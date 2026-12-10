#!/usr/bin/env python3
"""sync_update.py —— 发版清单回填闸（release/update.json 与 version.properties 必须同码）

病灶：`release/update.json` 长期停在 0.2.56/49，台账已到 0.2.63/55；端上判定只有
`hasNew = versionCode > VERSION_CODE`，清单不推进 = 后面每版修复都发不出去。
根因不是写错一版，是"出包 → 回填清单"这一段靠人记，忘一次就静默停一版。

用法：
    python3 release/sync_update.py --check            # 只比，不一致红（发版前必跑）
    python3 release/sync_update.py --write \
        --apk-url https://… --md5 … --size …            # 回填（三项必给，禁编造）

退出码：0 一致 / 1 不一致（LIST_DRIFT） / 2 参数不全（CALLER_ERROR） / 3 apkUrl 不可下
"""
import argparse, json, os, pathlib, re, sys, urllib.request

HERE = pathlib.Path(__file__).resolve().parent           # release/
ROOT = HERE.parent


def read_props():
    p = ROOT / 'version.properties'
    txt = p.read_text(encoding='utf-8')
    name = re.search(r'versionName\s*=\s*([^\s]+)', txt).group(1)
    code = int(re.search(r'versionCode\s*=\s*([0-9]+)', txt).group(1))
    return name, code


def read_json():
    p = HERE / 'update.json'
    return p, json.loads(p.read_text(encoding='utf-8'))


def head_ok(url):
    try:
        req = urllib.request.Request(url, method='HEAD')
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status == 200, r.headers.get('content-length', '?')
    except Exception as e:
        return False, str(e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--apk-url')
    ap.add_argument('--md5')
    ap.add_argument('--size', type=int)
    ap.add_argument('--notes')
    a = ap.parse_args()

    name, code = read_props()
    path, d = read_json()

    print('SYNC 本地: version.properties = %s / %s' % (name, code))
    print('SYNC 清单: update.json       = %s / %s' % (d.get('versionName'), d.get('versionCode')))

    if not a.write:
        if d.get('versionName') != name or int(d.get('versionCode', -1)) != code:
            print('SYNC FAIL LIST_DRIFT 清单与版本不一致（清单落后 = 老用户只被推到 %s/%s，后面每版都发不出去）'
                  % (d.get('versionName'), d.get('versionCode')))
            print('  修法：python3 release/sync_update.py --write --apk-url <真链> --md5 <md5> --size <bytes>')
            return 1
        print('SYNC PASS 清单与版本一致（%s/%s）' % (name, code))
        return 0

    if not (a.apk_url and a.md5 and a.size):
        print('SYNC FAIL CALLER_ERROR --write 必须同时给 --apk-url / --md5 / --size（禁编造下载地址）')
        return 2

    ok, clen = head_ok(a.apk_url)
    if not ok:
        print('SYNC FAIL APK_UNREACHABLE apkUrl 不可下（%s）：%s' % (a.apk_url, clen))
        return 3
    if clen != '?' and int(clen) != a.size:
        print('SYNC WARN SIZE_MISMATCH HEAD content-length=%s 与声明 --size=%s 不等' % (clen, a.size))

    d['versionName'] = name
    d['versionCode'] = code
    d['apkUrl'] = a.apk_url
    d['md5'] = a.md5
    d['size'] = a.size
    if a.notes:
        d['notes'] = a.notes
    path.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('SYNC WRITE 已回填 update.json → %s / %s' % (name, code))
    print('  下一步：把这份 JSON 同步到云端（?action=version 背后的那份），两处 code 必须相等，否则按 LIST_DRIFT 红')
    return 0


if __name__ == '__main__':
    sys.exit(main())
