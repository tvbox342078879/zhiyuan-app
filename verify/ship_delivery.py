#!/usr/bin/env python3
"""出包完成态判定（三态诚实，取代肉眼读日志）。

用法:
  python3 verify/ship_delivery.py <result.json> [--json]
  python3 verify/ship_delivery.py --selftest

凭据由 ship.sh 结束点（trap EXIT）写出，含 status/rc/ver/code/md5/size/apk。
本脚本读凭据后**实核 APK 与版本三处联动**，只有凭据与实物全一致才判 COMPLETE。

三态（B-02：没查到 != 没有，不折叠）:
  COMPLETE  退出码 0  凭据 rc=0 + APK 存在 + md5/size 实算一致 + RELEASES/版本联动一致 → 可交付
  FAILED    退出码 1  凭据 rc!=0 或 status=FAILED → 明确失败
  UNKNOWN   退出码 2  无凭据 / APK 缺失 / 凭据与实物对不上 → 无法判定，禁止交付

设计: 交付动作只在 COMPLETE 时发生；UNKNOWN 一律 fail-closed，不替后台宣布结果。
"""
import sys, os, json, hashlib, argparse, tempfile


def _md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _read_ver(root):
    d = {}
    p = os.path.join(root, 'version.properties')
    try:
        for line in open(p, encoding='utf-8'):
            line = line.strip()
            if line.startswith('versionName=') or line.startswith('versionCode='):
                k, v = line.split('=', 1)
                d[k] = v.strip()
    except Exception:
        pass
    return d


def _release_md5(root, ver, code):
    p = os.path.join(root, 'RELEASES.md')
    try:
        for line in open(p, encoding='utf-8'):
            if not line.lstrip().startswith('|'):
                continue
            cols = [c.strip() for c in line.strip().strip('|').split('|')]
            if len(cols) >= 6 and cols[0] == ver and cols[1] == str(code):
                return cols[-2]  # 从右数第2列 = md5（末列真机确认）
    except Exception:
        pass
    return None


def judge(result_path, root='.'):
    """返回 (state, detail_dict)。state ∈ COMPLETE/FAILED/UNKNOWN。"""
    reasons = []
    if not result_path or not os.path.isfile(result_path):
        return 'UNKNOWN', {'why': '无完成凭据（任务可能仍在跑或未写出）', 'reasons': reasons}

    try:
        d = json.load(open(result_path, encoding='utf-8'))
        if not isinstance(d, dict):
            raise ValueError('凭据非对象')
    except Exception as e:
        return 'UNKNOWN', {'why': '凭据解析失败: %s' % e, 'reasons': reasons}

    rc = d.get('rc')
    state = d.get('state') or d.get('status')
    if str(rc) != '0' or state == 'FAILED':
        return 'FAILED', {'why': '退出码 rc=%s / status=%s' % (rc, state),
                          'rc': rc, 'ver': d.get('ver'), 'reasons': reasons}

    ver, code = str(d.get('ver', '')), d.get('code')
    apk, md5, size = d.get('apk', ''), str(d.get('md5', '')), d.get('size')

    # 凭据 rc=0 也要实核实物，防止"凭据存在但包被改动/丢失"误交付
    if not apk or not os.path.isfile(apk):
        return 'UNKNOWN', {'why': '凭据称成功但 APK 不存在: %s' % apk, 'reasons': reasons}

    real_md5 = _md5(apk)
    if real_md5 != md5:
        return 'UNKNOWN', {'why': 'APK md5 与凭据不符（包被改动）',
                           'credential_md5': md5, 'real_md5': real_md5, 'reasons': reasons}
    real_size = os.path.getsize(apk)
    if str(real_size) != str(size):
        return 'UNKNOWN', {'why': 'APK size 与凭据不符',
                           'credential_size': size, 'real_size': real_size, 'reasons': reasons}

    vp = _read_ver(root)
    if vp.get('versionName') != ver or str(vp.get('versionCode')) != str(code):
        return 'UNKNOWN', {'why': 'version.properties 与凭据版本联动不一致',
                           'version_properties': vp, 'credential': {'ver': ver, 'code': code},
                           'reasons': reasons}

    rel_md5 = _release_md5(root, ver, code)
    if rel_md5 != md5:
        return 'UNKNOWN', {'why': 'RELEASES.md 版本行 md5 与凭据不符',
                           'release_md5': rel_md5, 'credential_md5': md5, 'reasons': reasons}

    return 'COMPLETE', {'ver': ver, 'code': code, 'md5': md5, 'size': real_size,
                        'apk': apk, 'reasons': reasons}


