# -*- coding: utf-8 -*-
"""账号账本离线自测（内存后端，不打 GitHub / 不花一分钱）。"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from account_store import MemLedger, AccountService, pwd_hash, AccountError

ok = True
def check(name, cond, detail=""):
    global ok
    print("  [%s] %s %s" % ("PASS" if cond else "FAIL", name, detail))
    if not cond:
        ok = False

db = MemLedger()
svc = AccountService(db)
SALT = "a1b2c3d4e5f60718293a4b5c6d7e8f90"
h = lambda p: pwd_hash(p, SALT)

print("== 1. 种子码 ==")
seed = svc.seed(owner="author", max_n=2)
check("生成种子码", seed.startswith("SEED-"), seed)

print("== 2. 注册 + 邀请链 ==")
try:
    r1 = svc.register("alice", h("pw1"), SALT, seed, "device-A")
    check("A 用种子码注册", r1["account"] == "alice" and r1["inviter"] == "author", str(r1))
except AccountError as e:
    check("A 注册", False, e.msg)
try:
    r2 = svc.register("bob", h("pw2"), SALT, "I-ALICE", "device-B")
    check("B 用 A 的邀请码注册，inviter=alice", r2["inviter"] == "alice", str(r2))
except AccountError as e:
    check("B 注册", False, e.msg)

print("== 3. 设备防刷 ==")
try:
    svc.register("carol", h("pw3"), SALT, seed, "device-A")
    check("同设备再注册被拒", False, "未拦截")
except AccountError as e:
    check("同设备再注册被拒", e.code == 409, "code=%d %s" % (e.code, e.msg))

print("== 4. 邀请码上限 ==")
try:
    svc.register("dave", h("pw4"), SALT, seed, "device-D")
    check("种子码第2人可注册", True)
except AccountError as e:
    check("种子码第2人可注册", False, e.msg)
try:
    svc.register("erin", h("pw5"), SALT, seed, "device-E")
    check("种子码超限被拒", False, "未拦截")
except AccountError as e:
    check("种子码超限被拒", e.code == 409, "code=%d" % e.code)

print("== 5. 登录 ==")
try:
    lg = svc.login("alice", h("pw1"))
    check("密码正确登录", lg["role"] == "GUEST", str(lg))
except AccountError as e:
    check("密码正确登录", False, e.msg)
try:
    svc.login("alice", h("wrong"))
    check("密码错误被拒", False, "未拦截")
except AccountError as e:
    check("密码错误被拒", e.code == 401, "code=%d" % e.code)

print("== 6. 账台聚合 ==")
st = svc.list_users()
check("总用户数=3", st["total"] == 3, "total=%d" % st["total"])
check("邀请树 alice->bob", "alice" in st["tree"] and "bob" in st["tree"]["alice"], str(st["tree"]))
check("排行榜含 alice", any(x["account"] == "alice" and x["invited"] == 1 for x in st["leaderboard"]), str(st["leaderboard"]))
check("等级分布含 BRONZE", st["tierDist"].get("BRONZE") == 3, str(st["tierDist"]))

print("== 7. 公告发布码 published ==")
pub = svc.published()
check("published 指向最新作者种子码", pub.get("code") == seed, str(pub))

print("== 8. 用户自助生成邀请码 invite-seed ==")
try:
    own = svc.invite_seed("alice", h("pw1"), max_n=10)
    check("用户自助生成自己的码", own["code"].startswith("SEED-") and own["owner"] == "alice", str(own))
    check("自助码不覆盖公告发布码", svc.published().get("code") == seed)
except AccountError as e:
    check("用户自助生成", False, e.msg)
try:
    svc.invite_seed("alice", h("wrong"))
    check("错误 hash 自助生成被拒", False, "未拦截")
except AccountError as e:
    check("错误 hash 自助生成被拒", e.code == 401, "code=%d" % e.code)

print("== 9. 用户看邀请数据 my-invites ==")
try:
    iv = svc.my_invites("alice", h("pw1"))
    codes = [c["code"] for c in iv["codes"]]
    check("含自动邀请码 I-ALICE", "I-ALICE" in codes, str(codes))
    check("含自助生成码", any(c.startswith("SEED-") for c in codes), str(codes))
    check("我邀请的人=bob", iv["invited"] == 1 and any(p["account"] == "bob" for p in iv["people"]), str(iv["people"]))
    check("剩余名额=自动码50+自助码10", iv["max"] == 60 and iv["remain"] == 59, "max=%d remain=%d" % (iv["max"], iv["remain"]))
except AccountError as e:
    check("看邀请数据", False, e.msg)
try:
    svc.my_invites("alice", h("wrong"))
    check("错误 hash 看数据被拒", False, "未拦截")
except AccountError as e:
    check("错误 hash 看数据被拒", e.code == 401, "code=%d" % e.code)

print("== 10. 作者口令豁免设备绑定 ==")
try:
    g = svc.register("grace", h("pw6"), SALT, "I-ALICE", "device-A", admin_bypass=True)
    check("作者豁免：同设备(device-A)注册第二账号成功", g["account"] == "grace", str(g))
except AccountError as e:
    check("作者豁免：同设备注册第二账号成功", False, e.msg)
try:
    svc.register("heidi", h("pw7"), SALT, "I-ALICE", "device-A")
    check("非豁免：同设备(device-A)第三账号仍被拒", False, "未拦截")
except AccountError as e:
    check("非豁免：同设备第三账号仍被拒", e.code == 409, "code=%d %s" % (e.code, e.msg))
try:
    check("豁免后 devices 记录仍指向最新账号", db.get("devices/device-A.json").get("account") == "grace",
          str(db.get("devices/device-A.json")))
except Exception as e:
    check("豁免后 devices 记录", False, str(e))

print("== 11. salt 大小写归一化（历史 bug：漏 lower 致大写账号误报不存在） ==")
# 账本实际存的是小写账号文件名；alice 已在上面注册
for label, name in [("原始小写", "alice"), ("首字母大写", "Alice"), ("全大写+空格", " ALICE ")]:
    try:
        got = svc.salt(name)
        check("salt %s 命中" % label, got == SALT, name)
    except Exception as e:
        check("salt %s 命中" % label, False, "%s -> %s" % (name, e))
try:
    svc.salt("nobody_here")
    check("salt 不存在账号仍报404", False, "未拦截")
except AccountError as e:
    check("salt 不存在账号仍报404", e.code == 404, "code=%d" % e.code)

print("\nSELFTEST_ACCOUNT", "ALL_PASS" if ok else "HAS_FAIL")
sys.exit(0 if ok else 1)
