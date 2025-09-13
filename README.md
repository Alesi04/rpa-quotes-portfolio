# RPA Quotes Project

This is a simple RPA (Robotic Process Automation) script built with Python and Selenium.  
It extracts quotes from one web portal and pastes them into another automatically.  
The project uses CSV and JSON files for configuration and logging for activity tracking.

## Features

- Extracts the first 10 quotes from the source portal.
- Pastes the quotes into the destination portal automatically.
- Configurable via `config.json` and `records.csv`.
- Logs all activity in `rpa_log.txt` for easy tracking.
- Headless mode supported for background execution.

## Requirements

- Python 3.8+  
- Google Chrome browser  
- ChromeDriver compatible with your Chrome version  
- Python packages: `selenium`

Install dependencies with:

```bash
pip install selenium
