# scraper_core.py

from selenium import webdriver
from selenium.webdriver.firefox.service import Service as FirefoxService
from webdriver_manager.firefox import GeckoDriverManager
from bs4 import BeautifulSoup
import time
from urllib.parse import quote
import os
import sys
import json
import re

# region_codes.py에서 분리된 지역 리스트들을 모두 불러옵니다.
from region_codes import (
    ALL_REGIONS_LIST, 
    SEOUL_REGION_LIST, BUSAN_REGION_LIST, DAEGU_REGION_LIST, 
    INCHEON_REGION_LIST, GWANGJU_REGION_LIST, DAEJEON_REGION_LIST, 
    ULSAN_REGION_LIST, SEJONG_REGION_LIST
) 

# --- 설정 (Config) ---
BASE_URL = "https://www.daangn.com/kr/buy-sell/?"
SCROLL_COUNT = 1
SCROLL_DELAY = 1
FIREFOX_BINARY_PATH = '/usr/bin/firefox' 

# 지역 코드 맵핑 (Flask에서 사용될 선택지)
REGION_MAP = {
    '1': (ALL_REGIONS_LIST, "전국 전체 모드"),
    '2': (SEOUL_REGION_LIST, "서울특별시 상세 모드"),
    '3': (BUSAN_REGION_LIST, "부산광역시 상세 모드"),
    '4': (DAEGU_REGION_LIST, "대구광역시 상세 모드"),
    '5': (INCHEON_REGION_LIST, "인천광역시 상세 모드"),
    '6': (GWANGJU_REGION_LIST, "광주광역시 상세 모드"),
    '7': (DAEJEON_REGION_LIST, "대전광역시 상세 모드"),
    '8': (ULSAN_REGION_LIST, "울산광역시 상세 모드"),
    '9': (SEJONG_REGION_LIST, "세종특별자치시 상세 모드"),
}

def setup_driver():
    """Firefox WebDriver를 설정하고 초기화합니다."""
    options = webdriver.FirefoxOptions()
    options.add_argument('-headless')
    options.set_preference("general.useragent.override", 
                           "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/115.0")
    
    if os.path.exists(FIREFOX_BINARY_PATH):
        options.binary_location = FIREFOX_BINARY_PATH

    service = FirefoxService(GeckoDriverManager().install())
    driver = webdriver.Firefox(service=service, options=options) 
    driver.implicitly_wait(10) 
    return driver


def parse_json_from_html(html_content, region_code):
    """HTML 소스 내에서 'Ongoing' 상품만 JSON 파싱하여 반환합니다."""
    results = []
    
    match = re.search(r'"fleamarketArticles":(\[.*?\])', html_content, re.DOTALL)
    if not match:
        return results

    try:
        articles_json_str = match.group(1)
        articles = json.loads(articles_json_str)
    except json.JSONDecodeError:
        return results

    for item in articles:
        if item.get('status') == 'Ongoing':
            raw_price = item.get('price', '0')
            try:
                price_text = f"{int(float(raw_price)):,}원" 
            except ValueError:
                price_text = raw_price
            
            results.append({
                "지역": item.get('region', {}).get('name', region_code.split('-')[0]),
                "제목": item.get('title', '제목 없음'),
                "가격": price_text,
                "링크": f"https://www.daangn.com{item['href']}" if item.get('href') else "링크 없음",
                "플랫폼": "당근마켓"
            })
            
    return results


def scrape_region(driver, search_term, min_price, max_price, region_code):
    """주어진 지역 코드에 대해 당근마켓 상품을 크롤링하고 결과를 반환합니다."""
    
    search_query_encoded = quote(search_term) 
    region_code_encoded = quote(region_code) 
    full_url = f"{BASE_URL}in={region_code_encoded}&price={min_price}__{max_price}&search={search_query_encoded}"
    
    try:
        driver.get(full_url)
        # print(f"  -> {region_code.split('-')[0]} 지역 접속 URL: {full_url}") # 터미널 출력 제거 (웹 환경용)
        
        # 스크롤 1회만 실행 (속도 최적화)
        last_height = driver.execute_script("return document.body.scrollHeight")
        for i in range(SCROLL_COUNT):
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(SCROLL_DELAY)
            new_height = driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height
            
        html_content = driver.page_source
        return parse_json_from_html(html_content, region_code)
            
    except Exception:
        # print(f"  -> {region_code.split('-')[0]} 크롤링 중 오류 발생/결과 없음.")
        return []

def run_scraper(search_term, min_price, max_price, mode_input):
    """
    사용자 입력과 모드에 따라 크롤링을 실행하고 결과를 반환합니다.
    """
    target_regions, mode_name = REGION_MAP.get(mode_input, (ALL_REGIONS_LIST, "전국 전체 모드 (기본)"))
    
    if not (search_term and min_price.isdigit() and max_price.isdigit()):
        return {"error": "유효한 검색어와 가격을 입력해야 합니다."}

    try:
        driver = setup_driver()
    except Exception as e:
        return {"error": f"WebDriver 초기화 실패: {e}"}

    all_items = []
    
    for i, region_code in enumerate(target_regions):
        # 터미널 대신 Flask 로그로 진행 상황 출력
        print(f"[{i+1}/{len(target_regions)}] 크롤링 중: {region_code.split('-')[0]}...")
        items = scrape_region(driver, search_term, min_price, max_price, region_code)
        all_items.extend(items)
        time.sleep(1) 
        
    driver.quit()
    
    return all_items

# 이 파일은 이제 모듈로 사용되므로 if __name__ == "__main__": 블록을 제거합니다.
