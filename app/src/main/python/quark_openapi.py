"""夸克官方开放平台协议实现（v0.4.7 接入；v0.4.6 为能力储备底座）。

来源：quark-skill-driver v0.1.1 公开文档 + 源码（pkg.go.dev / cnb.cool，AGPL-3.0）。
本模块只按其公开协议要素独立实现，不复制该库任何源码；用于「从根上」替换
网页 Cookie 直链方案：UC/Quark 网页 Cookie 取链成功但 CDN 下载 403——CDN
只认开放平台签发的 x_pan_client_id + x_pan_access_token Cookie（缺省即 412，
官方真机「下载回读字节比对 ✅（Cookie 鉴权修复后）」）。

三态诚实：沙箱无真实账号，授权换 token + CDN 下载**无法端到端验证**；
单测只覆盖纯函数（签名/包络/Cookie 拼装/端点/参数构造）。真机授权 + 下载
回读须用户配合才能确证，未完成前不宣称根治。

对外接口（字符串入参，供 Kotlin 经 PythonBridge 调用）：
  sign_probe()                       签名算法自检串（离线可单测）
  authorize_url(agent_id)            授权 URL 拼装（登录链路第一步）
  cdn_auth_cookie(access_token)      CDN 专用鉴权 Cookie 串（根治关键）
  cmd_quark_oauth_begin(plat)        创建授权会话 → 'BEGIN|url|page_code'
  cmd_quark_oauth_poll(page_code)    轮询授权结果 → 'OK|aac' / 'WAIT|' / 'ERR|'
  cmd_quark_oauth_token(aac, device_id)  aac 换 token 并落库 → 'ok|...' / 'ERR|'
  cmd_quark_oauth_status(plat)       本地 token 状态（含过期）
  cmd_quark_oauth_clear(plat)        清除本地 token
  cmd_quark_open_dlink(fid, plat)    开放平台取直链 → 'ok|url' / 'ERR|'（Bearer+签名）

安全（B-05）：clientID/signKey 是官方公开内置凭证（第三方 agent），非用户凭证；
用户 access_token 只写 app 私有目录 0600 文件，绝不上报/入版本库/出日志。
"""
import hashlib
import json
import os
import stat
import time
import urllib.parse
import urllib.request
import urllib.error

# 官方公开内置凭证（quark-skill-driver api 包 Constants，真机侦察）
CLIENT_ID = 'third_party_agent'
SIGN_KEY = 'cf134812e2de4032bd1cb7c3727e84b3'
BASE_URL = 'https://open-api-drive.quark.cn'
DEFAULT_AGENT_ID = 'openclaw'          # 官方默认；同账号仅一个助手在线
DEFAULT_DEVICE_NAME = 'Zhiyuan Android'
DEFAULT_WORK_DIR = '/sdcard/Android/data/com.netdisk.app'

# 授权链路端点（官方 auth 包：epAuthorizePage 等，运行时侦察）
EP_AUTHORIZE_PAGE = '/agent/v1/get_authorize_page_url'
EP_AAC_BY_PAGECODE = '/agent/v1/oauth/get_aac_by_pagecode'
EP_AGENT_AUTH_CODE = '/agent/v1/oauth/agent_auth_code'
EP_TOKEN_ROTATE = '/agent/v1/oauth/access_token/rotate'
# 业务端点（官方 /open/v1/* 面）
EP_FILE_LIST = '/open/v1/file/list'
EP_MULTI_DLINK = '/open/v1/file/multi_get_download_url'
EP_USER_INFO = '/open/v1/user/info'
# 兼容旧名（v0.4.6 底座用 /open/v1/oauth/*，实际错误；保留别名避免外部引用断裂）
EP_AUTHORIZE = EP_AUTHORIZE_PAGE
EP_AAC_BY_PAGecode = EP_AAC_BY_PAGECODE
EP_AGENT_AUTH_CODE_ALIAS = EP_AGENT_AUTH_CODE

