# -*- coding: utf-8 -*-
"""共享资源板（board）服务端逻辑。

设计（P1 一套钥匙）：
- 存储后端复用 GithubLedger 的 GH_PAT（只在云函数环境变量，绝不下发 APK）。
- 用户鉴权 = 账号 + pwd_hash 自证（与 invite_seed/my_invites 同口径），登录态即唯一钥匙，用户零 token。
- 全员读写同一份私有仓 board/（一个设备一个 <deviceHash>.json，内容数组），天然多人共享。
- list 内存缓存 90s，压 GitHub API 调用量（认证 token 5000 次/小时共用池）。
- 写操作后清缓存，全员下次拉取即见更新。

数据字段（与客户端 LedgerStore.Post / GitLedger 对齐）：
  id, kind, text, link, status, deviceHash, ts, fingerprint
"""
import json, time
from account_store import AccountError, _valid_account, require_author

BOARD = "board"
ARCHIVE = "board_archive"   # 失效归档区：软删除（移出共享列表但保留可回滚），list 不读此目录
CACHE_TTL = 90
_LIST_CACHE = {"data": None, "ts": 0.0}   # 模块级：同实例内跨请求复用

# 防绕过：每日发布配额（与客户端 Tier.kt 同口径，每板块独立）。服务端权威，不信客户端自报。
# 等级从账号账本 tier 读（注册写死 BRONZE；客户端本机授权码抬档不上报服务端，见诚实边界）。
# TRIAL=体验档（24h 同钻石配额 20），与 Model.kt:7 的 Role.TRIAL / Tier.kt:24 baseOf(TRIAL)=DIAMOND 对齐。
TIER_QUOTA = {"BRONZE": 1, "GOLD": 4, "TRIAL": 20, "DIAMOND": 20, "STAR": 10 ** 9}  # v0.7.63 对齐权益矩阵发布配额
# kind 权威状态：网盘/官池直接 LISTED，书签/需求 SUBMITTED 待审核；不信客户端传值。
STATUS_BY_KIND = {
    "OPEN_PAN": "LISTED", "OFFICIAL": "LISTED",
    "OPEN_SITE": "SUBMITTED", "DEMAND": "SUBMITTED",
}


