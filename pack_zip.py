#!/usr/bin/env python3
"""pack_zip.py — 资料库上传件打包（.apk 一律封成 zip，不传裸包）。

为什么封 zip：资料库历史同款拒收 .apk（iAn 2026-12-09 回报原文「资料库拒收 .apk（历史同款，改走 zip）」）。
              这类拒绝是通道属性，不是本版问题——所以机制上直接不传裸 apk，省掉每版碰一次壁。

零参数：版本名/码、APK 名全部自动推导（APK 名以 RELEASES.md 本版行为准，不信手填）。

zip 内含四件（全部可机检）：
  <apk>                原始包，字节不动
  SHA256SUMS.txt       apk 的 sha256（上传前算好，避免事后"传的和仓里是不是一个"）
  DELIVERY.json        ver/code/md5/sha256/size/commit/claim/时间 —— 回执核对用
  RELEASE-NOTE.md      RELEASES.md 本版行原文 + 换签提示（给收件人看，不用回仓查）

产物：<out>/iAn-v<ver>-c<code>.zip + <out>/lib_upload_payload.json（给 lib_upload_check.py 核回执）

用法:
  python3 pack_zip.py --repo .                     # 推导 + 打包 + 打印 md5/sha256
  python3 pack_zip.py --repo . --apk /workspace/交付/x.apk --out /workspace/交付
"""
import argparse, hashlib, json, os, subprocess, sys, zipfile, datetime

LIB_PARENT = '7VFU0secUZrWXqsCtjUgqc'
LIB_SPACE = 'dPQlQDHy2BUBWH2Zecy8Kd'


def sha256_of(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def md5_of(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def props(repo):
    d = {}
    for line in open(os.path.join(repo, 'version.properties'), encoding='utf-8'):
        if '=' in line and not line.strip().startswith('#'):
            k, v = line.split('=', 1)
            d[k.strip()] = v.strip()
    return d


def release_row(repo, ver, code):
    for line in open(os.path.join(repo, 'RELEASES.md'), encoding='utf-8'):
        s = line.strip()
        if not s.startswith('|'):
            continue
        cols = [c.strip() for c in s.strip('|').split('|')]
        if len(cols) >= 7 and cols[0] == ver and cols[1] == str(code):
            return cols
    return None


def find_apk(repo, name, extra):
    cands = []
    if extra:
        cands.append(extra)
    if name:
        cands += [os.path.join('/workspace/交付', name), os.path.join(repo, name),
                  os.path.join(repo, 'app/build/outputs/apk/debug', name)]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='.')
    ap.add_argument('--apk')
    ap.add_argument('--out')
    a = ap.parse_args()
    repo = os.path.abspath(a.repo)

    p = props(repo)
    ver, code = p.get('versionName'), p.get('versionCode')
    if not ver or not code:
        print('FAIL|version.properties 读不到版本名/码')
        sys.exit(1)

    row = release_row(repo, ver, code)
    apk_name = row[4] if row and len(row) > 4 else None
    apk = find_apk(repo, apk_name, a.apk)
    if not apk:
        print('FAIL|找不到 APK（RELEASES 本版行 APK 名=%s；用 --apk 显式指定）' % apk_name)
        sys.exit(1)

    size = os.path.getsize(apk)
    md5, sha = md5_of(apk), sha256_of(apk)
    row_md5 = row[5] if row and len(row) > 5 else ''
    md5_match = (row_md5 == md5)
    commit = subprocess.run(['git', '-C', repo, 'rev-parse', '--short', 'HEAD'],
                            capture_output=True, text=True).stdout.strip()
    claim_path = os.path.join(repo, 'claims', 'v%s.json' % ver)
    claim_ids = []
    if os.path.isfile(claim_path):
        claim_ids = [c.get('id') for c in json.load(open(claim_path, encoding='utf-8')).get('claims', [])]

    out_dir = a.out or os.path.dirname(os.path.abspath(apk))
    os.makedirs(out_dir, exist_ok=True)
    zip_name = 'iAn-v%s-c%s.zip' % (ver, code)
    zip_path = os.path.join(out_dir, zip_name)
    base = os.path.basename(apk)

    note = ('# iAn v%s / code%s\n\n%s\n\n> 换签提示：本线已换私有 release key，'
            '安装新版需卸载重装、数据不保；升级前先备份。\n' % (ver, code, row[3] if row else '(RELEASES 无本版行)'))
    delivery = {
        'ver': ver, 'code': int(code), 'apk': base, 'size': size,
        'md5': md5, 'sha256': sha, 'commit': commit,
        'built_at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        'claim': claim_ids, 'apk_md5_matches_releases': md5_match,
        'lib_parent': LIB_PARENT, 'lib_space': LIB_SPACE,
    }

    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(apk, base)
        z.writestr('SHA256SUMS.txt', '%s  %s\n' % (sha, base))
        z.writestr('DELIVERY.json', json.dumps(delivery, ensure_ascii=False, indent=2) + '\n')
        z.writestr('RELEASE-NOTE.md', note)

    zsize, zsha = os.path.getsize(zip_path), sha256_of(zip_path)
    payload = {'ver': ver, 'code': int(code), 'zip': zip_path, 'zip_name': zip_name,
               'zip_md5': md5_of(zip_path), 'zip_sha256': zsha, 'zip_size': zsize,
               'apk_md5': md5, 'lib_parent': LIB_PARENT, 'lib_space': LIB_SPACE}
    pj = os.path.join(out_dir, 'lib_upload_payload.json')
    open(pj, 'w', encoding='utf-8').write(json.dumps(payload, ensure_ascii=False, indent=2) + '\n')

    print('ZIP_OK|%s' % zip_path)
    print('  apk=%s size=%.1fMB md5=%s' % (base, size / 1048576, md5))
    print('  zip=%.1fMB sha256=%s' % (zsize / 1048576, zsha[:16]))
    print('  apk_md5_matches_releases=%s' % ('YES' if md5_match else 'NO —— 台账 md5=%s，先回填再传' % row_md5))
    print('  payload=%s' % pj)
    print()
    print('上传后用这条核回执（不要看 UPLOAD_RC，按正文判）：')
    print('  python3 lib_upload_check.py --stdin --payload %s --repo .' % pj)
    if not md5_match:
        sys.exit(3)


if __name__ == '__main__':
    main()
