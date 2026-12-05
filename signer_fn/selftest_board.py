# -*- coding: utf-8 -*-
"""board_store 离线自测：内存后端，覆盖鉴权/发布/共享/去重/失效/删除/权限。"""
import sys, time
from account_store import MemLedger, AccountError
from board_store import BoardService, _clear_cache

ok = True
def check(cond, label):
    global ok
    print(("  OK " if cond else "  ✗ ") + label)
    if not cond: ok = False

db = MemLedger()
# 造两个账号（模拟 register 落库：account/salt/hash/device/role）
import hashlib
def h(pwd, salt='a'*32): return hashlib.pbkdf2_hmac('sha256',pwd.encode(),bytes.fromhex(salt),100000,32).hex()
HA, HB = h('pwdA'), h('pwdB')
db.put('accounts/alice.json', {'account':'alice','hash':HA,'device':'devA','role':'GUEST','test_tier':'STAR'})  # 业务流用例豁免配额
db.put('accounts/bob.json',   {'account':'bob','hash':HB,'device':'devB','role':'GUEST','test_tier':'STAR'})  # 业务流用例豁免配额
db.put('accounts/author.json',{'account':'author','hash':h('pwdZ'),'device':'devZ','role':'AUTHOR'})
_clear_cache()
svc = BoardService(db)

print('[1] 鉴权')
try:
    svc.post('alice','WRONG',{'id':'x','deviceHash':'devA'})
    check(False,'错误hash应拒绝')
except AccountError as e:
    check(e.code==401,'错误hash→401 密码错误')
try:
    svc.post('nobody',HA,{'id':'x','deviceHash':'devA'})
    check(False,'不存在账号应拒绝')
except AccountError as e:
    check(e.code==404,'不存在账号→404')

print('[2] 发布 + 大小写归一')
r = svc.post('Alice',HA,{'id':'p1','kind':'OPEN_PAN','text':'资源1','link':'http://x','deviceHash':'devA','fingerprint':'fp1'})
check(r['owner']=='alice','账号大小写归一→alice')

print('[3] 全员共享（bob 能读到 alice 发的）')
_posts = svc.list()
check(any(p['id']=='p1' for p in _posts),'bob视角可见 alice 资源（同一份共享表）')

print('[4] 去重')
try:
    svc.post('alice',HA,{'id':'p2','deviceHash':'devA','fingerprint':'fp1'})
    check(False,'重复指纹应拒绝')
except AccountError as e:
    check(e.code==409,'重复指纹→409')

print('[5] 失效上报=软删除（bob 可标 alice 的资源，移出列表进归档）')
svc.report_invalid('bob',HB,'p1')
check(not any(p['id']=='p1' for p in svc.list()),'失效后从共享列表消失（只进不出→可出）')
_arch = db.get('board_archive/devA.json') or []
_p1 = next((x for x in _arch if x['id']=='p1'), None)
check(_p1 is not None and _p1['status']=='INVALID' and _p1.get('invalidBy')=='bob',
      '归档保留原条目+失效元数据（可回滚，非硬删）')

print('[6] 批量失效上报（一键测活：FAIL 的 id 一次提交）')
svc.post('bob',HB,{'id':'p5','deviceHash':'devB','fingerprint':'fp5'})
svc.post('bob',HB,{'id':'p6','deviceHash':'devB','fingerprint':'fp6'})
rb = svc.report_invalid_batch('alice',HA,['p5','p6','NOT_EXIST','p5'])
check(set(rb['archived'])=={'p5','p6'} and rb['missing']==['NOT_EXIST'],
      '批量归档：去重+命中/未命中分流')
check(not any(p['id'] in ('p5','p6') for p in svc.list()),'批量失效后两条都移出列表')
try:
    svc.report_invalid_batch('alice','WRONG',['p5'])
    check(False,'批量接口错误hash应拒绝')
