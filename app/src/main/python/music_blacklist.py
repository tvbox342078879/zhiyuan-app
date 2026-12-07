# -*- coding: utf-8 -*-
"""
music_blacklist.py — i Music 入列前黑名单过滤（v0.2.52 / P0）
 ==========================================================================
 职责边界：纯函数，只读内存规则，不联网、不写任何文件、不碰 ~/.codebuddy。
   规则来源：内置默认规则（随包）+ 可选用户规则（由 pan_shim 门面以 JSON 字符串传入，
             KS 侧 SharedPreferences 存储；本模块不落盘）。
 落点：search_all 轮转合并后、输出 TSV 前插 filter(collected)，入列前过滤——
       被拦的曲压根不进搜索结果（不展示后报错，那体验差）。
 四类规则：
   trial    试听片段（freeTrialInfo/preview/试听版/片段/30s）
   paid     付费/会员/版权限制（需会员/会员专享/付费专属/VIP专享/版权限制）
   keyword  曲名/歌手关键词（广告/搬运/DJ串烧）
   platform 平台级黑名单（源长期失效/风控）——默认空，避免误杀，可用户配置
 三态诚实：只做「明显标记」粗筛，拿不准的放行（不误杀正常曲）；精确试听/付费
           判定仍在取链环 music_doctor.trial_from_meta，本模块是列表层第一道闸。
"""
import json as _json

# 内置默认规则：保守词表——用明确标记，不用裸词（裸 vip / 试听 会误伤正常曲名）
DEFAULT_RULES = {
    "trial": ["试听版", "试听片段", "免费试听", "30秒试听", "30s试听", "preview", "freetrial"],
    "paid": ["需会员", "会员专享", "付费专属", "vip专享", "版权限制", "仅会员"],
    "keyword": ["广告推广", "搬运工", "dj串烧", "串烧舞曲"],
    "platform": [],  # 默认不预拉黑任何平台，避免误杀；用户可按需配置
}


def _norm(s):
    return (s or "").strip().lower()


def default_rules():
    """返回内置默认规则的深拷贝（纯值，无副作用）。"""
    return {k: list(v) for k, v in DEFAULT_RULES.items()}


def merge_rules(user_json=""):
    """内置默认 + 用户规则（JSON 字符串）合并，返回规则 dict。
       用户 JSON 形如 {"trial":["词"],"paid":[],"keyword":[],"platform":[]}；
       坏 JSON / 未知类别一律忽略，回落内置（三态诚实，不因坏配置崩搜索）。"""
    rules = default_rules()
    if not user_json or not str(user_json).strip():
        return rules
    try:
        ext = _json.loads(user_json)
        if not isinstance(ext, dict):
            return rules
        for k in DEFAULT_RULES:
            v = ext.get(k)
            if isinstance(v, list):
                seen = set(_norm(x) for x in rules[k])
                for x in v:
                    if isinstance(x, str) and x.strip():
                        nx = _norm(x)
                        if nx and nx not in seen:
                            rules[k].append(x.strip())
                            seen.add(nx)
    except Exception:                                    # noqa: BLE001
        pass
    return rules


def _hit(item, rules):
    """命中返回 (类别, 词)，未命中返回 None。只查 name/artist/platform 可见字段。"""
    name = _norm(item.get("name"))
    artist = _norm(item.get("artist"))
    text = "%s %s" % (name, artist)
    for cat in ("trial", "paid", "keyword"):
        for w in rules.get(cat, []):
            nw = _norm(w)
            if nw and nw in text:
                return (cat, nw)
    plat = _norm(item.get("platform"))
    if plat:
        for w in rules.get("platform", []):
            if _norm(w) == plat:
                return ("platform", _norm(w))
    return None


def filter(items, rules=None):
    """入列前过滤。返回 (保留列表, 过滤数, 原因列表)。
       items 为 dict 列表（search_all 的 collected），契约不变；拿不准放行。"""
    rules = rules if rules is not None else default_rules()
    kept, reasons = [], []
    for it in items or []:
        h = _hit(it, rules)
        if h:
            reasons.append("%s|%s|%s" % (_norm(it.get("name"))[:24], h[0], h[1]))
        else:
            kept.append(it)
    return kept, len(reasons), reasons


def selftest():
    """离线自检：四类命中 + 正常曲放行 + 坏配置回落 + 用户规则合并。"""
    r = default_rules()
    items = [
        {"name": "晴天", "artist": "周杰伦", "platform": "qq"},                 # 放行
        {"name": "孤勇者（试听版）", "artist": "陈奕迅", "platform": "migu"},  # trial
        {"name": "XX", "artist": "YY", "platform": "kugou", "meta": "需会员"},  # meta 不在字段→放行（只粗筛可见字段）
        {"name": "某曲 会员专享", "artist": "", "platform": "netease"},        # paid
        {"name": "DJ串烧 精选", "artist": "广告推广", "platform": "kuwo"},     # keyword
    ]
    kept, n, reasons = filter(items, r)
    assert len(kept) == 2 and n == 3, (len(kept), n, reasons)  # 晴天 + meta 那条放行
    assert any("trial" in x for x in reasons)
    assert any("paid" in x for x in reasons)
    assert any("keyword" in x for x in reasons)
    # 平台黑名单
    r2 = default_rules(); r2["platform"] = ["qq"]
    kept2, n2, _ = filter([{"name": "晴天", "artist": "周杰伦", "platform": "qq"}], r2)
    assert len(kept2) == 0 and n2 == 1
    # 用户规则合并 + 坏 JSON 回落
    m = merge_rules('{"keyword":["翻唱"],"bogus":["x"]}')
    assert "翻唱" in m["keyword"] and "bogus" not in m
    assert merge_rules("{bad json") == default_rules()
    kept3, n3, _ = filter([{"name": "晴天（翻唱）", "artist": "", "platform": "qq"}], m)
    assert n3 == 1
    return "OK|music_blacklist 自检通过（四类+放行+坏配置回落）"


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "selftest"
    if cmd == "selftest":
        print(selftest())
    elif cmd == "rules":
        print(_json.dumps(default_rules(), ensure_ascii=False))
    else:
        print("ERR|未知命令: %s" % cmd)