# token 本地存储：与网页 Cookie 分开（不覆盖已绑 Cookie，降级路径保留）
_BASE = os.path.expanduser('~/.codebuddy')
_TOKEN_FILES = {'quark': '.quark_open_token.json', 'uc': '.uc_open_token.json'}


def now_ms():
    return int(time.time() * 1000)


def sign_headers(method, path, tm=None, client_id=CLIENT_ID, sign_key=SIGN_KEY,
                 agent_id=DEFAULT_AGENT_ID):
    """官方签名三头：x-pan-token = SHA256("METHOD&path&tm&signKey")。"""
    m = (method or 'GET').upper()
    p = path or '/'
    t = int(tm) if tm is not None else now_ms()
    token = hashlib.sha256(('%s&%s&%s&%s' % (m, p, t, sign_key)).encode('utf-8')).hexdigest()
    return {
        'x-pan-client-id': client_id,
        'x-pan-tm': str(t),
        'x-pan-token': token,
        'agent_id': agent_id,
    }


def cdn_auth_cookie(access_token, client_id=CLIENT_ID):
    """CDN 下载专用鉴权 Cookie（官方真机核验：缺省即 412）。"""
    tok = (access_token or '').strip()
    if not tok:
        return ''
    return 'x_pan_client_id=%s; x_pan_access_token=%s' % (client_id, tok)


def authorize_url(agent_id=DEFAULT_AGENT_ID, page_url='', state=''):
    """兼容旧接口：给原始授权 URL 或拼一个结构 URL（真机以 begin 返回的为准）。"""
    if page_url:
        return page_url
    q = {'client_id': CLIENT_ID, 'agent_id': agent_id or DEFAULT_AGENT_ID}
    if state:
        q['state'] = state
    return '%s%s?%s' % (BASE_URL, EP_AUTHORIZE_PAGE, urllib.parse.urlencode(q))


def parse_envelope(body):
    """开放平台统一包络：status==0 且 data 存在为成功。"""
    try:
        env = json.loads(body) if isinstance(body, str) else body
    except Exception as e:
        return {'ok': False, 'errno': -1, 'msg': '包络非法 JSON: %s' % type(e).__name__}
    if not isinstance(env, dict):
        return {'ok': False, 'errno': -1, 'msg': '包络非对象'}
    status = env.get('status')
    data = env.get('data')
    if status == 0 and data is not None:
        return {'ok': True, 'errno': 0, 'data': data, 'metadata': env.get('metadata')}
    msg = env.get('agent_msg') or env.get('error_info') or '开放接口返回失败'
    return {'ok': False, 'errno': env.get('errno', -1), 'msg': str(msg)}


def _http(method, path, query=None, body=None, token='', timeout=25):
    """开放平台一次调用：签名三头（+Bearer）→ JSON 包络解析 → 结构化 dict。"""
    q = dict(query or {})
    q['req_id'] = '%d%s' % (int(time.time()), hashlib.md5(os.urandom(4)).hexdigest()[:4])
    url = BASE_URL + path + '?' + urllib.parse.urlencode(q)
    hdr = sign_headers(method, path)
    hdr['Content-Type'] = 'application/json'
    hdr['Accept'] = 'application/json'
    if token:
        hdr['Authorization'] = 'Bearer ' + token
    data = None
    if body is not None:
        data = json.dumps(body).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers=hdr, method=(method or 'GET').upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'replace')
        return {'ok': False, 'errno': e.code, 'msg': 'HTTP %d: %s' % (e.code, raw[:120])}
    except Exception as e:
        return {'ok': False, 'errno': -1, 'msg': '网络失败: %s' % type(e).__name__}
    return parse_envelope(raw)


def _device_id(plat):
    """稳定设备 ID：本地随机 UUID 文件，存在即复用（官方 DeviceID 同策略）。"""
    p = os.path.join(_BASE, '.%s_open_device' % plat)
    try:
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f:
                v = f.read().strip()
                if v:
                    return v
        import uuid
        v = uuid.uuid4().hex
        os.makedirs(_BASE, exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(v)
        os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)
        return v
    except Exception:
        return hashlib.md5(('%s%s' % (plat, os.getpid())).encode()).hexdigest()


