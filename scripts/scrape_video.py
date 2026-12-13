import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from common import download_image, fetch, get_soup, make_scraper, save_pending

# --- 輔助函式：解析 MissAV 詳細頁面 ---
def parse_details_page(soup):
    details = {}
    all_tags = [] 
    container = soup.find('div', class_='space-y-2')
    if not container:
        return {}, []

    rows = container.find_all('div', class_='text-secondary')
    for row in rows:
        label_tag = row.find('span')
        if not label_tag: continue
        label = label_tag.text.strip().replace(':', '')
        if not label: continue
            
        if label in ['番號', '標題']:
            value_tag = row.find('span', class_='font-medium')
            if value_tag: details[label] = value_tag.text.strip()
        elif label == '發行日期':
            value_tag = row.find('time')
            if value_tag: details[label] = value_tag.text.strip()
        else:
            links = row.find_all('a')
            if links:
                values = [a.text.strip() for a in links if a.text]
                if label in ['類型', '標籤']:
                    all_tags.extend(values)
                else:
                    details[label] = values
    
    final_details = {
        'release_date': details.get('發行日期'),
        'actress': details.get('女優', []),
        'male_actor': details.get('男優', []),
        'series': details.get('系列'),
        'studio': details.get('發行商'),
        'director': details.get('導演', [])
    }
    return final_details, all_tags

# --- Pornhub ---
def scrape_pornhub(url):
    print(f"  [Pornhub] 讀取 {url}")
    scraper = make_scraper()
    viewkey = parse_qs(urlparse(url).query).get('viewkey', [None])[0]
    if not viewkey:
        viewkey = url.rstrip('/').split('/')[-1]

    response = fetch(scraper, url)
    if response.status_code != 200:
        print(f"  [Pornhub] 連線失敗，狀態碼: {response.status_code}")
        return None
    soup = get_soup(response)

    title = ""
    meta_title = soup.find('meta', property='og:title')
    if meta_title:
        title = meta_title.get('content', '').strip()
    if not title:
        h1 = soup.find('h1', class_='titleText')
        if h1:
            title = h1.get_text(strip=True)
    if not title:
        print("  [Pornhub] 找不到標題，可能被擋或影片已下架")
        return None

    tags = ["porn", "pornhub"]
    wrapper = soup.find('div', class_='tagsWrapper')
    if wrapper:
        for a in wrapper.find_all('a'):
            text = a.get_text(strip=True)
            if text and "Pornhub" not in text and "Premium" not in text:
                tags.append(text)

    meta_image = soup.find('meta', property='og:image')
    image_url = meta_image.get('content', '') if meta_image else ''
    image_path = download_image(scraper, image_url, Path('images') / f"porn_{viewkey}.jpg")

    return {
        "title": title,
        "code": f"PH-{viewkey}",
        "imageUrl": image_path,
        "targetUrl": url,
        "tags": tags,
        "details": {"studio": ["Pornhub"]},
        "category": "porn",
    }


# --- MissAV ---
def code_matches(href, code):
    """確認搜尋結果真的是這個番號 (避免 466509 抓到 4665097)。
    比對時忽略 - 和空白，所以 FSDSS351 也會對到 fsdss-351。"""
    want = re.sub(r'[^a-z0-9]', '', code.lower())
    for segment in urlparse(href).path.lower().split('/'):
        joined = ''
        for token in segment.split('-'):
            joined += token
            if joined == want:
                return True
    return False


def scrape_missav(code):
    if code.startswith('http'):
        print("  影片請填番號，不是網址")
        return None

    scraper = make_scraper()
    formatted_code = code.replace(" ", "-").upper()
    base_url = "https://missav.ai"
    search_url = f"{base_url}/search/{quote(formatted_code)}"
    print(f"  [MissAV] 搜尋 {formatted_code}")

    response = fetch(scraper, search_url)
    if response.status_code != 200:
        print(f"  [MissAV] 連線失敗，狀態碼: {response.status_code}")
        return None
    soup = get_soup(response)

    results = []
    for thumb in soup.find_all('div', class_='thumbnail'):
        a, img = thumb.find('a'), thumb.find('img')
        if a and img and a.get('href'):
            results.append((a['href'], img))
    if not results:
        print(f"  [MissAV] 找不到 {formatted_code}")
        return None

    match = next(((h, i) for h, i in results if code_matches(h, formatted_code)), None)
    if not match:
        print(f"  [MissAV] 沒有完全符合 {formatted_code} 的結果，最接近的是: {results[0][0]}")
        print("  請確認番號有沒有打錯")
        return None
    href, img_tag = match

    target_url = href if href.startswith('http') else f"{base_url}{href}"
    image_url = img_tag.get('data-src') or img_tag.get('src')
    title = img_tag.get('title') or f"影片: {formatted_code}"

    details, tags = {}, ["video"]
    try:
        detail_soup = get_soup(fetch(scraper, target_url))
        details, new_tags = parse_details_page(detail_soup)
        tags.extend(new_tags)
        h1 = detail_soup.find('h1', class_='text-nord4')
        if h1:
            title = h1.get_text(strip=True)
    except Exception as e:
        print(f"  [MissAV] 詳細資料讀取失敗，只存基本資料: {e}")

    safe_code = re.sub(r'[^A-Z0-9_-]', '', formatted_code)
    image_path = download_image(scraper, image_url, Path('images') / f"video_{safe_code}.jpg")

    return {
        "title": title,
        "code": formatted_code,
        "imageUrl": image_path,
        "targetUrl": target_url,
        "tags": tags,
        "details": details,
        "category": "video",
    }


def main():
    ctype = os.environ.get('COLLECTION_TYPE')
    value = (os.environ.get('COLLECTION_VALUE') or '').strip()
    if not ctype or not value:
        print("錯誤：找不到類別或輸入值")
        sys.exit(1)

    try:
        if ctype == 'Porn':
            entry = scrape_pornhub(value)
        elif ctype == '影片':
            entry = scrape_missav(value)
        else:
            print(f"這個腳本不處理類別: {ctype}")
            entry = None
    except Exception as e:
        print(f"爬取發生錯誤: {e}")
        entry = None

    if not entry:
        print("爬取失敗，沒有存任何東西")
        sys.exit(1)
    save_pending(entry)


if __name__ == "__main__":
    main()
