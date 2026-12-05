# -*- coding: utf-8 -*-
"""账号锁/设备锁/体验档状态 回归自检（MemLedger，不打 GitHub）。"""
import sys
from account_store import MemLedger, AccountService, AccountError

ok = 0
def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    ok += 1
    print("PASS", name)

db = MemLedger()
svc = AccountService(db)
# 作者账号（模拟账本里已有 role=AUTHOR 的记录）
db.put("accounts/author.json", {"account": "author", "hash": "H" * 64,
                                "role": "AUTHOR", "status": "active"})
A, AH = "author", "H" * 64

# 1) 体验档：首次查设备建 trialStart，未注册
s1 = svc.trial_state("DEV_X")
check("trial first: unregistered", s1["registered"] is False)
check("trial first: trialStart set", s1["trialStart"] > 0 and s1["trialStart"] == s1["serverNow"])
check("trial first: not banned", s1["banned"] is False)

# 2) 重复查同一设备：trialStart 不变（不重置 24h）
s2 = svc.trial_state("DEV_X")
check("trial repeat: trialStart stable", s2["trialStart"] == s1["trialStart"])

# 3) 注册后：该设备 registered=true
seed = svc.seed(owner=A)
svc.register("alice", "P" * 64, "S" * 16, seed, "DEV_X")
s3 = svc.trial_state("DEV_X")
check("after register: registered", s3["registered"] is True and s3["account"] == "alice")
check("after register: trialStart kept", s3["trialStart"] == s1["trialStart"])
check("after register: status active", db.get("accounts/alice.json")["status"] == "active")

# 4) 账号锁：ban 账号 → login/me 403，设备状态 accountBanned
svc.ban(A, AH, "alice", "account")
check("ban account: rec status", db.get("accounts/alice.json")["status"] == "banned")
try:
    svc.login("alice", "P" * 64); check("ban account: login blocked", False)
except AccountError as e:
    check("ban account: login 403", e.code == 403)
try:
    svc.me("alice"); check("ban account: me blocked", False)
except AccountError as e:
    check("ban account: me 403", e.code == 403)
s4 = svc.trial_state("DEV_X")
check("ban account: state accountBanned", s4["accountBanned"] is True and s4["banned"] is True)
check("ban account: device lock independent", s4["deviceBanned"] is False)  # 两种锁独立

# 5) 解封账号
svc.unban(A, AH, "alice", "account")
check("unban account: status active", db.get("accounts/alice.json")["status"] == "active")
check("unban account: login ok", svc.login("alice", "P" * 64)["account"] == "alice")

# 6) 设备锁：ban 设备（用另一个未注册设备先激活）
svc.trial_state("DEV_Y")
svc.ban(A, AH, "DEV_Y", "device")
check("ban device: rec status", db.get("devices/DEV_Y.json")["status"] == "banned")
s6 = svc.trial_state("DEV_Y")
check("ban device: state deviceBanned", s6["deviceBanned"] is True and s6["banned"] is True)
# 设备锁不影响账号锁标志
check("ban device: account lock independent", s6["accountBanned"] is False)
svc.unban(A, AH, "DEV_Y", "device")
check("unban device: active", svc.trial_state("DEV_Y")["banned"] is False)

# 7) 非作者不可封禁
try:
    svc.ban("alice", "P" * 64, "author", "account")
    check("non-author ban blocked", False)
except AccountError as e:
    check("non-author ban blocked", e.code in (401, 403))

# 8) 存量豁免：无 status 字段的旧账号视为 active
db.put("accounts/legacy.json", {"account": "legacy", "hash": "L" * 64, "role": "GUEST"})
check("legacy account default active", svc.login("legacy", "L" * 64)["account"] == "legacy")

print("ALL PASS", ok)