def _token_path(plat):
    return os.path.join(_BASE, _TOKEN_FILES.get(plat, '.%s_open_token.json' % plat))


def _load_token(plat):
    try:
        with open(_token_path(plat), encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save_token(plat, d):
    try:
        os.makedirs(_BASE, exist_ok=True)
        p = _token_path(plat)
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False)
        os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)
        return True
    except Exception:
        return False


# ---- 登录链路（授权前接口，Auth=false） ----

def oauth_begin_params(plat):
    """创建授权会话请求体（官方 authorizePageReq 字段，纯函数可单测）。"""
    dev = _device_id(plat)
    return {
        'client_device_id': dev,
        'device_name': DEFAULT_DEVICE_NAME,
        'agent_id': DEFAULT_AGENT_ID,
        'client_id': CLIENT_ID,
        'work_dir': DEFAULT_WORK_DIR,
    }


def cmd_quark_oauth_begin(plat='quark'):
    """① 创建授权会话 → 'BEGIN|<authorize_page_url>|<page_code>'。
    page_code 落本地 token 文件（临时态），poll 阶段读回。"""
    plat = plat or 'quark'
    r = _http('POST', EP_AUTHORIZE_PAGE, body=oauth_begin_params(plat))
    if not r['ok']:
        return 'ERR|创建授权会话失败(errno %s): %s' % (r['errno'], r['msg'][:80])
    d = r['data'] or {}
    url = d.get('authorize_page_url') or ''
    code = d.get('page_code') or ''
    dev = d.get('device_id') or _device_id(plat)
    if not url or not code:
        return 'ERR|授权会话响应缺 authorize_page_url/page_code'
    cur = _load_token(plat)
    cur.update({'page_code': code, 'device_id': dev})
    _save_token(plat, cur)
    return 'BEGIN|%s|%s' % (url, code)


def cmd_quark_oauth_poll(page_code='', plat='quark'):
    """② 轮询授权结果 → 'OK|<aac>' / 'WAIT|...' / 'ERR|...'。
    page_code 为空时读本地（真机 UI 可只传 plat）。"""
    plat = plat or 'quark'
    code = (page_code or '').strip() or _load_token(plat).get('page_code', '')
    if not code:
        return 'ERR|缺 page_code，请先发起授权'
    q = {'page_code': code}
    r = _http('GET', EP_AAC_BY_PAGECODE, query=q)
    if not r['ok']:
        # pending 阶段服务端按未就绪返回（errno 非 0）→ WAIT，不打断轮询
        return 'WAIT|等待浏览器授权确认…'
    d = r['data'] or {}
    aac = d.get('agent_auth_code') or d.get('aac') or ''
    status = str(d.get('status') or '')
    if not aac:
        return 'WAIT|等待浏览器授权确认（%s）' % (status or 'pending')
    return 'OK|%s' % aac


def oauth_token_params(aac, device_id):
    """aac 换 token 查询参数（官方 exchangeReq 字段，纯函数可单测）。"""
    return {
        'agent_auth_code': aac,
        'client_device_id': device_id or '',
        'device_name': DEFAULT_DEVICE_NAME,
        'agent_id': DEFAULT_AGENT_ID,
        'work_dir': DEFAULT_WORK_DIR,
    }


