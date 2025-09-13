#!/usr/bin/env python3
"""
LinkedIn Job Application Automation Script
Python 3.13 compatible
"""

import os
import sys
import time
import random
import urllib.parse
from datetime import datetime
from pathlib import Path

# Third-party imports
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException, 
    ElementClickInterceptedException, StaleElementReferenceException
)
from webdriver_manager.chrome import ChromeDriverManager
from dotenv import load_dotenv

# Configuration
CONFIG = {
    "job_title": "Software Engineer",
    "location": "Remote",
    "resume_path": r"C:/Users/rk240/Downloads/Rajan-kumar@Resume.pdf (1).pdf",
    "max_applications": 500,
    "sleep_min": 0.5,
    "sleep_max": 1.5,
    "include_keywords": [],     # apply only if title contains one (empty = apply to all)
    "exclude_keywords": ["senior", "manager"] # skip if title contains any
}

# Profile reuse (default off)
USER_DATA_DIR = None  # e.g. r"C:/Users/rk240/AppData/Local/Google/Chrome/User Data"
PROFILE_DIR   = None  # e.g. "Default"

# Load environment variables from specific path
ENV_PATH = r"C:\Users\rk240\OneDrive\Desktop\Boat_JOB\.env"
load_dotenv(ENV_PATH)

def human_delay():
    """Random human-like delay"""
    time.sleep(random.uniform(CONFIG["sleep_min"], CONFIG["sleep_max"]))

