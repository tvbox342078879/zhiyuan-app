#!/usr/bin/env bash
# delivery_preflight.sh —— 交付前置检查（8 项，每项三态，默认只报告不改环境）
# 与 hub protocol/bin/preflight.sh（判据闸）分工不同：本件只管交付前置 8 项，已按 INSTR-046 T2 消同名。
# 输出：PASS|项名|依据  /  FAIL|项名|缺什么|怎么补  /  CANNOT|项名|无法判定原因
# 退出码：默认 0（只报告）；--strict 时任一 FAIL → 1
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CB="${BOOT_HOME:-$HOME}/.codebuddy"
STRICT=0; [ "${1:-}" = "--strict" ] && STRICT=1
FAILS=0

p() { echo "PASS|$1|$2"; }
f() { echo "FAIL|$1|$2|$3"; FAILS=$((FAILS+1)); }
c() { echo "CANNOT|$1|$2"; }

# 1 git 推送凭据
if [ -s "$HOME/.git-credentials" ] || git config --get credential.helper >/dev/null 2>&1; then
  p git凭据 "存在；不打印内容（B-05）"
else
  f git凭据 "缺 ~/.git-credentials 或 credential.helper" "由用户恢复；模型不代办"
fi
# 2 GitHub 登录
if command -v gh >/dev/null 2>&1 && timeout 15 gh auth status >/dev/null 2>&1; then
  p gh登录 "$(timeout 15 gh auth status 2>/dev/null | sed -n 's/.*account \([^ ]*\).*/\1/p' | head -1)"
else
  f gh登录 "未登录或 gh 不可用" "由用户执行 gh auth login"
fi
# 3 腾讯云 COS 凭证可读
if [ -r /root/tc_cred.json ]; then
  p COS凭证 "/root/tc_cred.json 可读（0600）；不打印内容"
else
  f COS凭证 "运行账号读不到 /root/tc_cred.json" "由用户授权可读或迁到 \$HOME 0600"
fi
# 4 JDK
JV=$(java -version 2>&1 | head -1 | grep -oE '"[0-9]+' | tr -d '"')
if [ -n "$JV" ] && [ "$JV" -ge 17 ] 2>/dev/null; then
  p JDK "$JV"
else
  f JDK "主号 ${JV:-未取到} <17 或缺失" "装 JDK 20（i安按 20 验证）"
fi
# 5 Android SDK
SP=$(grep -oE 'sdk.dir=.*' "$CB/../zhiyuan-app/local.properties" 2>/dev/null | head -1 | cut -d= -f2)
[ -z "$SP" ] && SP=$(grep -oE 'sdk.dir=.*' /workspace/zhiyuan-app/local.properties 2>/dev/null | head -1 | cut -d= -f2)
if [ -n "$SP" ] && [ -d "$SP/platforms" ]; then
  p AndroidSDK "$SP/platforms 可读"
else
  f AndroidSDK "local.properties sdk.dir 缺失或不可读" "由用户装 SDK 并修正 sdk.dir"
fi
# 6 pymupdf
if python3 -c 'import fitz' >/dev/null 2>&1; then
  p pymupdf "import fitz 成功"
else
  f pymupdf "未安装" "python3 -m pip install pymupdf>=2.2（失败记 CANNOT）"
fi
# 7 library 技能
if [ -f "$CB/skills/library/database/db_query.py" ]; then
  p library技能 "db_query.py 存在"
else
  f library技能 "缺 db_query.py" "由用户绑定 connector 或提供该文件"
fi

# 8 规则新鲜度（T3-B 挂点：开工前迟）三方比对：本地全文 / RULES.ref / 520pro git 真源
if [ -f "$ROOT/protocol/bin/pull_rules.sh" ] && [ -f "$ROOT/protocol/RULES.ref.json" ]; then
  OUT8="$(bash "$ROOT/protocol/bin/pull_rules.sh" 2>&1)"; RC8=$?
  case "$RC8" in
    0) p 规则新鲜度 "$(echo "$OUT8" | tail -1)" ;;
    5) f 规则新鲜度 "$(echo "$OUT8" | head -1)" "按 pull_rules.sh 提示更新全文与 RULES.ref.json；禁手改 ref" ;;
    *) c 规则新鲜度 "rc=$RC8 $(echo "$OUT8" | head -1)" ;;
  esac
else
  f 规则新鲜度 "缺 protocol/bin/pull_rules.sh 或 protocol/RULES.ref.json" "按 T3-B 落验真器与 ref"
fi

echo "--- 汇总：FAIL=$FAILS ---"
[ "$STRICT" -eq 1 ] && [ "$FAILS" -gt 0 ] && exit 1
exit 0
