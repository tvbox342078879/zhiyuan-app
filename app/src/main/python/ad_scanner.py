"""去引流扫描判据（端侧本地，v0.7.77 判据升级）。

真源：KEYWORDS 内联唯一真源（与 assets/rules/ad_keywords.json 八词一致，机检锁死），
不再出现「代码七词 / json 八词」双真源漂移。

判据升级：
- 强词单次命中即 hit；弱词（vx/xmly）需 2 次以上或与其他词共现，降误报（内部"先特殊后一般"）。
- 命中带计数与证据，scan_detail 输出可核对的命中数与词表来源。
- D-08 诚实：docx/图片/视频无真实扫描器 → 恒"无法判定"，不伪造 hit/干净。
返回 hit|干净|无法判定
"""
import re

# 唯一真源（八词，与 assets/rules/ad_keywords.json 一致；verify 机检校验两者同步）
KEYWORDS = ["微信", "vx", "加我", "扫码", "二维码", "公众号", "xmly", "私聊"]
# 弱词：短、易误报，需 2 次以上或与其他词共现才算命中
_WEAK = {"vx", "xmly"}
# 强词：单次命中即算
_STRONG = [k for k in KEYWORDS if k not in _WEAK]


def _hits(text):
    """返回 [(词, 次数)]，只记真命中的词。"""
    t = text or ""
    found = []
    for kw in KEYWORDS:
        n = t.count(kw)
        if n > 0:
            found.append((kw, n))
    return found


def _verdict(found):
    """按强弱词判据给结论：强词单次 hit；弱词需 ≥2 次或与其他词共现。"""
    strong = [(k, n) for k, n in found if k in _STRONG]
    weak = [(k, n) for k, n in found if k in _WEAK]
    if strong:
        return strong + weak
    # 只有弱词：单个弱词一次不算；累计≥2 或出现≥2 个不同弱词才算
    if sum(n for _, n in weak) >= 2 or len(weak) >= 2:
        return weak
    return []


def scan_text(text):
    found = _verdict(_hits(text))
    if not found:
        return "干净"
    return "hit|" + "|".join(k for k, _ in found)


def scan_detail(text):
    """完整处理结果：命中数 + 词表来源 + 结论，可核对。真源=KEYWORDS，不另立。"""
    raw = _hits(text or "")
    verdict = _verdict(raw)
    preview = (text or "")[:120] + ("…" if len(text or "") > 120 else "")
    lines = [
        "扫描对象：" + preview,
        "词表真源：ad_scanner.KEYWORDS（8 词，与 ad_keywords.json 机检同步）",
        "原始命中：" + ("、".join("%s×%d" % (k, n) for k, n in raw) if raw else "无"),
        "判据结论命中：" + ("、".join("%s×%d" % (k, n) for k, n in verdict) if verdict else "无"),
        "弱词规则：" + "/".join(sorted(_WEAK)) + " 需≥2次或共现",
        "结论：" + (("hit|" + "|".join(k for k, _ in verdict)) if verdict else "干净"),
        "说明：强词单次命中即 hit；docx/图片/视频无真实扫描器，恒无法判定（不伪造）",
    ]
    return "\n".join(lines)


def scan_docx(path):
    # D-08：无真实 ad-audit 内核，不伪造，保持无法判定
    return "无法判定|docx 扫描器待接 ad-audit 内核"


def scan_image(path):
    # D-08：无真实 OCR/二维码内核，不伪造
    return "无法判定|图片 OCR/二维码解码待接"


def selftest():
    """四类样本：强词 hit / 弱词单次不报 / 弱词多次 hit / docx 不伪造。"""
    cases = [
        ("微信扫码加我", "hit"),
        ("vx", "干净"),
        ("vx 加 vx", "hit"),
        ("本文介绍xmly有声书", "干净"),
        ("这是正常文章无引流", "干净"),
    ]
    out = []
    for text, expect in cases:
        got = scan_text(text)
        ok = got.startswith(expect)
        out.append((text[:12], ok, expect, got))
    d = scan_docx("x.docx")
    out.append(("docx", d.startswith("无法判定"), "无法判定", d[:20]))
    return out


if __name__ == "__main__":
    rs = selftest()
    for name, ok, expect, got in rs:
        print(("PASS" if ok else "FAIL"), repr(name), "expect=" + expect, "got=" + got)
    print("SELFTEST %d/%d" % (sum(1 for r in rs if r[1]), len(rs)))
