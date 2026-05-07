"""Browser automation utilities using selenium + webdriver-manager.

Provides simple helpers used by automation tasks (open URL, search YouTube,
play music, etc.). This is a minimal, safe wrapper to avoid unwanted
automation by default.
"""
from typing import Optional
import logging
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
import time

logger = logging.getLogger(__name__)


def _create_driver(headless: bool = False):
    try:
        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument('--headless=new')
        driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=options)
        return driver
    except Exception:
        logger.exception("Failed to create Chrome driver")
        return None


def open_url(url: str, headless: bool = False) -> Optional[webdriver.Chrome]:
    driver = _create_driver(headless=headless)
    if not driver:
        return None
    try:
        driver.get(url)
        return driver
    except Exception:
        logger.exception("Failed to open url: %s", url)
        try:
            driver.quit()
        except Exception:
            pass
        return None


def search_youtube(query: str, headless: bool = False) -> Optional[str]:
    driver = open_url("https://www.youtube.com", headless=headless)
    if not driver:
        return None
    try:
        time.sleep(2)
        search = driver.find_element(By.NAME, 'search_query') if driver.find_elements(By.NAME, 'search_query') else None
        if not search:
            search = driver.find_element(By.CSS_SELECTOR, 'input#search')
        search.send_keys(query)
        search.send_keys(Keys.RETURN)
        time.sleep(2)
        # try to click first result
        els = driver.find_elements(By.ID, 'video-title')
        if els:
            els[0].click()
            return els[0].get_attribute('href')
        return None
    except Exception:
        logger.exception("YouTube search failed")
        try:
            driver.quit()
        except Exception:
            pass
        return None