except AccountError as e:
    check(e.code==401,'批量接口错误hash→401')

print('[7] 删除权限')
svc.post('bob',HB,{'id':'p3','deviceHash':'devB','fingerprint':'fp3'})
try:
    svc.remove('alice',HA,'p3')
    check(False,'非本人非作者应拒绝删他人资源')
except AccountError as e:
    check(e.code==403,'非本人非作者→403')
svc.remove('bob',HB,'p3')
check(not any(p['id']=='p3' for p in svc.list()),'发布者本人可删')
# owner 优先：即便 deviceHash 与账本 device 不同，靠 owner 也能删本人资源
svc.post('bob',HB,{'id':'p4','deviceHash':'devHashHash16','fingerprint':'fp4'})
svc.remove('bob',HB,'p4')
check(not any(p['id']=='p4' for p in svc.list()),'deviceHash≠账本device时靠owner仍可删本人资源')
# 作者删他人
svc.post('alice',HA,{'id':'p7','deviceHash':'devA','fingerprint':'fp7'})
svc.remove('author',h('pwdZ'),'p7')
check(not any(p['id']=='p7' for p in svc.list()),'作者可删任意资源')

print('[8] 缓存失效：写后清缓存')
check(not any(p['id']=='p1' for p in svc.list()),'失效后列表立即更新（缓存已清）')

print('[9] 防绕过：status 服务端强制 / 配额 / ts 服务端时间 / 作者豁免')
HC = h('pwdC')
db.put('accounts/carol.json', {'account':'carol','hash':HC,'device':'devC','role':'GUEST','tier':'BRONZE'})
# 9a 客户端自封 LISTED 的书签被打回 SUBMITTED
svc.post('carol', HC, {'id':'c1','kind':'OPEN_SITE','status':'LISTED','deviceHash':'devC','fingerprint':'fc1'})
_c1 = next((p for p in svc.list() if p['id']=='c1'), None)
check(_c1 is not None and _c1['status']=='SUBMITTED', '书签自封LISTED被服务端打回SUBMITTED')
# 9b 网盘强制 LISTED（客户端传 SUBMITTED 也无效）
svc.post('carol', HC, {'id':'c2','kind':'OPEN_PAN','status':'SUBMITTED','deviceHash':'devC','fingerprint':'fc2'})
_c2 = next((p for p in svc.list() if p['id']=='c2'), None)
check(_c2 is not None and _c2['status']=='LISTED', '网盘自报SUBMITTED被服务端强制LISTED')
# 9c 青铜每板块 1 条/天（矩阵拍板）：c2 已占1条→第2条即409
try:
    svc.post('carol', HC, {'id':'c_over','kind':'OPEN_PAN','deviceHash':'devC','fingerprint':'fc_over'})
    check(False, '青铜网盘第2条应被配额拒绝')
except AccountError as e:
    check(e.code==409, '青铜网盘超1条→409（服务端权威配额·矩阵拍板）')
# 9d 客户端伪造昨天 ts 不影响服务端时间与当日计数
_yesterday = int(time.time()*1000) - 3*86400_000
svc.post('bob', HB, {'id':'c_fakets','kind':'OFFICIAL','status':'SUBMITTED','deviceHash':'devB',
                     'fingerprint':'fc_fakets','ts':_yesterday})
_cf = next((p for p in svc.list() if p['id']=='c_fakets'), None)
check(_cf is not None and _cf['ts'] != _yesterday and _cf['status']=='LISTED',
      '伪造昨天ts被服务端时间覆盖，官池强制LISTED')
# 9e 作者(role=AUTHOR)豁免配额：连发7条官池不同指纹全成功
_ok_author = True
for i in range(7):
    try:
        svc.post('author', h('pwdZ'), {'id':'ca%d'%i,'kind':'OFFICIAL','deviceHash':'devZ','fingerprint':'fca%d'%i})
    except AccountError:
        _ok_author = False
