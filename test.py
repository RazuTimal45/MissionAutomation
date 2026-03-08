# test.py - CORRECTED VERSION
import requests
import os
import logging
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import TimeoutException
import time
import threading
from urllib.parse import urlparse, parse_qs, urlencode
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter

# ==================== CONFIGURATION ====================
ADD_ITEMS_API = "http://localhost:5055/bot-submissions"

def setup_logging(thread_id):
    """Create a separate logger for each thread"""
    log_filename = f"nepal_mission_automation_{thread_id}_{int(time.time())}.log"
    
    logger = logging.getLogger(f"mission_automation_{thread_id}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.handlers = []
    
    fh = logging.FileHandler(log_filename, encoding='utf-8')
    fh.setLevel(logging.INFO)
    
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    
    formatter = logging.Formatter('%(asctime)s | %(name)s | %(levelname)-8s | %(message)s')
    fh.setFormatter(formatter)
    ch.setFormatter(formatter)
    
    logger.addHandler(fh)
    logger.addHandler(ch)
    
    logger.info(f"Log file: {os.path.abspath(log_filename)}")
    return logger

def download_file(url, filename, log):
    """Download file from URL"""
    try:
        response = requests.get(url, stream=True, timeout=30)
        response.raise_for_status()
        with open(filename, "wb") as f:
            for chunk in response.iter_content(1024):
                f.write(chunk)
        log.info(f"Downloaded: {filename}")
    except Exception as e:
        log.error(f"Failed to download {url}: {e}")
        raise

def get_extension_from_url(url):
    return os.path.splitext(url.split("?")[0])[1]



def upload_file(driver, wait, xpath, file_path, log):
    try:
        file_input = wait.until(
            EC.presence_of_element_located((By.XPATH, xpath))
        )

        driver.execute_script("""
            arguments[0].style.display='block';
            arguments[0].style.opacity=1;
            arguments[0].style.visibility='visible';
        """, file_input)

        file_input.send_keys(os.path.abspath(file_path))

        # 🔥 Force Quasar to notice the file
        driver.execute_script("""
            arguments[0].dispatchEvent(new Event('change', { bubbles: true }));
        """, file_input)

        log.info(f"✅ Uploaded: {file_path}")

    except Exception as e:
        log.error(f"❌ Upload failed: {e}")
        raise

def fill_if_needed(input_el, new_value, log, field_name="field"):
    """Fill input only if empty or incorrect (Quasar-safe)"""
    current_value = input_el.get_attribute("value") or ""

    log.info(f"{field_name} current value: '{current_value}'")

    # Normalize comparison
    if current_value.strip() == (new_value or "").strip():
        log.info(f"{field_name} already correct → skipping")
        return

    log.info(f"Updating {field_name} → '{new_value}'")
    input_el.click()
    input_el.send_keys(Keys.CONTROL, "a")
    input_el.send_keys(Keys.DELETE)
    time.sleep(0.1)
    input_el.send_keys(new_value)

def process_application(data, thread_id):
    """Process a single Mission application in a separate browser"""
    log = setup_logging(thread_id)
    driver = None
    user_photo_path = None
    passport_path = None
    
    try:
        log.info(f"{'='*60}")
        log.info(f"Starting automation for Application #{thread_id}")
        log.info(f"{'='*60}")
        
        # CORRECTED: Extract data with proper field names
        PASSPORT_COUNTRY = (data.get("passport_country") or data.get("passportIssuedPlace") or data.get("applyingFrom"))
        VISA_TYPE = data.get("visa_type", "Tourist")
        PASSPORT_NUMBER = data.get("passportNo") or data.get("passport_number") or ""
        raw_dob = data.get("dob", "")
        DOB = raw_dob.split("T")[0] if raw_dob else ""
        
        # Use the computed full_name field
        FULL_NAME = f"{data.get('firstName', '').strip()} {data.get('lastName', '').strip()}".strip()
        
        GENDER = data.get("gender", "")
        OCCUPATION = data.get("occupation", "")
        COUNTRY_ADDRESS = data.get("country_address", "")
        COUNTRY_NUMBER = data.get("country_number", "")  # Original phone from country
        EMAIL = data.get("email", "")
        
        # Use both possible field names for passport validity
        raw_passport_validity = data.get("passport_validity", data.get("passportExpiryDate", ""))
        PASSPORT_VALIDITY = raw_passport_validity.split("T")[0] if raw_passport_validity else ""
        
        VISA_OPTION = data.get("visa_option", "")
        
        # Use the computed purpose_of_visa field
        PURPOSE_OF_VISA =  data.get("visitReason", "")
        
        HOTEL_ADDRESS = data.get("hotel_address", "")
        
        # Use both possible field names for Nepal contact
        COUNTRY_NUMBER_OPTIONAL = data.get("stayContactNo", "")
        
        # Use both possible field names for passport scan
        PASSPORT_SCAN_URL = data.get("passportImgUrl", "")
        
        # Use both possible field names for user photo
        USER_PHOTO_URL =data.get("photoUrl", "")
        
        

        download_success = True

        try:
            download_file(USER_PHOTO_URL, user_photo_path, log)
        except Exception as exc:
            log.error(f"Failed to download user photo: {exc}")
            download_success = False

        try:
            download_file(PASSPORT_SCAN_URL, passport_path, log)
        except Exception as exc:
            log.error(f"Failed to download passport scan: {exc}")
            download_success = False

        if not download_success:
            log.warning("One or both files failed to download → uploads will likely fail")
            # You can raise here if you want to stop, or continue for testing
            
        
        # Setup Chrome with anti-detection
        log.info("Initializing Chrome browser...")
        options = webdriver.ChromeOptions()
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        options.add_argument("--start-maximized")
        
        driver = webdriver.Chrome(options=options)
        wait = WebDriverWait(driver, 20)
        actions = ActionChains(driver)
        
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined});")
        
        log.info("Opening Nepal Mission application form...")
        driver.get(f"https://nepaliport-new.immigration.gov.np/online-visa-missionManage/application?dob={DOB}")
        
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".q-form")))
        time.sleep(0.5)
    
        
        # Step 1: Initial Form Fields
        embassy_input = wait.until(
            EC.element_to_be_clickable((
                By.XPATH, "//input[@aria-label='Select Embassy' and @role='combobox']"
            ))
        )

        embassy_input.click()
        embassy_input.clear()
        embassy_input.send_keys("bangkok")
        time.sleep(0.5)

        # 🔥 Quasar needs this
        embassy_input.send_keys(Keys.ARROW_DOWN)
        embassy_input.send_keys(Keys.ENTER)
        time.sleep(0.3)


        log.info(f"Filling Passport Country: {PASSPORT_COUNTRY}")

        country_input = wait.until(
            EC.element_to_be_clickable((
                By.XPATH, "//input[@aria-label='Select Nationality' and @role='combobox']"
            ))
        )

        country_input.click()
        country_input.clear()
        country_input.send_keys(PASSPORT_COUNTRY)
        time.sleep(0.5)

        # 🔥 Select first filtered option (Quasar way)
        country_input.send_keys(Keys.ARROW_DOWN)
        country_input.send_keys(Keys.ENTER)

        time.sleep(0.3)


        log.info(f"Selecting Visa Type: {VISA_TYPE}")

        # Wait until input is clickable
        visa_input = wait.until(
            EC.element_to_be_clickable((
                By.XPATH, "//input[@aria-label='Select Visa Type' and @role='combobox']"
            ))
        )

        # Click and clear input
        visa_input.click()
        visa_input.send_keys(Keys.CONTROL, "a")
        visa_input.send_keys(Keys.DELETE)

        # Type the visa type (partial typing is usually enough)
        visa_input.send_keys('Tourist')
        time.sleep(0.5)  # wait for dropdown to filter

        # Select first option from filtered list
        visa_input.send_keys(Keys.ARROW_DOWN)
        visa_input.send_keys(Keys.ENTER)

        time.sleep(0.3)

        
        log.info(f"Entering Passport Number: {PASSPORT_NUMBER}")

        passport_input = wait.until(
            EC.element_to_be_clickable((
                By.XPATH, "//input[@aria-label='Passport No.' and @type='text']"
            ))
        )

        passport_input.click()
        passport_input.send_keys(Keys.CONTROL, "a")
        passport_input.send_keys(Keys.DELETE)
        passport_input.send_keys(PASSPORT_NUMBER)
        passport_input.send_keys(Keys.TAB)
        time.sleep(0.5)
    
        
        
        log.info("Clicking first PROCEED button...")

        # Wait until button with text 'PROCEED' is clickable
        proceed_btn = wait.until(
            EC.element_to_be_clickable((
                By.XPATH, "//button[.//span[text()='PROCEED']]"
            ))
        )

        time.sleep(0.3)

        # Use ActionChains to move and click
        actions = ActionChains(driver)
        actions.move_to_element(proceed_btn).pause(0.3).click().perform()

        log.info("✅ First PROCEED clicked!")
        
        wait.until(EC.presence_of_element_located((By.XPATH, "//input[@aria-label='Full Name']")))
      
        
        # Modify URL to include passport_validity
        current_url = driver.current_url
        log.info(f"Current URL: {current_url}")
        
        parsed_url = urlparse(current_url)
        query_params = parse_qs(parsed_url.query)
        query_params['passport_validity'] = [PASSPORT_VALIDITY]
        query_params['full_name'] = [FULL_NAME]
        query_params['user_image'] = [USER_PHOTO_URL]
        query_params['passport_scan_image'] = [PASSPORT_SCAN_URL]
        new_query_string = urlencode(query_params, doseq=True)
        new_url = f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}?{new_query_string}"
        
        log.info(f"Navigating to URL with passport_validity parameter...")
        driver.get(new_url)
        wait.until(EC.presence_of_element_located((By.XPATH, "//input[@aria-label='Full Name']")))
        time.sleep(0.3)
      
        
        driver.save_screenshot(f"step1_complete_{thread_id}.png")
        
        # Step 2: Personal Details
        log.info("=== Filling Personal Details ===")
        
        log.info(f"Re-filling Full Name after reload: {FULL_NAME}")

        full_name_input = wait.until(
            EC.element_to_be_clickable((By.XPATH, "//input[@aria-label='Full Name']"))
        )

        full_name_input.send_keys(Keys.CONTROL, "a")
        full_name_input.send_keys(Keys.DELETE)
        full_name_input.send_keys(FULL_NAME)
        time.sleep(0.5)

        log.info(f"Selecting Gender: {GENDER}")

        # Wait for the input to be clickable
        gender_input = wait.until(
            EC.element_to_be_clickable((
                By.XPATH, "//input[@aria-label='Select Gender' and @role='combobox']"
            ))
        )
        time.sleep(0.2)
        # Click input and clear it (Quasar-safe)
        actions = ActionChains(driver)
        actions.move_to_element(gender_input).click().perform()
        gender_input.send_keys(Keys.CONTROL, "a")
        gender_input.send_keys(Keys.DELETE)
        time.sleep(0.2)

        # Type partial gender (optional, for filtering)
        gender_input.send_keys(GENDER)
        time.sleep(0.2)

        # Select first option from dropdown
        gender_input.send_keys(Keys.ARROW_DOWN)
        gender_input.send_keys(Keys.ENTER)

        time.sleep(0.2)
        # ✅ NEW - Use this:
        log.info(f"Selecting Occupation: {OCCUPATION}")
        occupation_input = wait.until(EC.element_to_be_clickable((
            By.XPATH, "//input[@aria-label='Select Occupation' and @type='search']"
        )))
        time.sleep(0.2)
        # Click and type
        actions = ActionChains(driver)
        actions.move_to_element(occupation_input).click().perform()

        # Clear and type occupation
        occupation_input.send_keys(Keys.CONTROL, "a")
        occupation_input.send_keys(Keys.DELETE)
        occupation_input.send_keys(OCCUPATION)
        time.sleep(0.5)  # Wait for dropdown to filter

        # Select using keyboard (most reliable)
        occupation_input.send_keys(Keys.ARROW_DOWN)
        occupation_input.send_keys(Keys.ENTER)
        time.sleep(0.3)

        log.info("✅ Occupation selected")
        
        # log.info(f"Filling Address: {COUNTRY_ADDRESS}")
        # address_input = wait.until(EC.presence_of_element_located((By.XPATH, 
        #     "//input[contains(@aria-label, 'Address of') or contains(@aria-label, 'Address')]")))
        # address_input.clear()
        # address_input.send_keys(COUNTRY_ADDRESS)
        # time.sleep(0.3)
        address_input = wait.until(EC.presence_of_element_located((
            By.XPATH, "//input[contains(@aria-label, 'Address of') or contains(@aria-label, 'Address')]"
        )))

        fill_if_needed(address_input, COUNTRY_ADDRESS, log, "Address")
        time.sleep(0.3)

        
        # log.info(f"Filling Phone Number: {COUNTRY_NUMBER}")
        # phone_input = wait.until(EC.presence_of_element_located((By.XPATH, 
        #     "//input[contains(@aria-label, 'Contact Number') or contains(@aria-label, 'Phone')]")))
        # phone_input.clear()
        # phone_input.send_keys(COUNTRY_NUMBER)
        # time.sleep(0.2)
        phone_input = wait.until(EC.presence_of_element_located((
            By.XPATH, "//input[contains(@aria-label, 'Contact Number') or contains(@aria-label, 'Phone')]"
        )))

        fill_if_needed(phone_input, COUNTRY_NUMBER, log, "Phone")
        time.sleep(0.2)

        
        # log.info(f"Filling Email: {EMAIL}")
        # email_input = wait.until(EC.presence_of_element_located((By.XPATH, "//input[@aria-label='Email ']")))
        # email_input.clear()
        # email_input.send_keys(EMAIL)
        # time.sleep(0.3)
        email_input = wait.until(EC.presence_of_element_located((
            By.XPATH, "//input[normalize-space(@aria-label)='Email']"
        )))

        fill_if_needed(email_input, EMAIL, log, "Email")
        time.sleep(0.3)



        log.info('in this reach')
        # User Photo
        # log.info("Uploading User Photo...")
        # upload_file(
        #     driver,
        #     wait,
        #     "/html/body/div[1]/div/div[2]/div/div[3]/div/div/form/div[2]/div[9]/div/div[1]/label/div/div[1]/div[2]/div[2]/input[1]",
        #     user_photo_path,
        #     log
        # )
        # time.sleep(1)  # Also increased wait time

        # log.info("Uploading Passport Scan...")
        # upload_file(
        #     driver,
        #     wait,
        #     "/html/body/div[1]/div/div[2]/div/div[3]/div/div/form/div[4]/div[4]/div/div[1]/label/div/div[1]/div[2]/div[2]/input[1]",
        #     passport_path,   
        #     log
        # )
        # time.sleep(1)

        log.info("Clicking second PROCEED button...")
        proceed_btn_1 = wait.until(EC.element_to_be_clickable((By.XPATH, 
            "//button[@data-testid='proceed-btn-1']")))
        driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'smooth'});", proceed_btn_1)
        time.sleep(0.2)
        actions.move_to_element(proceed_btn_1).pause(0.5).click().perform()
        log.info("✅ Second PROCEED clicked!")
        time.sleep(0.2)
        
        # Step 3: Visa Details
        log.info("=== Filling Visa Details ===")
        
        log.info(f"Selecting Visa Option: {VISA_OPTION}")
        visa_option_input = wait.until(EC.element_to_be_clickable((By.XPATH, 
            "//input[@aria-label='Visa option']")))
        visa_option_input.click()
        time.sleep(0.3)
        visa_option_input.clear()
        visa_option_input.send_keys(VISA_OPTION)
        time.sleep(0.2)
        
        first_option = wait.until(EC.element_to_be_clickable((By.XPATH, 
            "(//div[@role='option'])[1]")))
        driver.execute_script("arguments[0].click();", first_option)
        time.sleep(0.2)
        
        
        log.info(f"Selecting Purpose Of Visa: {PURPOSE_OF_VISA}")
        purpose_input = wait.until(EC.element_to_be_clickable((By.XPATH, 
            "//input[@aria-label='purpose_of_visa' and @type='search']")))
        purpose_input.click()
        time.sleep(0.3)
        purpose_input.clear()
        purpose_input.send_keys(PURPOSE_OF_VISA)
        time.sleep(0.2)
        
        purpose_option = wait.until(EC.element_to_be_clickable((By.XPATH, 
            "(//div[@role='option'])[1]")))
        driver.execute_script("arguments[0].click();", purpose_option)
        time.sleep(0.3)
        
        log.info(f"Filling Hotel Address: {HOTEL_ADDRESS}")
        hotel_input = wait.until(EC.presence_of_element_located((By.XPATH, 
            "//input[@aria-label='Address/Hotel ']")))
        hotel_input.clear()
        hotel_input.send_keys(HOTEL_ADDRESS)
        time.sleep(0.2)
        
        log.info(f"Filling Nepal Contact Number: {COUNTRY_NUMBER_OPTIONAL}")
        nepal_contact_input = wait.until(EC.presence_of_element_located((By.XPATH, 
            "//input[@aria-label='Contact Number of Nepal (Optional)']")))
        nepal_contact_input.clear()
        nepal_contact_input.send_keys(COUNTRY_NUMBER_OPTIONAL)
        time.sleep(0.3)
        
        log.info("Clicking third PROCEED button...")
        proceed_btn_2 = wait.until(EC.element_to_be_clickable((By.XPATH, 
            "//button[@data-testid='proceed-btn-2']")))
        proceed_btn_2.click()
        time.sleep(0.3)
        
        log.info("Clicking final PROCEED button...")
        proceed_btn_3 = wait.until(EC.element_to_be_clickable((By.XPATH, 
            "//button[@data-testid='proceed-btn-3']")))
        proceed_btn_3.click()
        
        log.info("✅ All fields filled successfully!")
        driver.save_screenshot(f"application_complete_{thread_id}.png")
        log.info(f"Screenshot saved: application_complete_{thread_id}.png")
        
        log.info(f"{'='*60}")
        log.info(f"✅ APPLICATION #{thread_id} COMPLETED SUCCESSFULLY!")
        log.info(f"Check OTP in email: {EMAIL}")
        log.info(f"{'='*60}")
        
        # Keep browser open
        log.info("\n⏸️  Browser will remain open. Press Enter to close...")
        input(f"[Application #{thread_id}] Press Enter to close browser...")
        
    except TimeoutException as e:
        log.error(f"⏰ Timeout error: {e}")
        if driver:
            driver.save_screenshot(f"timeout_error_{thread_id}.png")
            log.error(f"Screenshot saved: timeout_error_{thread_id}.png")
    except Exception as e:
        log.error(f"❌ Error: {e}")
        if driver:
            driver.save_screenshot(f"error_{thread_id}.png")
            log.error(f"Screenshot saved: error_{thread_id}.png")
    finally:
        if driver:
            driver.quit()
            log.info(f"Browser for Application #{thread_id} closed")
        
        # Clean up downloaded files
        try:
            if 'user_photo_path' in locals() and os.path.exists(user_photo_path):
                os.remove(user_photo_path)
            if 'passport_path' in locals() and os.path.exists(passport_path):
                os.remove(passport_path)
        except:
            pass

