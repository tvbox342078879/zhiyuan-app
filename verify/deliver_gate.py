#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""交付闸（v0.7.85 交付前置机制）：判定「本轮是否必须立刻交付 APK」。

解决的根因（本会话实证）：APK 已产出却把 present_files 压到回合末尾的「下一步」，
被推迟到不会自己启动的下一轮，用户被迫反复催「到哪了 / 为何交付放最后」。

机制：交付闸 = ship_delivery 三态判定（复用现成正门，不重造）+ 交付状态.json 可交付信号，
两者一致且 COMPLETE → 输出 DELIVER_NOW，要求「同一轮立刻交付，禁止压后」。

用法:
  python3 verify/deliver_gate.py --ver 0.7.84 [--logdir DIR] [--root DIR]
  python3 verify/deliver_gate.py --selftest

三态/退出码（与 ship_delivery 对齐，fail-closed）:
  0 DELIVER_NOW  凭据 COMPLETE + 交付状态可交付 + APK/版本三处一致 → 当轮必须交付
  1 FAILED       凭据 FAILED → 不交付，明确失败
  2 UNKNOWN      无凭据 / 交付状态矛盾 / 实物对不上 → 禁止交付，不替后台宣布结果
"""
import sys, os, json, argparse, tempfile, subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ship_delivery  # 复用现成三态判定正门

# R-13：三支闸脚本名显式落在 deliver_gate.py 源码里（此前只读 gate-plan.json 的 cmd
# 字符串，本文件 grep 不到 preflight_ledger/handoff_ledger/rollback_gate，被判"零调用"）。
# 脚本名从这里取，JSON 只提供参数；任一闸缺映射即 BLOCK。
GATE_SCRIPTS = {
    "preflight": "verify/preflight_ledger.py",
    "handoff": "verify/handoff_ledger.py",
    "rollback": "verify/rollback_gate.py",
}


def run_ticket_gate(plan_path: str, handoff_report: str = None) -> int:
    """R-9 收工闸：三支行为闸只接这一处入口（preflight/handoff/rollback）。
    按 gate-plan.json 逐支调用，任一非 0 → BLOCK rc=1；全绿 rc=0。fail-closed。"""
    if not os.path.isfile(plan_path):
        print('[deliver-gate] BLOCK 缺闸单 %s｜需要条件：docs/交付/gate-plan.json' % plan_path)
        return 1
    try:
        plan = json.load(open(plan_path, encoding='utf-8'))
    except Exception as e:
        print('[deliver-gate] BLOCK 闸单解析失败 %s' % e)
        return 1
    gates = plan.get('gates') or []
    if not gates:
        print('[deliver-gate] BLOCK 闸单无 gates｜需要条件：至少一支闸')
        return 1
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(plan_path))))
    failed = []
    # R-9 反门：闸单闸名集合必须与源码登记的三支一致，删一支即 BLOCK。
    # 早期实现只遍历 gates，删掉 rollback 后剩两支全绿 = 假绿（违反 fail-closed）。
    gate_names = {g.get("name") for g in gates}
    missing_gates = set(GATE_SCRIPTS) - gate_names
    if missing_gates:
        failed.append("闸单缺支 %s（须与 GATE_SCRIPTS 三支齐：%s）" % (
            ", ".join(sorted(missing_gates)), ", ".join(sorted(GATE_SCRIPTS))))
    for g in gates:
        name = g.get('name', '?')
        script = GATE_SCRIPTS.get(name)
        if not script:
            failed.append('%s 未登记到 GATE_SCRIPTS（闸单出现未知闸，fail-closed）' % name)
            continue
        if not os.path.isfile(os.path.join(root, script)):
            failed.append('%s 脚本不存在：%s' % (name, script))
            continue
        # 脚本名来自本文件常量（源码显式调用三支闸），JSON 只给参数。
        cmd = ['python3', script] + list(g.get('args') or [])
        # 反判据：--handoff-report 覆盖 handoff 闸的交接单路径（喂缺段单必须 BLOCK）。
        if name == 'handoff' and handoff_report:
            cmd = ['python3', script, handoff_report]
        p = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
        tail = (p.stdout or p.stderr).strip().splitlines()
        last = tail[-1] if tail else '(no output)'
        print('[deliver-gate:%s] rc=%d %s' % (name, p.returncode, last))
        if p.returncode != 0:
            failed.append('%s rc=%d' % (name, p.returncode))
            # 透传 BLOCK 行，反判据要求输出里出现 handoff_ledger 的 BLOCK
            for line in tail:
                if 'BLOCK' in line:
                    print(line)
    if failed:
        print('[deliver-gate] BLOCK 收工闸未过：%s' % '; '.join(failed))
        return 1
    print('[deliver-gate] PASS 三支闸全绿（%s）' % ', '.join(g.get('name', '?') for g in gates))
    return 0


def find_credential(ver, logdir):
    """两处命名：去点 ship_result_v0784.json / 带点 ship_result_v0.7.84.json。"""
    for name in ('ship_result_v%s.json' % ver.replace('.', ''),
                 'ship_result_v%s.json' % ver):
        p = os.path.join(logdir, name)
        if os.path.isfile(p):
            return p
    return None


def read_deliver_state(root):
    p = os.path.join(root, '交付状态.json')
    if not os.path.isfile(p):
        return None
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return None


def judge_deliver(ver, logdir, root):
    """返回 (code, line)。code 0/1/2，line 是人话结论。"""
    cred = find_credential(ver, logdir)
    if not cred:
        return 2, ('UNKNOWN | 无 v%s 机器凭据（任务可能仍在跑）→ 禁止交付，不替后台宣布结果' % ver)
    state, detail = ship_delivery.judge(cred, root)
    if state == 'FAILED':
        return 1, 'FAILED | 机器凭据 rc!=0 → 不交付：%s' % detail.get('why', '')
    if state == 'UNKNOWN':
        return 2, 'UNKNOWN | 凭据与实物不符 → 禁止交付：%s' % detail.get('why', '')

    # 凭据 COMPLETE：核对交付状态镜像信号（不是第二真源，缺/矛盾都 fail-closed）
    ds = read_deliver_state(root)
    if ds is None:
        return 2, 'UNKNOWN | 缺交付状态.json，无法确认可交付信号 → 禁止交付'
    if str(ds.get('ver')) != str(ver) or str(ds.get('code')) != str(detail.get('code')):
        return 2, 'UNKNOWN | 交付状态版本与凭据不一致 → 禁止交付'
    if ds.get('可交付') is not True:
        return 2, 'UNKNOWN | 交付状态可交付!=true → 禁止交付（trap 未收口或脚本失败）'
    if str(ds.get('ship_state')) != 'COMPLETE':
        return 2, 'UNKNOWN | 交付状态 ship_state=%s 非 COMPLETE → 禁止交付' % ds.get('ship_state')
    if str(ds.get('md5')) != str(detail.get('md5')):
        return 2, 'UNKNOWN | 交付状态 md5 与凭据不符 → 禁止交付'

    return 0, ('DELIVER_NOW | ver=%s code=%s | md5=%s | size=%s | apk=%s | '
               '同轮立刻 present_files，禁止压到下一轮' % (
                   detail['ver'], detail['code'], detail['md5'], detail['size'], detail['apk']))


def _selftest():
    import shutil
    root = tempfile.mkdtemp(prefix='deliver_gate_st_')
    logdir = os.path.join(root, 'logs')
    os.makedirs(logdir, exist_ok=True)
    ver, code = '9.9.9', 999
    apk = os.path.join(root, 'fake.apk')
    content = b'fake-apk-content'
    with open(apk, 'wb') as f:
        f.write(content)
    md5 = ship_delivery._md5(apk)
    with open(os.path.join(root, 'version.properties'), 'w', encoding='utf-8') as f:
        f.write('versionName=%s\nversionCode=%s\n' % (ver, code))
    with open(os.path.join(root, 'RELEASES.md'), 'w', encoding='utf-8') as f:
        f.write('| 版本 | versionCode | 日期 | 做了啥 | APK | md5 | 真机确认 |\n')
        f.write('| %s | %s | 2026-01-01 | 测试 | fake.apk | %s | ⏳ |\n' % (ver, code, md5))
    cred = os.path.join(logdir, 'ship_result_v999.json')
    ds_path = os.path.join(root, '交付状态.json')

    def write_cred(status='COMPLETE', rc=0, m=md5):
        json.dump({'status': status, 'rc': rc, 'ver': ver, 'code': code,
                   'md5': m, 'size': len(content), 'apk': apk},
                  open(cred, 'w', encoding='utf-8'))

    def write_ds(can=True, state='COMPLETE', m=md5):
        json.dump({'ver': ver, 'code': code, 'md5': m,
                   'ship_state': state, '可交付': can},
                  open(ds_path, 'w', encoding='utf-8'))

    results = []
    def case(name, got, want):
        results.append((name, got, want, got == want))

    # 真凭据 + 真状态 → DELIVER_NOW
    write_cred(); write_ds()
    case('真凭据DELIVER_NOW', judge_deliver(ver, logdir, root)[0], 0)
    # 篡改凭据 md5 → UNKNOWN
    write_cred(m='0' * 32); write_ds()
    case('篡改md5→UNKNOWN', judge_deliver(ver, logdir, root)[0], 2)
    # 缺凭据 → UNKNOWN
    os.remove(cred)
    case('缺凭据→UNKNOWN', judge_deliver(ver, logdir, root)[0], 2)
    # 凭据FAILED → FAILED
    write_cred(status='FAILED', rc=1); write_ds()
    case('凭据FAILED→FAILED', judge_deliver(ver, logdir, root)[0], 1)
    # 凭据COMPLETE但交付状态矛盾(可交付=false) → UNKNOWN
    write_cred(); write_ds(can=False)
    case('状态矛盾→UNKNOWN', judge_deliver(ver, logdir, root)[0], 2)
    # 缺交付状态.json → UNKNOWN
    os.remove(ds_path)
    case('缺状态文件→UNKNOWN', judge_deliver(ver, logdir, root)[0], 2)

    npass = 0
    for name, got, want, ok in results:
        print(('  ✓ ' if ok else '  ✗ ') + '%s (got=%s want=%s)' % (name, got, want))
        npass += ok
    shutil.rmtree(root, ignore_errors=True)
    print('selftest: %d/%d' % (npass, len(results)))
    sys.exit(0 if npass == len(results) else 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ver')
    ap.add_argument('--logdir', default=os.environ.get('LOGDIR', '/tmp'))
    ap.add_argument('--root', default='.')
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--ticket-gate', action='store_true', help='R-13 收工闸：源码显式调用三支行为闸')
    ap.add_argument('--plan', default='docs/交付/gate-plan.json')
    ap.add_argument('--handoff-report', default=None, help='反判据：覆盖 handoff 闸的交接单路径（缺段单须 BLOCK）')
    args = ap.parse_args()
    if args.selftest:
        _selftest()
        return
    if args.ticket_gate:
        sys.exit(run_ticket_gate(args.plan, args.handoff_report))
    if not args.ver:
        ap.error('缺 --ver（或用 --selftest）')
    code, line = judge_deliver(args.ver, args.logdir, args.root)
    print('[deliver-gate] ' + line)
    sys.exit(code)


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print('[deliver-gate] UNKNOWN | 闸异常 fail-closed: %s' % e)
        sys.exit(2)
