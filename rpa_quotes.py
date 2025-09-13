"""
RPA Script: extract the first N quotes from a web portal and paste them into another.

Features:
- Extract up to N quotes (text + optional author)
- Paste each quote into destination fields with retries
- Optional submit after paste
- Writes output CSV with status per quote
- Creates example config / csv if missing
"""

import csv
import datetime
import json
import logging
import os
import time
from typing import Dict, List, Optional

from selenium import webdriver
from selenium.common.exceptions import (
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options

# ----------------------------
# CONFIGURATION (defaults)
# ----------------------------
DEFAULT_CONFIG_PATH = (
    r"C:\Users\Alexis\Desktop\VSC\simple_rpa_copypaste\config.json"
)
DEFAULT_CSV_PATH = (
    r"C:\Users\Alexis\Desktop\VSC\simple_rpa_copypaste\records.csv"
)

DEFAULT_CONFIG = {
    "portal_a": {
        "url": "https://quotes.toscrape.com/",
        "selector": ".quote span.text",
        "author_selector": ".quote small.author",
    },
    "portal_b": {
        "url": "https://www.w3schools.com/html/html_forms.asp",
        "fields": {"first_name": "#fname"},
        "submit_selector": None,
        "login": None,
    },
    "behavior": {
        "quotes_limit": 10,
        "paste_retries": 3,
        "retry_delay_seconds": 1,
        "headless": True,
    },
}

# ----------------------------
# CONFIGURE LOGGING
# ----------------------------
logging.basicConfig(
    filename="rpa_log.txt",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


# ----------------------------
# HELPERS / I/O
# ----------------------------
def load_config(config_file: str = DEFAULT_CONFIG_PATH) -> Dict:
    """Load configuration from JSON; create an example if missing."""
    if not os.path.exists(config_file):
        parent_dir = os.path.dirname(config_file)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)
        with open(config_file, "w", encoding="utf-8") as f_obj:
            json.dump(DEFAULT_CONFIG, f_obj, indent=4, ensure_ascii=False)
        print(f"Created example config at: {config_file}")
        logging.info("Created default config file at %s", config_file)
        return DEFAULT_CONFIG

    with open(config_file, "r", encoding="utf-8") as f_obj:
        return json.load(f_obj)


def read_records(csv_file: str = DEFAULT_CSV_PATH) -> List[Dict]:
    """Read records from CSV; create an example CSV if missing."""
    if not os.path.exists(csv_file):
        parent_dir = os.path.dirname(csv_file)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)
        with open(csv_file, "w", newline="", encoding="utf-8") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(["record_id", "first_name", "last_name", "email"])
            writer.writerow(["1", "Juan", "Perez", "juan@example.com"])
        print(f"Created example CSV at: {csv_file}")
        logging.info("Created default records CSV at %s", csv_file)

    with open(csv_file, newline="", encoding="utf-8") as csvfile:
        return list(csv.DictReader(csvfile))


# ----------------------------
# SELENIUM SETUP
# ----------------------------
def setup_driver(headless: bool = True) -> webdriver.Chrome:
    """Initialize Selenium Chrome driver (headless optional)."""
    chrome_options = Options()
    if headless:
        chrome_options.add_argument("--headless")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--window-size=1920,1080")
        chrome_options.add_argument("--log-level=3")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-software-rasterizer")
    driver = webdriver.Chrome(options=chrome_options)
    return driver


# ----------------------------
# CORE ACTIONS
# ----------------------------
def login_portal(driver: webdriver.Chrome, login_config: Dict) -> None:
    """Perform login using selectors from login_config."""
    driver.get(login_config["url"])
    WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable(
            (By.CSS_SELECTOR, login_config["username_selector"])
        )
    ).send_keys(login_config["username"])
    driver.find_element(By.CSS_SELECTOR, login_config["password_selector"]).send_keys(
        login_config["password"]
    )
    driver.find_element(
        By.CSS_SELECTOR, login_config["submit_selector"]).click()
    print("Login completed.")
    logging.info("Login completed.")


def extract_multiple_quotes(
    driver: webdriver.Chrome,
    url: str,
    selector: str,
    author_selector: Optional[str] = None,
    limit: int = 10,
) -> List[Dict]:
    """
    Extract up to `limit` quotes from `url`.
    Returns list of dicts: {'text', 'author'}.
    """
    driver.get(url)
    WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, selector))
    )
    elements = driver.find_elements(By.CSS_SELECTOR, selector)
    texts = [el.text for el in elements[:limit]]

    authors = []
    if author_selector:
        try:
            author_elements = driver.find_elements(
                By.CSS_SELECTOR, author_selector)
            authors = [ae.text for ae in author_elements[:limit]]
        except (TimeoutException, WebDriverException):
            # If author extraction fails, default to empty strings
            authors = [""] * len(texts)
    else:
        authors = [""] * len(texts)

    quotes: List[Dict] = []
    for i, txt in enumerate(texts):
        quotes.append(
            {"text": txt, "author": authors[i] if i < len(authors) else ""}
        )
    return quotes


