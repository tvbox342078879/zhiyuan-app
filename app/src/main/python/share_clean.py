# -*- coding: utf-8 -*-
"""文件级净化判据（v0.7.95）——净化到转存闭环的判定层。

为什么单独成模块：转存链路（pan.py）与预览链路（pan_shim）必须用**同一份判据**，
否则「预览说会跳过 3 个」和「实际转了 9 个」必然对不上。单一真源在这里。

三档，边界写死，不假装能看文件内容：
  exclude 确定剔除：文件名/目录名命中引流词、伪装成导航页的后缀、0 字节
  doubt   存疑保留：正文不可见的文档/图片/压缩包（内容级扫描无内核，标黄不删）
  keep    确定保留：音视频等正常类型且名字干净

诚实边界：本模块只看**名字与大小**，看不到 docx 正文、图片二维码。
所以对外只能说「已按文件名清洗」，绝不能说「已清除文件内广告」。
"""
import re

# 引流/垃圾词：前 8 个与 ad_scanner.KEYWORDS 同源（机检锁死），后面是文件级补充特征。
# 为什么补充：分享包里常见的不是「加我微信」整句，而是「更多资源」「最新地址」「防失联」这类报名。
KEYWORDS = ["微信", "vx", "加我", "扫码", "二维码", "公众号", "xmly", "私聊",
            "更多资源", "最新地址", "防失联", "解压密码", "站长", "必看", "网址",
            "qq群", "电报", "telegram", "关注领取", "福利", "资源站"]

# 导航/快捷方式类后缀：这些几乎只用来把人引到站外，正常资料不会以它们为主体
JUNK_EXT = (".url", ".lnk", ".website", ".webloc")

# 正文不可见的类型 → 存疑（不删，只标黄）
OPAQUE_EXT = (".docx", ".doc", ".pdf", ".txt", ".rtf", ".wps",
              ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp",
              ".zip", ".rar", ".7z", ".tar", ".gz")

# 正常媒体类型 → 确定保留
MEDIA_EXT = (".mp4", ".mkv", ".avi", ".mov", ".flv", ".wmv", ".ts", ".m4v",
             ".mp3", ".flac", ".wav", ".aac", ".m4a",
             ".epub", ".mobi", ".azw3")


def _ext(name):
    n = (name or "").lower()
    i = n.rfind(".")
    return n[i:] if i > 0 else ""


def _hit_words(text):
    t = (text or "").lower()
    return [k for k in KEYWORDS if k in t]


def judge_name(name, size=0, parent=""):
    """判一个文件。返回 (verdict, reason)。

    parent：所在目录全路径（用于「目录名脏 → 其中文件标存疑」）。
    """
    low = (name or "").lower()
    ext = _ext(low)
    base = low.rsplit("/", 1)[-1]

    # ① 0 字节：不可能是有用文件
    try:
        if int(size or 0) == 0:
            return "exclude", "0 字节（空文件）"
    except (TypeError, ValueError):
        pass

    # ② 快捷方式/导航页：只用于引流
    if ext in JUNK_EXT:
        return "exclude", "导航/快捷方式文件（%s）" % ext

    # ③ 文件名命中引流词
    hw = _hit_words(base)
    if hw:
        return "exclude", "文件名含引流词：%s" % "、".join(hw[:3])

    # ④ 所在目录名命中引流词 → 文件本身可疑但不算脏，交人判断
    if parent:
        pw = _hit_words(parent)
        if pw:
            return "doubt", "所在目录名含引流词：%s" % "、".join(pw[:3])

    # ⑤ 正文不可见类型 → 存疑保留
    if ext in OPAQUE_EXT:
        return "doubt", "文档/图片/压缩包，正文不可见（未验内容）"

    # ⑥ 明确媒体
    if ext in MEDIA_EXT:
        return "keep", ""

    # ⑦ 其余：名字干净就当正常文件
    return "keep", ""


