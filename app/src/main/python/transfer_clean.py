# -*- coding: utf-8 -*-
"""净化转存的暂存/改名/撤销执行器（v0.7.96）。

只支持接口已取证的 quark/uc；其它平台明确返回 unsupported，由调用方走原通道。
安全边界：
  1. 每次落到新建的独立批次目录，绝不写网盘根目录；
  2. 转存后回读批次目录校验文件数与总大小，不把 HTTP 200 当完成；
  3. 改名只走 share_clean.clean_name，保存原名→新名映射；重名自动加 (1)；
  4. 撤销只删除快照中记录的批次 fid，不按文件名/时间猜，避免误伤同名文件。
凭证只从 pan._load_pan_cookie 读，不落盘、不打印。
"""
import json
import os
import re
import threading
import time
import uuid
from urllib.parse import quote

_LOCK = threading.RLock()
_STORE = os.path.expanduser('~/.codebuddy/.clean_transfer_batches.json')


def _load_store():
    try:
        with open(_STORE, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {'batches': []}
    except Exception:
        return {'batches': []}


def _save_store(d):
    os.makedirs(os.path.dirname(_STORE), exist_ok=True)
    tmp = _STORE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.chmod(tmp, 0o600)
    os.replace(tmp, _STORE)


def _record(b):
    with _LOCK:
        d = _load_store()
        d['batches'] = [x for x in d.get('batches', []) if x.get('id') != b['id']] + [b]
        d['batches'] = d['batches'][-30:]
        _save_store(d)


def _get(batch_id):
    with _LOCK:
        return next((x for x in _load_store().get('batches', []) if x.get('id') == batch_id), None)


def _req(pan, plat, path, body=None, cookie=None):
    if body is None:
        return pan._pan_req(path, platform=plat, cookie=cookie)
    return pan._pan_req(path, body, platform=plat, cookie=cookie)


def _mkdir(pan, plat, parent, name, cookie):
    ok, d = _req(pan, plat, '/1/clouddrive/file?pr=ucpro&fr=pc&uc_param_str=',
                 {'pdir_fid': parent, 'file_name': name, 'dir_path': '', 'dir_init_lock': False}, cookie)
    if not ok or (d.get('status') not in (None, 200, 0, 'ok')):
        raise RuntimeError('新建暂存目录失败: %s' % str(d)[:160])
    fid = str((d.get('data') or {}).get('fid') or '')
    if not fid:
        raise RuntimeError('新建暂存目录未返回 fid')
    return fid


def _list_tree(pan, plat, root, cookie, limit=1000):
    """回读网盘目录（不是分享目录），返回 path/fid/dir/size。"""
    out, queue, seen = [], [(root, '')], set()
    while queue and len(out) < limit:
        fid, prefix = queue.pop(0)
        if fid in seen:
            continue
        seen.add(fid)
        ok, d = _req(pan, plat, '/1/clouddrive/file?pr=ucpro&fr=pc&pdir_fid=%s'
                     '&_page=1&_size=200&_fetch_total=1&_fetch_sub_count=1' % quote(fid, safe=''), cookie=cookie)
        if not ok or d.get('status') != 200:
            raise RuntimeError('回读暂存目录失败: %s' % str(d)[:160])
        for f in (d.get('data') or {}).get('list') or []:
            name = f.get('file_name') or ''
            is_dir = bool(f.get('dir'))
            out.append({'fid': f.get('fid') or '', 'name': name, 'path': prefix + name,
                        'dir': is_dir, 'size': int(f.get('size') or 0)})
            if is_dir:
                queue.append((f['fid'], prefix + name + '/'))
    if queue:
        raise RuntimeError('暂存目录超过 %d 项，拒绝继续改名' % limit)
    return out


def _unique_name(wanted, used):
    if wanted not in used:
        used.add(wanted)
        return wanted
    i = 1
    while True:
        base, ext = os.path.splitext(wanted)
        candidate = '%s (%d)%s' % (base, i, ext)
        if candidate not in used:
            used.add(candidate)
            return candidate
        i += 1


def _rename(pan, plat, fid, name, cookie):
    ok, d = _req(pan, plat, '/1/clouddrive/file/rename?pr=ucpro&fr=pc&uc_param_str=',
                 {'fid': fid, 'file_name': name}, cookie)
    if not ok or (d.get('status') not in (None, 200, 0, 'ok')):
        raise RuntimeError('改名失败: %s' % str(d)[:160])


def transfer_clean(url, code='', platform='', fids_csv='', parent_fid='0', sleep_fn=time.sleep):
    """执行净化→暂存→校验→改名，返回 JSON 字符串。失败也带 batchId 供撤销。"""
    import pan
    import share_clean
    pwd_id, detected = pan.pan_parse_share_ex(url)
    plat = detected or platform or 'quark'
    if plat not in ('quark', 'uc'):
        return json.dumps({'ok': False, 'unsupported': True,
                           'error': '%s 暂不支持暂存/改名闭环，请走网页端或原转存通道' % plat}, ensure_ascii=False)
    ck = pan._load_pan_cookie(plat)
    if not ck:
        return json.dumps({'ok': False, 'error': '缺少 %s 登录态，无法转存' % plat}, ensure_ascii=False)
    ok, r = _req(pan, plat, '/1/clouddrive/share/sharepage/token?pr=ucpro&fr=pc',
                 {'pwd_id': pwd_id, 'passcode': code or '', 'support_visit_limit_private_share': True})
    if not ok or r.get('status') != 200 or not (r.get('data') or {}).get('stoken'):
        return json.dumps({'ok': False, 'error': '分享 token 获取失败: %s' % str(r)[:160]}, ensure_ascii=False)
    st = r['data']['stoken']
    rows, errs = pan._walk_share(plat, pwd_id, st, 5000)
    if errs:
        return json.dumps({'ok': False, 'error': '有目录读取失败，拒绝半量转存: %s' % errs[0][1]}, ensure_ascii=False)
    wanted = {x.strip() for x in (fids_csv or '').split(',') if x.strip()}
    selected, skipped = [], []
    for row in rows:
        if row.get('kind') != 'file':
            continue
        parent = row['path'].rsplit('/', 1)[0] + '/' if '/' in row['path'] else ''
        verdict, reason = share_clean.judge_name(row['path'], row.get('size') or 0, parent)
        if wanted and row.get('fid') not in wanted:
            continue
        if verdict == 'exclude':
            skipped.append({'path': row['path'], 'reason': reason})
        else:
            selected.append(row)
    if not selected:
        return json.dumps({'ok': False, 'error': '没有可转存文件（已剔除 %d 个）' % len(skipped)}, ensure_ascii=False)

    batch_id = uuid.uuid4().hex[:10]
    batch = {'id': batch_id, 'platform': plat, 'url': url, 'pwd_id': pwd_id,
             'created': int(time.time()), 'stageFid': '', 'status': 'preparing',
             'selected': len(selected), 'skipped': skipped, 'renames': [], 'error': ''}
    root_fid = ''
    try:
        title = str((r.get('data') or {}).get('title') or '').strip()
        safe_title = re.sub(r'[\\/:*?"<>|\r\n]', '_', title)[:40] or '净化批次'
        name = '%s-%s' % (safe_title, time.strftime('%m%d-%H%M%S'))
        root_fid = _mkdir(pan, plat, str(parent_fid or '0'), name, ck)
        batch['stageFid'] = root_fid
        batch['stageName'] = name
        batch['status'] = 'transferring'
        _record(batch)
        by_pdir = {}
        for f in selected:
            by_pdir.setdefault(f['pdir'], []).append(f)
        for pdir, group in by_pdir.items():
            ok, d = _req(pan, plat, '/1/clouddrive/share/sharepage/save?pr=ucpro&fr=pc&uc_param_str=',
                         {'pwd_id': pwd_id, 'stoken': st,
                          'fid_list': [x['fid'] for x in group],
                          'fid_token_list': [x['token'] for x in group],
                          'to_pdir_fid': root_fid, 'pdir_fid': pdir, 'scene': 'link'}, ck)
            if not ok or (d.get('status') not in (None, 200, 0, 'ok')):
                raise RuntimeError('转存被拒: %s' % str(d)[:180])
            task_id = str((d.get('data') or {}).get('task_id') or '')
            if task_id:
                done = False
                for i in range(15):
                    sleep_fn(2)
                    ok2, t2 = _req(pan, plat, '/1/clouddrive/task?pr=ucpro&fr=pc&task_id=%s&retry_index=%d'
                                   % (quote(task_id, safe=''), i), cookie=ck)
                    status = ((t2.get('data') or {}).get('status') if ok2 else None)
                    if status == 2:
                        done = True
                        break
                    if status == 3:
                        raise RuntimeError('转存任务失败')
                if not done:
                    raise RuntimeError('转存任务未确认完成，暂存目录可撤销')
        batch['status'] = 'verifying'
        _record(batch)
        actual = _list_tree(pan, plat, root_fid, ck)
        files = [x for x in actual if not x['dir']]
        expected_size = sum(int(x.get('size') or 0) for x in selected)
        actual_size = sum(x['size'] for x in files)
        if len(files) != len(selected) or actual_size != expected_size:
            raise RuntimeError('暂存校验不符：期望 %d 个/%d 字节，实际 %d 个/%d 字节' %
                               (len(selected), expected_size, len(files), actual_size))
        # 先改深层目录，再改文件；每个目录内重名加序号，绝不覆盖同名文件。
        used, renamed, errors = {}, {}, []
        for item in sorted(actual, key=lambda x: (x['path'].count('/'), x['dir']), reverse=True):
            if item['path'] == item['name']:
                continue
            parent = item['path'].rsplit('/', 1)[0] + '/' if '/' in item['path'] else ''
            wanted_name = _unique_name(share_clean.clean_name(item['name']), used.setdefault(parent, set()))
            if wanted_name == item['name']:
                continue
            try:
                _rename(pan, plat, item['fid'], wanted_name, ck)
                renamed[item['fid']] = {'old': item['name'], 'new': wanted_name, 'path': item['path']}
            except Exception as e:
                errors.append('%s: %s' % (item['path'], e))
        batch['renames'] = list(renamed.values())
        if errors:
            raise RuntimeError('已转存并校验，但 %d 项改名失败：%s' % (len(errors), errors[0]))
        batch['status'] = 'ready'
        batch['fileCount'] = len(files)
        batch['totalSize'] = actual_size
        _record(batch)
        return json.dumps({'ok': True, 'batchId': batch_id, 'stageFid': root_fid,
                           'stageName': batch['stageName'], 'fileCount': len(files),
                           'totalSize': actual_size, 'renamed': len(renamed),
                           'skipped': len(skipped)}, ensure_ascii=False)
    except Exception as e:
        batch['status'] = 'failed'
        batch['error'] = str(e)
        _record(batch)
        return json.dumps({'ok': False, 'batchId': batch_id, 'stageFid': root_fid,
                           'stageName': batch.get('stageName', ''), 'error': str(e),
                           'canUndo': bool(root_fid)}, ensure_ascii=False)


def undo_batch(batch_id, platform=''):
    """只删本批次目录 fid；重复撤销返回 already_undone，不误删其它文件。"""
    import pan
    with _LOCK:
        b = _get(batch_id)
        if not b:
            return json.dumps({'ok': False, 'error': '找不到批次记录'}, ensure_ascii=False)
        if b.get('status') == 'undone':
            return json.dumps({'ok': True, 'alreadyUndone': True}, ensure_ascii=False)
        fid = str(b.get('stageFid') or '')
        plat = b.get('platform') or platform
        if not fid or plat not in ('quark', 'uc'):
            return json.dumps({'ok': False, 'error': '批次没有可靠撤销锚点'}, ensure_ascii=False)
        ck = pan._load_pan_cookie(plat)
        if not ck:
            return json.dumps({'ok': False, 'error': '缺少登录态，无法撤销'}, ensure_ascii=False)
        ok, d = _req(pan, plat, '/1/clouddrive/file/delete?pr=ucpro&fr=pc&uc_param_str=',
                     {'actoin_type': 2, 'exclude_fids': [], 'filelist': [fid]}, ck)
        if not ok or (d.get('status') not in (None, 200, 0, 'ok')):
            return json.dumps({'ok': False, 'error': '撤销失败: %s' % str(d)[:180]}, ensure_ascii=False)
        b['status'] = 'undone'
        b['undoneAt'] = int(time.time())
        _record(b)
        return json.dumps({'ok': True, 'batchId': batch_id}, ensure_ascii=False)


if __name__ == '__main__':
    print('transfer_clean: 执行模块，请通过 transfer_clean/undo_batch 调用')