def paste_with_retries(
    driver: webdriver.Chrome,
    selector: str,
    value: str,
    retries: int = 3,
    retry_delay: float = 1.0,
) -> Optional[str]:
    """Attempt to send_keys(value) to selector with retries."""
    last_exc = None
    for attempt in range(1, retries + 1):
        try:
            element = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
            )
            element.clear()
            element.send_keys(value)
            return None
        except (TimeoutException, WebDriverException) as exc:
            logging.warning(
                "Paste attempt %s failed for selector %s: %s", attempt, selector, exc
            )
            time.sleep(retry_delay)
            last_exc = exc
    return str(last_exc)


def submit_if_needed(
    driver: webdriver.Chrome, submit_selector: Optional[str]
) -> Optional[str]:
    """Click submit button if selector provided; return error string on failure."""
    if not submit_selector:
        return None
    try:
        button = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, submit_selector))
        )
        button.click()
        time.sleep(0.5)
        return None
    except (TimeoutException, WebDriverException) as exc:
        return str(exc)


# ----------------------------
# HIGH LEVEL FLOW
# ----------------------------
def process_first_n_quotes(driver: webdriver.Chrome, config: Dict, n: int = 10) -> None:
    """Extract first n quotes and paste them into portal_b; save results CSV."""
    portal_a = config["portal_a"]
    portal_b = config["portal_b"]
    behavior = config.get("behavior", {})

    portal_a_url = portal_a["url"]
    portal_a_selector = portal_a["selector"]
    portal_a_author_selector = portal_a.get("author_selector")

    portal_b_url = portal_b["url"]
    portal_b_fields = portal_b["fields"]
    portal_b_submit = portal_b.get("submit_selector")
    portal_b_login = portal_b.get("login")

    paste_retries = behavior.get("paste_retries", 3)
    retry_delay = behavior.get("retry_delay_seconds", 1.0)

    if portal_b_login:
        login_portal(driver, portal_b_login)

    try:
        quotes = extract_multiple_quotes(
            driver,
            portal_a_url,
            portal_a_selector,
            author_selector=portal_a_author_selector,
            limit=n,
        )
    except (TimeoutException, WebDriverException) as exc:
        print(f"Failed to extract quotes from {portal_a_url}: {exc}")
        logging.error("Failed to extract quotes from %s: %s",
                      portal_a_url, exc)
        return

    if not quotes:
        print("No quotes found to process.")
        logging.info("No quotes found at %s", portal_a_url)
        return

    results: List[Dict] = []
    for idx, quote in enumerate(quotes, start=1):
        data_dict = {field: "" for field in portal_b_fields}
        mapped = False

        for logical in ("quote", "text", "author"):
            for field_key in portal_b_fields:
                if field_key.lower() == logical:
                    value = quote["author"] if logical == "author" else quote["text"]
                    data_dict[field_key] = value
                    mapped = True

        if not mapped:
            first_field = list(portal_b_fields.keys())[0]
            data_dict[first_field] = quote["text"]

        driver.get(portal_b_url)
        paste_error = None

        for field_key, selector in portal_b_fields.items():
            val = data_dict.get(field_key, "")
            if val == "":
                continue
            err = paste_with_retries(
                driver, selector, val, retries=paste_retries, retry_delay=retry_delay
            )
            if err:
                paste_error = f"Field {field_key} error: {err}"
                logging.error(
                    "Paste error for quote #%s field %s: %s", idx, field_key, err
                )
                break

        submit_error = None
        if paste_error is None and portal_b_submit:
            submit_error = submit_if_needed(driver, portal_b_submit)
            if submit_error:
                logging.error("Submit error for quote #%s: %s",
                              idx, submit_error)

        status = "OK" if (
            paste_error is None and submit_error is None) else "ERROR"
        err_msg = paste_error or submit_error or ""
        results.append(
            {
                "index": idx,
                "quote": quote["text"],
                "author": quote.get("author", ""),
                "status": status,
                "error": err_msg,
            }
        )

        print(f"Quote #{idx}: status={status}")
        logging.info("Quote #%s processed status=%s", idx, status)

    out_dir = os.path.dirname(DEFAULT_CSV_PATH) or "."
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = os.path.join(out_dir, f"output_quotes_{timestamp}.csv")
    with open(out_path, "w", newline="", encoding="utf-8") as outf:
        writer = csv.writer(outf)
        writer.writerow(["index", "quote", "author", "status", "error"])
        for r in results:
            writer.writerow(
                [r["index"], r["quote"], r["author"], r["status"], r["error"]])
    print(f"Wrote results to {out_path}")
    logging.info("Wrote results to %s", out_path)


# ----------------------------
# ENTRYPOINT
# ----------------------------
def main() -> None:
    """Main entry point for the script."""
    config = load_config(DEFAULT_CONFIG_PATH)
    _ = read_records(DEFAULT_CSV_PATH)
    behavior = config.get("behavior", {})
    headless = behavior.get("headless", True)
    driver = setup_driver(headless=headless)

    try:
        limit = behavior.get("quotes_limit", 10)
        process_first_n_quotes(driver, config, n=limit)
    finally:
        driver.quit()
        print("Process finished.")


if __name__ == "__main__":
    main()
