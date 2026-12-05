"""分享链接解析：复用 share-parser 的 PLATFORM_RULES 表驱动思路。
返回 shareId|提取码|显示名

P0.72 新增 clean()：内容净化（粘贴即整理）。
去话术/干扰串不做逐行删除，只按白名单抽 link/name/code/platform 三类有效字段，
其余一律丢弃；返回 link|name|code|platform。此函数是资源提交净化的唯一真源。
"""
import re
import unicodedata

PLATFORM_RULES = {
    "quark": r"pan\.quark\.cn/s/([A-Za-z0-9]+)",
    "uc": r"drive\.uc\.cn/s/([A-Za-z0-9]+)",
    "baidu": r"pan\.baidu\.com/s/([A-Za-z0-9_-]+)",
    "xunlei": r"pan\.xunlei\.com/s/([A-Za-z0-9]+)",
    # P0.36 新增 7 家分享识别（全量取证端点）：正则只做识别，
    # 真正的取链走 pan_shim DL_SPECS 对应 resolver；无登录通道的平台只能游客直取。
    "123": r"(?:www\.123pan\.com|www\.123865\.com)/s/([A-Za-z0-9]+)",
    "115": r"115\.com/s/([A-Za-z0-9]+)",
    "139": r"yun\.139\.com/(?:s|share)/([A-Za-z0-9]+)",
    "guangya": r"guangyapan\.com/s/([A-Za-z0-9]+)",
    "lanzou": r"(?:pan\.lanzoui\.com|www\.lanzoux\.com|lanzoui\.com)/([A-Za-z0-9]+)",
    "ilanzou": r"(?:www\.)?ilanzou\.com/s/([A-Za-z0-9]+)",
    # P0.39 阿里：公开实现 取证正则（www.aliyundrive.com|www.alipan.com)/s/<shareId>[/folder/<id>]。
    "ali": r"(?:www\.aliyundrive\.com|www\.alipan\.com)/s/([A-Za-z0-9]+)",
}


def parse(url):
    for platform, pattern in PLATFORM_RULES.items():
        m = re.search(pattern, url)
        if m:
            code = ""
            cm = re.search(r"[?&]pwd=([A-Za-z0-9]{4})", url)
            if cm:
                code = cm.group(1)
            return f"{m.group(1)}|{code}|{platform}"
    return "ERR|无法识别的分享链接"


def clean(text):
    """内容净化：从整段分享文案白名单抽取 link|name|code|platform。

    规则（不逐行删噪音，只取有效字段）：
      1 归一化：NFKC 全角转半角 + 去零宽/不可见字符；
      2 抽链接：第一个 http(s)://，遇空白/中文/引号截断——话术与干扰串自然丢弃；
      3 平台：按 PLATFORM_RULES 认（唯一真源，不另立表）；
      4 提取码：URL ?pwd= 优先，其次口令 /~xxx~:/，再其次「提取码/口令/密码: xxxx」；
      5 资源名：「」优先，退化【】，取不到留空由上层兜底。
    返回 link|name|code|platform；无链接返回 ERR|原因|||。
    """
    s = unicodedata.normalize("NFKC", text or "")
    s = re.sub(r"[\u200b-\u200f\ufeff\u2060]", "", s)

    m = re.search(r"https?://[^\s\u4e00-\u9fff\"'<>）)，。；]+", s)
    link = m.group(0).rstrip(".,;)）") if m else ""
    if not link:
        return "ERR|未识别到链接|||"

    plat = ""
    for platform, pattern in PLATFORM_RULES.items():
        if re.search(pattern, link):
            plat = platform
            break

    code = ""
    cm = re.search(r"[?&]pwd=([A-Za-z0-9]+)", link)
    if cm:
        code = cm.group(1)
    if not code:
        cm = re.search(r"/~([A-Za-z0-9]+)~:/", s)
        if cm:
            code = cm.group(1)
    if not code:
        cm = re.search(r"(?:提取码|口令|密码)[:：]?\s*([A-Za-z0-9]{4,12})", s)
        if cm:
            code = cm.group(1)

    name = ""
    nm = re.search(r"「([^」]{1,80})」", s)
    if nm:
        name = nm.group(1).strip()
    if not name:
        nm = re.search(r"【([^】]{1,80})】", s)
        if nm:
            name = nm.group(1).strip()

    return f"{link}|{name}|{code}|{plat}"