check(_ok_author, '作者豁免配额：连发7条不被限')

print('[10] test_tier 测试覆盖：作者号切青铜复现坑、off恢复、非法值fail-closed')
# 作者号切青铜：必须失去豁免，第6条被拦（否则测试无意义）
db.put('accounts/author.json', {'account':'author','hash':h('pwdZ'),'device':'devZ','role':'AUTHOR','tier':'STAR','test_tier':'BRONZE'})
_clear_cache()
_ok6 = True
for i in range(10):
    try:
        svc.post('author', h('pwdZ'), {'id':'ta%d'%i,'kind':'OFFICIAL','deviceHash':'devZ','fingerprint':'fta%d'%i})
    except AccountError:
        _ok6 = False
        break
check(_ok6 is False, '作者号切青铜：连发被配额拦（测试态屏蔽作者豁免，坑可复现）')
# 作者号切回 off（删 test_tier）：恢复作者豁免，再发不被限
_rec = db.get('accounts/author.json'); _rec.pop('test_tier', None); db.put('accounts/author.json', _rec)
_ok7 = True
for i in range(20, 27):
    try:
        svc.post('author', h('pwdZ'), {'id':'tb%d'%i,'kind':'OFFICIAL','deviceHash':'devZ','fingerprint':'ftb%d'%i})
    except AccountError:
        _ok7 = False
check(_ok7, '作者号off test_tier：恢复豁免，连发不被限')
# 非法 test_tier 不放大权限：作者号设 PLATINUM 应回退青铜被拦
db.put('accounts/author.json', {'account':'author','hash':h('pwdZ'),'device':'devZ','role':'AUTHOR','tier':'STAR','test_tier':'PLATINUM'})
_clear_cache()
_ok8 = True
for i in range(30, 37):
    try:
        svc.post('author', h('pwdZ'), {'id':'tc%d'%i,'kind':'OFFICIAL','deviceHash':'devZ','fingerprint':'ftc%d'%i})
    except AccountError:
        _ok8 = False
        break
check(_ok8 is False, '非法test_tier回退青铜（fail-closed不放大权限）')

print('[11] test_tier 四档配额边界全覆盖：黄金4/钻石20/星耀不限')
# 每档用独立账号，避免与 [10] 的 author+OFFICIAL 当日计数串味；
# 且 role 全设 AUTHOR，顺带验证测试态对黄金/钻石屏蔽作者豁免、星耀保留豁免。
for _name, _quota in (('tgold', 4), ('ttrial', 20), ('tdiamond', 20), ('tstar', None)):
    _tt = _name[1:].upper()   # GOLD / DIAMOND / STAR
    db.put('accounts/%s.json' % _name, {
        'account': _name, 'hash': h(_name), 'device': 'dev' + _name,
        'role': 'AUTHOR', 'tier': 'STAR', 'test_tier': _tt})
    _clear_cache()
    _sent, _blocked = 0, False
    for i in range(25 if _quota is None else _quota + 1):
        try:
            svc.post(_name, h(_name), {
                'id': '%s_%d' % (_name, i), 'kind': 'OFFICIAL',
                'deviceHash': 'dev' + _name,
                'fingerprint': '%s_fp%d' % (_name, i)})
            _sent += 1
        except AccountError as e:
            if e.code == 409:
                _blocked = True
            break
    if _quota is None:
        check(_sent == 25 and not _blocked,
              'test_tier=STAR：作者号不限额，连发25条全过')
    else:
        check(_sent == _quota and _blocked,
              'test_tier=%s：前%d条成功、第%d条409拦截（配额边界精确）'
              % (_tt, _quota, _quota + 1))

print('[12] 作者切档方法：effective_tier / set_test_tier 五档')
db.put('accounts/author.json', {'account':'author','hash':h('pwdZ'),'device':'devZ','role':'AUTHOR','tier':'STAR'})
_info = svc.effective_tier('author', h('pwdZ'))
check(_info['tier']=='STAR' and _info['exempt'] and _info['quota']>=10**9,
      'whoami：真实 STAR Effective=STAR 且豁免')
