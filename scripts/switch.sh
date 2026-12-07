#!/usr/bin/env bash
# switch.sh — 换项目先读（v4 S5，≤25行）：cd → cat PROJECT.md → 印记可追溯 → 最近3坑
set -uo pipefail
D="${1:-.}"; [ -f "$D/PROJECT.md" ] || { echo "✗ 缺 PROJECT.md：$D"; exit 1; }
cd "$D" || exit 1
echo "════ 身份卡 ════"; cat PROJECT.md
echo "════ 印记可追溯性 ════"
ENVF="${HOME}/.codebuddy/ENV_ID.json"; MP="/workspace/520pro/verify/病号映射表.json"
if [ -f "$ENVF" ]; then
  c=$(python3 -c "import json;print(json.load(open('$ENVF')).get('boot_commit',''))" 2>/dev/null)
  if [ -n "$c" ] && git cat-file -e "$c^{commit}" 2>/dev/null; then echo "✓ 印记 $c 可解析"
  else echo "✗ 印记不可追溯（$c）—— 无法判定或悬空"; fi
else echo "· 无 ENV_ID.json —— 印记无法判定（装一次 install.sh）"; fi
echo "════ 最近 3 张病号卡 ════"
[ -f "$MP" ] && python3 -c "
import json
d=json.load(open('$MP',encoding='utf-8'))
for x in d.get('diseases',[])[-3:]: print(' ·',x.get('id'),x.get('name',''))
" 2>/dev/null || echo "· 病号表不可读（无法判定）"
