#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""测试等级切换工具：给指定账号账本写 test_tier，方便作者号复现青铜/黄金/钻石的坑。

设计要点（P0.64）：
- 只改服务端账本 accounts/{a}.json 的 test_tier 字段；role(作者权益)不动，官池/授权不受影响。
- test_tier 只被 board_store.post 读取用于配额模拟；客户端无感，服务端权威。
- 凭证走 /tmp/.gh_pat（0600），不回显；写法与 deploy.py 同口径。
- off 撤销：删掉 test_tier 字段，恢复账号真实 tier。

用法：
  python3 test_tier.py lwd203318 bronze     # 切青铜（5条/天）
  python3 test_tier.py lwd203318 gold       # 黄金（10条/天）
  python3 test_tier.py lwd203318 diamond    # 钻石（20条/天）
  python3 test_tier.py lwd203318 star       # 星耀（不限）
  python3 test_tier.py lwd203318 off        # 撤销，恢复真实 tier
  python3 test_tier.py lwd203318            # 查看当前状态（只读）
"""
import os, sys
from account_store import GithubLedger, REPO, _valid_account
from board_store import TIER_QUOTA   # 唯一真源：配额数不在此复制（M2）

TIERS = ("BRONZE", "GOLD", "DIAMOND", "STAR")
LEVEL = {"bronze": "BRONZE", "gold": "GOLD", "diamond": "DIAMOND", "star": "STAR"}


def main():
    args = sys.argv[1:]
    if not args or len(args) > 2:
        print("用法: test_tier.py <账号> [bronze|gold|diamond|star|off]")
        print("      省略第二参数=只读查看当前状态")
        sys.exit(2)
    a = str(args[0]).strip().lower()
    if not _valid_account(a):
        print("账号格式不合法（3-32位字母数字_-）")
        sys.exit(2)
    action = str(args[1]).strip().lower() if len(args) == 2 else None
    if action is not None and action != "off" and action not in LEVEL:
        print("等级只能是 bronze/gold/diamond/star/off")
        sys.exit(2)

    pat = os.environ.get("GH_PAT", "")
    if not pat and os.path.exists("/tmp/.gh_pat"):
        pat = open("/tmp/.gh_pat").read().strip()
    if not pat:
        print("GH_PAT 未配置（环境变量或 /tmp/.gh_pat）")
        sys.exit(2)

    db = GithubLedger(repo=REPO, pat=pat)
    path = "accounts/" + a + ".json"
    rec = db.get(path)
    if not rec:
        print("账号不存在: " + a)
        sys.exit(1)

    real_tier = str(rec.get("tier") or "BRONZE").upper()
    cur_test = rec.get("test_tier")

    if action is None:  # 只读
        print("账号=%s role=%s 真实tier=%s test_tier=%s" % (
            a, rec.get("role", "GUEST"), real_tier, cur_test or "(无)"))
        # 有效等级/每日配额：四档一眼可见，测试时不用去翻代码
        eff = str(cur_test or real_tier or "BRONZE").upper()
        if eff not in TIER_QUOTA:
            eff = "BRONZE"   # 与 board_store 同口径：非法值 fail-closed 回青铜
        q = TIER_QUOTA[eff]
        print("有效等级=%s 每日配额=%s" % (
            eff, "不限" if q >= 10 ** 9 else "%d条/板块" % q))
        return
    if action == "off":
        rec.pop("test_tier", None)
        db.put(path, rec)
        print("已撤销 test_tier，恢复真实等级 %s（role=%s 未动）" % (real_tier, rec.get("role", "GUEST")))
        return

    new_tier = LEVEL[action]
    rec["test_tier"] = new_tier
    db.put(path, rec)
    print("已切 test_tier=%s（role=%s 未动；真实tier=%s 保留，off 可恢复）" % (
        new_tier, rec.get("role", "GUEST"), real_tier))


if __name__ == "__main__":
    main()