def _epoch_day(ts_ms):
    """北京时间日号（UTC+8），与客户端 localEpochDay()=(now+8h)/86400 同口径。"""
    return int((int(ts_ms) + 8 * 3600 * 1000) // 86400_000)


def _clear_cache():
    _LIST_CACHE["data"] = None
    _LIST_CACHE["ts"] = 0.0


class BoardService:
    def __init__(self, db):
        self.db = db

    # ── 鉴权：账号 + pwd_hash 自证 ──────────────────────────────
    def _auth(self, account, hash_hex):
        a = str(account or "").strip().lower()
        if not _valid_account(a):
            raise AccountError(400, "账号格式不合法")
        rec = self.db.get("accounts/" + a + ".json")
        if not rec:
            raise AccountError(404, "账号不存在")
        if rec.get("hash") != str(hash_hex or ""):
            raise AccountError(401, "密码错误")
        return a, rec

    # ── 有效等级：test_tier 覆盖 tier 的唯一口径（M1 真源，post 与方法共用）──
    @staticmethod
    def _effective(rec):
        """返回 (tier, is_author, quota, test_tier)。测试态屏蔽作者豁免、非法值回退青铜。"""
        test_tier = str(rec.get("test_tier") or "").strip().upper()
        if test_tier:
            tier = test_tier if test_tier in TIER_QUOTA else "BRONZE"
            return tier, (tier == "STAR"), TIER_QUOTA[tier], test_tier
        tier = str(rec.get("tier") or "").strip().upper()
        if tier not in TIER_QUOTA:
            tier = "BRONZE"
        return tier, (rec.get("role") == "AUTHOR" or tier == "STAR"), TIER_QUOTA[tier], ""

    def effective_tier(self, account, hash_hex):
        """作者切档面板读当前有效等级/配额：账号+hash 自证，只读不改账本。"""
        a, rec = self._auth(account, hash_hex)
        tier, is_author, quota, test_tier = self._effective(rec)
        return {"account": a, "role": rec.get("role", "GUEST"),
                "realTier": str(rec.get("tier") or "BRONZE").upper(),
                "testTier": test_tier, "tier": tier,
                "quota": quota, "exempt": bool(is_author)}

    def set_test_tier(self, account, hash_hex, tier):
        """作者切档：六档 bronze/gold/trial/diamond/star/off（trial=体验档，24h 同钻石配额）。
        作者闸用 require_author 真源（账号+hash+账本 role=AUTHOR），不再靠 ADMIN_TOKEN——
        闸下沉到 svc 层，selftest 可直接断言"非作者切档 403、作者放行"。"""
        a, rec = require_author(self.db, account, hash_hex)
        t = str(tier or "").strip().upper()
        if t == "OFF":
            rec.pop("test_tier", None)
        elif t in TIER_QUOTA:
            rec["test_tier"] = t
        else:
            raise AccountError(400, "等级只能是 bronze/gold/trial/diamond/star/off")
        self.db.put("accounts/" + a + ".json", rec)
        info = self.effective_tier(a, hash_hex)
        info["action"] = "off(恢复真实等级)" if t == "OFF" else t
        return info

    @staticmethod
    def _safe_hash(h):
        h = str(h or "").strip()
        return h if h and all(c.isalnum() or c in "-_" for c in h) else None

    def _all_files(self):
        return [n for n in self.db.ls(BOARD) if n.endswith(".json")]

    # ── 读：全员共享资源（带缓存）────────────────────────────────
    def list(self, kind=None):
        now = time.time()
        data = _LIST_CACHE["data"]
        if data is None or (now - _LIST_CACHE["ts"]) >= CACHE_TTL:
            data = []
            for n in self._all_files():
                arr = self.db.get(BOARD + "/" + n)
                if isinstance(arr, list):
                    data.extend(arr)
            _LIST_CACHE["data"] = data
            _LIST_CACHE["ts"] = now
        out = data if not kind else [p for p in data if p.get("kind") == kind]
        out = sorted(out, key=lambda p: p.get("ts", 0), reverse=True)
        return out

    # ── 写：发布资源 ────────────────────────────────────────────
    def post(self, account, hash_hex, post):
        a, rec = self._auth(account, hash_hex)
        dev = self._safe_hash(post.get("deviceHash"))
        if not dev:
            raise AccountError(400, "deviceHash 无效")
        fp = str(post.get("fingerprint") or "").strip()
        if fp and any(p.get("fingerprint") == fp for p in self.list()):
            raise AccountError(409, "该资源已存在，不能重复发布")

        # 防绕过①：status 服务端权威。网盘/官池直接 LISTED、书签/需求 SUBMITTED，
        # 不信客户端自报（否则直调 API 可把书签自封 LISTED 绕过审核）。
        kind = str(post.get("kind") or "OPEN_PAN")
        status = STATUS_BY_KIND.get(kind, "SUBMITTED")
        # 防绕过②：发布时间服务端生成。客户端可伪造 ts 到昨天来规避当日配额计数。
        now_ms = int(time.time() * 1000)
        day = _epoch_day(now_ms)
        # 防绕过③：每板块每日配额，服务端按账号账本 tier 强制（客户端本地计数只是 UX）。
        # test_tier 覆盖口径统一走 _effective()（M1 真源）：测试态屏蔽作者豁免、非法值回退青铜，
        # 否则作者切青铜仍无限、测不到坑；官池/授权权益不看 tier，不受影响。
        tier, is_author, quota, _test_tier = self._effective(rec)
        if not is_author:
            today_count = 0
            for n in self._all_files():
                arr = self.db.get(BOARD + "/" + n)
                if not isinstance(arr, list):
                    continue
                for p in arr:
                    # 按 owner+kind+北京时间当天计数，与客户端 todayCount 同口径；ts 已是服务端写入值。
                    if (p.get("owner") == a and p.get("kind") == kind
                            and _epoch_day(p.get("ts", 0)) == day):
                        today_count += 1
            if today_count >= quota:
                raise AccountError(409, "今日该板块额度已用完（每天 %d 条）" % quota)

        path = BOARD + "/" + dev + ".json"
        arr = self.db.get(path) or []
        if not isinstance(arr, list):
            arr = []
        obj = {
            "id": str(post.get("id") or ""),
            "kind": kind,
            "text": str(post.get("text") or ""),
            "link": str(post.get("link") or ""),
            "status": status,
            "deviceHash": dev,
            "owner": a,   # 发布者账号（本人删除按此判定，不用 deviceHash——后者是哈希后的16位，与账本原始device不等）
            "ts": now_ms,
            "fingerprint": fp,
        }
        arr.append(obj)
        self.db.put(path, arr)
        _clear_cache()
        return {"ok": True, "id": obj["id"], "owner": a, "status": status, "quota": quota}

    def _find(self, id):
        """返回 (path, arr, post)；未找到返回 (None, None, None)。"""
        for n in self._all_files():
            path = BOARD + "/" + n
            arr = self.db.get(path)
            if not isinstance(arr, list):
                continue
            for p in arr:
                if p.get("id") == id:
                    return path, arr, p
        return None, None, None

    # ── 失效上报：任何登录用户可标，移出共享列表进归档（软删除，可回滚）──
    def _archive(self, id, account):
        """把资源从 board/ 移到 board_archive/，返回是否命中。归档保留原条目全字段+失效元数据。"""
        path, arr, p = self._find(id)
        if p is None:
            return False
        arr.remove(p)
        self.db.put(path, arr)
        p["status"] = "INVALID"
        p["invalidAt"] = int(time.time())
        p["invalidBy"] = account
        apath = ARCHIVE + "/" + path.rsplit("/", 1)[-1]
        aarr = self.db.get(apath) or []
        if not isinstance(aarr, list):
            aarr = []
        aarr.append(p)
        self.db.put(apath, aarr)
        return True

    def report_invalid(self, account, hash_hex, id):
        a, _ = self._auth(account, hash_hex)
        if not self._archive(id, a):
            raise AccountError(404, "资源不存在")
        _clear_cache()
        return {"ok": True, "id": id, "archived": True}

    # ── 批量失效上报（一键测活：客户端判定 FAIL 的 id 列表一次提交）──
    def report_invalid_batch(self, account, hash_hex, ids):
        a, _ = self._auth(account, hash_hex)
        ok, missing = [], []
        seen = set()
        for i in (ids or []):
            sid = str(i).strip()
            if not sid or sid in seen:
                continue
            seen.add(sid)
            (ok if self._archive(sid, a) else missing).append(sid)
        if ok:
            _clear_cache()
        return {"ok": True, "archived": ok, "missing": missing}

    # ── 已归档列表：人工复核入口（list 不读归档，单独暴露）─────
    def archived(self):
        """返回已归档（失效/误判）的条目，供 App 展示"恢复上架/永久删除"。"""
        out = []
        for n in self.db.ls(ARCHIVE):
            if not n.endswith(".json"):
                continue
            arr = self.db.get(ARCHIVE + "/" + n)
            if isinstance(arr, list):
                out.extend(arr)
        return sorted(out, key=lambda p: p.get("invalidAt", 0), reverse=True)

    # ── 人工复核回滚：假失效从归档移回上架 ──────────────────────
    def _find_in_archive(self, id):
        """返回 (path, arr, post)；归档里没有返回 (None, None, None)。"""
        for n in self.db.ls(ARCHIVE):
            if not n.endswith(".json"):
                continue
            path = ARCHIVE + "/" + n
            arr = self.db.get(path)
            if not isinstance(arr, list):
                continue
            for p in arr:
                if p.get("id") == id:
                    return path, arr, p
        return None, None, None

    def restore(self, account, hash_hex, id):
        """把误判失效的资源从归档移回共享列表，恢复权威 status。
        鉴权与 remove 同口径：作者或发布者本人。不计配额（回滚不是新发布）。"""
        a, rec = self._auth(account, hash_hex)
        apath, aarr, p = self._find_in_archive(id)
        if p is None:
            raise AccountError(404, "归档中无此资源")
        is_author = rec.get("role") == "AUTHOR" or a == "author"
        owner = p.get("owner", "")
        is_owner = (owner == a) if owner else (p.get("deviceHash") == rec.get("device", ""))
        if not is_author and not is_owner:
            raise AccountError(403, "只能恢复自己发布的资源或作者操作")
        # 从归档移除
        aarr.remove(p)
        self.db.put(apath, aarr)
        # 恢复为 kind 对应的权威状态，清掉失效元数据
        p["status"] = STATUS_BY_KIND.get(p.get("kind", "OPEN_PAN"), "LISTED")
        for k in ("invalidAt", "invalidBy"):
            p.pop(k, None)
        dev = self._safe_hash(p.get("deviceHash")) or "restored"
        path = BOARD + "/" + dev + ".json"
        arr = self.db.get(path) or []
        if not isinstance(arr, list):
            arr = []
        arr.append(p)
        self.db.put(path, arr)
        _clear_cache()
        return {"ok": True, "id": id, "restored": True, "status": p["status"]}

    # ── 删除：作者本人或发布者本人 ──────────────────────────────
    def remove(self, account, hash_hex, id):
        a, rec = self._auth(account, hash_hex)
        path, arr, p = self._find(id)
        if p is None:
            raise AccountError(404, "资源不存在")
        is_author = rec.get("role") == "AUTHOR" or a == "author"
        # 本人判定：优先用 owner（发布时写入的账号）；旧数据无 owner 时回退 deviceHash 比对。
        owner = p.get("owner", "")
        is_owner = (owner == a) if owner else (p.get("deviceHash") == rec.get("device", ""))
        if not is_author and not is_owner:
            raise AccountError(403, "只能删除自己发布的资源")
        arr.remove(p)
        self.db.put(path, arr)
        _clear_cache()
        return {"ok": True, "id": id}
