#!/usr/bin/env bash
# 三个锚点脚本的正反 fixture 自测：每条都要求“该红的真红、该绿的真绿”。
# 用法: bash selftest.sh            # 全绿输出 SELFTEST PASS
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d)"
G="git -c user.email=selftest@local -c user.name=selftest -c commit.gpgsign=false"
PASS=0; FAIL=0

chk() { # chk <名称> <期望rc> <实际rc>
  if [ "$2" = "$3" ]; then echo "  OK   $1 (rc=$3)"; PASS=$((PASS+1));
  else echo "  MISMATCH $1 (expect=$2 got=$3)"; FAIL=$((FAIL+1)); fi
}

echo "== 构造 fixture 仓（本地 bare 远端，不依赖网络） =="
$G init -q --bare "$TMP/remote.git"
$G clone -q "$TMP/remote.git" "$TMP/w"
( cd "$TMP/w" && $G commit -q --allow-empty -m init && $G branch -M main && $G push -q origin main )
$G clone -q "$TMP/remote.git" "$TMP/w2" && ( cd "$TMP/w2" && $G checkout -q main )

echo "== R1 preflight_ledger =="
python3 "$HERE/preflight_ledger.py" "$TMP/w" > "$TMP/r1a.log" 2>&1; chk "同步仓应 PASS" 0 $?
grep -q "领先=0 落后=0" "$TMP/r1a.log" && { echo "  OK   同步仓双数为 0/0"; PASS=$((PASS+1)); } || { echo "  MISMATCH 双数缺失"; FAIL=$((FAIL+1)); }

( cd "$TMP/w" && $G commit -q --allow-empty -m a1 && $G commit -q --allow-empty -m a2 )
python3 "$HERE/preflight_ledger.py" "$TMP/w" > "$TMP/r1b.log" 2>&1; chk "本地领先 2 应 PASS" 0 $?
grep -q "领先=2 落后=0" "$TMP/r1b.log" && { echo "  OK   首屏报出“领先=2”"; PASS=$((PASS+1)); } || { echo "  MISMATCH 未报领先"; FAIL=$((FAIL+1)); }

( cd "$TMP/w2" && $G commit -q --allow-empty -m b1 && $G commit -q --allow-empty -m b2 && $G push -q origin main )
python3 "$HERE/preflight_ledger.py" "$TMP/w" > "$TMP/r1c.log" 2>&1; chk "落后 2 应 BLOCK" 2 $?
grep -q "落后=2" "$TMP/r1c.log" && { echo "  OK   首屏报出“落后=2”"; PASS=$((PASS+1)); } || { echo "  MISMATCH 未报落后"; FAIL=$((FAIL+1)); }

( cd "$TMP/w" && git remote set-url origin "$TMP/does-not-exist.git" )
python3 "$HERE/preflight_ledger.py" "$TMP/w" > "$TMP/r1d.log" 2>&1; chk "拉不到远端应 UNKNOWN" 3 $?
grep -q "落后量未知" "$TMP/r1d.log" && { echo "  OK   拉不到远端写“落后量未知”"; PASS=$((PASS+1)); } || { echo "  MISMATCH 未写落后量未知"; FAIL=$((FAIL+1)); }
( cd "$TMP/w" && git remote set-url origin "$TMP/remote.git" )

echo "== R2 handoff_ledger =="
cat > "$TMP/ho_good.md" <<'EOF'
## 交接四值
- 远端 HEAD: 6443b7a441b36e6ca66ded66d95862063b12a19a
- 本地 HEAD: 35c16aa233ac7dd7a3c1f771b8b92eac9a8b9b21
- 落后 commit 数: 0
- 到期点: 2026-12-10 18:00 +08:00
- 责任人: i安模型
EOF
python3 "$HERE/handoff_ledger.py" "$TMP/ho_good.md" > "$TMP/r2a.log" 2>&1; chk "四值齐备应 PASS" 0 $?

grep -v "到期点" "$TMP/ho_good.md" > "$TMP/ho_bad.md"
python3 "$HERE/handoff_ledger.py" "$TMP/ho_bad.md" > "$TMP/r2b.log" 2>&1; chk "缺到期点应 BLOCK" 1 $?
grep -q '"missing": \["deadline"\]' "$TMP/r2b.log" && { echo "  OK   BLOCK 点名 deadline"; PASS=$((PASS+1)); } || { echo "  MISMATCH 未点名 deadline"; FAIL=$((FAIL+1)); }

echo "== R3 rollback_gate =="
( cd "$TMP/w" && $G tag wip/selftest-1 )
printf 'hello\n' > "$TMP/w/art.txt"
( cd "$TMP/w" && $G add art.txt && $G commit -q -m art )
SHA=$(sha256sum "$TMP/w/art.txt" | awk '{print $1}')
printf '%s  art.txt\n' "$SHA" > "$TMP/manifest.txt"
printf '# 交付单\n恢复命令：git reset --hard 9efb8ba\n' > "$TMP/ev.md"
python3 "$HERE/rollback_gate.py" --repo "$TMP/w" --ref wip/selftest-1 --manifest "$TMP/manifest.txt" --evidence "$TMP/ev.md" > "$TMP/r3a.log" 2>&1
chk "三件齐备应 PASS" 0 $?

python3 "$HERE/rollback_gate.py" --repo "$TMP/w" --ref wip/no-such-tag --manifest "$TMP/manifest.txt" --evidence "$TMP/ev.md" > "$TMP/r3b.log" 2>&1
chk "无 tag 应 BLOCK" 1 $?

printf '%s  art.txt\n' "0000000000000000000000000000000000000000000000000000000000000000" > "$TMP/manifest_bad.txt"
python3 "$HERE/rollback_gate.py" --repo "$TMP/w" --ref wip/selftest-1 --manifest "$TMP/manifest_bad.txt" --evidence "$TMP/ev.md" > "$TMP/r3c.log" 2>&1
chk "指纹不符应 BLOCK" 1 $?

printf '# 交付单\n（无恢复命令）\n' > "$TMP/ev_bad.md"
python3 "$HERE/rollback_gate.py" --repo "$TMP/w" --ref wip/selftest-1 --manifest "$TMP/manifest.txt" --evidence "$TMP/ev_bad.md" > "$TMP/r3d.log" 2>&1
chk "缺恢复命令应 BLOCK" 1 $?

echo
echo "SELFTEST 通过=$PASS 不符=$FAIL"
[ "$FAIL" -eq 0 ] && { echo "SELFTEST PASS"; rm -rf "$TMP"; exit 0; }
echo "SELFTEST FAIL"; echo "现场保留: $TMP"; exit 1
