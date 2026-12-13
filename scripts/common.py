"""爬蟲共用工具：連線逾時、編碼修正、防重複、暫存新資料。"""
import json
import sys
from pathlib import Path

import cloudscraper
from bs4 import BeautifulSoup

TIMEOUT = 30            # 每次連線最多等幾秒
DATA_FILE = 'data.json'
PENDING_FILE = 'pending_entry.json'
DEFAULT_IMAGE = 'scripts/icon.jpg'


def make_scraper():
    return cloudscraper.create_scraper()


def fetch(scraper, url, **kwargs):
    """GET 一個網址，一定帶逾時，避免卡死整個 Action。"""
    kwargs.setdefault('timeout', TIMEOUT)
    return scraper.get(url, **kwargs)


def get_soup(response):
    """用 UTF-8 解析網頁，避免標題變成 è®©æ 這種亂碼。"""
    response.encoding = 'utf-8'
    return BeautifulSoup(response.text, 'html.parser')


def fix_mojibake(text):
    """把被當成 latin-1 讀進來的 UTF-8 文字轉回來；轉不了就原樣回傳。"""
    if not text or not any('\u0080' <= c <= 'ÿ' for c in text):
        return text
    try:
        return text.encode('latin-1').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def download_image(scraper, url, save_path):
    """下載圖片到 save_path，成功回傳路徑字串，失敗回傳預設圖。"""
    if not url:
        return DEFAULT_IMAGE
    try:
        resp = fetch(scraper, url)
        resp.raise_for_status()
        if resp.headers.get('Content-Type', '').startswith('text/') or len(resp.content) < 500:
            raise ValueError(f"不是圖片 ({resp.headers.get('Content-Type')})")
        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        save_path.write_bytes(resp.content)
        print(f"  圖片已儲存: {save_path.as_posix()}")
        return save_path.as_posix()
    except Exception as e:
        print(f"  圖片下載失敗，改用預設圖: {e}")
        return DEFAULT_IMAGE


def load_data():
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return []


def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write('\n')


def _norm_code(code):
    return (code or '').replace(' ', '-').upper()


def is_same(a, b):
    """同一網址，或同類別同番號，就算重複。"""
    if a.get('targetUrl') and a.get('targetUrl') == b.get('targetUrl'):
        return True
    if a.get('category') in ('video', 'comic') and a.get('category') == b.get('category'):
        return _norm_code(a.get('code')) != '' and _norm_code(a.get('code')) == _norm_code(b.get('code'))
    return False


def merge_entry(data, entry):
    """把新資料放最前面；已經有了就不重複加。回傳 True 表示有新增。"""
    for item in data:
        if is_same(item, entry):
            print(f"已經收藏過了，略過: {item.get('title')}")
            return False
    data.insert(0, entry)
    return True


def save_pending(entry):
    """爬蟲完成後先把新資料存成暫存檔，由 apply_entry.py 合併進 data.json。"""
    for key in ('title', 'targetUrl', 'category'):
        if not entry.get(key):
            print(f"資料缺少 {key}，不儲存: {entry}")
            sys.exit(1)
    entry['title'] = fix_mojibake(entry['title'].strip())
    with open(PENDING_FILE, 'w', encoding='utf-8') as f:
        json.dump(entry, f, ensure_ascii=False, indent=2)
    print(f"爬取成功: {entry['title']}")