def cmd_quark_oauth_token(aac='', plat='quark'):
    """③ aac 换 token 并落库 → 'ok|...' / 'ERR|...'。
    device_id 取授权会话返回值，与 begin/poll 同会话。"""
    plat = plat or 'quark'
    aac = (aac or '').strip()
    if not aac:
        return 'ERR|缺 agent_auth_code'
    cur = _load_token(plat)
    dev = cur.get('device_id') or _device_id(plat)
    r = _http('GET', EP_AGENT_AUTH_CODE, query=oauth_token_params(aac, dev))
    if not r['ok']:
        return 'ERR|换取 token 失败(errno %s): %s' % (r['errno'], r['msg'][:80])
    d = r['data'] or {}
    tok = d.get('access_token') or ''
    if not tok:
        return 'ERR|token 响应缺 access_token'
    cur.update({
        'access_token': tok,
        'refresh_token': d.get('refresh_token') or '',
        'access_token_expires_at': d.get('access_token_expires_at') or 0,
        'refresh_token_expires_at': d.get('refresh_token_expires_at') or 0,
        'user_id': d.get('user_id') or '',
        'device_id': d.get('device_id') or dev,
        'platform': plat,
    })
    if not _save_token(plat, cur):
        return 'ERR|token 落库失败（私有目录不可写）'
    return 'ok|%s 官方授权完成，token 已安全落库（%d 字节）' % (plat, len(tok))


def cmd_quark_oauth_status(plat='quark'):
    """本地 token 状态 → 'yes|user_id|剩余秒' / 'expired|...' / 'no'。"""
    plat = plat or 'quark'
    d = _load_token(plat)
    tok = d.get('access_token') or ''
    if not tok:
        return 'no'
    exp = int(d.get('access_token_expires_at') or 0)
    left = (exp - now_ms()) // 1000 if exp > 0 else -1
    if exp > 0 and left <= 0:
        return 'expired|%s' % (d.get('user_id') or '')
    return 'yes|%s|%d' % (d.get('user_id') or '', left)


def cmd_quark_oauth_clear(plat='quark'):
    """清除本地 token（不动网页 Cookie，降级路径保留）。"""
    plat = plat or 'quark'
    try:
        p = _token_path(plat)
        if os.path.exists(p):
            os.remove(p)
        return 'ok|已清除 %s 官方授权凭证（网页 Cookie 保留）' % plat
    except Exception as e:
        return 'ERR|清除失败: %s' % e


def _valid_token(plat):
    """取有效 access_token：未授权/过期返回空（触发降级）。"""
    d = _load_token(plat)
    tok = d.get('access_token') or ''
    if not tok:
        return ''
    exp = int(d.get('access_token_expires_at') or 0)
    if exp > 0 and now_ms() >= exp:
        return ''      # 过期不自动 rotate（rotate 需 refresh+device，且互踢后无效），交真机重授权
    return tok


def cmd_quark_open_dlink(fid, plat='quark'):
    """开放平台取直链：Bearer + 签名三头，POST multi_get_download_url {fids}。
    成功 'ok|<download_url>'；失败 'ERR|...'（调用方据此降级网页 Cookie 路线）。"""
    plat = plat or 'quark'
    fid = (fid or '').strip()
    if not fid:
        return 'ERR|fid 为空'
    tok = _valid_token(plat)
    if not tok:
        return 'ERR|官方 token 缺失/过期，需重新授权或降级 Cookie'
    r = _http('POST', EP_MULTI_DLINK, body={'fids': [fid]}, token=tok)
    if not r['ok']:
        return 'ERR|开放平台取链失败(errno %s): %s' % (r['errno'], r['msg'][:80])
    arr = r['data'] if isinstance(r['data'], list) else []
    for it in arr:
        if isinstance(it, dict) and it.get('download_url'):
            return 'ok|%s' % it['download_url']
    return 'ERR|开放平台未返回 download_url'


def sign_probe():
    fixed_tm = 1700000000000
    h = sign_headers('GET', EP_FILE_LIST, tm=fixed_tm)
    expect = hashlib.sha256(('GET&%s&%d&%s' % (EP_FILE_LIST, fixed_tm, SIGN_KEY))
                            .encode('utf-8')).hexdigest()
    return 'ok|%s|%s' % (h['x-pan-token'], 'PASS' if h['x-pan-token'] == expect else 'FAIL')


if __name__ == '__main__':
    print(sign_probe())
