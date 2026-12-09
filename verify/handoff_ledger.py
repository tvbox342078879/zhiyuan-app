#!/usr/bin/env python3
# R2 锚点：授权不推 → 四值必须落账，缺一项即 BLOCK。
# 用法: handoff_ledger.py <handoff文件> [--json]
# 输出: HANDOFF PASS/BLOCK + missing=[]
# rc:   0 PASS / 1 BLOCK(缺字段) / 3 UNKNOWN(文件读不到)
import re
import sys
import json
import pathlib

# 字段别名：英文键 或 中文键
FIELDS = {
    "remote_head": [r"remote_head", r"远端\s*HEAD", r"远端提交"],
    "local_head": [r"local_head", r"本地\s*HEAD", r"本地提交"],
    "behind": [r"behind", r"落后\s*commit\s*数", r"落后数"],
    "deadline": [r"deadline", r"到期点", r"到期时间"],
    "owner": [r"owner", r"责任人", r"接手人"],
}

REQUIRED = ["remote_head", "local_head", "behind", "deadline", "owner"]
HEX = re.compile(r"^[0-9a-fA-F]{7,40}$")


def find(text, keys):
    for k in keys:
        m = re.search(r"(?im)^\s*[-*]?\s*(?:%s)\s*[:：]\s*(.+?)\s*$" % k, text)
        if m:
            v = m.group(1).strip()
            if v and v not in ("-", "—", "无", "TODO", "待填"):
                return v
    return None


# B3 selftest 在 main 之前拦截
if "--selftest" in sys.argv:
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from _selftest_lib import dual
    GOOD = ("remote_head: abc1234567890\nlocal_head: abc1234567890\n"
            "behind: 0\ndeadline: 2026-12-31\nowner: iAn\n")
    def _pre(d): open(d+"/handoff.md","w",encoding="utf-8").write(GOOD)
    def _bad(d): open(d+"/handoff.md","w",encoding="utf-8").write(GOOD.replace("owner: iAn\n",""))
    sys.exit(dual(__file__, [], _bad, expect_good=0, pre_fn=_pre, args=["handoff.md"]))

def main():

    if len(sys.argv) < 2:
        print("UNKNOWN 未给 handoff 文件｜需要条件：path")
        return 3
    p = pathlib.Path(sys.argv[1])
    if not p.is_file():
        print("UNKNOWN 文件不存在：%s｜需要条件：可读路径" % p)
        return 3
    text = p.read_text(encoding="utf-8")

    got, missing, bad = {}, [], []
    for key in REQUIRED:
        v = find(text, FIELDS[key])
        if v is None:
            missing.append(key)
            continue
        got[key] = v
        if key in ("remote_head", "local_head") and not HEX.match(v):
            bad.append("%s 不是 commit sha: %s" % (key, v))
        if key == "behind" and not re.match(r"^\d+$", v):
            bad.append("behind 不是整数: %s" % v)

    out = {"missing": missing, "bad": bad, "values": got}
    print(json.dumps(out, ensure_ascii=False))
    if missing or bad:
        print("BLOCK 交接闸：缺 %d 项 / 格式错 %d 项 —— 只写“已授权不推”而无四值 = BLOCK"
              % (len(missing), len(bad)))
        return 1
    print("HANDOFF PASS 四值齐备（远端 %s / 本地 %s / 落后 %s / 到期 %s / 责任人 %s）"
          % (got["remote_head"][:12], got["local_head"][:12], got["behind"],
             got["deadline"], got["owner"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
