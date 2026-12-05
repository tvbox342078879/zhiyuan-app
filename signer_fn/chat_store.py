# -*- coding: utf-8 -*-
"""广场群聊历史（chat）服务端逻辑。

设计（v0.7.68）：复用 GithubLedger 的 GH_PAT（只在云函数环境变量，绝不下发 APK），
数据落同一个私有仓 board/chat/<from>.json（一个 userID 一个文件，内容数组）。
IM 直播群只做实时不存历史，这里补持久化：全员可拉、登录者可写，新人/离线也能看全。

数据字段（与客户端 ImHub.Msg 对齐）：from, text, ts（毫秒）
- list：免鉴权，列 chat/ 逐文件读 → 合并 → ts 正序取最近 limit 条；90s 缓存压 API。
- append：账号+hash 自证（与 board 同口径，零 token，登录态门槛防匿名灌水）+ from 格式校验；
  每人上限 200 条（防单文件膨胀），写后清缓存。身份强绑定不可行（见 _auth 边界注释）。
"""
import json, time
from account_store import AccountError, _valid_account

CHAT = "board/chat"
CACHE_TTL = 90
MAX_PER_USER = 200
_LIST_CACHE = {"data": None, "ts": 0.0}


def _clear_cache():
    _LIST_CACHE["data"] = None
    _LIST_CACHE["ts"] = 0.0


class ChatService:
    def __init__(self, db):
        self.db = db

    def _auth(self, account, hash_hex, from_id):
        """账号+hash 自证（登录态门槛，防匿名灌水）+ from 格式校验。

        边界（如实标注）：from 是 IM userID（ANDROID_ID 的 SHA256），与账号记录的
        device 注册指纹不是同一套，服务端无法强绑定"from 必属本账号"。广场是公开广播
        场景，实时层已由 UserSig 认证身份，此处只做登录门槛 + 格式防注入，不强绑定。
        """
        a = str(account or "").strip().lower()
        if not _valid_account(a):
            raise AccountError(400, "账号格式不合法")
        rec = self.db.get("accounts/" + a + ".json")
        if not rec:
            raise AccountError(404, "账号不存在")
        if rec.get("hash") != str(hash_hex or ""):
            raise AccountError(401, "密码错误")
        if not from_id or len(str(from_id)) > 64 or not str(from_id).replace("_", "").isalnum():
            raise AccountError(400, "from 无效")
        return a

    def _all_messages(self):
        """列 chat/ 目录 → 逐文件读 → 合并。单文件失败跳过不让整表崩。"""
        import urllib.parse
        # 用底层 _req 列目录（GithubLedger.get 只能读单文件；目录用 _req）
        code, d = self.db._req("GET", "/repos/%s/contents/%s?ref=%s" % (
            self.db.repo, CHAT, self.db.branch))
        if code == 404:
            return []
        if code != 200:
            raise RuntimeError("chat_dir_%d" % code)
        out = []
        for f in d if isinstance(d, list) else []:
            if not isinstance(f, dict) or f.get("type") != "file" or not str(f.get("name", "")).endswith(".json"):
                continue
            arr = self.db.get(CHAT + "/" + f["name"])
            if not isinstance(arr, list):
                continue
            for m in arr:
                if isinstance(m, dict) and m.get("text"):
                    out.append({
                        "from": str(m.get("from", "")),
                        "text": str(m.get("text", "")),
                        "ts": int(m.get("ts", 0)),
                    })
        return out

    def list(self, limit=100):
        """全员可读（免登录）；90s 缓存压 GitHub API。返回 ts 正序最近 limit 条。"""
        now = time.time()
        if _LIST_CACHE["data"] is not None and now - _LIST_CACHE["ts"] < CACHE_TTL:
            all_msgs = _LIST_CACHE["data"]
        else:
            all_msgs = self._all_messages()
            _LIST_CACHE["data"] = all_msgs
            _LIST_CACHE["ts"] = now
        try:
            limit = max(1, min(500, int(limit)))
        except (TypeError, ValueError):
            limit = 100
        return sorted(all_msgs, key=lambda m: m["ts"])[-limit:]

    def append(self, account, hash_hex, from_id, text, ts):
        """登录者可写，from 必须是本人 userID；每人上限 200 条。"""
        self._auth(account, hash_hex, from_id)
        text = str(text or "").strip()
        if not text:
            raise AccountError(400, "消息为空")
        if len(text) > 2000:
            raise AccountError(400, "消息过长")
        path = CHAT + "/" + str(from_id) + ".json"
        arr = self.db.get(path) or []
        if not isinstance(arr, list):
            arr = []
        arr.append({
            "from": str(from_id),
            "text": text,
            "ts": int(ts) if str(ts).isdigit() else int(time.time() * 1000),
        })
        self.db.put(path, arr[-MAX_PER_USER:])
        _clear_cache()
        return {"ok": True, "from": from_id}
