# -*- coding: utf-8 -*-
"""社区黑名单库（v0.7.106）：跨用户共享广告指纹，存储结合 git（GitHub 私有仓 board/blacklist_shared.json）。

设计（与 board/chat 同栈同钥匙，B-08 正本入口）：
- 存储 = GithubLedger（服务端 GH_PAT，只在云函数环境变量，绝不下发 APK），单文件聚合库。
- 条目键 = 归一化名 n + 大小 sz + 平台 plat（指纹三元组）；同名不同物靠 sz 区分，防误判（S-07）。
- 信誉分 trust = marks / (marks + reports)：marks=用户标记数，reports=误报纠错数。
- 级别服务端权威计算：marks>=3 且 trust>=0.8 → auto（端侧自动拦）；trust>=0.5 → doubt（端侧只标黄）；
  trust<0.3 → 从库中除名（误杀自愈）。
- 免登录可读（op=get，与 board list 同口径）；写（put/report）账号+pwd_hash 自证。
- 模块级缓存 90s 压 GitHub API 调用量；写后清缓存。
"""
import json, time
from account_store import AccountError, _valid_account

BL_PATH = "board/blacklist_shared.json"
CACHE_TTL = 90
_CACHE = {"data": None, "ts": 0.0}
MAX_ITEMS = 5000          # 单文件聚合上限，防无限膨胀
MAX_BATCH = 20            # 单次 put 指纹上限，防滥用
# 少量历史条目的兜底（冷启动种子，纯广告模式名；marks 置 0 由真实用户标记累积）
SEED_PATTERNS = []


def _trust(marks, reports):
    return marks / float(marks + reports) if (marks + reports) > 0 else 0.0


def _level(marks, reports):
    """服务端权威级别：auto / doubt / ''(不足以下结论)。<0.3 由调用方除名。"""
    t = _trust(marks, reports)
    if marks >= 3 and t >= 0.8:
        return "auto"
    if t >= 0.5:
        return "doubt"
    return ""


def _clear_cache():
    _CACHE["data"] = None
    _CACHE["ts"] = 0.0


def _key(n, sz, plat):
    return "%s|%s|%s" % (str(n or "").strip().lower(), str(sz or ""), str(plat or "").strip().lower())


def _load(db):
    if _CACHE["data"] is not None and time.time() - _CACHE["ts"] < CACHE_TTL:
        return _CACHE["data"]
    raw = db.get(BL_PATH)
    data = raw if isinstance(raw, dict) and isinstance(raw.get("items"), list) else {"items": []}
    _CACHE["data"] = data
    _CACHE["ts"] = time.time()
    return data


def _save(db, data):
    data["ts"] = int(time.time() * 1000)
    db.put(BL_PATH, data)
    _clear_cache()


def _prune(data):
    """信誉除名 + 容量裁剪：trust<0.3 删；超 MAX_ITEMS 按 trust 低优先淘汰。"""
    items = [x for x in data["items"] if _trust(x.get("marks", 0), x.get("reports", 0)) >= 0.3]
    if len(items) > MAX_ITEMS:
        items.sort(key=lambda x: -_trust(x.get("marks", 0), x.get("reports", 0)))
        items = items[:MAX_ITEMS]
    data["items"] = items
    return data


def _find(data, n, sz, plat):
    k = _key(n, sz, plat)
    for x in data["items"]:
        if _key(x.get("n"), x.get("sz"), x.get("plat")) == k:
            return x
    return None


class BlacklistService:
    def __init__(self, db):
        self.db = db

    # ── 鉴权：与 board 同口径（账号 + pwd_hash 自证）─────────────
    def _auth(self, account, hash_hex):
        a = str(account or "").strip().lower()
        if not _valid_account(a):
            raise AccountError(400, "账号格式不合法")
        rec = self.db.get("accounts/" + a + ".json")
        if not rec:
            raise AccountError(404, "账号不存在")
        if rec.get("hash") != str(hash_hex or ""):
            raise AccountError(401, "密码错误")
        return a

    def get(self):
        """全员共享库（免登录可读，与 board list 同口径）。只回 auto/doubt 级。"""
        data = _load(self.db)
        out = []
        for x in data["items"]:
            lv = _level(x.get("marks", 0), x.get("reports", 0))
            if lv in ("auto", "doubt"):
                out.append({"n": x.get("n"), "sz": x.get("sz"), "plat": x.get("plat"),
                            "marks": x.get("marks", 0), "reports": x.get("reports", 0),
                            "level": lv})
        return {"items": out, "total": len(out)}

    def put(self, account, hash_hex, fps):
        """上传指纹（登录自证）：同键 marks+1，新键 marks=1；单次上限 MAX_BATCH。"""
        self._auth(account, hash_hex)
        if isinstance(fps, str):
            fps = json.loads(fps)
        if not isinstance(fps, list) or not fps:
            raise AccountError(400, "fps 必须是非空数组")
        data = _prune(_load(self.db))
        n_put = 0
        for fp in fps[:MAX_BATCH]:
            if not isinstance(fp, dict):
                continue
            n = str(fp.get("n") or "").strip().lower()
            if not n:
                continue
            sz, plat = fp.get("sz"), str(fp.get("plat") or "").strip().lower()
            hit = _find(data, n, sz, plat)
            if hit:
                hit["marks"] = int(hit.get("marks", 0)) + 1
            else:
                data["items"].append({"n": n, "sz": sz, "plat": plat, "marks": 1,
                                      "reports": 0, "ts": int(time.time() * 1000)})
            n_put += 1
        if n_put:
            _save(self.db, data)
        return {"ok": True, "put": n_put, "total": len(data["items"])}

    def report(self, account, hash_hex, n, sz, plat):
        """误报纠错（登录自证）：reports+1，trust 下降，跌破 0.3 由 _prune 除名。"""
        self._auth(account, hash_hex)
        data = _prune(_load(self.db))
        hit = _find(data, n, sz, plat)
        if not hit:
            raise AccountError(404, "社区库无此条目")
        hit["reports"] = int(hit.get("reports", 0)) + 1
        _save(self.db, data)
        return {"ok": True, "marks": hit["marks"], "reports": hit["reports"],
                "trust": round(_trust(hit["marks"], hit["reports"]), 2)}
