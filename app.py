# app.py

from flask import Flask, render_template, request, redirect, url_for
import json
import os
from scraper_core import run_scraper, REGION_MAP
import threading

app = Flask(__name__)

# 임시 저장소 (크롤링된 결과를 저장하고 웹페이지에 표시하기 위함)
results_cache = []
is_crawling = False
crawler_thread = None

@app.route('/', methods=['GET'])
def index():
    """메인 검색 페이지 및 결과 표시 페이지"""
    global is_crawling
    
    # REGION_MAP에서 옵션 목록을 HTML 템플릿에 전달합니다. (⭐ 수정 반영)
    region_options = []
    for key, (lst, name) in REGION_MAP.items():
        # (키, 이름, 지역 리스트 길이)를 계산하여 템플릿에 전달
        region_options.append((key, name, len(lst))) 
    
    # 가격을 정렬 가능한 형태로 변환하고 가격 낮은 순으로 정렬합니다.
    def clean_price(item):
        price_str = item.get('가격', '0').replace('원', '').replace(',', '').strip()
        try:
            return float(price_str)
        except ValueError:
            return 0.0

    sorted_items = sorted(results_cache, key=clean_price)
    
    # is_crawling 상태를 전역 변수에서 가져옵니다.
    return render_template('index.html', 
                           items=sorted_items, 
                           region_options=region_options,
                           is_crawling=is_crawling,
                           # Note: REGION_MAP은 템플릿에 직접 전달하지 않습니다.
                          )

def start_crawler_thread(search_term, min_price, max_price, mode_input):
    """크롤링을 별도의 스레드에서 시작합니다."""
    global results_cache, is_crawling
    is_crawling = True
    
    try:
        new_results = run_scraper(search_term, min_price, max_price, mode_input)
        if isinstance(new_results, dict) and 'error' in new_results:
             print(f"크롤링 오류 발생: {new_results['error']}")
        else:
             # 결과 캐시 업데이트
             results_cache = new_results
             
    except Exception as e:
        print(f"스레드 내 크롤링 오류: {e}")
    finally:
        is_crawling = False
        print("크롤링 스레드 종료.")


@app.route('/search', methods=['POST'])
def search():
    """검색 요청을 처리하고 크롤링을 시작합니다."""
    global crawler_thread, is_crawling
    
    if is_crawling:
        # 이미 크롤링 중인 경우 리다이렉트 (중복 방지)
        return redirect(url_for('index'))

    # 폼 데이터 가져오기
    search_term = request.form['search_term']
    min_price = request.form['min_price']
    max_price = request.form['max_price']
    region_mode = request.form['region_mode'] # 🚨 변수 이름 region_mode로 통일
    
    # 크롤링을 백그라운드 스레드에서 실행
    crawler_thread = threading.Thread(target=start_crawler_thread, 
                                      args=(search_term, min_price, max_price, region_mode))
    crawler_thread.start()
    
    return redirect(url_for('index'))

if __name__ == '__main__':
    # Flask 서버 실행
    app.run(debug=True, host='0.0.0.0')