def judge_items(rows):
    """给清单批量打标。rows 每项需含 path/kind/size。

    目录本身不单独判（转存是文件粒度），但目录名会影响其下文件（见 judge_name 的 parent）。
    返回新列表，每项补 verdict/reason。
    """
    out = []
    for r in rows or []:
        if r.get("kind") == "dir":
            continue
        path = r.get("path") or r.get("name") or ""
        parent = path.rsplit("/", 1)[0] + "/" if "/" in path else ""
        v, why = judge_name(path, r.get("size") or 0, parent)
        item = dict(r)
        item["verdict"] = v
        item["reason"] = why
        out.append(item)
    return out


def clean_name(name):
    """按可枚举的模式洗文件名（去掉引流尾巴与方括号广告段）。

    只删明确模式，不猜：洗不掉的保持原样，绝不拼一个「看起来干净」的新名字。
    """
    n = name or ""
    base, ext = n, ""
    i = n.rfind(".")
    if i > 0:
        base, ext = n[:i], n[i:]

    # 去掉【…】/[…] 里含引流词的整段
    def _drop_bracket(m):
        seg = m.group(0)
        return "" if _hit_words(seg) else seg
    base = re.sub(r"【[^】]{0,40}】|\[[^\]]{0,40}\]", _drop_bracket, base)

    # 去掉「更多资源+v:xxx」「加微信xxx」「公众号xxx」这类尾巴
    tail = re.compile(r"[\s\-_—|·]*(?:更多资源|最新地址|防失联|加微信|加我|公众号|"
                      r"扫码|关注领取|资源站|网址)[^\s\-_—|·]{0,30}$", re.I)
    prev = None
    while prev != base:
        prev = base
        base = tail.sub("", base)

    base = re.sub(r"[\s\-_—|·]{2,}", " ", base).strip(" -_—|·")
    if not base:
        return n            # 洗完空了说明原本整名都是广告，保留原名让人自己看
    return base + ext


def summarize(items):
    """统计三档数量，供 UI 一行展示。"""
    ex = [i for i in items if i.get("verdict") == "exclude"]
    db = [i for i in items if i.get("verdict") == "doubt"]
    kp = [i for i in items if i.get("verdict") == "keep"]
    return {"total": len(items), "keep": len(kp), "doubt": len(db), "exclude": len(ex),
            "excludeNames": [i.get("path") for i in ex][:20]}


def selftest():
    cases = [
        ("第1课.mp4", 1024, "", "keep"),
        ("更多资源+微信xxx.txt", 10, "", "exclude"),
        ("必看说明.txt", 10, "", "exclude"),
        ("某资料.docx", 1024, "", "doubt"),
        ("扫码关注.jpg", 1024, "", "exclude"),
        ("资源.url", 10, "", "exclude"),
        ("空文件.txt", 0, "", "exclude"),
        ("正常.zip", 1024, "", "doubt"),
        ("讲义.pdf", 1024, "【更多资源】合集/", "doubt"),
        ("第2课.mp4", 2048, "", "keep"),
    ]
    ok = 0
    for name, size, parent, want in cases:
        got, why = judge_name(name, size, parent)
        good = got == want
        ok += 1 if good else 0
        print(("  ✅" if good else "  ❌"), name, "→", got, "|", why)
    print("clean_name:", clean_name("【更多资源+微信abc】第1课.mp4"))
    print("clean_name:", clean_name("第3课 加微信xxxx.mp4"))
    print("clean_name:", clean_name("第4课.mp4"))
    print("summarize:", summarize(judge_items([{"path": "a.mp4", "size": 10, "kind": "file"},
                                               {"path": "b.txt", "size": 0, "kind": "file"}])))
    print("%d/%d" % (ok, len(cases)))
    return ok == len(cases)


if __name__ == "__main__":
    import sys
    sys.exit(0 if selftest() else 1)
