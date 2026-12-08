#!/usr/bin/env python3
"""claim_bootstrap.py — 从上一版自动派生本版 claim（最小可用版），把"手抄 claim"从链路里移除。

病根：publish.sh 步骤 0 硬校验 claims/v<ver>.json，而这一直靠人复制上一版改版本号
      （pkg.sh 排错清单③原话：「复制上一版 claim 改版本号」）。手工成本直接变成
      Release 断档的成本——v0.2.57 之后 release 全没了。

派生规则（可验证、不臆造）：
  C1 版本三联动：由 version.properties + RELEASES.md 机械生成，永远可靠
  其余 C 项：沿用上一版，把 needle 里出现的旧版本号/旧 code 逐字替换为本版，并打
            "_inherited_from": "<旧版>" 标记——继承断言不等于已验，人要看一眼
  desc：取 RELEASES.md 本版行的「做了什么」列原文
  boundary：明写「自动派生，业务新断言需人工补」

用法:
  python3 claim_bootstrap.py --repo .                    # 生成 claims/v<当前版>.json
  python3 claim_bootstrap.py --repo . --ver 0.2.59 --code 52
  python3 claim_bootstrap.py --repo . --ver 0.2.59 --out /tmp/x.json   # 只生成不落盘到 claims/
"""
import argparse, glob, json, os, re, subprocess, sys


def read_releases(repo):
    p = os.path.join(repo, 'RELEASES.md')
    rows = []
    try:
        for line in open(p, encoding='utf-8'):
            s = line.strip()
            if not s.startswith('|'):
                continue
            cols = [c.strip() for c in s.strip('|').split('|')]
            if len(cols) >= 7 and re.fullmatch(r'\d+\.\d+\.\d+', cols[0]):
                rows.append(cols)
    except Exception:
        pass
    return rows


def read_props(repo):
    d = {}
    p = os.path.join(repo, 'version.properties')
    for line in open(p, encoding='utf-8'):
        if '=' in line and not line.strip().startswith('#'):
            k, v = line.split('=', 1)
            d[k.strip()] = v.strip()
    return d


def prev_claim(repo, ver):
    """取 claims/ 下版本号小于 ver 的最大那份，返回 (ver, dict) 或 (None, None)。"""
    best = None
    for p in glob.glob(os.path.join(repo, 'claims', 'v*.json')):
        m = re.fullmatch(r'v(\d+\.\d+\.\d+)\.json', os.path.basename(p))
        if not m:
            continue
        v = m.group(1)
        if tuple(map(int, v.split('.'))) < tuple(map(int, ver.split('.'))):
            if best is None or tuple(map(int, v.split('.'))) > tuple(map(int, best[0].split('.'))):
                best = (v, p)
    if not best:
        return None, None
    try:
        return best[0], json.load(open(best[1], encoding='utf-8'))
    except Exception:
        return best[0], None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='.')
    ap.add_argument('--ver')
    ap.add_argument('--code')
    ap.add_argument('--out')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    repo = os.path.abspath(a.repo)

    props = read_props(repo)
    ver = a.ver or props.get('versionName')
    code = a.code or props.get('versionCode')
    if not ver or not code:
        print('缺版本名/码（version.properties 读不到，也未用 --ver/--code 指定）')
        sys.exit(1)

    rows = read_releases(repo)
    this_row = next((r for r in rows if r[0] == ver), None)
    desc = this_row[3] if this_row else '（RELEASES.md 无本版行，desc 待补）'

    pv, pc = prev_claim(repo, ver)
    base = pc or {}
    old_ver = (pv or '').lstrip('v')
    old_code = None
    if this_row:
        pass
    # 上一版 code：从上一版 claim 的 C1 needle 里取
    if base.get('claims'):
        for c in base['claims']:
            for ck in c.get('checks', []):
                m = re.search(r'versionCode=(\d+)', ck.get('needle', ''))
                if m:
                    old_code = m.group(1)

    claims = [{
        'id': 'C1',
        'desc': '版本三联动 v%s/code%s + RELEASES 表顶占位行' % (ver, code),
        'checks': [
            {'type': 'contains', 'file': 'version.properties', 'needle': 'versionName=%s' % ver},
            {'type': 'contains', 'file': 'version.properties', 'needle': 'versionCode=%s' % code},
            {'type': 'contains', 'file': 'RELEASES.md', 'needle': '| %s | %s |' % (ver, code)},
        ],
    }]

    inherited = 0
    if base.get('claims'):
        for c in base['claims']:
            if c.get('id') == 'C1':
                continue
            c2 = json.loads(json.dumps(c))
            for ck in c2.get('checks', []):
                n = ck.get('needle', '')
                if old_ver and old_ver != ver:
                    n = n.replace('v' + old_ver, 'v' + ver).replace(old_ver, ver)
                if old_code and str(old_code) != str(code):
                    n = n.replace('versionCode=%s' % old_code, 'versionCode=%s' % code)
                    n = n.replace('code%s' % old_code, 'code%s' % code)
                ck['needle'] = n
            c2['_inherited_from'] = 'v' + pv if pv else 'unknown'
            claims.append(c2)
            inherited += 1

    out = {
        'version': 'v' + ver,
        'desc': desc,
        'claims': claims,
        'boundary': '自动派生的最小可用 claim：C1 版本三联动为机械生成；其余 %d 条继承自 v%s，'
                    '仅替换了版本串，未逐条复核——业务新断言需人工补，继承项需人工看一眼再放行。'
                    % (inherited, pv or '-'),
        'previous': 'v' + pv if pv else None,
    }

    path = a.out or os.path.join(repo, 'claims', 'v%s.json' % ver)
    text = json.dumps(out, ensure_ascii=False, indent=2)
    if a.dry_run:
        print(text[:1200])
        print('…（%d 条断言，其中继承 %d 条）' % (len(claims), inherited))
        sys.exit(0)

    if not a.out:
        os.makedirs(os.path.join(repo, 'claims'), exist_ok=True)
    open(path, 'w', encoding='utf-8').write(text + '\n')
    print('已生成 %s（%d 条断言，继承 %d 条，previous=%s）'
          % (path, len(claims), inherited, out['previous']))

    gate = os.path.join(repo, 'verify', 'claim_gate.py')
    if os.path.isfile(gate):
        print('=== 跑 claim_gate 校验 ===')
        r = subprocess.run([sys.executable, gate, path], cwd=repo, capture_output=True, text=True)
        print((r.stdout or '')[-800:] or (r.stderr or '')[-400:])
        sys.exit(r.returncode)


if __name__ == '__main__':
    main()
