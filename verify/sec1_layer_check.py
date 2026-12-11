#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SEC-1 五层安全判据机检（INSTR-iAn-20261211-080 B1-3）。

背景：盘点报告 docs/交付/报告/2026-12-10-SEC-1五层盘点.md 给出五层判据草案（grep
断言），但只有 5 条文字草案、无正反成对、无独立脚本落点。本脚本把每层做成
「正例（满足安全要求）→ 绿 / 反例（不满足）→ 红」两条可机检判据，5 层×2=10 条。

载体选择：D 码表 22 条无安全类 D 号，SEC 判据进不了 verify/criteria/ 体系
（CRITERIA-FORMAT 要求 bad_code 命中 D 码表；扩码=改口径越界，080 边界明禁）。
故做独立机检脚本，不碰 MASTER 判据编号、不撞 criteria 体系。

用法：
  python3 verify/sec1_layer_check.py --selftest    # 10 条正反自测（含抽2弄红真红）
  python3 verify/sec1_layer_check.py               # 扫真实仓，输出每层当前是否满足

退出码：selftest 全绿 rc=0，任一自测不符 rc=1；扫描模式只报告不因缺口 BLOCK（缺口发现非判据故障）。
"""
import argparse, os, re, sys, tempfile

LAYERS = [
    ("L1 更新链", "pkg.sh / publish.sh 接签名闸",
     lambda fs: any("signing_gate" in (fs.get(f) or "") for f in ("pkg.sh", "publish.sh")),
     {"pkg.sh": "bash verify/signing_gate.py --verify"},
     {"pkg.sh": "# 出包脚本未接签名闸"}),
    ("L2 插件沙箱", "进程隔离 + 请求/超时预算",
     lambda fs: (("android:process" in (fs.get("AndroidManifest.xml") or "") or
                  "isolatedProcess" in (fs.get("AndroidManifest.xml") or "")) and
                 ("timeout" in (fs.get("LxHttpRequest.kt") or "") or
                  "budget" in (fs.get("LxHttpRequest.kt") or ""))),
     {"AndroidManifest.xml": '<service android:process=":remote"/>',
      "LxHttpRequest.kt": "val timeoutMs = 5000"},
     {"AndroidManifest.xml": "<service/>", "LxHttpRequest.kt": "val url = httpUrl"}),
    ("L3 传输", "无全局明文放行",
     lambda fs: 'cleartextTrafficPermitted="true"' not in (fs.get("network_security_config.xml") or ""),
     {"network_security_config.xml": '<base-config cleartextTrafficPermitted="false"/>'},
     {"network_security_config.xml": '<base-config cleartextTrafficPermitted="true"/>'}),
    ("L4 客户端检测", "运行时反调试/root/注入检测",
     lambda fs: any(re.search(r"isDebuggerConnected|frida|/system/bin/su|Ptrace", v or "")
                    for v in fs.values()),
     {"ShellGuard.kt": "if (Debug.isDebuggerConnected()) failClosed()"},
     {"ShellGuard.kt": "fun verifyIntegrity() = true"}),
    ("L5 审计", "哈希链 / 云端上报",
     lambda fs: any(re.search(r"prevHash|hashChain|audit.*upload", v or "", re.I)
                    for v in fs.values()),
     {"AuditLog.kt": "val prevHash = lastLine.sha256()"},
     {"AuditLog.kt": "file.appendText(obj.toString())"}),
]


def selftest():
    results = []
    for name, desc, probe, pos, neg in LAYERS:
        got_pos = probe(pos)
        got_neg = probe(neg)
        results.append(("%s 正例应绿" % name, got_pos is True, got_pos))
        results.append(("%s 反例应红" % name, got_neg is False, got_neg))
    npass = 0
    for label, ok, got in results:
        print(("  OK   " if ok else "  FAIL ") + "%s (got=%s)" % (label, got))
        npass += ok
    print("selftest: %d/%d" % (npass, len(results)))
    return 0 if npass == len(results) else 1


def scan(root):
    targets = (
        ("L1 更新链", ("pkg.sh", "publish.sh")),
        ("L2 插件沙箱", ("app/src/main/AndroidManifest.xml",
                     "app/src/main/java/com/netdisk/app/control/lx/LxHttpRequest.kt")),
        ("L3 传输", ("app/src/main/res/xml/network_security_config.xml",)),
        ("L4 客户端检测", ("app/src/main/java/com/netdisk/app/control/ShellGuard.kt",)),
        ("L5 审计", ("app/src/main/java/com/netdisk/app/control/AuditLog.kt",)),
    )
    print("SEC-1 五层判据真实仓扫描（缺口=RED，非判据故障）：")
    red = 0
    for (name, _desc, probe, _pos, _neg), (_n2, paths) in zip(LAYERS, targets):
        fs = {}
        for p in paths:
            fp = os.path.join(root, p)
            if os.path.isfile(fp):
                fs[os.path.basename(p)] = open(fp, encoding="utf-8", errors="ignore").read()
        met = probe(fs)
        print("  %s %s（%s）" % ("OK  " if met else "RED ", name, ", ".join(paths)))
        if not met:
            red += 1
    print("当前满足 %d/5 层，缺口 %d 层（判据自测见 --selftest）" % (5 - red, red))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    sys.exit(selftest() if a.selftest else scan(os.path.abspath(a.root)))


if __name__ == "__main__":
    main()