def _selftest():
    """正反变异：COMPLETE/FAILED/UNKNOWN 三态均能复现，验证闸不是摆设。"""
    import shutil
    root = tempfile.mkdtemp(prefix='ship_delivery_st_')
    ver, code, content = '9.9.9', 999, b'fake-apk-content-for-selftest'
    apk = os.path.join(root, 'fake.apk')
    with open(apk, 'wb') as f:
        f.write(content)
    md5, size = _md5(apk), len(content)
    with open(os.path.join(root, 'version.properties'), 'w', encoding='utf-8') as f:
        f.write('versionName=%s\nversionCode=%s\n' % (ver, code))
    with open(os.path.join(root, 'RELEASES.md'), 'w', encoding='utf-8') as f:
        f.write('| 版本 | versionCode | 日期 | 做了啥 | APK | md5 | 真机确认 |\n')
        f.write('| %s | %s | 2026-01-01 | 测试 | fake.apk | %s | ⏳ |\n' % (ver, code, md5))

    def write_result(name, rc=0, m=md5, s=size, status='COMPLETE', p=apk):
        path = os.path.join(root, name)
        json.dump({'status': status, 'rc': rc, 'ver': ver, 'code': code,
                   'md5': m, 'size': s, 'apk': p}, open(path, 'w', encoding='utf-8'))
        return path

    cases = [
        ('真凭据+真APK', write_result('ok.json'), root, 'COMPLETE'),
        ('rc!=0', write_result('fail.json', rc=1, status='FAILED'), root, 'FAILED'),
        ('无凭据', os.path.join(root, 'none.json'), root, 'UNKNOWN'),
        ('md5 被改', write_result('badmd5.json', m='0' * 32), root, 'UNKNOWN'),
        ('APK 丢失', write_result('noapk.json', p=os.path.join(root, 'gone.apk')), root, 'UNKNOWN'),
    ]
    ok, total = 0, 0
    for name, rp, rt, expect in cases:
        state, detail = judge(rp, rt)
        flag = 'OK ' if state == expect else 'BAD'
        print('  [%s] %-14s expect=%s got=%s' % (flag, name, expect, state))
        ok += (state == expect); total += 1
    # --ver 自动匹配凭据：去点名命中 / 找不到（B-02 不折叠）
    find_ok = write_result('ship_result_v%s.json' % ver.replace('.', ''))
    hit, err = _find_credential(ver, root)
    print('  [%s] %-14s %s' % ('OK ' if hit == find_ok else 'BAD', '按版本名自动找', err or hit))
    ok += (hit == find_ok); total += 1
    miss, err = _find_credential('0.0.0', root)
    print('  [%s] %-14s %s' % ('OK ' if miss is None else 'BAD', '找不到凭据', err))
    ok += (miss is None); total += 1
    shutil.rmtree(root, ignore_errors=True)
    print('ship_delivery selftest: %d/%d' % (ok, total))
    return 0 if ok == total else 1


def _find_credential(ver, logdir):
    """按版本名自动匹配凭据（去点名优先、带点名兜底），根治手拼文件名找错。
    返回 (path, err)：命中唯一一个→path；找不到/多个→(None, 原因)。"""
    if not ver:
        return None, '缺版本名'
    cands = [
        os.path.join(logdir, 'ship_result_v%s.json' % ver.replace('.', '')),
        os.path.join(logdir, 'ship_result_v%s.json' % ver),
    ]
    found = [p for p in cands if os.path.isfile(p)]
    if len(found) == 1:
        return found[0], None
    if len(found) > 1:
        return None, '匹配到多个凭据: %s' % found
    return None, 'LOGDIR=%s 下未找到 v%s 凭据（试过去点名/带点名）' % (logdir, ver)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('result', nargs='?')
    ap.add_argument('--ver', help='给版本名自动在 LOGDIR 下匹配凭据，免手拼文件名')
    ap.add_argument('--logdir', default=os.environ.get('LOGDIR', '/tmp'))
    ap.add_argument('--root', default='.')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args()
    if args.selftest:
        sys.exit(_selftest())

    result = args.result
    if args.ver:
        result, err = _find_credential(args.ver, args.logdir)
        if err:
            print('[ship-delivery] UNKNOWN | %s' % err)
            print('无法判定：禁止交付。')
            sys.exit(2)
    if not result:
        ap.error('缺 result.json 或 --ver；或用 --selftest')

    state, detail = judge(result, args.root)
    if args.json:
        print(json.dumps({'state': state, **detail}, ensure_ascii=False))
    elif state == 'COMPLETE':
        print('[ship-delivery] COMPLETE | ver=%s code=%s | md5=%s | size=%s | apk=%s'
              % (detail['ver'], detail['code'], detail['md5'], detail['size'], detail['apk']))
        print('可交付：凭据与 APK 实物、版本三处联动全一致。')
    elif state == 'FAILED':
        print('[ship-delivery] FAILED | %s' % detail['why'])
    else:
        print('[ship-delivery] UNKNOWN | %s' % detail['why'])
        print('无法判定：禁止交付，等后台完成通知后重跑；不得当作已完成。')
    sys.exit({'COMPLETE': 0, 'FAILED': 1, 'UNKNOWN': 2}[state])


if __name__ == '__main__':
    main()
