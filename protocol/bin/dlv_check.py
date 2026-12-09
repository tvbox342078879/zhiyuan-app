#!/usr/bin/env python3
# 交付单校验：front-matter 必填 / 六段齐全 / 结论词取值合法 / 禁词 / UNKNOWN 计数自洽。
# 用法: dlv_check.py <单文件>
# rc: 0 PASS / 1 BLOCK
import sys
import re
import json
import pathlib

REQUIRED = ["dlv_id", "project", "type", "phase", "commit", "parent",
            "rollback_ref", "verdict", "unknown", "author", "actor", "rules_version", "ts"]
VERDICTS = {"PASS", "PARTIAL", "BLOCK"}
CHANNEL_WORDS = ("推仓库", "推资料库", "上传仓库", "仓库")

TYPES = {"FT", "HANDOFF", "ONBOARD", "AUTHZ", "RV"}
AUTHZ_FIELDS = ["authz_quote", "authz_scope", "authz_until", "authz_by"]
LINE_VERDICTS = {"PASS", "BLOCK", "FAIL", "SKIP", "UNKNOWN"}
SECTIONS = ["【一 取证】", "【二 判据】", "【三 改动】", "【四 未做与UNKNOWN】", "【五 回滚】", "【六 待拍板】"]
BANNED = ["基本可用", "大体", "应该没问题", "差不多", "大概率", "已基本完成", "应该可以", "问题不大"]


def main():
    if len(sys.argv) < 2:
        print("BLOCK 未给文件")
        return 1
    p = pathlib.Path(sys.argv[1])
    if not p.is_file():
        print("BLOCK 文件不存在：%s" % p)
        return 1
    raw = p.read_text(encoding="utf-8")
    errs, warns = [], []
    # D-07b 通道词：把「推仓库」说成「网盘」= 混用两个不同物
    for ln in raw.splitlines():
        if "网盘" in ln and any(w in ln for w in CHANNEL_WORDS):
            errs.append("通道词混用（D-07b）：推仓库目标=WorkBuddy「资料库」i安/APK 夹，非网盘也非豆包资料库；行：%s" % ln.strip()[:40])
            break

    # front-matter
    m = re.match(r"(?s)^---\s*\n(.*?)\n---", raw)
    fm = {}
    if not m:
        errs.append("缺 front-matter（文件必须以 --- 开头，含 key: value 块）")
    else:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                fm[k.strip()] = v.strip()
    if fm.get("rules_version", "") >= "v1.3" and not fm.get("progress_ref"):
        errs.append("v1.3 起 front-matter 必填 progress_ref（指回 docs/交付/PROGRESS.json 的 commit:路径）")
    for k in REQUIRED:
        if not fm.get(k):
            errs.append("front-matter 缺字段 %s" % k)
    if fm.get("verdict") and fm["verdict"] not in VERDICTS:
        errs.append("verdict 取值非法：%s（只许 %s）" % (fm["verdict"], "/".join(sorted(VERDICTS))))
    if fm.get("type") and fm["type"] not in TYPES:
        errs.append("type 取值非法：%s（只许 %s）" % (fm["type"], "/".join(sorted(TYPES))))
    if fm.get("type") == "AUTHZ":
        if fm.get("parent", "") in ("none", "无", "-"):
            fm["parent"] = ""
        for k in AUTHZ_FIELDS:
            if not fm.get(k) or fm.get(k, "").startswith("<"):
                errs.append("AUTHZ 票缺 %s（四件齐才受理；模型不得互授，只有用户能授权）" % k)
    if not re.match(r"^DLV-[A-Za-z0-9]+-\d{8}-\d{3}$", fm.get("dlv_id", "")):
        errs.append("dlv_id 格式错：%s（应 DLV-<工程>-<YYYYMMDD>-<3位序号>）" % fm.get("dlv_id"))
    # ── D-17 身份认领校验：actor 必须在 actor_map 里，且与 project 一致 ──
    try:
        amap = json.loads((pathlib.Path(__file__).resolve().parent / "actor_map.json").read_text(encoding="utf-8"))
        roles = amap["roles"]
    except Exception as e:
        errs.append("actor_map.json 不可读，身份无法判定：%s" % e)
        roles = {}
    act, proj, rv = fm.get("actor", ""), fm.get("project", ""), fm.get("rules_version", "")
    if not act:
        if rv >= "v1.2":
            errs.append("v1.2 起 front-matter 必填 actor（身份未认领的单不受理）：补 actor: %s" % (proj or "<自己>"))
        else:
            warns.append("缺 actor（v1.1 旧单，可受理但不计身份已认领）")
    elif roles:
        if act not in roles:
            errs.append("actor 非法：%s（只许 %s）" % (act, "/".join(roles)))
        elif proj and act.lower() != proj.lower() and not (act == "audit" and fm.get("type") == "RV"):
            errs.append("身份与单不符：actor=%s 却在 project=%s 名下交单（越界）" % (act, proj))
    for k in ("commit", "parent"):
        if fm.get(k) and not re.match(r"^[0-9a-fA-F]{7,40}$", fm[k]):
            errs.append("%s 不是 commit sha：%s" % (k, fm[k]))

    body = raw[m.end():] if m else raw

    # 六段
    for s in SECTIONS:
        if s not in body:
            errs.append("缺段落 %s" % s)

    # 禁词
    for w in BANNED:
        if w in body:
            errs.append("出现禁词「%s」（结论词只许 PASS/BLOCK/FAIL/SKIP/UNKNOWN）" % w)

    # verdict 行取值
    for v in re.findall(r"(?m)^.*verdict:\s*([A-Za-z]+)", body):
        if v.upper() not in LINE_VERDICTS:
            errs.append("判据 verdict 取值非法：%s" % v)

    # 命令存在性
    if not re.search(r"(?m)^\s*\$ ", body):
        errs.append("全文无「$ 命令」行：判据必须给可执行命令")

    # UNKNOWN 计数自洽
    fm_unknown = fm.get("unknown")
    if fm_unknown and fm_unknown.isdigit():
        n = len(re.findall(r"verdict:\s*UNKNOWN", body))
        if int(fm_unknown) != n:
            errs.append("unknown 字段=%s 但正文 verdict: UNKNOWN 出现 %d 次" % (fm_unknown, n))

    if errs:
        print("BLOCK 交付单不合格（%d 项）：" % len(errs))
        for e in errs:
            print("  - " + e)
        return 1
    print("PASS 交付单合格 %s / %s / %s" % (fm["dlv_id"], fm["project"], fm["verdict"]))
    for w in warns:
        print("  warn " + w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