def main():
    """Main function to continuously poll API and spawn browser threads"""
    print("="*70)
    print("           NEPAL Mission MULTI-BROWSER AUTOMATION")
    print("="*70)
    print(f"API Endpoint: {ADD_ITEMS_API}")
    print("Status: Monitoring API for new applications...")
    print("="*70)
    print()
    
    processed_count = 0
    last_data_length = 0
    
    while True:
        try:
            response = requests.get(ADD_ITEMS_API, timeout=10)
            response.raise_for_status()
            api_data = response.json()

            if not api_data.get("status"):
                time.sleep(3)
                continue

            result = api_data.get("result")

            # Normalize to a list
            data_list = [result] if isinstance(result, dict) else result

            
            current_data_length = len(data_list)
            
            # Check if new data has been added
            if current_data_length > last_data_length:
                # Process only the new entries
                new_entries = data_list[last_data_length:]
                
                for data in new_entries:
                    processed_count += 1
                    
                    print(f"\n{'='*70}")
                    print(f"🆕 NEW APPLICATION DETECTED! (#{processed_count})")
                    print(f"{'='*70}")
                    print(f"Name: {data.get('full_name', 'N/A')}")
                    print(f"Passport: {data.get('passport_number', 'N/A')}")
                    print(f"Email: {data.get('email', 'N/A')}")
                    print(f"{'='*70}")
                    
                    # Start a new thread for this application
                    thread = threading.Thread(
                        target=process_application,
                        args=(data, processed_count),
                        daemon=False
                    )
                    thread.start()
                    
                    print(f"✅ Browser #{processed_count} launched in separate thread")
                    print()
                
                last_data_length = current_data_length
            
            elif current_data_length == 0 and last_data_length == 0:
                # No data yet
                print("⏳ Waiting for data... (Send POST request to API)", end='\r')
            
            time.sleep(3)
            
        except requests.exceptions.RequestException as e:
            print(f"\n⚠️  API connection error: {e}")
            print("Retrying in 5 seconds...")
            time.sleep(5)
        except KeyboardInterrupt:
            print("\n\n🛑 Stopping API monitor...")
            print("Active browser windows will remain open.")
            break
        except Exception as e:
            print(f"\n❌ Unexpected error: {e}")
            time.sleep(5)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nProgram terminated by user.")