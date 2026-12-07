# -*- coding: utf-8 -*-
"""账号账本地基（零成本）：GitHub 私有仓 contents API 存储，PAT 只走 SCF 环境变量 GH_PAT。

账本结构（每个对象一个文件，避免集中热点文件并发互相覆盖）：
  accounts/{accountId}.json    -> {account,salt,hash,inviter,device,role,tier,created,lastLogin,ownCode}
  invite-codes/{code}.json     -> {owner,max,used,created}
  devices/{deviceHash}.json    -> {account,created}

密码协议（APK 端须逐字对齐）：
  salt = 16 随机字节的 hex（注册时客户端生成并保存）
  hash = PBKDF2-HMAC-SHA256(pwd_utf8, salt_bytes, 100000).hex()
  登录：客户端拿 salt 重算 hash 传服务端比对；服务端永不存明文。

邀请：注册必带邀请码；作者 seed 生成种子码(上限50)，放公告；
      每个账号注册成功自动获得自己的邀请码 I-{account}（上限50）。
防刷：devices/{deviceHash} 已绑别的账号 -> 拒注册（同设备只能一账号）。
"""
import os, json, time, base64, hashlib, hmac, urllib.request, urllib.error

REPO = os.environ.get("GH_ACCOUNT_REPO", "tvbox342078879/zhiyuan-netdisk-archive")
GH_PAT = os.environ.get("GH_PAT", "")
DEFAULT_MAX = 50
ITER = 100000


# ── 密码工具（APK 端逐字对齐）──────────────────────────────────
def pwd_hash(pwd, salt_hex):
    return hashlib.pbkdf2_hmac("sha256", pwd.encode("utf-8"),
                               bytes.fromhex(salt_hex), ITER).hex()


# ── 存储后端抽象 ─────────────────────────────────────────────
class Ledger:
    def get(self, path):          # -> dict | None
        raise NotImplementedError
    def put(self, path, obj):     # -> None（乐观锁由后端处理）
        raise NotImplementedError
    def ls(self, prefix):         # -> list[str] 文件名
        raise NotImplementedError


class MemLedger(Ledger):
    """离线自测后端，不打 GitHub。"""
    def __init__(self):
        self.d = {}
    def get(self, path):
        v = self.d.get(path)
        return json.loads(json.dumps(v)) if v is not None else None
    def put(self, path, obj):
        self.d[path] = json.loads(json.dumps(obj))
    def ls(self, prefix):
        pre = prefix.rstrip("/") + "/"
        return [k[len(pre):].split("/")[0] for k in self.d
                if k.startswith(pre) and "/" not in k[len(pre):]]


