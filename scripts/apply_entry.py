"""把 pending_entry.json 合併進 data.json（會自動略過重複的）。"""
import json
import sys

from common import PENDING_FILE, load_data, save_data, merge_entry


def main():
    try:
        with open(PENDING_FILE, 'r', encoding='utf-8') as f:
            entry = json.load(f)
    except FileNotFoundError:
        print(f"找不到 {PENDING_FILE}，沒有東西可以加入")
        sys.exit(1)

    data = load_data()
    if merge_entry(data, entry):
        save_data(data)
        print(f"已加入 data.json: {entry.get('title')}")


if __name__ == '__main__':
    main()
