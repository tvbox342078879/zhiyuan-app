#!/usr/bin/env python3
"""P0.72 粘贴即整理：净化真源 share_parser.clean 的回归机检。
不依赖 Chaquopy/安卓，直接 import python 模块跑样本，断言 link/name/code/platform 抽取正确。
退出码 0=全绿，1=有用例失败。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if "--selftest" in sys.argv:
    sys.path.insert(0, str(ROOT / "verify"))
    from _selftest_lib import dual
    def _bad(d):
        p = d + "/app/src/main/python/share_parser.py"
        s = open(p, encoding="utf-8").read()
        # 让 clean 恒返回空，样本解析全错
        s = s.replace("def clean(", "def clean_orig(", 1)
        s += "\ndef clean(s):\n    return 'ERR|selftest'\n"
        open(p, "w", encoding="utf-8").write(s)
    sys.exit(dual(__file__, [
        ("app/src/main/python/share_parser.py", "app/src/main/python/share_parser.py"),
    ], _bad, expect_good=0))

sys.path.insert(0, str(ROOT / "app" / "src" / "main" / "python"))
import share_parser  # noqa: E402

CASES = [
    # 用户真机样本：微信绿气泡夸克原文案（话术+干扰串+口令+链接+「666」标题）
    (
        "我用夸克网盘给你分享了「666」，点击链接或复制整段内容，打开「夸克APP」即可获取\n"
        "砼二低枫及并词词目由娃汪\n"
        "/~76c13ccmkC~:/\n"
        "https://pan.quark.cn/s/959d8bede304",
        dict(link="https://pan.quark.cn/s/959d8bede304", name="666",
             code="76c13ccmkC", plat="quark"),
    ),
    # 分离型提取码（百度）
    (
        "链接：https://pan.baidu.com/s/1AbC_xYz 提取码: ab12",
        dict(link="https://pan.baidu.com/s/1AbC_xYz", name="", code="ab12", plat="baidu"),
    ),
    # URL 自带 pwd（阿里）
    (
        "https://www.alipan.com/s/abc123?pwd=9k2m 复制这段内容",
        dict(link="https://www.alipan.com/s/abc123?pwd=9k2m", name="", code="9k2m", plat="ali"),
    ),
    # 无链接：必须 fail-closed
    ("这里只有话术没有链接", dict(err=True)),
]


def check():
    failed = 0
    for i, (raw, exp) in enumerate(CASES, 1):
        got = share_parser.clean(raw).split("|")
        if exp.get("err"):
            ok = got[0] == "ERR"
            detail = f"期望 ERR，实得 {got[0]}"
        else:
            link, name, code, plat = (got + ["", "", "", ""])[:4]
            ok = (link == exp["link"] and name == exp["name"]
                  and code == exp["code"] and plat == exp["plat"])
            detail = f"期望 {exp} / 实得 link={link} name={name} code={code} plat={plat}"
        print(f"[{'PASS' if ok else 'FAIL'}] 样本{i}: {detail}")
        failed += 0 if ok else 1
    return failed


if __name__ == "__main__":
    n = check()
    print(f"\n结果：{len(CASES) - n}/{len(CASES)} 通过")
    sys.exit(1 if n else 0)
