#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""作者号白名单管理：把指定账号账本 role 设为 AUTHOR（或撤销/查看）。

作者身份真源 = 账本 accounts/{a}.json 的 role==AUTHOR（服务端唯一可见的作者凭据）。
签发授权码(action=sign)与切测试档(set_test_tier)都按此判定，口令 ADMIN_TOKEN 已下线。

凭证走环境变量 GH_PAT 或 /tmp/.gh_pat（0600），不回显。写法与 test_tier.py 同口径。
用法：
  python3 set_author.py lwd203318 on     # 设为作者号
  python3 set_author.py lwd203318 off    # 撤销作者号（回 GUEST）
  python3 set_author.py lwd203318        # 只读查看当前 role
"""
import os, sys
from account_store import GithubLedger, REPO, _valid_account

ROLES = ("GUEST", "USER", "DIAMOND", "AUTHOR")


def main():
    args = sys.argv[1:]
    if not args or len(args) > 2:
        print("用法: set_author.py <账号> [on|off]  （省略第二参数=只读查看）")
        sys.exit(2)
    a = str(args[0]).strip().lower()
    if not _valid_account(a):
        print("账号格式不合法（3-32位字母数字_-）")
        sys.exit(2)
    action = str(args[1]).strip().lower() if len(args) == 2 else None
    if action is not None and action not in ("on", "off"):
        print("第二参数只能是 on / off")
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

    cur = str(rec.get("role") or "GUEST").upper()
    if action is None:
        print("账号=%s role=%s tier=%s（作者号=role AUTHOR 才可签发/切档）" % (
            a, cur, str(rec.get("tier") or "BRONZE").upper()))
        return
    if action == "on":
        rec["role"] = "AUTHOR"
    else:
        rec["role"] = "GUEST"
    db.put(path, rec)
    print("已把 %s role 从 %s 改为 %s（签发/切档即时生效，无需重部署）" % (
        a, cur, rec["role"]))


if __name__ == "__main__":
    main()
