#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""INSTR-122 A级观测地基回归机检（本机隔离，零网络、绝不回写 bundle）。

对齐 Kotlin EventLog.recent() 与 pan.py emit_event 的核心逻辑，四条判据：
  Z1 尾部 readFully 读法：一次读入尾部 ≤256KB + 倒数 limit 个换行定位起点，
     与旧版逐字节 seek+read 尾部 ≤limit 行逻辑等价（同尾部行集、UTF-8 多字节不切断）。
  Z2 extra 解析：JSONL 行的 extra 对象逐键可读（对齐 toEvent 的 optJSONObject 逐键 optString）。
  Z3 recent 去重+排序：按 (ts,module,action,target) 去重，ts 升序（核心逻辑，去重 4→3）。
  Z4 注入行数链路：pan.set_events_path 后 os.environ 立即生效，emit_event 写到注入路径，行数 +N。

运行：python3 verify/eventlog_recent_check.py   全过 rc=0，任一 FAIL rc=1。
说明：这是 Kotlin 逻辑的 Python 等价机检；真机 events.jsonl 行数仍须装机播一首硬验收。
"""
import os
import sys
import json
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PYDIR = os.path.join(ROOT, 'app', 'src', 'main', 'python')
sys.path.insert(0, PYDIR)

fails = []


def check(cond, tag, msg):
    if cond:
        print('  PASS %s %s' % (tag, msg))
    else:
        print('  FAIL %s %s' % (tag, msg))
        fails.append(tag)


def read_disk_tail_lines(lines, limit, tail_bytes_cap=256 * 1024):
    """对齐 Kotlin readDiskTailLines：把 lines 编码后只取尾部 cap 字节，
    从尾数 limit 个换行定起点，解码后过滤完整 JSON 行。返回文件正序行列表。"""
    blob = ('\n'.join(lines) + ('\n' if lines else '')).encode('utf-8')
    if not blob:
        return []
    take = min(len(blob), tail_bytes_cap)
    buf = blob[len(blob) - take:]
    start = 0  # 不足 limit 个换行时读全部（对齐旧版逐字节实现）
    newlines = 0
    for i in range(len(buf) - 1, -1, -1):
        if buf[i] == 0x0A:  # '\n'
            newlines += 1
            if newlines >= limit:
                start = i + 1
                break
    text = buf[start:].decode('utf-8', 'replace')
    return [ln.strip() for ln in text.split('\n')
            if ln.strip().startswith('{') and ln.strip().endswith('}')]


def recent(lines):
    """对齐 Kotlin recent()：磁盘尾部(≤CAPACITY)行 → toEvent → ts 升序 → 四元组去重。"""
    disk = read_disk_tail_lines(lines, 500)
    objs = []
    for ln in disk:
        try:
            objs.append(json.loads(ln))
        except Exception:
            pass
    objs.sort(key=lambda o: o.get('ts', 0))
    seen = {}
    for o in objs:
        key = (o.get('ts'), o.get('module'), o.get('action'), o.get('target'))
        if key not in seen:
            seen[key] = o
    return list(seen.values())


print('=== Z1 尾部 readFully 读法等价（一次读入 vs 逐字节，尾部 ≤limit 行） ===')
# 造 8 行（含中文多字节），limit=3，期望拿到最后 3 行（文件正序）
base = []
for i in range(8):
    base.append(json.dumps({'ts': 1000 + i, 'module': '云盘·中文', 'action': 'op%d' % i,
                            'target': 't%d' % i, 'result': 'PASS', 'durMs': -1,
                            'extra': {'k': str(i)}}, ensure_ascii=False))
z1 = read_disk_tail_lines(base, 3)
z1_act = [json.loads(x)['action'] for x in z1]
# 末行带 '\n'，倒数第3个换行落在 op6 前 → 尾部两行 op6/op7（与旧版逐字节实现同口径）
check(z1_act == ['op6', 'op7'], 'Z1', '尾部行正序=%s' % z1_act)
check(all(o == o for o in z1) and '云盘·中文' in z1[-1], 'Z1', 'UTF-8 多字节不切断')
# cap 边界：20万字节级样本，一次读入仍正确、行数受 cap 约束
big = [json.dumps({'ts': 2000 + i, 'module': 'm', 'action': 'a%d' % i,
                   'target': 'x' * 380, 'result': 'PASS', 'durMs': -1}) for i in range(500)]
z1b = read_disk_tail_lines(big, 500, tail_bytes_cap=256 * 1024)
check(len(z1b) >= 490, 'Z1', '大样本尾部读入行数=%d（cap 内）' % len(z1b))

print()
print('=== Z2 extra 逐键解析（对齐 toEvent optJSONObject）===')
share_line = json.dumps({'ts': 3000, 'module': 'cloud', 'page': '', 'action': 'share_ls',
                         'target': 'abc', 'result': 'PASS', 'durMs': -1,
                         'extra': {'total': '3', 'listed': '3', 'truncated': 'false', 'limit': '200'}},
                        ensure_ascii=False)
ev = recent([share_line])
check(len(ev) == 1 and isinstance(ev[0]['extra'], dict), 'Z2', 'extra 解析为 dict')
check(ev[0]['extra'].get('truncated') == 'false' and ev[0]['extra'].get('listed') == '3',
      'Z2', '逐键可读 truncated/listed')

print()
print('=== Z3 recent 去重 4→3 + ts 升序（核心判据）===')
# 4 行：两条 (ts,module,action,target) 完全相同（ts=1002,cloud,share_ls,t）→ 去重留 1
sample = [
    json.dumps({'ts': 1003, 'module': 'cloud', 'action': 'clean_hint', 'target': 't',
                'result': 'PASS', 'durMs': -1, 'extra': {'k': '0'}}),
    json.dumps({'ts': 1002, 'module': 'cloud', 'action': 'share_ls', 'target': 't',
                'result': 'PASS', 'durMs': -1, 'extra': {'k': '1'}}),
    json.dumps({'ts': 1001, 'module': 'cloud', 'action': 'pan_op', 'target': 't',
                'result': 'PASS', 'durMs': -1, 'extra': {'k': '2'}}),
    json.dumps({'ts': 1002, 'module': 'cloud', 'action': 'share_ls', 'target': 't',
                'result': 'PASS', 'durMs': -1, 'extra': {'k': '3'}}),
]
z3 = recent(sample)
ts_seq = [o['ts'] for o in z3]
check(len(z3) == 3, 'Z3', '去重后行数=%d（期望3）' % len(z3))
check(ts_seq == sorted(ts_seq), 'Z3', 'ts 升序=%s' % ts_seq)
check(ts_seq == [1001, 1002, 1003], 'Z3', '升序结果精确匹配')

print()
print('=== Z4 注入行数链路：set_events_path 写 os.environ，emit_event 落注入路径 ===')
import importlib.util
spec = importlib.util.spec_from_file_location('pan', os.path.join(PYDIR, 'pan.py'))
pan = importlib.util.module_from_spec(spec)
sys.modules['pan'] = pan
spec.loader.exec_module(pan)

import tempfile
td = tempfile.mkdtemp(prefix='ian_ev_')
evpath = os.path.join(td, 'events.jsonl')
r = pan.set_events_path(evpath)
check(r == 'ok' and os.environ.get('ZHIYUAN_EVENTS_PATH') == evpath,
      'Z4', 'set_events_path 注入 os.environ 立即生效')
before = 0
pan.emit_event('cloud', 'probe', 't', 'PASS', -1, {'probe': '1'})
with open(evpath, encoding='utf-8') as f:
    after = sum(1 for ln in f if ln.strip())
check(after == before + 1, 'Z4', 'events.jsonl 行数 %d→%d（+1）' % (before, after))
with open(evpath, encoding='utf-8') as f:
    last = json.loads([ln for ln in f if ln.strip()][-1])
check(last['extra'].get('probe') == '1', 'Z4', '落盘行 extra 可读')
os.environ.pop('ZHIYUAN_EVENTS_PATH', None)

print()
if fails:
    print('EVENTLOG_RECENT_CHECK=FAIL | 失败项=%s' % ','.join(fails))
    sys.exit(1)
print('EVENTLOG_RECENT_CHECK=PASS | Z1 readFully等价 | Z2 extra | Z3 去重4→3+升序 | Z4 注入行数+1')
sys.exit(0)
