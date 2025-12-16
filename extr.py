import csv
import time
import re
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

class GrantsScraper:
    def __init__(self):
        self.base_url = "https://xn--80afcdbalict6afooklqi5o.xn--p1ai"
        self.driver = None
        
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
        
    def get_project_links_from_page(self, page_num):
        """Extract project links from a cards page"""
        url = f"{self.base_url}/public/application/cards?page={page_num}"
        print(f"Fetching page {page_num}...")
        
        try:
            self.driver.get(url)
            time.sleep(2)  # Wait for page to load
            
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
            time.sleep(2)
            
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
                'implementation_period': '',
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
                        data['implementation_period'] = text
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
                        data['requested_amount'] = number
                    elif 'Cофинансирование' in title:
                        data['cofinancing'] = number
                    elif 'Общая сумма расходов' in title:
                        data['total_amount'] = number
            except NoSuchElementException:
                pass
            
            return data
            
        except Exception as e:
            print(f"Error extracting data from {project_url}: {e}")
            return None
    
    def scrape_pages(self, start_page=1, end_page=3, output_file='grants_data.csv'):
        """Scrape multiple pages and save to CSV"""
        self.setup_driver()
        
        # CSV headers
        fieldnames = [
            'url', 'status', 'title', 'contest', 'direction', 
            'application_number', 'submission_date', 'requested_amount',
            'cofinancing', 'total_amount', 'implementation_period',
            'organization', 'inn', 'ogrn'
        ]
        
        # Open CSV file
        with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            try:
                for page_num in range(start_page, end_page + 1):
                    # Get project links from cards page
                    project_urls = self.get_project_links_from_page(page_num)
                    
                    # Extract data from each project
                    for project_url in project_urls:
                        data = self.extract_project_data(project_url)
                        
                        if data:
                            writer.writerow(data)
                            csvfile.flush()  # Save immediately
                        
                        time.sleep(1)  # Be polite to the server
                    
                    time.sleep(1)  # Delay between pages
                    
            finally:
                self.driver.quit()
        
        print(f"Scraping complete! Data saved to {output_file}")

# Usage example
if __name__ == "__main__":
    scraper = GrantsScraper()
    
    # Scrape pages 1-10 (adjust as needed)
    # For all 8000+ pages, use: scraper.scrape_pages(1, 8000)
    scraper.scrape_pages(start_page=1, end_page=10, output_file='grants_data.csv')