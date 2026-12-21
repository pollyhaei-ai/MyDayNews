#!/usr/bin/env bash
# publish.sh — 網頁更新完之後，將 news-nav 推送到 GitHub pollyhaei-ai/MyDayNews
# 用法：bash publish.sh
# Token 來源（repo 以外）：環境變數 GITHUB_TOKEN，或者檔案 /home/box/.config/mydaynews/github_token（權限 600）
# Token 只經 GIT_ASKPASS 臨時傳畀 git，唔會寫入 .git/config、remote URL 或任何檔案。
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
REPO_URL="https://github.com/pollyhaei-ai/MyDayNews.git"
BRANCH="main"
TOKEN_FILE="${MYDAYNEWS_TOKEN_FILE:-/home/box/.config/mydaynews/github_token}"
ASKPASS="/home/box/.config/mydaynews/askpass.sh"

if [ -z "${GITHUB_TOKEN:-}" ] && [ ! -s "$TOKEN_FILE" ]; then
  echo "錯誤：搵唔到 GitHub token（環境變數 GITHUB_TOKEN 或 $TOKEN_FILE）" >&2; exit 1
fi
if [ -n "${GITHUB_TOKEN:-}" ]; then
  # 如用環境變數，寫入 repo 以外嘅臨時檔畀 askpass 讀，結束時刪除
  TMPTOK="$(mktemp /tmp/mydaynews-tok.XXXXXX)"; chmod 600 "$TMPTOK"
  printf '%s' "$GITHUB_TOKEN" > "$TMPTOK"; trap 'rm -f "$TMPTOK"' EXIT
  export MYDAYNEWS_TOKEN_FILE="$TMPTOK"
else
  export MYDAYNEWS_TOKEN_FILE="$TOKEN_FILE"
fi
export GIT_ASKPASS="$ASKPASS" GIT_TERMINAL_PROMPT=0

[ -d .git ] || git init -q -b "$BRANCH"
git remote get-url origin >/dev/null 2>&1 || git remote add origin "$REPO_URL"
# 確保 remote URL 冇嵌入 token
git remote set-url origin "$REPO_URL"

# 安全檢查：準備提交嘅檔案唔可以含有 token
if git grep -I -q -E '(^|[^[:alnum:]_])(github_pat_[A-Za-z0-9_]{20,}|ghp_[A-Za-z0-9]{20,})' -- . 2>/dev/null || \
   grep -rIl -E '(^|[^[:alnum:]_])(github_pat_[A-Za-z0-9_]{20,}|ghp_[A-Za-z0-9]{20,})' --exclude-dir=.git . >/dev/null 2>&1; then
  echo "錯誤：專案檔案入面發現疑似 GitHub token，已停止，唔會 commit／push" >&2; exit 1
fi

git add .
if git diff --cached --quiet; then
  echo "冇改動，唔會建立 commit"
else
  git commit -q -m "update news"
  echo "已 commit：$(git rev-parse --short HEAD)"
fi

# 遠端如有本地未有嘅 commit，先合併（唔 force push）
git fetch -q origin
if git rev-parse -q --verify "refs/remotes/origin/$BRANCH" >/dev/null; then
  if ! git merge-base --is-ancestor "origin/$BRANCH" HEAD; then
    echo "遠端有新 commit，先合併…"
    git merge -q --no-edit --allow-unrelated-histories "origin/$BRANCH" || { echo "合併有衝突，請人手處理，未 push" >&2; exit 1; }
  fi
fi

if git rev-parse -q --verify "refs/remotes/origin/$BRANCH" >/dev/null && [ "$(git rev-parse HEAD)" = "$(git rev-parse "origin/$BRANCH")" ]; then
  echo "遠端已係最新，唔需要 push"
else
  git push -q -u origin "HEAD:$BRANCH"
  echo "已 push 到 origin/$BRANCH：$(git rev-parse HEAD)"
fi
