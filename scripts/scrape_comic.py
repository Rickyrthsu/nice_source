import io
import os
import sys
from pathlib import Path

from PIL import Image

from common import DEFAULT_IMAGE, fetch, get_soup, make_scraper, save_pending


def scrape_comic(code):
    scraper = make_scraper()
    target_url = f"https://nhentai.net/g/{code}/"
    print(f"  讀取 {target_url}")

    response = fetch(scraper, target_url)
    if response.status_code != 200:
        print(f"  連線失敗，狀態碼: {response.status_code}")
        return None
    soup = get_soup(response)

    title_tag = soup.select_one('#info h1.title')
    if not title_tag:
        print("  找不到標題，網頁結構可能改了")
        return None
    pretty = title_tag.select_one('.pretty')
    title = (pretty or title_tag).get_text(strip=True)

    tags = [t.get_text(strip=True) for t in soup.select('.tag .name')]

    image_path = DEFAULT_IMAGE
    try:
        img_tag = soup.select_one('#cover img')
        raw_url = img_tag.get('data-src') or img_tag.get('src')
        if raw_url.startswith('//'):
            raw_url = 'https:' + raw_url
        print(f"  下載封面: {raw_url}")
        img_resp = fetch(scraper, raw_url)
        img_resp.raise_for_status()
        img = Image.open(io.BytesIO(img_resp.content))
        if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
            img = img.convert('RGBA')
            bg = Image.new('RGB', img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[3])
            img = bg
        elif img.mode != 'RGB':
            img = img.convert('RGB')
        save_path = Path('images') / f"{code}.jpg"
        save_path.parent.mkdir(exist_ok=True)
        img.save(save_path, 'JPEG', quality=90, optimize=True)
        image_path = save_path.as_posix()
    except Exception as e:
        print(f"  封面下載或轉檔失敗，改用預設圖: {e}")

    return {
        "title": title,
        "code": code,
        "imageUrl": image_path,
        "targetUrl": target_url,
        "tags": tags,
        "category": "comic",
    }


def main():
    code = (os.environ.get('COLLECTION_VALUE') or '').strip()
    if not code.isdigit():
        print(f"漫畫請填數字番號，收到的是: {code!r}")
        sys.exit(1)
    try:
        entry = scrape_comic(code)
    except Exception as e:
        print(f"爬取漫畫 {code} 發生錯誤: {e}")
        entry = None
    if not entry:
        print("爬取失敗，沒有存任何東西")
        sys.exit(1)
    save_pending(entry)


if __name__ == "__main__":
    main()