class GithubLedger(Ledger):
    API = "https://api.github.com"
    def __init__(self, repo=REPO, pat=GH_PAT, branch=None):
        if not pat:
            raise RuntimeError("GH_PAT 未配置")
        self.repo, self.pat = repo, pat
        self.branch = branch or self._default_branch()
        self._sha = {}

    def _req(self, method, path, body=None):
        url = self.API + path
        data = json.dumps(body, ensure_ascii=False).encode('utf-8') if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": "Bearer " + self.pat,
            "Accept": "application/vnd.github+json",
            "User-Agent": "zhiyuan-account-scf",
            "Content-Type": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.status, json.loads(r.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            try:
                return e.code, json.loads(raw or "{}")
            except Exception:
                return e.code, {"message": raw[:200]}

    def _default_branch(self):
        code, d = self._req("GET", "/repos/" + self.repo)
        return (d.get("default_branch") or "main") if code == 200 else "main"

    def _path(self, p):
        # 项目名/文件名可含中文（progress/知源网盘.json）；GitHub contents API 路径
        # 必须 percent-encode，否则 SCF(Py3.9) urlopen 按 ascii 编码抛 UnicodeEncodeError。
        # safe='/' 保留路径分隔符，只编码段内字符（B-15 模式：board/chat 中文键同受益）。
        from urllib.parse import quote
        return "/repos/%s/contents/%s" % (self.repo, quote(p, safe='/'))

    def get(self, path):
        code, d = self._req("GET", self._path(path) + "?ref=" + self.branch)
        if code == 404:
            return None
        if code != 200:
            raise RuntimeError("gh_get_%d:%s" % (code, str(d.get("message", ""))[:80]))
        c = d.get("content", "")
        self._sha[path] = d.get("sha")
        return json.loads(base64.b64decode(c).decode("utf-8")) if c else None

    def put(self, path, obj):
        body = {
            "message": "account ledger upsert " + path,
            "content": base64.b64encode(
                json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode('utf-8')).decode(),
            "branch": self.branch,
        }
        if path in self._sha and self._sha[path]:
            body["sha"] = self._sha[path]
        code, d = self._req("PUT", self._path(path), body)
        if code not in (200, 201):
            raise RuntimeError("gh_put_%d:%s" % (code, str(d.get("message", ""))[:80]))
        self._sha[path] = (d.get("content") or {}).get("sha")

    def ls(self, prefix):
        code, d = self._req("GET", self._path(prefix) + "?ref=" + self.branch)
        if code == 404:
            return []
        if code != 200:
            raise RuntimeError("gh_ls_%d" % code)
        if isinstance(d, list):
            return [x.get("name", "") for x in d if x.get("type") == "file"]


# ── 业务逻辑 ─────────────────────────────────────────────────
class AccountError(Exception):
    def __init__(self, code, msg):
        self.code, self.msg = code, msg


def _valid_account(a):
    return bool(a) and 3 <= len(a) <= 32 and all(c.isalnum() or c in "_-" for c in a)


def require_author(db, account, hash_hex):
    """服务端认作者的唯一真源（M1）：账号+hash 自证 + 账本 role==AUTHOR，否则拒。
    签发授权码(action=sign)与切测试档(set_test_tier)共用此口径，杜绝两处漂移。
    不带 ADMIN_TOKEN——作者身份由账本 role 决定，口令已下线。"""
    a = str(account or "").strip().lower()
    if not _valid_account(a):
        raise AccountError(400, "账号格式不合法")
    rec = db.get("accounts/" + a + ".json")
    if not rec:
        raise AccountError(404, "账号不存在")
    if rec.get("hash") != str(hash_hex or ""):
        raise AccountError(401, "密码错误")
    if rec.get("role") != "AUTHOR":
        raise AccountError(403, "仅作者账号可操作")
    return a, rec


class AccountService:
    def __init__(self, ledger):
        self.db = ledger

    def seed(self, owner="", max_n=DEFAULT_MAX):
        """作者生成种子码（放公告）。生成后即写 published 指针，公告端可拉取。"""
        code = "SEED-" + base64.b16encode(os.urandom(4)).decode()[:8].upper()
        now = int(time.time())
        self.db.put("invite-codes/" + code + ".json",
                    {"owner": owner or "author", "max": int(max_n), "used": 0,
                     "created": now})
        # 作者发布码指针：永远指向最新一张，公告卡读它即可自动同步
        self.db.put("state/published.json",
                    {"code": code, "max": int(max_n), "created": now,
                     "owner": owner or "author"})
        return code

    def published(self):
        """当前公告发布的种子码（免 token，任何 App 可读）。"""
        return self.db.get("state/published.json") or {}

    def invite_seed(self, account, pwd_hash_hex, max_n=DEFAULT_MAX):
        """用户自助生成自己的邀请码（好友码，不进公告）。验账号+hash。"""
        a = str(account).strip().lower()
        rec = self.db.get("accounts/" + a + ".json")
        if not rec:
            raise AccountError(404, "账号不存在")
        if rec.get("hash") != str(pwd_hash_hex):
            raise AccountError(401, "密码错误")
        code = "SEED-" + base64.b16encode(os.urandom(4)).decode()[:8].upper()
        self.db.put("invite-codes/" + code + ".json",
                    {"owner": a, "max": int(max_n), "used": 0, "created": int(time.time())})
        return {"code": code, "owner": a, "max": int(max_n)}

    def my_invites(self, account, pwd_hash_hex):
        """用户看自己的邀请数据：我的码（含用量）+ 我邀请的人。验账号+hash。"""
        a = str(account).strip().lower()
        rec = self.db.get("accounts/" + a + ".json")
        if not rec:
            raise AccountError(404, "账号不存在")
        if rec.get("hash") != str(pwd_hash_hex):
            raise AccountError(401, "密码错误")
        codes = []
        for n in self.db.ls("invite-codes"):
            if not n.endswith(".json"):
                continue
            c = self.db.get("invite-codes/" + n)
            if c and c.get("owner") == a:
                codes.append({"code": n[:-5], "max": c.get("max", DEFAULT_MAX),
                              "used": c.get("used", 0), "created": c.get("created", 0)})
        people = []
        for n in self.db.ls("accounts"):
            if not n.endswith(".json"):
                continue
            u = self.db.get("accounts/" + n)
            if u and u.get("inviter") == a:
                people.append({"account": u.get("account", n[:-5]),
                               "created": u.get("created", 0)})
        people.sort(key=lambda x: x.get("created", 0), reverse=True)
        total_max = sum(c["max"] for c in codes)
        total_used = sum(c["used"] for c in codes)
        return {"account": a, "codes": codes, "people": people,
                "invited": len(people), "max": total_max,
                "used": total_used, "remain": max(0, total_max - total_used)}

    def salt(self, account):
        # 与 register/login/me 同口径：账号一律先 strip+lower 再拼文件路径。
        # 旧版此处用原始大小写，用户输入含大写字母时拼出 accounts/Lwd203318.json
        # 而实际存的是 accounts/lwd203318.json → 404 误报"账号不存在"，登录卡在取盐第一步。
        a = str(account).strip().lower()
        rec = self.db.get("accounts/" + a + ".json")
        if not rec:
            raise AccountError(404, "账号不存在")
        return rec.get("salt", "")

    def register(self, account, pwd_hash_hex, salt_hex, invite, device, max_check=True, admin_bypass=False):
        a = str(account).strip().lower()
        if not _valid_account(a):
            raise AccountError(400, "账号格式不合法（3-32位字母数字_-）")
        if not salt_hex or len(salt_hex) < 16:
            raise AccountError(400, "salt 无效")
        if not pwd_hash_hex or len(pwd_hash_hex) != 64:
            raise AccountError(400, "密码 hash 无效")
        invite = str(invite).strip().upper()
        device = str(device).strip()
        if not invite or not device:
            raise AccountError(400, "邀请码/设备标识不能为空")
        if self.db.get("accounts/" + a + ".json"):
            raise AccountError(409, "账号已存在")
        bound = self.db.get("devices/" + device + ".json")
        # 体验档首次查状态会建设备记录但 account 为空，必须放行让用户体验档到期后能注册。
        # 仅当设备真正绑定到别的账号时才拒（存量设备/多账号防刷口径不变）。
        _bound_account = str(bound.get("account", "") or "") if bound else ""
        if not admin_bypass and _bound_account and _bound_account != a:
            raise AccountError(409, "该设备已绑定其他账号，不可再注册")
        code = self.db.get("invite-codes/" + invite + ".json")
        if not code:
            raise AccountError(400, "邀请码无效")
        if max_check and code.get("used", 0) >= code.get("max", DEFAULT_MAX):
            raise AccountError(409, "邀请码已达上限")
        now = int(time.time())
        own = "I-" + a.upper()
        rec = {"account": a, "salt": salt_hex, "hash": pwd_hash_hex,
               "inviter": code.get("owner", ""), "device": device,
               "role": "GUEST", "tier": "BRONZE", "inviteCode": own,
               "created": now, "lastLogin": now, "status": "active"}
        self.db.put("accounts/" + a + ".json", rec)
        # 设备记录保留体验档首次启动时间 trialStart，绑定账号并置 active
        dev = self.db.get("devices/" + device + ".json") or {}
        dev.update({"account": a, "created": dev.get("created", now),
                    "trialStart": dev.get("trialStart", now), "status": "active"})
        self.db.put("devices/" + device + ".json", dev)
        code["used"] = code.get("used", 0) + 1
        self.db.put("invite-codes/" + invite + ".json", code)
        # 新账号自动获得自己的邀请码
        self.db.put("invite-codes/" + own + ".json",
                    {"owner": a, "max": DEFAULT_MAX, "used": 0, "created": now})
        return {"account": a, "inviteCode": own, "inviter": rec["inviter"]}

    def login(self, account, pwd_hash_hex):
        a = str(account).strip().lower()
        rec = self.db.get("accounts/" + a + ".json")
        if not rec:
            raise AccountError(404, "账号不存在")
        if rec.get("hash") != str(pwd_hash_hex):
            raise AccountError(401, "密码错误")
        if rec.get("status", "active") != "active":
            raise AccountError(403, "账号已被封禁")
        rec["lastLogin"] = int(time.time())
        self.db.put("accounts/" + a + ".json", rec)
        return {"account": a, "role": rec.get("role", "GUEST"),
                "tier": rec.get("tier", "BRONZE"), "inviter": rec.get("inviter", ""),
                "inviteCode": rec.get("inviteCode", "")}

    def me(self, account):
        a = str(account).strip().lower()
        rec = self.db.get("accounts/" + a + ".json")
        if not rec:
            raise AccountError(404, "账号不存在")
        if rec.get("status", "active") != "active":
            raise AccountError(403, "账号已被封禁")
        return {"account": a, "role": rec.get("role", "GUEST"),
                "status": rec.get("status", "active"),
                "tier": rec.get("tier", "BRONZE"), "inviter": rec.get("inviter", ""),
                "inviteCode": rec.get("inviteCode", ""), "created": rec.get("created", 0)}

    # ── 体验档 / 两种锁（账号锁 + 设备锁）──────────────────────
    def trial_state(self, device):
        """用户态免鉴权、只按设备号查：云端为体验计时与封禁真源。
        返回 {registered, account, banned, deviceBanned, accountBanned,
        trialStart, serverNow}。首次出现的设备建 trial 记录（trialStart=serverNow），
        用于新用户 24h 体验倒计时；serverNow 供端侧校时防改系统时间。"""
        device = str(device or "").strip()
        if not device:
            raise AccountError(400, "device 不能为空")
        now = int(time.time())
        dev = self.db.get("devices/" + device + ".json") or {}
        if not dev:
            dev = {"account": "", "created": now, "trialStart": now, "status": "active"}
            self.db.put("devices/" + device + ".json", dev)
        trial_start = int(dev.get("trialStart", dev.get("created", now)) or now)
        device_banned = dev.get("status", "active") != "active"
        account = str(dev.get("account", "") or "")
        acct_banned = False
        if account:
            arec = self.db.get("accounts/" + account + ".json") or {}
            acct_banned = arec.get("status", "active") != "active"
        return {"registered": bool(account), "account": account,
                "banned": device_banned or acct_banned,
                "deviceBanned": device_banned, "accountBanned": acct_banned,
                "trialStart": trial_start, "serverNow": now}

    def _assert_author(self, account, hash_hex):
        a, _ = require_author(self.db, account, hash_hex)
        return a

    def ban(self, account, hash_hex, target, target_type):
        """作者封禁（账号 + hash 自证）。account 与 device 两种锁彼此独立。"""
        self._assert_author(account, hash_hex)
        t = str(target_type or "").strip().lower()
        # 账号名归一化小写；设备号(ANDROID_ID)大小写敏感，必须原样保留。
        target = str(target or "").strip()
        if t == "account":
            target = target.lower()
        if not target:
            raise AccountError(400, "目标不能为空")
        if t == "account":
            rec = self.db.get("accounts/" + target + ".json")
            if not rec:
                raise AccountError(404, "账号不存在")
            rec["status"] = "banned"
            self.db.put("accounts/" + target + ".json", rec)
        elif t == "device":
            d = self.db.get("devices/" + target + ".json")
            if not d:
                raise AccountError(404, "设备不存在（未激活体验档）")
            d["status"] = "banned"
            self.db.put("devices/" + target + ".json", d)
        else:
            raise AccountError(400, "target_type 只能是 account/device")
        return {"target": target, "type": t, "status": "banned"}

    def unban(self, account, hash_hex, target, target_type):
        """作者解封（账号 + hash 自证）。"""
        self._assert_author(account, hash_hex)
        t = str(target_type or "").strip().lower()
        # 账号名归一化小写；设备号大小写敏感原样保留（与 ban 同口径）。
        target = str(target or "").strip()
        if t == "account":
            target = target.lower()
        if t == "account":
            rec = self.db.get("accounts/" + target + ".json")
            if not rec:
                raise AccountError(404, "账号不存在")
            rec["status"] = "active"
            self.db.put("accounts/" + target + ".json", rec)
        elif t == "device":
            d = self.db.get("devices/" + target + ".json")
            if not d:
                raise AccountError(404, "设备不存在")
            d["status"] = "active"
            self.db.put("devices/" + target + ".json", d)
        else:
            raise AccountError(400, "target_type 只能是 account/device")
        return {"target": target, "type": t, "status": "active"}

    def list_users(self):
        """作者账台：聚合用户量/等级分布/邀请树/排行榜。"""
        names = self.db.ls("accounts")
        users = []
        for n in names:
            if not n.endswith(".json"):
                continue
            rec = self.db.get("accounts/" + n)
            if rec:
                users.append(rec)
        now = int(time.time())
        day = 86400
        tier_dist, role_dist = {}, {}
        children = {}
        for u in users:
            tier_dist[u.get("tier", "BRONZE")] = tier_dist.get(u.get("tier", "BRONZE"), 0) + 1
            role_dist[u.get("role", "GUEST")] = role_dist.get(u.get("role", "GUEST"), 0) + 1
            inv = u.get("inviter", "")
            if inv and inv != "author":
                children.setdefault(inv, []).append(u.get("account"))
        leaderboard = sorted(
            [{"account": k, "invited": len(v)} for k, v in children.items()],
            key=lambda x: -x["invited"])[:20]
        return {
            "total": len(users),
            "today": sum(1 for u in users if now - u.get("created", 0) < day),
            "active7d": sum(1 for u in users if now - u.get("lastLogin", 0) < 7 * day),
            "tierDist": tier_dist, "roleDist": role_dist,
            "leaderboard": leaderboard,
            "tree": children,
        }
