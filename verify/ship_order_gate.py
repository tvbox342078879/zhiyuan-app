#!/usr/bin/env python3
"""出包交付顺序闸（S0→S6，顺序不可跳）。

一句话：出包慢不要紧，但"出了包却没落库"是交付事故。本闸把这件事变成可判红的机器判定。

用法:
  GH_TOKEN=<token> python3 ship_order_gate.py --ver 0.2.58 --code 51 --repo <仓路径> [--apk <apk路径>] [--json]

顺序与每一步的判据（任一 BLOCK 即整版未交付）:
  S0 版本真源   version.properties 的 ver/code 必须等于本版；不等 = 没回填就出包
  S1 编译凭据   /tmp/ship_result_v<ver>.json 存在且 rc=0（没有 = 编译结果不可寻址）
  S2 出包实物   APK 存在且 md5/size 与凭据一致
  S3 落仓       GitHub Release v<ver> 存在，asset 名与大小对得上（这是"他的仓里"的可寻址位置）
  S3b tag 归位  tag v<ver> 指向的 commit 里 version.properties 必须就是本版；否则 tag 是漂的
  S4 落资料库   仓内 docs/交付/LIB-RECEIPT.json 有本版回执(node_id + parent_id + md5)
                注意：本闸只能核回执，不能代传——上传只有宿主侧 LibraryUpload 能做
  S5 台账       RELEASES.md 有本版行，且该行 md5 与实物一致
  S6 状态一致   docs/交付状态.json（若存在）的 ver 必须等于本版

退出码: 0=全过  1=有 BLOCK  2=只 UNKNOWN（不可交付，但不撒谎）
"""
import argparse, hashlib, json, os, subprocess, sys, urllib.request, urllib.error

REPO_API = 'https://api.github.com/repos/tvbox342078879/zhiyuan-app'