def save_debug_artifacts(driver, stage):
    """Save screenshot and HTML dump for debugging"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    try:
        # Screenshot
        screenshot_path = f"debug_{stage}_{timestamp}.png"
        driver.save_screenshot(screenshot_path)
        print(f"Debug screenshot saved: {screenshot_path}")
        
        # HTML dump
        html_path = f"debug_{stage}_{timestamp}.html"
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(driver.page_source)
        print(f"Debug HTML saved: {html_path}")
        
    except Exception as e:
        print(f"Error saving debug artifacts: {repr(e)}")

def build_driver():
    """Initialize Chrome driver with anti-automation hardening"""
    print("Initializing Chrome driver...")
    
    chrome_options = Options()
    chrome_options.add_argument("--start-maximized")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    
    # Profile reuse if configured
    if USER_DATA_DIR and PROFILE_DIR:
        chrome_options.add_argument(f"--user-data-dir={USER_DATA_DIR}")
        chrome_options.add_argument(f"--profile-directory={PROFILE_DIR}")
        print(f"Using profile: {PROFILE_DIR}")
    
    try:
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        
        # Remove webdriver flag
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        })
        
        return driver
        
    except Exception as e:
        print(f"Error initializing driver: {repr(e)}")
        raise

def captcha_present(driver):
    """Check if CAPTCHA or challenge is present"""
    captcha_selectors = [
        "iframe[src*='captcha']",
        "iframe[src*='challenge']",
        ".captcha-container",
        "#captcha",
        "[data-testid*='captcha']",
        ".challenge-page"
    ]
    
    for selector in captcha_selectors:
        try:
            elements = driver.find_elements(By.CSS_SELECTOR, selector)
            if elements and elements[0].is_displayed():
                return True
        except Exception:
            continue
    
    return False

def wait_for_captcha_clear(driver, timeout=300):
    """Wait for CAPTCHA to be cleared (max 5 minutes)"""
    print("CAPTCHA/challenge detected. Please solve it manually...")
    
    start_time = time.time()
    while time.time() - start_time < timeout:
        if not captcha_present(driver):
            print("CAPTCHA cleared! Continuing...")
            return True
        time.sleep(5)  # Check every 5 seconds
    
    print("CAPTCHA timeout reached. Exiting...")
    return False

def login(driver):
    """Login to LinkedIn using credentials from .env"""
    print("Logging into LinkedIn...")
    
    try:
        driver.get("https://www.glassdoor.com/member/profile/login")
        human_delay()
        
        # Get credentials
        email = os.getenv("rajankumar.er1@gmail.com")
        password = os.getenv("Rudra@9643")
        
        if not email or password:
            raise ValueError("LinkedIn credentials not found in .env file")
        
        # Fill login form
        email_field = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "username"))
        )
        email_field.send_keys(email)
        human_delay()
        
        password_field = driver.find_element(By.ID, "password")
        password_field.send_keys(password)
        human_delay()
        
        # Submit login
        login_button = driver.find_element(By.XPATH, "//button[@type='submit']")
        login_button.click()
        human_delay()
        
        # Check for CAPTCHA/2FA after login
        if captcha_present(driver):
            if not wait_for_captcha_clear(driver):
                return False
        
        # Wait for successful login (feed page)
        WebDriverWait(driver, 15).until(
            EC.any_of(
                EC.presence_of_element_located((By.CLASS_NAME, "feed-nav-item")),
                EC.presence_of_element_located((By.CLASS_NAME, "global-nav__primary-link"))
            )
        )
        
        print("Successfully logged into LinkedIn")
        return True
        
    except Exception as e:
        print(f"Login failed: {repr(e)}")
        save_debug_artifacts(driver, "login_failure")
        return False

def build_jobs_url(job_title, location, easy_apply=True):
    """Build LinkedIn jobs search URL with Easy Apply filter"""
    base_url = "https://www.linkedin.com/jobs/search/?"
    
    params = {
        "keywords": job_title,
        "location": location
    }
    
    if easy_apply:
        params["f_AL"] = "true"
    
    # URL encode parameters
    encoded_params = []
    for key, value in params.items():
        encoded_key = urllib.parse.quote_plus(str(key))
        encoded_value = urllib.parse.quote_plus(str(value))
        encoded_params.append(f"{encoded_key}={encoded_value}")
    
    return base_url + "&".join(encoded_params)

def open_job_search(driver):
    """Navigate to jobs search and wait for results"""
    print(f"Searching for '{CONFIG['job_title']}' jobs in '{CONFIG['location']}'...")
    
    try:
        jobs_url = build_jobs_url(CONFIG["job_title"], CONFIG["location"])
        driver.get(jobs_url)
        human_delay()
        
        # Wait for job results with multiple possible selectors
        result_selectors = [
            "ul.jobs-search-results__list li",
            "div.jobs-search-results-list__list-item",
            "[data-occludable-job-id]"
        ]
        
        jobs_found = False
        for selector in result_selectors:
            try:
                WebDriverWait(driver, 15).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                )
                jobs_found = True
                break
            except TimeoutException:
                continue
        
        if not jobs_found:
            # Check for empty state
            empty_state_selectors = [
                ".jobs-search-no-results",
                ".jobs-search-no-results__content",
                "*[text()*='No matching jobs']"
            ]
            
            for selector in empty_state_selectors:
                try:
                    driver.find_element(By.CSS_SELECTOR, selector)
                    print("No matching jobs found. Exiting gracefully.")
                    return False
                except NoSuchElementException:
                    continue
            
            print("Job results not loaded and no empty state detected")
            save_debug_artifacts(driver, "search_load_failure")
            return False
        
        print("Job search results loaded successfully")
        return True
        
    except Exception as e:
        print(f"Error opening job search: {repr(e)}")
        save_debug_artifacts(driver, "search_failure")
        return False

def should_apply_to_job(job_title):
    """Check if job title meets include/exclude criteria"""
    title_lower = job_title.lower()
    
    # Check exclude keywords first
    for exclude_keyword in CONFIG["exclude_keywords"]:
        if exclude_keyword.lower() in title_lower:
            return False
    
    # Check include keywords
    if CONFIG["include_keywords"]:
        for include_keyword in CONFIG["include_keywords"]:
            if include_keyword.lower() in title_lower:
                return True
        return False  # No include keywords matched
    
    return True  # No include keywords specified, so apply

def apply_to_job(driver, job_card):
    """Apply to a single job"""
    try:
        # Scroll into view and click job card
        driver.execute_script("arguments[0].scrollIntoView(true);", job_card)
        time.sleep(0.3)  # Quick delay for scroll
        
        # Try regular click first, fallback to JavaScript click
        try:
            WebDriverWait(driver, 3).until(EC.element_to_be_clickable(job_card))
            job_card.click()
        except (ElementClickInterceptedException, TimeoutException):
            driver.execute_script("arguments[0].click();", job_card)
        
        time.sleep(0.5)  # Quick delay for page load
        
        # Get job title from detail pane
        job_title_selectors = [
            ".job-details-jobs-unified-top-card__job-title",
            ".jobs-unified-top-card__job-title",
            ".job-details-job-summary__job-title",
            "h1"
        ]
        
        job_title = "Unknown Job"
        for selector in job_title_selectors:
            try:
                title_element = driver.find_element(By.CSS_SELECTOR, selector)
                job_title = title_element.text.strip()
                break
            except NoSuchElementException:
                continue
        
        print(f"Attempting to apply to: {job_title}")
        
        # Check if we should apply to this job
        if not should_apply_to_job(job_title):
            print(f"Skipping job due to keyword filters: {job_title}")
            return False
        
        # Find Easy Apply button
        apply_button_selectors = [
            "button.jobs-apply-button",
            "button[data-control-name*='inapply']",
            "button[aria-label*='Easy Apply']",
            "button[aria-label*='Apply']",
            "button[aria-label*='Quick Apply']"
        ]
        
        apply_button = None
        for selector in apply_button_selectors:
            try:
                buttons = driver.find_elements(By.CSS_SELECTOR, selector)
                for button in buttons:
                    if button.is_displayed() and button.is_enabled():
                        button_text = button.text.lower()
                        if any(keyword in button_text for keyword in ["easy apply", "apply", "quick apply"]):
                            apply_button = button
                            break
                if apply_button:
                    break
            except Exception:
                continue
        
        if not apply_button:
            print(f"No Easy Apply button found for: {job_title}")
            return False
        
        # Click apply button with fallback
        try:
            WebDriverWait(driver, 3).until(EC.element_to_be_clickable(apply_button))
            apply_button.click()
        except (ElementClickInterceptedException, TimeoutException):
            driver.execute_script("arguments[0].click();", apply_button)
        
        time.sleep(0.5)  # Quick delay for modal load
        
        # Handle application wizard
        if handle_application_wizard(driver):
            # Log successful application
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open("applied_jobs.txt", "a", encoding="utf-8") as f:
                f.write(f"{timestamp} - {job_title}\n")
            print(f"Successfully applied to: {job_title}")
            return True
        else:
            print(f"Failed to complete application for: {job_title}")
            return False
            
    except Exception as e:
        print(f"Error applying to job: {repr(e)}")
        return False

def handle_application_wizard(driver):
    """Handle the application modal wizard"""
    try:
        # Wait for modal to appear
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".jobs-easy-apply-modal, .application-modal"))
        )
        
        # Upload resume if file input is present
        resume_path = CONFIG["resume_path"]
        if resume_path and os.path.exists(resume_path):
            try:
                file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
                for file_input in file_inputs:
                    if file_input.is_displayed():
                        file_input.send_keys(resume_path)
                        time.sleep(0.5)  # Quick delay for file upload
                        print("Resume uploaded")
                        break
            except Exception as e:
                print(f"Error uploading resume: {repr(e)}")
        
        # Button priority order
        button_priority = [
            "submit",
            "done", 
            "review",
            "next",
            "continue",
            "apply"
        ]
        
        max_iterations = 10
        iteration = 0
        
        while iteration < max_iterations:
            iteration += 1
            time.sleep(0.3)  # Quick delay between button searches
            
            # Find all buttons in the modal with comprehensive selectors
            all_buttons = driver.find_elements(By.CSS_SELECTOR, "button")
            
            button_clicked = False
            
            for priority_word in button_priority:
                if button_clicked:
                    break
                    
                # Check all buttons for matching text or attributes
                for button in all_buttons:
                    try:
                        if not (button.is_displayed() and button.is_enabled()):
                            continue
                            
                        # Check button text
                        button_text = button.text.lower().strip()
                        
                        # Check aria-label
                        aria_label = button.get_attribute("aria-label")
                        aria_text = aria_label.lower() if aria_label else ""
                        
                        # Check data attributes
                        data_control = button.get_attribute("data-control-name")
                        data_text = data_control.lower() if data_control else ""
                        
                        # Check class names
                        class_names = button.get_attribute("class")
                        class_text = class_names.lower() if class_names else ""
                        
                        # Match priority word in any of these attributes
                        if (priority_word in button_text or 
                            priority_word in aria_text or 
                            priority_word in data_text or 
                            priority_word in class_text):
                            
                            # Try regular click first, fallback to JavaScript
                            try:
                                WebDriverWait(driver, 2).until(EC.element_to_be_clickable(button))
                                button.click()
                            except (ElementClickInterceptedException, TimeoutException):
                                driver.execute_script("arguments[0].click();", button)
                            
                            print(f"Clicked '{priority_word}' button (text: '{button_text}')")
                            time.sleep(0.3)  # Quick delay after button click
                            button_clicked = True
                            
                            # Check if we clicked Submit or Done (end states)
                            if priority_word in ["submit", "done"]:
                                return True
                            break
                            
                    except Exception as e:
                        continue
            
            if not button_clicked:
                print("No more buttons to click in application wizard")
                break
        
        print("Application wizard completed (max iterations reached)")
        return True
        
    except Exception as e:
        print(f"Error in application wizard: {repr(e)}")
        return False

def iterate_and_apply(driver):
    """Iterate through job cards and apply to jobs"""
    print("Starting job application process...")
    
    applications_count = 0
    max_applications = CONFIG["max_applications"]
    
    try:
        # Get all job cards (handles lazy loading)
        job_card_selectors = [
            "ul.jobs-search-results__list li",
            "div.jobs-search-results-list__list-item",
            "[data-occludable-job-id]"
        ]
        
        job_cards = []
        for selector in job_card_selectors:
            try:
                cards = driver.find_elements(By.CSS_SELECTOR, selector)
                if cards:
                    job_cards = cards
                    break
            except Exception:
                continue
        
        if not job_cards:
            print("No job cards found")
            return applications_count
        
        print(f"Found {len(job_cards)} job cards")
        
        for i, job_card in enumerate(job_cards):
            if applications_count >= max_applications:
                print(f"Reached maximum applications limit ({max_applications})")
                break
            
            try:
                # Scroll to load more jobs if needed
                if i % 10 == 0:  # Every 10th job, scroll to load more
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    time.sleep(0.5)  # Quick scroll delay
                
                if apply_to_job(driver, job_card):
                    applications_count += 1
                    print(f"Applications submitted: {applications_count}/{max_applications}")
                
                time.sleep(0.2)  # Minimal delay between jobs
                
            except StaleElementReferenceException:
                print("Job card became stale, skipping...")
                continue
            except Exception as e:
                print(f"Error processing job card {i}: {repr(e)}")
                continue
        
        return applications_count
        
    except Exception as e:
        print(f"Error in job iteration: {repr(e)}")
        return applications_count

def main():
    """Main function"""
    driver = None
    
    try:
        print("Starting LinkedIn Job Application Automation")
        print(f"Target: {CONFIG['job_title']} in {CONFIG['location']}")
        print(f"Max applications: {CONFIG['max_applications']}")
        
        # Initialize driver
        driver = build_driver()
        
        # Login
        if not login(driver):
            print("Login failed. Exiting.")
            return
        
        # Open job search
        if not open_job_search(driver):
            print("Job search failed. Exiting.")
            return
        
        # Apply to jobs
        applications_count = iterate_and_apply(driver)
        
        print(f"\nJob application automation completed!")
        print(f"Total applications submitted: {applications_count}")
        
    except KeyboardInterrupt:
        print("\nScript interrupted by user")
    except Exception as e:
        print(f"Unexpected error: {repr(e)}")
        if driver:
            save_debug_artifacts(driver, "unexpected_error")
    finally:
        if driver:
            print("Closing browser...")
            driver.quit()

if __name__ == "__main__":
    main()