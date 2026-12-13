import os
import sys
from urllib.parse import parse_qs, urlparse

from common import fetch, get_soup, make_scraper, save_pending


def get_anime_code(url):
    """從網址取出代碼 (例如 ?v=103525 取 103525，沒有就取最後一段路徑)"""
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if 'v' in qs:
        return qs['v'][0]
    parts = [p for p in parsed.path.split('/') if p]
    return parts[-1] if parts else "unknown"


def get_title(url):
    try:
        response = fetch(make_scraper(), url)
        if response.status_code != 200:
            print(f"連線失敗，狀態碼: {response.status_code}")
            return None
        soup = get_soup(response)
        og = soup.find('meta', property='og:title')
        if og and og.get('content'):
            return og['content'].strip()
        if soup.title and soup.title.text.strip():
            return soup.title.text.strip()
    except Exception as e:
        print(f"讀取標題發生錯誤: {e}")
    return None


def main():
    url = (os.environ.get('COLLECTION_VALUE') or '').strip()
    if not url.startswith('http'):
        print(f"動漫請填完整網址，收到的是: {url!r}")
        sys.exit(1)

    title = get_title(url) or "抓取失敗_請手動修改標題"
    code = get_anime_code(url)
    image_filename = f"anime_{code}.jpg"

    save_pending({
        "title": title,
        "code": code,
        "imageUrl": f"images/{image_filename}",
        "targetUrl": url,
        "tags": ["anime"],
        "details": {},
        "category": "anime",
    })
    print("==================================================")
    print(f"需要手動上傳封面：命名為 {image_filename} 放進 images/")
    print("還沒上傳前，網頁會先顯示預設圖。")
    print("==================================================")


if __name__ == "__main__":
    main()
