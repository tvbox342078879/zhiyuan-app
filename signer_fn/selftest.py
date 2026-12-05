#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""云端签名服务本地自验：不连云，注入环境变量后直接调 main_handler。"""
import os, base64, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY = HERE.parent / "author_private.pem"
os.environ["AUTHOR_PRIV_B64"] = base64.b64encode(KEY.read_bytes()).decode()
os.environ["SIGN_ADMIN_TOKEN"] = "selftest-token-9f8a7b"

import index
from account_store import MemLedger, pwd_hash

# 作者号免口令：签发改为账本 role==AUTHOR + hash 自证。注入内存账本，含一个作者号与一个非作者号。
_TEST_SALT = "0" * 32
_AUTHOR_HASH = pwd_hash("authorpwd", _TEST_SALT)
_GUEST_HASH = pwd_hash("guestpwd", _TEST_SALT)
_ledger = MemLedger()
_ledger.put("accounts/author1.json", {"account": "author1", "hash": _AUTHOR_HASH,
                                      "role": "AUTHOR", "tier": "STAR"})
_ledger.put("accounts/guest1.json", {"account": "guest1", "hash": _GUEST_HASH,
                                     "role": "GUEST", "tier": "BRONZE"})
index._AUTHOR_LEDGER = _ledger
AUTH = dict(account="author1", hash=_AUTHOR_HASH)   # 每次签发带作者号自证

def call(**kw):
    ev = {"queryString": kw}
    return index.main_handler(ev, None)

def j(r):
    import json
    return r["statusCode"], json.loads(r["body"])

CASES = []
# 1 授权签发 + 配对验签
code, body = j(call(**AUTH,device="d-001", role="AUTHOR", plan="year", caller="t"))
ok = code == 200
sys.path.insert(0, str(HERE.parent))
import issue_license
fmt, res = issue_license.verify_with_app_key(body["data"]["code"], "d-001") if ok else ("-", "no")
CASES.append(("授权签发+App公钥验签", ok and res == "通过", "http=%d verify=%s" % (code, res)))
# 2 作者号白名单闸：非作者账号 403 + 作者账号错 hash 401（口令已下线，传 token 不再放行）
code2, _ = j(call(account="guest1", hash=_GUEST_HASH, device="d-001", role="AUTHOR", plan="year"))
CASES.append(("非作者账号签发拒绝403", code2 == 403, "http=%d" % code2))
code2b, _ = j(call(account="author1", hash="wronghash", device="d-001", role="AUTHOR", plan="year"))
CASES.append(("作者号错hash签发拒绝401", code2b == 401, "http=%d" % code2b))
# 3 篡改设备号验签失败
if ok:
    _, res3 = issue_license.verify_with_app_key(body["data"]["code"], "d-002")
    CASES.append(("换设备验签失败", res3.startswith("失败"), res3))
# 4 非法参数
c4, _ = j(call(**AUTH,device="bad|id", role="AUTHOR", plan="year"))
CASES.append(("设备含|拒绝", c4 == 400, "http=%d" % c4))
c5, _ = j(call(**AUTH,device="d-003", role="HACKER", plan="year"))
CASES.append(("非法角色拒绝", c5 == 400, "http=%d" % c5))
# 5 限频：同 token+device 连签超阈值
codes = [j(call(**AUTH,device="rate-device", role="USER", plan="month", caller="t"))[0] for _ in range(5)]
CASES.append(("限频生效", 429 in codes, "codes=%s" % codes))
# 6 永久卡：签 permanent 能被 App 公钥验签，且到期为极大值
cp, bp = j(call(**AUTH,device="perm-device", role="AUTHOR", plan="permanent", caller="t"))
fp, rp = issue_license.verify_with_app_key(bp["data"]["code"], "perm-device") if cp == 200 else ("-", "no")
exp_ms = int(base64.b64decode(bp["data"]["code"]).decode().split("|")[1]) if cp == 200 else 0
CASES.append(("永久卡签发+验签", cp == 200 and rp == "通过" and exp_ms > 4102444800000,
              "http=%d verify=%s expire=%d" % (cp, rp, exp_ms)))
# 7 钻石角色：新增第四档可签发且能被 App 公钥验签
cd, bd = j(call(**AUTH,device="dia-device", role="DIAMOND", plan="year", caller="t"))
fd, rd = issue_license.verify_with_app_key(bd["data"]["code"], "dia-device") if cd == 200 else ("-", "no")
CASES.append(("钻石角色签发+验签", cd == 200 and rd == "通过", "http=%d verify=%s" % (cd, rd)))
# 8 体验档：TRIAL+trial 签出24h码、App公钥验签通过、到期恰为24h
ct, bt = j(call(**AUTH,device="trial-device", role="TRIAL", plan="trial", caller="trialtest"))
ft, rt = issue_license.verify_with_app_key(bt["data"]["code"], "trial-device") if ct == 200 else ("-", "no")
exp_t = int(base64.b64decode(bt["data"]["code"]).decode().split("|")[1]) if ct == 200 else 0
delta_h = round((exp_t - time.time() * 1000) / 3600000, 1)
CASES.append(("体验档签发+24h+验签", ct == 200 and rt == "通过" and 23 <= delta_h <= 24,
              "http=%d verify=%s 到期约%sh" % (ct, rt, delta_h)))
# 9 一设备仅领一次：同设备二次签 TRIAL 返回 409
ct2, _ = j(call(**AUTH,device="trial-device", role="TRIAL", plan="trial", caller="trialtest"))
CASES.append(("体验同设备二次拒绝", ct2 == 409, "http=%d" % ct2))
# 10 体验档不能签长日期
cl, _ = j(call(**AUTH,device="trial-long", role="TRIAL", plan="year", caller="trialtest"))
CASES.append(("体验档拒绝长套餐", cl == 400, "http=%d" % cl))
# 11 作者运营台账号作者号闸：seed/list-users 非作者 403、作者放行、错 hash 401
cs1, _ = j(call(account="guest1", hash=_GUEST_HASH, action="account", op="list-users"))
CASES.append(("非作者查账台拒绝403", cs1 == 403, "http=%d" % cs1))
cs2, _ = j(call(account="author1", hash="wronghash", action="account", op="list-users"))
CASES.append(("作者号错hash查账台401", cs2 == 401, "http=%d" % cs2))
cs3, bs3 = j(call(**AUTH, action="account", op="list-users"))
CASES.append(("作者号查账台放行200", cs3 == 200, "http=%d" % cs3))
cs4, bs4 = j(call(**AUTH, action="account", op="seed", max=5, caller="fake-owner"))
# seed owner 用自证作者账号，不信 caller（防挂名）；返回 code 非空即成功
CASES.append(("作者号生成种子码放行200", cs4 == 200 and bool(bs4.get("data", {}).get("code")),
              "http=%d" % cs4))
cs5, _ = j(call(account="guest1", hash=_GUEST_HASH, action="account", op="seed"))
CASES.append(("非作者生成种子码拒绝403", cs5 == 403, "http=%d" % cs5))

allok = True
for name, ok, detail in CASES:
    allok &= ok
    print(("PASS" if ok else "FAIL"), name, "|", detail)
print("RESULT", "ALL_PASS" if allok else "HAS_FAIL")
sys.exit(0 if allok else 1)