for _t in ('BRONZE', 'GOLD', 'TRIAL', 'DIAMOND', 'STAR'):
    _r = svc.set_test_tier('author', h('pwdZ'), _t)
    check(_r['tier']==_t and _r['testTier']==_t,
          'set_test_tier=%s 生效' % _t)
_r = svc.set_test_tier('author', h('pwdZ'), 'TRIAL')
check(_r['quota']==20 and not _r['exempt'],
      'set_test_tier=TRIAL：配额20、体验档不享作者豁免')
_r = svc.set_test_tier('author', h('pwdZ'), 'OFF')
check(_r['tier']=='STAR' and _r['testTier']=='',
      'set_test_tier=OFF 恢复真实 STAR')
try:
    svc.set_test_tier('author', h('pwdZ'), 'PLATINUM')
    check(False, '非法档应拒绝')
except AccountError as e:
    check(e.code==400, '非法档 PLATINUM→400（fail-closed）')

print('[13] 作者号白名单：非作者切档 403、作者放行（口令已下线）')
try:
    svc.set_test_tier('alice', HA, 'STAR')
    check(False, '非作者切档应拒绝')
except AccountError as e:
    check(e.code==403, '非作者(GUEST)切STAR→403（账本role闸生效）')
try:
    _r = svc.set_test_tier('author', h('pwdZ'), 'GOLD')
    check(_r['tier']=='GOLD', '作者(AUTHOR)切GOLD放行')
except AccountError:
    check(False, '作者切档不应被拒')
# 恢复 author 原始态，避免影响后续（若有）
svc.set_test_tier('author', h('pwdZ'), 'OFF')

print('[14] restore 人工复核回滚：假失效从归档移回上架')
# p1 是 alice 发的网盘，被 bob 标失效进归档；alice(owner) 复核为假失效→恢复
_rr = svc.restore('alice', HA, 'p1')
check(_rr.get('restored') and _rr.get('status')=='LISTED', 'owner复核：归档网盘恢复为LISTED')
check(any(p['id']=='p1' for p in svc.list()), '恢复后重新出现在共享列表')
check(not any(x['id']=='p1' for x in (db.get('board_archive/devA.json') or [])), '恢复后归档里已移除')
# 书签恢复应为 SUBMITTED（kind 权威状态，不因回滚自封 LISTED）
svc.post('alice', HA, {'id':'rs1','kind':'OPEN_SITE','deviceHash':'devA','fingerprint':'frs1'})
svc.report_invalid('bob', HB, 'rs1')
_rr2 = svc.restore('alice', HA, 'rs1')
check(_rr2.get('status')=='SUBMITTED', '书签恢复按kind权威→SUBMITTED（不绕过审核）')
# 权限：bob 非 owner 非作者不能恢复 alice 的
svc.post('alice', HA, {'id':'rp8','kind':'OPEN_PAN','deviceHash':'devA','fingerprint':'frp8'})
svc.report_invalid('bob', HB, 'rp8')
try:
    svc.restore('bob', HB, 'rp8')
    check(False, '非owner非作者恢复应拒绝')
except AccountError as e:
    check(e.code==403, '非owner非作者恢复→403')
# 作者可恢复任意
_rr3 = svc.restore('author', h('pwdZ'), 'rp8')
check(_rr3.get('restored'), '作者可恢复任意资源')
# 归档里没有的 id → 404
try:
    svc.restore('alice', HA, 'NOT_IN_ARCHIVE')
    check(False, '归档无此id应拒绝')
except AccountError as e:
    check(e.code==404, '归档无此id→404')

print('\nSELFTEST_BOARD', 'ALL_PASS' if ok else 'HAS_FAIL')
sys.exit(0 if ok else 1)
