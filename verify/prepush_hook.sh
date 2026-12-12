#!/bin/sh
# 交单 pre-push 钩子本体（版本化，安装在 hub 仓 .git/hooks/pre-push）
#   交付单走 dlv.sh push（DLV:）；中枢基建提交放行 protocol:/sync:/audit:；临时 wip/ 与 Merge 放行；其余直推拦。
#   INSTR-095 落点层 → INSTR-097 交单四件闸：
#     ①单在inbox ②commit可达 ③落点在origin/main ④instr_sha在hub可达
#   闸本体 = verify/landing_gate_full.py（审计统一版 audit/landing_gate.py 字节拷贝，sha256=b7a49edb…）
#   调用层 = verify/landing_gate_prepush.sh（版本化、建临时投影仓解 ①INBOX 时序自锁）
#   无 SKIP 分支、无 --no-verify 通道——rc!=0 拒单出仓。
# 安装：bash protocol/bin/install_prepush.sh [目标仓路径]（CI-003 换机可复现）
msg=$(git log -1 --format=%s)
case "$msg" in
  DLV:*)
    # INSTR-111 rev3 §6①：自定位仓根，不硬编码别的机器路径（换机即活）
    ZY="${ZY_REPO:-$(git rev-parse --show-toplevel)}"
    CALL="$ZY/verify/landing_gate_prepush.sh"
    [ -f "$CALL" ] || { echo "BLOCK 四件闸调用层缺失：$CALL（fail-closed）" >&2; exit 1; }
    found=0
    # INSTR-111 rev3 §7①：关 quotepath（中文目录被 git 八进制转义致命中=0）
    #   只认文件名 DLV-<proj>-<date>-<nnn>.md，不认目录布局（hub=inbox 本仓=docs/交付）；
    #   proj 从文件名取，不用 cut -f2（目录名不固定会取错）。
    for f in $(git -c core.quotepath=false diff-tree --no-commit-id --name-only -r HEAD 2>/dev/null \
               | grep -E 'DLV-[A-Za-z0-9]+-[0-9]{8}-[0-9]{3}\.md$'); do
      found=1
      proj=$(printf '%s' "$f" | sed -E 's#.*/DLV-([A-Za-z0-9]+)-.*#\1#')
      dlv=$(basename "$f" .md)
      bash "$CALL" "$(pwd)" "$proj" "$dlv" "$ZY" "$ZY" >/tmp/hub-prepush-gate.log 2>&1
      grc=$?
      if [ "$grc" -ne 0 ]; then
        echo "BLOCK 单出仓四件闸未过：$f（rc=$grc）" >&2
        sed 's/^/   /' /tmp/hub-prepush-gate.log >&2
        exit 1
      fi
    done
    [ "$found" -eq 1 ] || { echo "BLOCK DLV 提交未含任何 DLV 单（无单可核，fail-closed）" >&2; exit 1; }
    exit 0
    ;;
  wip/*|Merge*|protocol:*|sync:*|audit:*) exit 0;;
  *) echo "BLOCK 直推被拦：commit message 须以 DLV:/protocol:/sync:/audit:/wip/ 或 Merge 开头" >&2; exit 1;;
esac