def md5_of(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def read_props_text(text):
    d = {}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('versionName=') or line.startswith('versionCode='):
            k, v = line.split('=', 1)
            d[k] = v.strip()
    return d


def git(repo, *args):
    return subprocess.run(['git', '-C', repo] + list(args),
                          capture_output=True, text=True)


def api(path):
    tok = os.environ.get('GH_TOKEN', '')
    if not tok:
        return None, '缺 GH_TOKEN，无法访问仓'
    req = urllib.request.Request(REPO_API + path,
                                headers={'Authorization': 'token ' + tok,
                                         'Accept': 'application/vnd.github+json'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode('utf-8')), None
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, '404 不存在'
        return None, 'HTTP %s' % e.code
    except Exception as e:
        return None, '网络失败: %s' % e


def release_row(repo, ver):
    """返回 RELEASES.md 里该版这一行的 md5，找不到返回 None。"""
    p = os.path.join(repo, 'RELEASES.md')
    if not os.path.isfile(p):
        return None
    lines = open(p, encoding='utf-8').read().splitlines()
    for line in lines:
        s = line.strip()
        if not s.startswith('|'):
            continue
        cols = [c.strip() for c in s.strip('|').split('|')]
        if len(cols) >= 7 and cols[0] == ver:
            return cols[-2]  # 从右数第2列 = md5（末列=机检）
    return None


def judge(ver, code, repo, apk=None, logdir='/tmp'):
    steps = []  # (step, state, detail)

    def add(step, state, detail):
        steps.append((step, state, detail))

    # S0 版本真源（对历史版：工作区已前进是正常的，看 tag 里那份；对当前版：必须等于）
    vp_path = os.path.join(repo, 'version.properties')
    vp = read_props_text(open(vp_path, encoding='utf-8').read()) if os.path.isfile(vp_path) else {}
    tag_ok = git(repo, 'rev-parse', '--verify', 'refs/tags/v%s^{commit}' % ver).returncode == 0
    if vp.get('versionName') == ver and str(vp.get('versionCode')) == str(code):
        add('S0', 'PASS', 'version.properties=%s/%s' % (ver, code))
    elif tag_ok:
        add('S0', 'PASS', '工作区已前进到 %s/%s，本版以 tag 内那份为准（见 S3b）'
            % (vp.get('versionName'), vp.get('versionCode')))
    else:
        add('S0', 'BLOCK', 'version.properties=%s/%s，本版要求 %s/%s，且无 tag 可佐证（没回填就出包）'
            % (vp.get('versionName'), vp.get('versionCode'), ver, code))

    # S1 编译/出包凭据
    cred_candidates = [os.path.join(logdir, 'ship_result_v%s.json' % ver.replace('.', '')),
                       os.path.join(logdir, 'ship_result_v%s.json' % ver)]
    cred_path = next((p for p in cred_candidates if os.path.isfile(p)), None)
    cred = {}
    if not cred_path:
        add('S1', 'UNKNOWN', 'LOGDIR=%s 下没有 v%s 的完成凭据（编译结果不可寻址）' % (logdir, ver))
    else:
        try:
            cred = json.load(open(cred_path, encoding='utf-8'))
            if str(cred.get('rc')) != '0':
                add('S1', 'BLOCK', '凭据 rc=%s' % cred.get('rc'))
            else:
                add('S1', 'PASS', '凭据 %s rc=0' % os.path.basename(cred_path))
        except Exception as e:
            add('S1', 'BLOCK', '凭据解析失败: %s' % e)

    # S2 出包实物
    real_md5 = real_size = None
    apk = apk or cred.get('apk')
    if not apk or not os.path.isfile(apk):
        add('S2', 'UNKNOWN', 'APK 取不到（%s）——易失盘上的包一旦丢了就无法补验' % (apk or '凭据无 apk 字段'))
    else:
        real_md5, real_size = md5_of(apk), os.path.getsize(apk)
        if cred and (real_md5 != str(cred.get('md5')) or str(real_size) != str(cred.get('size'))):
            add('S2', 'BLOCK', 'APK 实物与凭据不符 md5=%s size=%s' % (real_md5[:8], real_size))
        else:
            add('S2', 'PASS', '%s size=%.1fMB md5=%s' % (os.path.basename(apk), real_size / 1048576, real_md5[:8]))

    # S3 落仓
    rel, err = api('/releases/tags/v%s' % ver)
    if rel is None:
        add('S3', 'BLOCK', 'GitHub Release v%s 不存在（%s）——包只在易失盘，等于没交付' % (ver, err))
    else:
        assets = [(a.get('name'), a.get('size')) for a in rel.get('assets', [])]
        if not assets:
            add('S3', 'BLOCK', 'tag v%s 的 release 没有任何 asset' % ver)
        else:
            hit = [a for a in assets if a[0].endswith('.apk')]
            if not hit:
                add('S3', 'BLOCK', 'release 里没有 apk asset: %s' % assets)
            elif real_size and hit[0][1] != real_size:
                add('S3', 'BLOCK', 'release asset 大小 %s 与实物 %s 不符' % (hit[0][1], real_size))
            else:
                add('S3', 'PASS', 'release v%s asset=%s %.1fMB'
                    % (ver, hit[0][0], hit[0][1] / 1048576))

    # S3b tag 归位
    rc_tag = git(repo, 'rev-parse', '--verify', 'refs/tags/v%s^{commit}' % ver)
    if rc_tag.returncode != 0:
        add('S3b', 'BLOCK', 'tag v%s 不存在（版本有号无 tag）' % ver)
    else:
        sha = rc_tag.stdout.strip()
        blob = git(repo, 'show', '%s:version.properties' % sha)
        tagvp = read_props_text(blob.stdout) if blob.returncode == 0 else {}
        if tagvp.get('versionName') != ver or str(tagvp.get('versionCode')) != str(code):
            add('S3b', 'BLOCK', 'tag v%s → %s 里的版本是 %s/%s，不是 %s/%s（tag 与版本漂移）'
                % (ver, sha[:7], tagvp.get('versionName'), tagvp.get('versionCode'), ver, code))
        else:
            add('S3b', 'PASS', 'tag v%s → %s 版本一致' % (ver, sha[:7]))

    # S4 资料库回执
    lib_path = os.path.join(repo, 'docs/交付/LIB-RECEIPT.json')
    lib = {}
    if os.path.isfile(lib_path):
        try:
            lib = json.load(open(lib_path, encoding='utf-8'))
        except Exception:
            lib = {}
    item = (lib.get(ver) or {}) if isinstance(lib, dict) else {}
    if not item.get('node_id') or not item.get('parent_id'):
        add('S4', 'UNKNOWN', '资料库无本版回执（需 node_id + parent_id）→ 用户"资料库里没东西"正是这一步没做')
    else:
        if real_md5 and item.get('md5') and item['md5'] != real_md5:
            add('S4', 'BLOCK', '资料库回执 md5 与实物不符（传的不是这一版）')
        else:
            add('S4', 'PASS', '资料库 node_id=%s parent_id=%s' % (item['node_id'], item['parent_id']))

    # S5 台账
    row_md5 = release_row(repo, ver)
    if row_md5 is None:
        add('S5', 'BLOCK', 'RELEASES.md 没有 %s 这一行' % ver)
    elif real_md5 and row_md5 != real_md5:
        add('S5', 'BLOCK', '台账 md5=%s 与实物 %s 不符' % (row_md5[:8], real_md5[:8]))
    else:
        add('S5', 'PASS', 'RELEASES.md 有本版行 md5=%s' % (row_md5 or '?')[:8])

    # S6 状态一致（真源必须进仓：docs/交付/交付状态.json，不再只留在易失盘）
    st_path = None
    for cand in ('docs/交付/交付状态.json', '交付状态.json', 'docs/交付状态.json'):
        p = os.path.join(repo, cand)
        if os.path.isfile(p):
            st_path = p
            break
    if not st_path:
        add('S6', 'UNKNOWN', '仓内无交付状态.json（本机制规定必须在 docs/交付/ 入库，否则交付状态不可寻址）')
    elif vp.get('versionName') != ver:
        add('S6', 'SKIP', '历史版复核：交付状态快照只对当前线最新版生效（现为 %s）' % vp.get('versionName'))
    else:
        try:
            st = json.load(open(st_path, encoding='utf-8'))
            if str(st.get('ver')) != ver:
                add('S6', 'BLOCK', '交付状态.json ver=%s，不是本版 %s' % (st.get('ver'), ver))
            else:
                add('S6', 'PASS', '交付状态 ver=%s ship_state=%s' % (ver, st.get('ship_state')))
        except Exception as e:
            add('S6', 'BLOCK', '交付状态解析失败: %s' % e)

    return steps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ver', required=True)
    ap.add_argument('--code', required=True)
    ap.add_argument('--repo', default='.')
    ap.add_argument('--apk')
    ap.add_argument('--logdir', default=os.environ.get('LOGDIR', '/tmp'))
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    steps = judge(a.ver, a.code, a.repo, a.apk, a.logdir)
    blocks = [s for s in steps if s[1] == 'BLOCK']
    unknowns = [s for s in steps if s[1] == 'UNKNOWN']
    if a.json:
        print(json.dumps([{'step': s, 'state': t, 'detail': d} for s, t, d in steps],
                         ensure_ascii=False, indent=1))
    else:
        for s, t, d in steps:
            print('%-4s %-7s %s' % (s, t, d))
        print()
        if blocks:
            print('[ship-order] BLOCK | v%s 未交付：%d 项硬缺口（%s）'
                  % (a.ver, len(blocks), '/'.join(b[0] for b in blocks)))
        elif unknowns:
            print('[ship-order] UNKNOWN | v%s 不可判定：%d 项缺证据（%s）'
                  % (a.ver, len(unknowns), '/'.join(u[0] for u in unknowns)))
        else:
            print('[ship-order] COMPLETE | v%s 四落点一致，可宣布完成' % a.ver)
    sys.exit(0 if not blocks and not unknowns else (1 if blocks else 2))


if __name__ == '__main__':
    main()
