import csv
import time
import json
import re
from pathlib import Path
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

class GrantsScraper:
    def __init__(self):
        self.base_url = "https://xn--80afcdbalict6afooklqi5o.xn--p1ai"
        self.driver = None
        self.progress_file = 'scraper_progress.json'
        
    def setup_driver(self):
        """Initialize Selenium WebDriver"""
        options = webdriver.ChromeOptions()
        options.add_argument('--headless')  # Run in background
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
        
        self.driver = webdriver.Chrome(options=options)
        self.wait = WebDriverWait(self.driver, 10)
        
    def save_progress(self, page_num, project_index, total_projects):
        """Save current progress to file"""
        progress = {
            'last_page': page_num,
            'last_project_index': project_index,
            'total_projects_on_page': total_projects,
            'timestamp': datetime.now().isoformat()
        }
        with open(self.progress_file, 'w', encoding='utf-8') as f:
            json.dump(progress, f, indent=2)
    
    def load_progress(self):
        """Load progress from file if exists"""
        if Path(self.progress_file).exists():
            with open(self.progress_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None
    
    def clear_progress(self):
        """Clear progress file"""
        if Path(self.progress_file).exists():
            Path(self.progress_file).unlink()
    
    def parse_implementation_period(self, period_text):
        """
        Parse implementation period string and return start and end dates
        Expected format: "01.03.2026 - 30.11.2026"
        """
        if not period_text or '-' not in period_text:
            return '', ''
        
        try:
            parts = period_text.split('-')
            if len(parts) == 2:
                start_date = parts[0].strip()
                end_date = parts[1].strip()
                return start_date, end_date
        except Exception as e:
            print(f"Error parsing period '{period_text}': {e}")
        
        return '', ''
    
    def clean_amount(self, amount_text):
        """
        Clean amount string and convert to integer
        Input: " 620 375,00 ₽" or "1 644 268,00 ₽"
        Output: 620375 or 1644268
        """
        if not amount_text:
            return ''
        
        try:
            # Remove currency symbol
            cleaned = amount_text.replace('₽', '')
            # Remove all spaces
            cleaned = cleaned.replace(' ', '')
            # Remove non-breaking spaces (if any)
            cleaned = cleaned.replace('\u00a0', '')
            # Remove decimal part (,00)
            cleaned = cleaned.split(',')[0]
            # Convert to integer
            return int(cleaned)
        except (ValueError, AttributeError) as e:
            print(f"Error cleaning amount '{amount_text}': {e}")
            return ''
        
    def get_project_links_from_page(self, page_num):
        """Extract project links from a cards page"""
        url = f"{self.base_url}/public/application/cards?page={page_num}"
        print(f"Fetching page {page_num}...")
        
        try:
            self.driver.get(url)
            time.sleep(0.5)
            
            # Find all project card links
            links = self.driver.find_elements(By.CSS_SELECTOR, "a[href*='/public/application/item?id=']")
            
            project_urls = []
            for link in links:
                href = link.get_attribute('href')
                if href and href not in project_urls:
                    project_urls.append(href)
            
            print(f"Found {len(project_urls)} project links on page {page_num}")
            return project_urls
            
        except Exception as e:
            print(f"Error fetching page {page_num}: {e}")
            return []
    
    def extract_project_data(self, project_url):
        """Extract data from a specific project page"""
        print(f"Extracting data from: {project_url}")
        
        try:
            self.driver.get(project_url)
            time.sleep(0.5)
            
            # Wait for winner-info section to load
            self.wait.until(EC.presence_of_element_located((By.CLASS_NAME, "winner-info")))
            
            data = {
                'url': project_url,
                'status': '',
                'title': '',
                'contest': '',
                'direction': '',
                'application_number': '',
                'submission_date': '',
                'requested_amount': '',
                'cofinancing': '',
                'total_amount': '',
                'implementation_start': '',
                'implementation_end': '',
                'organization': '',
                'inn': '',
                'ogrn': ''
            }
            
            # Extract status
            try:
                status_elem = self.driver.find_element(By.CSS_SELECTOR, ".winner-info__status span")
                data['status'] = status_elem.text.strip()
            except NoSuchElementException:
                pass
            
            # Extract title
            try:
                title_elem = self.driver.find_element(By.CSS_SELECTOR, ".winner-info__title")
                data['title'] = title_elem.text.strip()
            except NoSuchElementException:
                pass
            
            # Extract all list items
            list_items = self.driver.find_elements(By.CSS_SELECTOR, ".winner-info__list-item")
            
            for item in list_items:
                try:
                    title = item.find_element(By.CLASS_NAME, "winner-info__list-item-title").text.strip()
                    text = item.find_element(By.CLASS_NAME, "winner-info__list-item-text").text.strip()
                    
                    if 'Конкурс' in title:
                        data['contest'] = text
                    elif 'Грантовое направление' in title:
                        data['direction'] = text
                    elif 'Номер заявки' in title:
                        data['application_number'] = text
                    elif 'Дата подачи' in title:
                        data['submission_date'] = text
                    elif 'Сроки реализации' in title:
                        # Parse implementation period into start and end dates
                        start, end = self.parse_implementation_period(text)
                        data['implementation_start'] = start
                        data['implementation_end'] = end
                    elif 'Организация' in title:
                        data['organization'] = text
                    elif title == 'ИНН':
                        data['inn'] = text
                    elif title == 'ОГРН':
                        data['ogrn'] = text
                except NoSuchElementException:
                    continue
            
            # Extract financial information from circle bar
            try:
                circle_items = self.driver.find_elements(By.CSS_SELECTOR, ".circle-bar__info-item")
                
                for item in circle_items:
                    title = item.find_element(By.CLASS_NAME, "circle-bar__info-item-title").text.strip()
                    number = item.find_element(By.CLASS_NAME, "circle-bar__info-item-number").text.strip()
                    
                    if 'Запрашиваемая сумма' in title:
                        data['requested_amount'] = self.clean_amount(number)
                    elif 'Cофинансирование' in title:
                        data['cofinancing'] = self.clean_amount(number)
                    elif 'Общая сумма расходов' in title:
                        data['total_amount'] = self.clean_amount(number)
            except NoSuchElementException:
                pass
            
            return data
            
        except Exception as e:
            print(f"Error extracting data from {project_url}: {e}")
            return None
    
    def scrape_pages(self, start_page=1, end_page=10, output_file='grants_data.csv', resume=True):
        """Scrape multiple pages and save to CSV with resume capability"""
        
        # Check for existing progress
        progress = None
        if resume:
            progress = self.load_progress()
            if progress:
                print(f"Found previous progress: Page {progress['last_page']}, Project {progress['last_project_index']}")
                print(f"Last run: {progress['timestamp']}")
                user_input = input("Resume from last position? (y/n): ").strip().lower()
                if user_input == 'y':
                    start_page = progress['last_page']
                    print(f"Resuming from page {start_page}")
                else:
                    progress = None
                    self.clear_progress()
        
        self.setup_driver()
        
        # CSV headers
        fieldnames = [
            'url', 'status', 'title', 'contest', 'direction', 
            'application_number', 'submission_date', 'requested_amount',
            'cofinancing', 'total_amount', 'implementation_start', 
            'implementation_end', 'organization', 'inn', 'ogrn'
        ]
        
        # Determine file mode
        file_mode = 'a' if (progress and Path(output_file).exists()) else 'w'
        file_exists = Path(output_file).exists()
        
        # Open CSV file
        with open(output_file, file_mode, newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            # Write header only if new file
            if file_mode == 'w' or not file_exists:
                writer.writeheader()
            
            try:
                for page_num in range(start_page, end_page + 1):
                    # Get project links from cards page
                    project_urls = self.get_project_links_from_page(page_num)
                    
                    # Determine starting index for this page
                    start_index = 0
                    if progress and page_num == progress['last_page']:
                        start_index = progress['last_project_index'] + 1
                        print(f"Resuming from project {start_index} on page {page_num}")
                        progress = None  # Clear progress after resuming
                    
                    # Extract data from each project
                    for idx, project_url in enumerate(project_urls[start_index:], start=start_index):
                        try:
                            data = self.extract_project_data(project_url)
                            
                            if data:
                                writer.writerow(data)
                                csvfile.flush()  # Save immediately
                                
                                # Save progress after each successful extraction
                                self.save_progress(page_num, idx, len(project_urls))
                            
                            time.sleep(0.5)
                            
                        except KeyboardInterrupt:
                            print("\n\nScript interrupted by user!")
                            print(f"Progress saved. Resume from page {page_num}, project {idx}")
                            raise
                        except Exception as e:
                            print(f"Error processing project {idx} on page {page_num}: {e}")
                            # Save progress even on error
                            self.save_progress(page_num, idx, len(project_urls))
                            continue
                    
                    time.sleep(1)
                    print(f"Completed page {page_num}/{end_page}")
                
                # Clear progress file after successful completion
                self.clear_progress()
                print("\n=== Scraping completed successfully! ===")
                    
            except KeyboardInterrupt:
                print("\n\nScraping paused. Run again with resume=True to continue.")
            finally:
                self.driver.quit()
        
        print(f"Data saved to {output_file}")

# Usage example
if __name__ == "__main__":
    scraper = GrantsScraper()
    
    # First run - will start from beginning
    # scraper.scrape_pages(start_page=1, end_page=100, output_file='grants_data.csv')
    
    # If interrupted, run again with resume=True (default)
    scraper.scrape_pages(start_page=1, end_page=8500, output_file='grants_data.csv', resume=True)
    
    # For full scrape of all pages:
    # scraper.scrape_pages(start_page=1, end_page=8000, output_file='grants_data.csv', resume=True)