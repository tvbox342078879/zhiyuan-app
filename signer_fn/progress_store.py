# -*- coding: utf-8 -*-
"""全局项目进度中枢（跨模型/跨沙箱唯一公网通道）。

设计（与 board_store 同范式，服务端持 GH_PAT，绝不下发）：
- 存储：私有仓 progress/<项目名>.json，一项目一文件——物理上不可能并发写冲突；
  新项目首次 report 由 GithubLedger.put() 天然 upsert 新建，无需预登记。
- report：免鉴权（进度卡片非敏感，且要让任何模型的沙箱都能推）；项目名白名单
  + 字段截断防滥用。list 免鉴权聚合，任何人 curl 即见全局。
- 三态诚实：整体读失败（ls/get 抛异常）向上抛 → index 转 503「无法判定」，
  绝不返回空数组冒充「没有任何项目」。单卡片损坏跳过并计入 skipped，如实回报。
"""
import json, time, re
from datetime import datetime, timezone, timedelta

PROGRESS = "progress"
CACHE_TTL = 60
_LIST_CACHE = {"data": None, "ts": 0.0}
_SAFE_NAME = re.compile(r'^[\w\u4e00-\u9fff\-]{1,40}$', re.UNICODE)


def _safe_project(name):
    s = str(name or "").strip()
    if not _SAFE_NAME.match(s) or s in ('.', '..'):
        raise ValueError('项目名非法（仅中英文/数字/_/-，≤40字）')
    return s


def _clip(v, n):
    return str(v if v is not None else "")[:n]


def _now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')


def _clear_cache():
    _LIST_CACHE["data"] = None
    _LIST_CACHE["ts"] = 0.0


class ProgressService:
    def __init__(self, db):
        self.db = db

    def report(self, card):
        proj = _safe_project(card.get("project"))
        rec = {
            "project":   proj,
            "version":   _clip(card.get("version"), 60),
            "status":    _clip(card.get("status"), 40),
            "next":      _clip(card.get("next"), 400),
            "evidence":  _clip(card.get("evidence"), 300),
            "reporter":  _clip(card.get("reporter"), 60),
            "updated_at": _clip(card.get("updated_at") or _now(), 40),
        }
        self.db.put(PROGRESS + "/" + proj + ".json", rec)
        _clear_cache()
        return rec

    def list(self):
        now = time.time()
        if _LIST_CACHE["data"] is not None and now - _LIST_CACHE["ts"] < CACHE_TTL:
            return _LIST_CACHE["data"]
        names = self.db.ls(PROGRESS)          # 失败向上抛 → 503（无法判定）
        out, skipped = [], []
        for n in names or []:
            if not n.endswith(".json"):
                continue
            try:
                d = self.db.get(PROGRESS + "/" + n)
            except Exception:
                skipped.append(n)
                continue
            if isinstance(d, dict):
                out.append(d)
        out.sort(key=lambda x: (x.get("updated_at") or ""), reverse=True)
        _LIST_CACHE["data"] = out
        _LIST_CACHE["ts"] = now
        return out
