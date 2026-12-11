#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""部署签名服务到 SCF（广州）。凭证从 0600 文件读，明文私钥/口令只做环境变量注入，不回显。"""
import os, sys, io, zipfile, base64, time, glob
from pathlib import Path
from tencentcloud.common import credential
from tencentcloud.scf.v20180416.scf_client import ScfClient
from tencentcloud.scf.v20180416 import models

FN = "signer"
HERE = Path(__file__).resolve().parent
DELIVER = HERE.parent
lines = open('/tmp/.signer_cred').read().split()
scf = ScfClient(credential.Credential(lines[0], lines[1]), 'ap-guangzhou')

# 复用 ledger 的账本库凭证（从云端 GetFunction 读，不回显）
g = models.GetFunctionRequest(); g.FunctionName = 'ledger'
ledger = scf.GetFunction(g)
env_ledger = {}
if getattr(ledger, 'Environment', None):
    for e in (ledger.Environment.Variables or []):
        env_ledger[e.Key] = e.Value or ''
assert all(k in env_ledger for k in ('LEDGER_SID','LEDGER_SKEY','LEDGER_ENV_ID')), '账本库凭证缺失'

priv_b64 = (DELIVER/'author_private.b64').read_text().strip()
token = ''
for line in (DELIVER/'签发口令.txt').read_text().splitlines():
    if line.startswith('口令:'):
        token = line.split(':',1)[1].strip()
assert token and priv_b64, '私钥或口令缺失'

def _code_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('index.py', (HERE/'index.py').read_bytes())
        z.writestr('storage.py', (HERE/'storage.py').read_bytes())
        z.writestr('account_store.py', (HERE/'account_store.py').read_bytes())
        z.writestr('board_store.py', (HERE/'board_store.py').read_bytes())
        z.writestr('chat_store.py', (HERE/'chat_store.py').read_bytes())
        z.writestr('probe_engine.py', (HERE/'probe_engine.py').read_bytes())
        z.writestr('blacklist_store.py', (HERE/'blacklist_store.py').read_bytes())
        z.writestr('progress_store.py', (HERE/'progress_store.py').read_bytes())
        for py in glob.glob('/usr/local/lib/python3.12/dist-packages/ecdsa/*.py'):
            z.writestr('ecdsa/'+os.path.basename(py), open(py,'rb').read())
        z.writestr('six.py', open('/usr/lib/python3/dist-packages/six.py','rb').read())
    return buf.getvalue()

mode = sys.argv[1] if len(sys.argv) > 1 else 'deploy'

if mode == 'create':
    # 新建函数：Python3.9，入口 index.main_handler
    req = models.CreateFunctionRequest()
    req.FunctionName = FN
    req.Runtime = 'Python3.9'
    req.Handler = 'index.main_handler'
    req.MemorySize = 128
    req.Timeout = 20
    code_obj = models.Code()
    code_obj.ZipFile = base64.b64encode(_code_zip()).decode()
    req.Code = code_obj
    def _var(k, v):
        x = models.Variable(); x.Key = k; x.Value = v; return x
    pat = open('/tmp/.gh_pat').read().strip() if os.path.exists('/tmp/.gh_pat') else ''
    env = models.Environment()
    env.Variables = [
        _var('AUTHOR_PRIV_B64', priv_b64),
        _var('SIGN_ADMIN_TOKEN', token),
        _var('LEDGER_SID', env_ledger['LEDGER_SID']),
        _var('LEDGER_SKEY', env_ledger['LEDGER_SKEY']),
        _var('LEDGER_ENV_ID', env_ledger['LEDGER_ENV_ID']),
        _var('GH_PAT', pat),
    ]
    req.Environment = env
    r = scf.CreateFunction(req)
    print('CREATE_OK', r.RequestId)
    sys.exit(0)

if mode == 'update':
    req = models.UpdateFunctionCodeRequest(); req.FunctionName = FN
    req.ZipFile = base64.b64encode(_code_zip()).decode()
    r = scf.UpdateFunctionCode(req)
    print('UPDATE_OK', r.RequestId)
    sys.exit(0)

if mode == 'config':
    # 只更新环境变量（注入 GH_PAT 账号账本凭证），不重传代码/私钥
    pat = open('/tmp/.gh_pat').read().strip()
    assert pat, 'GH_PAT 缺失'
    gp = models.GetFunctionRequest(); gp.FunctionName = FN
    cur = scf.GetFunction(gp)
    envs = {}
    if getattr(cur, 'Environment', None):
        for e in (cur.Environment.Variables or []):
            if e.Key != 'GH_PAT':
                envs[e.Key] = e.Value or ''
    envs['GH_PAT'] = pat
    def _var(k, v):
        x = models.Variable(); x.Key = k; x.Value = v; return x
    req = models.UpdateFunctionConfigurationRequest(); req.FunctionName = FN
    env = models.Environment(); env.Variables = [_var(k, v) for k, v in envs.items()]
    req.Environment = env
    r = scf.UpdateFunctionConfiguration(req)
    print('CONFIG_OK', r.RequestId, 'GH_PAT注入')
    sys.exit(0)

if mode == 'manifest-on':
    # 启用清单验签：设 MANIFEST_VERIFY=1 + 注入公钥（base64，避免环境变量换行问题）
    import base64 as _b64
    gp = models.GetFunctionRequest(); gp.FunctionName = FN
    cur = scf.GetFunction(gp)
    envs = {}
    if getattr(cur, 'Environment', None):
        for e in (cur.Environment.Variables or []):
            envs[e.Key] = e.Value or ''
    envs['MANIFEST_VERIFY'] = '1'
    envs['MANIFEST_PUBKEY'] = _b64.b64encode((DELIVER/'release/manifest_pub.pem').read_bytes()).decode()
    def _v(k, v):
        x = models.Variable(); x.Key = k; x.Value = v; return x
    req = models.UpdateFunctionConfigurationRequest(); req.FunctionName = FN
    env = models.Environment(); env.Variables = [_v(k, v) for k, v in envs.items()]
    req.Environment = env
    r = scf.UpdateFunctionConfiguration(req)
    print('MANIFEST_ON_OK', r.RequestId)
    sys.exit(0)

if mode == 'trigger':
    req = models.CreateTriggerRequest()
    req.FunctionName = FN
    req.Type = 'http'
    req.TriggerName = 'signer-http'
    import json as _json
    req.TriggerDesc = _json.dumps({
        'AuthType': 'NONE',
        'NetConfig': {'EnableIntranet': False, 'EnableExtranet': True},
        'CorsConfig': {'Enable': False},
    })
    r = scf.CreateTrigger(req)
    print('TRIGGER_OK', r.RequestId)
    sys.exit(0)

if mode == 'status':
    for _ in range(25):
        gp = models.GetFunctionRequest(); gp.FunctionName = FN
        d = scf.GetFunction(gp)
        if getattr(d, 'Status', '') == 'Active':
            print('ACTIVE')
            break
        time.sleep(2)
    else:
        print('NOT_ACTIVE_TIMEOUT'); sys.exit(2)
    tr = models.ListTriggersRequest(); tr.FunctionName = FN
    r = scf.ListTriggers(tr)
    for t in (r.Triggers or []):
        desc = getattr(t, 'TriggerDesc', '')
        s = desc if isinstance(desc, str) else str(desc)
        print('TRIGGER_URL=', s)
    sys.exit(0)

print('MODE?', mode)
