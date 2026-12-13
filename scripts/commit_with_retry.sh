#!/usr/bin/env bash
# 用法: commit_with_retry.sh "<commit 訊息>" <修改資料的指令...>
#
# 同時跑好幾個 Action 時，後推的那個會因為 main 已經被別人更新而推不上去。
# 這裡的做法：每次都先拿最新的 main，再重新套用自己的修改，然後推；
# 推失敗就等幾秒重來，最多 8 次。新下載的圖片是未追蹤檔案，reset 不會刪掉它們。
set -u

msg="$1"
shift

git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

for attempt in 1 2 3 4 5 6 7 8; do
  echo "--- 第 ${attempt} 次嘗試儲存 ---"
  git fetch --quiet origin main
  git reset --hard --quiet origin/main

  "$@" || exit 1

  git add -A data.json images
  if git diff --cached --quiet; then
    echo "沒有需要儲存的變更"
    exit 0
  fi

  git commit --quiet -m "$msg"
  if git push --quiet origin HEAD:main; then
    echo "儲存完成"
    exit 0
  fi

  wait_s=$(( RANDOM % 10 + 5 ))
  echo "有別的任務剛好也在存檔，${wait_s} 秒後重試"
  sleep "$wait_s"
done

echo "重試多次仍失敗"
exit 1
