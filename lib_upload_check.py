#!/usr/bin/env python3
"""lib_upload_check.py — 资料库上传回执判定（按正文判，不信 UPLOAD_RC）。

为什么必须这样判：iAn 2026-12-09 实测「脚本 UPLOAD_RC=0 是假绿，实际返回 error」——
              rc 只看进程退出，不代表通道接了。这是典型的"退出码当作结果"（B-02 同型）。

判定（三态，不折叠）：
  PASS     正文含 node_id 与预期的 parent_id，且不含任何失败字样
  REJECT   正文出现 error/失败/拒收/不支持/类型不允许 等 → 明确被拒（含 .apk 被拒的识别）
  UNKNOWN  两者都没有（例如只有一行 rc=0）→ 按未交付（D-01），不许当成功

PASS 时可用 --write-receipt 写 docs/交付/LIB-RECEIPT.json，格式与交付顺序机制 v1.2 的 S4 一致。
写完 S4 就能从 UNKNOWN 转 PASS——这是闭环的最后一段。

用法:
  cat upload.log | python3 lib_upload_check.py --stdin --payload /workspace/交付/lib_upload_payload.json --repo . --write-receipt
  python3 lib_upload_check.py --file resp.txt --payload ... --repo .
  python3 lib_upload_check.py --text "node_id=xxx parent_id=7VFU0..." --payload ... --repo .
"""
import argparse, json, os, re, sys

FAIL_WORDS = ['error', 'failed', 'failure', 'denied', 'reject', 'refus', 'unsupported',
              '失败', '错误', '拒收', '拒绝', '不支持', '不允许', '未授权', '超时']


def load_text(a):
    if a.text:
        return a.text
    if a.file:
        return open(a.file, encoding='utf-8', errors='replace').read()
    if a.stdin:
        return sys.stdin.read()
    return ''


def judge(text, expect_parent):
    low = text.lower()
    node = None
    for pat in (r'"?node[_ ]?id"?\s*[:=]\s*"?([A-Za-z0-9_\-]{6,})', r'nodeId["\']?\s*:\s*["\']([A-Za-z0-9_\-]{6,})'):
        m = re.search(pat, text, re.I)
        if m:
            node = m.group(1)
            break
    parent = None
    for pat in (r'"?parent[_ ]?id"?\s*[:=]\s*"?([A-Za-z0-9_\-]{6,})', r'parentId["\']?\s*:\s*["\']([A-Za-z0-9_\-]{6,})'):
        m = re.search(pat, text, re.I)
        if m:
            parent = m.group(1)
            break
    hits = [w for w in FAIL_WORDS if w in low]
    rc0 = bool(re.search(r'UPLOAD_RC\s*[:=]\s*0|rc\s*[:=]\s*0', text, re.I))

    if hits:
        return 'REJECT', '正文含失败字样: %s%s' % (
            '/'.join(hits), '（同时出现 rc=0，正是假绿）' if rc0 else ''), node, parent
    if node and (parent == expect_parent or expect_parent is None):
        return 'PASS', 'node_id=%s parent_id=%s 正文无失败字样' % (node, parent), node, parent
    if node and parent != expect_parent:
        return 'REJECT', 'parent_id=%s 不是预期夹子 %s（传错地方）' % (parent, expect_parent), node, parent
    if rc0:
        return 'UNKNOWN', '只有 rc=0、没有 node_id——UPLOAD_RC 不是结果，按未交付', node, parent
    return 'UNKNOWN', '正文既无 node_id 也无失败字样，无法判定', node, parent


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--stdin', action='store_true')
    g.add_argument('--file')
    g.add_argument('--text')
    ap.add_argument('--payload')
    ap.add_argument('--repo', default='.')
    ap.add_argument('--write-receipt', action='store_true')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    text = load_text(a)
    payload = {}
    if a.payload and os.path.isfile(a.payload):
        payload = json.load(open(a.payload, encoding='utf-8'))
    ver = payload.get('ver')
    expect_parent = payload.get('lib_parent') or '7VFU0secUZrWXqsCtjUgqc'
    if not ver:
        print('UNKNOWN|缺 payload（--payload 传入 pack_zip.py 生成的 lib_upload_payload.json）')
        sys.exit(2)

    state, why, node, parent = judge(text, expect_parent)
    if a.json:
        print(json.dumps({'state': state, 'why': why, 'node_id': node, 'parent_id': parent,
                          'ver': ver}, ensure_ascii=False, indent=1))
    else:
        print('[lib-upload] %-7s v%s | %s' % (state, ver, why))

    if state == 'PASS' and a.write_receipt:
        rp = os.path.join(a.repo, 'docs/交付/LIB-RECEIPT.json')
        os.makedirs(os.path.dirname(rp), exist_ok=True)
        cur = {}
        if os.path.isfile(rp):
            try:
                cur = json.load(open(rp, encoding='utf-8'))
            except Exception:
                cur = {}
        cur[ver] = {
            'node_id': node,
            'parent_id': parent,
            'space': payload.get('lib_space', ''),
            'md5': payload.get('apk_md5', ''),
            'zip': payload.get('zip_name', ''),
            'zip_sha256': payload.get('zip_sha256', ''),
            'uploaded_at': payload.get('built_at', ''),
        }
        open(rp, 'w', encoding='utf-8').write(json.dumps(cur, ensure_ascii=False, indent=2) + '\n')
        print('  已写回执 %s → %s/%s' % (os.path.basename(rp), ver, node))

    if state == 'REJECT' and re.search(r'\.apk|apk', text, re.I):
        print('  提示：资料库拒收 .apk 是通道属性，改传 zip（pack_zip.py 已默认封 zip）')

    sys.exit({'PASS': 0, 'REJECT': 1, 'UNKNOWN': 2}[state])


if __name__ == '__main__':
    main()
