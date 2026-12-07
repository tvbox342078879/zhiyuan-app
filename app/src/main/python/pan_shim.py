"""pan.py 适配层：真身 = 同目录 pan.py（learn-hub 1685 行，原样打包，md5 同源）。

设计：不改 pan.py 一行（它是 CLI 工具，函数收 Namespace、print 输出、sys.exit 退出，
Kotlin 侧无法直接调）。本 shim 把 Kotlin 的字符串接口翻译成对 pan.py 真身能力的调用：
  · save/rm —— 构造 Namespace 调真身 cmd_pan_save/cmd_pan_rm，重定向 stdout 收输出，
               捕获 SystemExit 当返回码（真身的所有踩坑固化：fid 数组/轮询/破坏性门禁全复用）。
  · list/dl/mv —— pan.py 本身没有这些命令（它是分享取料工具，不是"列自己网盘"），
               用真身的 _pan_req + _load_pan_cookie 底层函数按同一套协议实现，三态不折叠。
  · info   —— 复用真身 cmd_pan_info 的列树逻辑。

凭证：复用 pan.py 的 _load_pan_cookie（~/.codebuddy/.<plat>_cookie 或环境变量），
安卓侧由 Kotlin 写 cookie 到 app 私有目录并设 HOME。无凭证时明确报错，不臆造数据。
"""
import contextlib
import io as _io
import json
import os
import sys
import threading
from argparse import Namespace

# v0.5.1：按既定口径——默认网页 Cookie 路线，不自造 OAuth 开放平台通道。
# 参考实现只有网页 Cookie（取链 + Cookie 新鲜度 + 头绑定 + 换链续传 + UA 降级），
# 官方 OAuth 是 v0.4.7 自造的偏离（真机 errno 404 取链失败实证）。设 True 可恢复
# OAuth 优先做对照实验，默认 False 不拖垮网页 Cookie 主路。
OAUTH_FIRST = False

try:
    import pan as _pan           # 真身（同目录 pan.py）
except Exception as _e:          # pragma: no cover
    _pan = None
    _IMPORT_ERR = str(_e)

# ── 通用防劫持（P0.35）：DNS over HTTPS，取链/下载/CAS 三路共用 ──────────────
# 装在此处 = Kotlin 首次调 pan_shim 任一函数即生效；net_guard 替换 urllib 底层
# DNS 解析，真身 pan.py 的 urlopen 也自动被覆盖（DNS 层无差别），pan.py 一行不改。
# 保守：DoH 失败自动退系统 DNS，不成为新单点故障；只换解析 IP，不改任何请求头/
# 登录协议/UA。WebView 账密不走 Python，平台限制无法覆盖（登记例外）。
try:
    import net_guard as _net_guard
    _NET_GUARD_STATUS = _net_guard.install()
except Exception as _e:          # 防劫持是增强，装失败不影响原有能力
    _net_guard = None
    _NET_GUARD_STATUS = 'FAIL|net_guard 安装失败: %s' % type(_e).__name__

# 取链接口 /1/clouddrive/file/download 强校验「夸克 PC 客户端」UA：
# 普通浏览器 UA（含 Chrome 120/131）一律返回 code=23018 download file size limit，
# 与文件实际大小无关（实测 900MB 也报）。换 PC 客户端 UA 后大文件取链通过。
# 来源：公开实现 src/config.js DEFAULT_USER_AGENT，
#       与 clawhub czyyr008/batch-downloader「客户端 UA 绕过 size limit」一致。
# 本 app 只接入 quark，故运行时覆盖真身全局 PAN_UA——不改 pan.py 一行，保持真身同源。
# v0.5.2 按既定口径：UA 精确串对齐标准 QuarkConstants.kt:28-30
# （Electron/18.3.5.12-a038f7b798 ... Channel/pckk_other_ch），替换原第三方
# 公开实现 版本（Electron/18.3.5.4 Channel/395ed7d3）。取链与下载共用本串。
QUARK_PC_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
               'quark-cloud-drive/2.5.20 Chrome/100.0.4896.160 Electron/18.3.5.12-a038f7b798 Safari/537.36 Channel/pckk_other_ch')
if _pan is not None:
    _pan.PAN_UA = QUARK_PC_UA


# P0.37 统一凭证读取：4 家沿用真身 _load_pan_cookie（行为不变）；新增 6 家真身
# _load_pan_cookie 的 else 分支会误读 .quark_cookie（pan.py:458，真身红线不改），
# 故这 6 家改从 cred_store 读各自平台文件，避免"登录存 .123_cookie 取链读 quark"错配。
_EXTRA_PLATS = ('123', '115', '139', 'guangya', 'lanzou', 'ilanzou', 'tianyi', 'ali')


def _load_ck(plat='quark'):
    """取登录态：4 家走真身，6 家走 cred_store（路径正确），缺则 ''. 不改真身一行。"""
    if plat in _EXTRA_PLATS:
        try:
            import cred_store as _cs
            with open(_cs._path(plat), encoding='utf-8') as _f:
                return _f.read().strip()
        except Exception:
            return ''
    return _pan._load_pan_cookie(plat)


def _ready():
    return _pan is not None


def _fid(dir_id):
    """目录 fid 归一化：夸克/UC 根目录 fid 固定是 '0'（见 pan.py --pdir/--to 默认值）。
    历史调用点传过 'root'/'根目录'/'/'，统一映射到 '0'，防止把非法 fid 发给 API
    导致返回空列表被 UI 误显示成『目录为空』。"""
    v = (dir_id or '').strip()
    return '0' if v in ('', 'root', '/', '根目录', '0') else v


# ── 非夸克族平台：列自己网盘 / 取链 真身 ──────────────────────────────
# 证据边界（B-02 三态诚实）：
#  · 百度列目录 = 公开抓包契约（pan.baidu.com/api/list + BDUSS/STOKEN + x-requested-with），
#    字段 fs_id/isdir/size/server_filename 已公开资料交叉验证；本机无真机 cookie，未联调。
#  · 百度取链 = 公开 filemetas?dlink=1 + dlink 302；cookie 路线参数组合查不到完整版，
#    取不到就明确 ERR（UNKNOWN），绝不伪造 download_url。
#  · 迅雷列目录/取链需 x_token（网页 localStorage 的 JWT，不在 cookie）——本 app 只能贴 cookie，
#    拿不到 x_token 就明确 ERR，不臆造；拿到则走 /drive/v1/files 公开契约（OpenList 源）。
# 全程只走 pan.http_get（SSRF 防护），不新开裸请求。

BAIDU_LIST = 'https://pan.baidu.com/api/list'
BAIDU_FILEMETAS = 'https://pan.baidu.com/api/filemetas'
BAIDU_TEMPLATE = 'https://pan.baidu.com/api/gettemplatevariable'
BAIDU_REF = 'https://pan.baidu.com/disk/home?channel=chunlei'
# ── 三路 UA 硬隔离（登录 / 取链 / 下载 / 观看 各走一条，改一路不碰另一路）──────
# 真源：11-24 真机实证「取链 UA 与下载 UA 字符串完全相同（都是 Chrome 120 浏览器 UA）」，
# 那版就是能下的版本（会话 L23600/L23633）。31326 是百度风控码，非"要求 pan.baidu.com"。
# 以下四个常量各自独立命名：调用方只准引用本路常量，改任一路不影响其余三路。
BAIDU_AUTH_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                 '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')  # 登录路（扫码/token）
BAIDU_RESOLVE_UA = BAIDU_AUTH_UA   # 取链路（列目录/取链 filemetas）——独立命名，冻结浏览器 UA
BAIDU_DL_UA = BAIDU_AUTH_UA        # 下载路（CDN 分片下载）——独立命名，回归浏览器 UA（风控不甩锅 UA）
BAIDU_UA = BAIDU_AUTH_UA           # 兼容别名：历史 _xhr/账号函数引用（值不变，登录逻辑零改动）
# 账号信息专用 UA：实测 quota 接口在「仅 BDUSS（扫码落库无 STOKEN）+ Windows UA」时 errno=-6，
# 换 Android UA 即 errno=0 有空间；uinfo/membership 对 UA 不敏感仍正常。
# 公开实现使用 Android UA——用它兼容扫码登录态（只有 BDUSS/BAIDUID）。
BAIDU_ACCOUNT_UA = ('Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 '
                    '(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36')
XUNLEI_API = 'https://api-pan.xunlei.com'


def _xhr(cookie, referer, ua=BAIDU_UA):
    # 百度 web api 风控三件套：Origin + Referer(channel=chunlei) + X-Requested-With，
    # 缺一可能返回 errno=-7/-9（invalid request）。详见 pan.baidu.com 契约交叉验证。
    return {'User-Agent': ua, 'Cookie': cookie, 'Referer': referer,
            'Origin': 'https://pan.baidu.com',
            'x-requested-with': 'XMLHttpRequest'}


def _baidu_bdstoken(ck):
    """从 gettemplatevariable 取 bdstoken（列目录/取链部分接口要）。取不到返回 ''。"""
    try:
        st, pl, _rs = _pan.http_get(BAIDU_TEMPLATE + '?fields=["bdstoken"]',
                                    timeout=20, headers=_xhr(ck, BAIDU_REF))
        if st == 'ok':
            j = json.loads(pl)
            return (j.get('result') or {}).get('bdstoken', '') or ''
    except Exception:
        pass
    return ''


def _baidu_root_fix(d):
    """百度无 fid 概念，根目录是 '/'；Kotlin 传的 '0'/'root' 一律归一为 '/'。"""
    s = (d or '').strip()
    return '/' if s in ('', '0', 'root', '/') else s


def _baidu_my_list(dir_path, ck):
    """列百度自己网盘目录。dir_path 是网盘内路径（根 '/'），返回 TSV。
    真身契约：GET /api/list?dir=<quote(path)>&web=1&order=name&desc=0&num=1000&page=1...
    返回 errno=0 + list[]，字段 fs_id/isdir/size/server_filename/path。

    关键：TSV 首列(id)输出完整路径而非 fs_id——Kotlin loadDir(f.id) 把首列回传
    再列子目录，而百度列目录只认路径；取链时 _baidu_my_dlink 从路径反查 fs_id。
    """
    from urllib.parse import quote
    d = _baidu_root_fix(dir_path)
    q = (f'?order=name&desc=0&showempty=0&web=1&page=1&num=1000'
         f'&dir={quote(d, safe="")}&channel=chunlei&app_id=250528&clienttype=0')
    st, pl, rs = _pan.http_get(BAIDU_LIST + q, timeout=25, headers=_xhr(ck, BAIDU_REF))
    if st != 'ok':
        return 'ERR|百度列目录请求失败: ' + str(rs)[:120]
    try:
        j = json.loads(pl)
    except Exception:
        return 'ERR|百度列目录返回非 JSON: ' + str(pl)[:120]
    if j.get('errno') not in (0, '0'):
        return 'ERR|百度列目录业务失败(errno=%s): %s' % (j.get('errno'), _baidu_errno_hint(j.get('errno')))
    out = []
    for f in (j.get('list') or []):
        is_dir = int(f.get('isdir') or 0) == 1
        name = f.get('server_filename') or f.get('filename') or ''
        full = f.get('path') or ''
        if not full:
            base = '' if d == '/' else d.rstrip('/')
            full = base + '/' + name
        size = 0 if is_dir else int(f.get('size') or 0)
        kind = 'dir' if is_dir else _kind_of(name)
        # 首列用完整路径：列子目录 loadDir(f.id) 回传即可直接用
        out.append(f'{full}\t{name}\t{full}\t{size}\t{kind}')
    return '\n'.join(out)


def _baidu_errno_hint(errno):
    return {
        '-6': '登录态无效/未登录（Cookie 的 BDUSS 失效或缺失，请重新绑定完整 Cookie 或重新扫码）',
        '-7': '目录名错误/无权访问（路径可能不对或无权限，换目录或网络重试）',
        '2': '参数错误/目标路径的父目录不存在或完整路径构造有误（换目录重试）',
        '-8': '文件名非法或已存在（换名字重试）',
        '-12': '分享/目录不可用或出口 IP 被拒（无法判定，换网络重试）',
        '31034': '请求过快，稍后重试', '31064': '账号受限，稍后重试',
    }.get(str(errno), '见 err_no 码')


def _baidu_path_to_fsid(path, ck):
    """由完整路径反查 fs_id：拆父目录+文件名，列父目录按 server_filename 匹配。
    filemetas 只认 fs_id，而 list TSV 首列给的是路径，故下载前需此转换。
    """
    from urllib.parse import quote
    if not path or path == '/':
        return ''
    parent, _, name = path.rpartition('/')
    parent = _baidu_root_fix(parent)
    q = (f'?order=name&desc=0&showempty=0&web=1&page=1&num=1000'
         f'&dir={quote(parent, safe="")}&channel=chunlei&app_id=250528&clienttype=0')
    try:
        st, pl, _rs = _pan.http_get(
            BAIDU_LIST + q, timeout=25,
            headers=_xhr(ck, BAIDU_REF, ua=_dl_spec('baidu').get('resolve_ua') or BAIDU_RESOLVE_UA))
        if st != 'ok':
            return ''
        j = json.loads(pl)
        if j.get('errno') not in (0, '0'):
            return ''
        for f in (j.get('list') or []):
            if (f.get('server_filename') or f.get('filename') or '') == name:
                return str(f.get('fs_id') or '')
    except Exception:
        pass
    return ''


def _baidu_my_dlink(file_ref, ck, plat='baidu'):
    """百度自己网盘文件取 dlink：GET /api/filemetas?fsids=[<id>]&dlink=1&web=1。
    file_ref 是 list TSV 首列（完整路径）；先反查 fs_id（兼容纯 fs_id 直传）。
    dlink 为 302 到 CDN；下载头需带 BDUSS cookie + 百度 UA。取不到明确 ERR。
    plat 参数为统一取链签名（DL_SPECS 查表调用），百度自身不使用。
    """
    fs_id = file_ref
    if file_ref and not str(file_ref).isdigit():
        fs_id = _baidu_path_to_fsid(file_ref, ck)
    if not fs_id:
        return 'ERR|百度取链：无法由路径定位文件 fs_id（文件或目录已变动，无法判定）'
    q = f'?fsids=[{fs_id}]&dlink=1&web=1&needmedia=0'
    # 取链 UA 必须浏览器 UA（filemetas 契约），与下载 UA(pan.baidu.com) 分开。
    st, pl, rs = _pan.http_get(
        BAIDU_FILEMETAS + q, timeout=25,
        headers=_xhr(ck, BAIDU_REF, ua=_dl_spec(plat).get('resolve_ua') or BAIDU_RESOLVE_UA))
    if st != 'ok':
        return 'ERR|AUTH|百度取链请求失败: ' + str(rs)[:120]
    try:
        j = json.loads(pl)
    except Exception:
        return 'ERR|百度取链返回非 JSON: ' + str(pl)[:120]
    if j.get('errno') not in (0, '0'):
        eno = j.get('errno')
        # 登录态类 errno 打 AUTH| → 上层有界自愈；业务类（文件不存在等）不重试
        auth = str(eno) in ('-6', '110', '31034', '21004', '19')
        return 'ERR|%s百度取链业务失败(errno=%s): %s' % (
            'AUTH|' if auth else '', eno, _baidu_errno_hint(eno))
    info = (j.get('info') or [])
    dlink = (info[0].get('dlink') if info else '') or ''
    return dlink or 'ERR|百度未返回 dlink（该文件可能不支持直链，无法判定）'


# ── 百度 App 直链签名算法（公开实现修复包 lib/pan/baidu.js::getAppShareUrl 同款，P0.38）──
# 适用面（三态诚实）：这是"分享文件"的 share/list 播放/下载直链路线，需 shareid/uk/fsid/
#   randsk/BDUSS/uid 六要素；我方 DL_SPECS['baidu'] 走的是"自己网盘" filemetas 取链，
#   两者场景不同、不是替代关系。此处只落地【签名算法 + URL 构造】纯函数（可离线单测
#   对齐公开实现 golden），联网取 uid / 真取链需真 BDUSS，沙箱无法闭合，不写假实现。
# 出处：baidu.js:467-518（双 sha1）、:486（BDUSS 正则）、:501-513（objectToQuery）。
BAIDU_APP_LIST = 'https://pan.baidu.com/share/list'
BAIDU_APP_UA = 'netdisk;P2SP;2.2.91.136;android-android;'   # baidu.js:480
BAIDU_APP_DEVUID = '73CED981D0F186D12BC18CAE1684FFD5|VSRCQTF6W'  # baidu.js:483
_BAIDU_APP_SALT1 = 'ebrcUYiuxaZv2XGu7KIYKxUrqfnOfpDF'       # baidu.js:495
_BAIDU_APP_SALT2 = '11.30.2ae5821440fab5e1a61a025f014bd8972'  # baidu.js:498


def _baidu_app_sha1(s):
    """SHA1 十六进制，等价 CryptoJS.SHA1(s).toString(CryptoJS.enc.Hex)。"""
    import hashlib
    return hashlib.sha1((s or '').encode('utf-8')).hexdigest()


def _baidu_app_bduss(ck):
    """从 cookie 取 BDUSS，对齐公开实现 baidu.js:486 的 /BDUSS=(.+?);/。"""
    import re as _re
    m = _re.search(r'BDUSS=([^;]+)', ck or '')
    return m.group(1) if m else ''


def _baidu_app_sign(bduss, uid, time_ms, devuid=BAIDU_APP_DEVUID):
    """双 sha1 签名：sha1(sha1(BDUSS)+uid+SALT1+time+devuid+SALT2)。

    顺序与常量逐字对齐 baidu.js:492-499；node 原版 golden（BDUSS=TESTBDUSS_s001,
    uid=1100645580551,time=1770000000123）= 757fc2ce0328aaa95c791affc0554613efce9559。"""
    return _baidu_app_sha1(
        _baidu_app_sha1(bduss) + str(uid) + _BAIDU_APP_SALT1 +
        str(time_ms) + devuid + _BAIDU_APP_SALT2)


def _baidu_app_list_url(shareid, uk, fsid, randsk, bduss, uid, time_ms,
                        devuid=BAIDU_APP_DEVUID):
    """构造 share/list App 直链 URL，对齐 baidu.js:501-513 objectToQuery。

    JS encodeURIComponent 与 Python quote 的安全字符一致集：A-Za-z0-9-_.!~*'()；
    devuid 的 '|' 被编码为 %7C（node golden 验证）。纯函数，不发请求。"""
    from urllib.parse import quote
    _safe = "-_.!~*'()"
    rand = _baidu_app_sign(bduss, uid, time_ms, devuid)
    q = (('shareid', shareid), ('uk', uk), ('fid', fsid), ('sekey', randsk),
         ('origin', 'dlna'), ('devuid', devuid), ('clienttype', 1),
         ('channel', 'android_12_zhao_bd-netdisk_1024266h'),
         ('version', '11.30.2'), ('time', str(time_ms)), ('rand', rand))
    return BAIDU_APP_LIST + '?' + '&'.join(
        '%s=%s' % (quote(str(k), safe=_safe), quote(str(v), safe=_safe)) for k, v in q)


def _xunlei_token(ck):
    """迅雷 drive/v1 需 x_token（localStorage JWT），cookie 里通常没有。
    支持三种来源：cookie 中 x_token/token 字段、环境变量 XUNLEI_TOKEN。
    都没有返回 ''（调用方明确 ERR，不臆造）。"""
    import os
    env = (os.environ.get('XUNLEI_TOKEN') or '').strip()
    if env:
        return env
    for part in (ck or '').split(';'):
        if '=' in part:
            k, v = part.split('=', 1)
            if k.strip().lower() in ('x_token', 'token', 'access_token'):
                return v.strip()
    return ''


# P0.95 迅雷 x_token 过期识别（真机 2026-11-28 截图原文）：
#   HTTP 401 {"error":"unauthenticated","error_code":16,
#             "error_details":"...oidc: token is expired (Token Expiry: 2026-11-27 23:04:49 ..."}
# captcha 层已过（能走到 files 拿服务端原文），故这是 Authorization x_token 过期，非 captcha/非 client_id。
# 迅雷 device flow（P0.81:312 dex 铁证）响应仅 access_token/expires_at、无 refresh_token，
# 不能像阿里 P0.71 自动 refresh——只能明确提示重绑，不臆造、不甩 JSON 原文。
def _xunlei_token_expired(raw):
    """仅按服务端原文判 token 过期，不猜。dict/JSON 字符串/纯文本均可。"""
    s = str(raw or '')
    i = s.find('{')
    if i >= 0:
        try:
            j = json.loads(s[i:])
            if str(j.get('error_code') or '') == '16':
                return True
            if str(j.get('error') or '').lower() == 'unauthenticated':
                return True
        except Exception:
            pass
    return any(k in s for k in ('oidc: token is expired', 'token is expired',
                                'unauthenticated', '帐号认证失败', 'error_code":16'))


def _xunlei_jwt_exp(token):
    """解 x_token(JWT) payload.exp → (expired, 过期时间本地串)；非 JWT/解不出 → (False, '')，
    交服务端判定，不折叠成'已过期'。真机 x_token 是网页 localStorage 的 JWT(eyJ...)。"""
    try:
        parts = str(token).split('.')
        if len(parts) < 2:
            return False, ''
        import base64 as _b64
        seg = parts[1] + '=' * (-len(parts[1]) % 4)
        payload = json.loads(_b64.urlsafe_b64decode(seg.encode()).decode('utf-8'))
        exp = int(payload.get('exp') or 0)
        if not exp:
            return False, ''
        import time as _t
        return exp < int(_t.time()), _t.strftime('%Y-%m-%d %H:%M:%S', _t.localtime(exp))
    except Exception:
        return False, ''


# ── P0.94 迅雷 captcha_token 动态申请（公开实现 dex 铁证，2026-11-28）──
# P0.77 曾用 AList 账号密码体系 Xp6vsxz_7IYVw2BB/8.31.0.9726/10盐 申请 captcha，
# 真机 error_code=9 `client_id not match`——captcha 指纹与登录体系不属同一客户端。
# 公开实现 铁证（/tmp/fish_smali_scan.txt:2918573/2918644/2919324/2922943/2922980）：
#   client_id=ZUBzD9J_XPXfn7f7 / client_version=1.10.0.2633 / package=com.xunlei.browser
#   device_id=5505bd0cab8c9469b98e5891d9fb3e0d（固定值，clientinfo 拼接同串 :2919324）
#   UA=ANDROID-com.xunlei.browser/1.10.0.2633 networkType/WIFI appid/22062（:2923xx）
#   9 盐逐轮 md5 前缀 '1.'（:2918573-2918647 filled-new-array v1..v9）
#   captcha action 列自有文件 = 'get:drive/v1/files'（小写无斜杠，:2940376）；
#     分享场景是 'get:/drive/v1/share'（:2923124），两者不同，列目录用前者。
# 盐值绑定 ZUB client——不可与 Xp6/XW 混用（client_id not match 教训）。
_XL_APP_CLIENT_ID = 'ZUBzD9J_XPXfn7f7'
_XL_APP_CLIENT_VER = '1.10.0.2633'
_XL_APP_PACKAGE = 'com.xunlei.browser'
_XL_APP_UA = 'ANDROID-com.xunlei.browser/1.10.0.2633 networkType/WIFI appid/22062'
_XL_DEVICE_ID = '5505bd0cab8c9469b98e5891d9fb3e0d'
_XL_CAPTCHA_ACTION = 'get:drive/v1/files'
_XL_ALGORITHMS = (
    'uWRwO7gPfdPB/0NfPtfQO+71',
    'F93x+qPluYy6jdgNpq+lwdH1ap6WOM+nfz8/V',
    '0HbpxvpXFsBK5CoTKam',
    'dQhzbhzFRcawnsZqRETT9AuPAJ+wTQso82mRv',
    'SAH98AmLZLRa6DB2u68sGhyiDh15guJpXhBzI',
    'unqfo7Z64Rie9RNHMOB',
    '7yxUdFADp3DOBvXdz0DPuKNVT35wqa5z0DEyEvf',
    'RBG',
    'ThTWPG5eC0UBqlbQ+04nZAptqGCdpv9o55A',
)


def _xunlei_captcha_sign(device_id, ts):
    """公开实现 GetCaptchaSign（:2919321-2919413）：clientinfo=client_id+ver+package+device
    +13位毫秒 ts，逐 9 盐 md5-hex 迭代，前缀 '1.'。真源抓包 clientinfo 常量见 :2919324。
    注意 device_id 必须与 body/header 的 X-Device-Id 同一值，否则服务端签名对不上。"""
    import hashlib as _hl
    s = _XL_APP_CLIENT_ID + _XL_APP_CLIENT_VER + _XL_APP_PACKAGE + device_id + str(ts)
    for alg in _XL_ALGORITHMS:
        s = _hl.md5((s + alg).encode('utf-8')).hexdigest()
    return '1.' + s


def _xunlei_jwt_uid(token):
    """从 access_token(JWT) payload 取 user_id；非 JWT/解不出返回 ''（不猜）。"""
    import base64 as _b64
    try:
        parts = str(token).split('.')
        if len(parts) < 2:
            return ''
        p = parts[1]
        p += '=' * (-len(p) % 4)
        d = json.loads(_b64.urlsafe_b64decode(p.encode()))
        for k in ('user_id', 'uid', 'userid', 'sub'):
            if d.get(k):
                return str(d[k])
    except Exception:
        pass
    return ''


def _xunlei_uid(token, device_id):
    """user_id：① JWT payload ② GET /v1/user/me（Bearer）。都失败返回 ''。"""
    uid = _xunlei_jwt_uid(token)
    if uid:
        return uid
    hdr = {'User-Agent': _XL_APP_UA,
           'Authorization': token if str(token).lower().startswith('bearer ') else ('Bearer ' + token),
           'x-device-id': _XL_DEVICE_ID, 'x-client-id': _XL_APP_CLIENT_ID,
           'x-client-version': _XL_APP_CLIENT_VER, 'Referer': 'https://pan.xunlei.com/'}
    st, pl, _rs = _pan.http_get('https://xluser-ssl.xunlei.com/v1/user/me',
                                timeout=20, headers=hdr, err_body=True, return_status=True)
    if st == 'ok':
        try:
            payload = pl[1] if isinstance(pl, tuple) else pl
            d = json.loads(payload)
            for k in ('user_id', 'userID', 'sub', 'uid'):
                if d.get(k):
                    return str(d[k])
        except Exception:
            pass
    return ''


def _xunlei_list_ctoken(token, device_id):
    """列目录前申请 captcha_token：POST /v1/shield/captcha/init。
    公开实现 铁证（:2922943-2923156）：body 五字段 action/captcha_token/client_id/
    device_id/meta + redirect_uri，meta 四字段 timestamp/captcha_sign/client_version/
    package_name（无 user_id）。header 三指纹头 + UA 用同一 ZUB 体系，不混 Xp6/XW。
    返回 (ctoken, err)；err 非空=失败（带服务端原文），调用方据此明确提示。"""
    import time as _t
    ts = str(int(_t.time() * 1000))
    meta = {'timestamp': ts, 'captcha_sign': _xunlei_captcha_sign(device_id, ts),
            'client_version': _XL_APP_CLIENT_VER, 'package_name': _XL_APP_PACKAGE}
    body = {'action': _XL_CAPTCHA_ACTION, 'captcha_token': '',
            'client_id': _XL_APP_CLIENT_ID, 'device_id': device_id,
            'meta': meta, 'redirect_uri': 'xlaccsdk01://xunlei.com/callback?state=harbor'}
    hdr = {'User-Agent': _XL_APP_UA, 'accept': 'application/json;charset=UTF-8',
           'Content-Type': 'application/json', 'x-device-id': device_id,
           'x-client-id': _XL_APP_CLIENT_ID, 'x-client-version': _XL_APP_CLIENT_VER,
           'Origin': 'https://pan.xunlei.com', 'Referer': 'https://pan.xunlei.com/'}
    url = 'https://xluser-ssl.xunlei.com/v1/shield/captcha/init'
    st, pl, rs = _pan.http_get(url, timeout=25, method='POST',
                               data=json.dumps(body).encode('utf-8'),
                               headers=hdr, err_body=True, return_status=True)
    if st != 'ok':
        code, raw = (pl if isinstance(pl, tuple) else (rs, ''))
        return '', 'captcha/init HTTP %s: %s' % (code, str(raw)[:200])
    payload = pl[1] if isinstance(pl, tuple) else pl
    try:
        d = json.loads(payload)
    except Exception:
        return '', 'captcha/init 非 JSON: %s' % str(payload)[:200]
    if str(d.get('url') or ''):
        return '', 'captcha/init 需人工验证: %s' % str(d.get('url'))[:200]
    ct = str(d.get('captcha_token') or '')
    if not ct:
        return '', 'captcha/init 未返回 captcha_token: %s' % str(d)[:200]
    return ct, ''


def _xunlei_my_list(parent_id, ck):
    token = _xunlei_token(ck)
    if not token:
        return 'ERR|迅雷需要 x_token（网页 localStorage 的 JWT），当前 cookie 里没有；请把 x_token 一并贴入或设 XUNLEI_TOKEN'
    # P0.95：请求前 JWT 本地预检——x_token 已过期则快速失败并明确引导重绑，
    # 不浪费一次 captcha/init 申请；迅雷无 refresh_token，服务端也救不了，重绑是唯一出路。
    _expired, _exp_s = _xunlei_jwt_exp(token)
    if _expired:
        return ('AUTH|迅雷登录态 x_token 已于 %s 过期；迅雷 OAuth 无 refresh_token 无法自动续期，'
                '请在云盘页点「重绑」重新扫码授权（真机 2026-11-28 原文 error_code=16 token is expired）' % _exp_s)
    # P0.67：真机 401 原文 `invalid auth header`——OAuth 网关要求 Authorization: Bearer <token>。
    # CAS 路径存的是 OAuth access_token（被错贴 x_token 标签），补 Bearer 前缀对齐 AList/官方网关。
    auth = token if token.lower().startswith('bearer ') else ('Bearer ' + token)
    # P0.69 真机 400 `device_id is empty` 根因：Request 硬校验 x-device-id(32位)/x-client-id/
    # x-client-version 三头。P0.94 全部改公开实现 ZUB 体系铁证——device_id 用固定值
    # 5505bd0c...（与 captcha 签名/clientinfo 同一值，dex :2919324/2922980），
    # 三头 client_id/ver 走 _XL_* 常量；此前 Xp6/md5 自造 device 与 captcha 不同源 →
    # 真机 client_id not match。：captcha_token 仍动态申请，失败带原文不猜。
    _did = _XL_DEVICE_ID
    _ct, _ct_err = _xunlei_list_ctoken(token, _did)
    if _ct_err:
        return 'ERR|迅雷 captcha 申请失败：' + _ct_err
    hdr = {'User-Agent': _XL_APP_UA, 'Authorization': auth,
           'x-device-id': _did, 'x-client-id': _XL_APP_CLIENT_ID,
           'x-client-version': _XL_APP_CLIENT_VER,
           'X-Captcha-Token': _ct, 'Referer': 'https://pan.xunlei.com/', 'Content-Type': 'application/json'}
    from urllib.parse import quote
    q = (f'/drive/v1/files?space=&parent_id={quote(parent_id or "", safe="")}'
         f'&limit=100&page_token=')
    st, pl, rs = _pan.http_get(XUNLEI_API + q, timeout=25, headers=hdr,
                               err_body=True, return_status=True)
    code, raw = (pl if isinstance(pl, tuple) else (200, pl)) if st == 'ok' else (
        (pl if isinstance(pl, tuple) else (rs, '')))
    _LAST_LIST_RAW['url'] = (XUNLEI_API + q).split('?')[0]
    _LAST_LIST_RAW['body'] = str(raw)[:600]
    if st != 'ok':
        # P0.95：401 + 服务端 token is expired 原文 → 认证态过期，明确引导重绑，不甩 JSON 原文。
        if str(code) == '401' or _xunlei_token_expired(raw):
            _detail = ''
            _expired2, _exp_s2 = _xunlei_jwt_exp(token)
            if _exp_s2:
                _detail = '（x_token exp=%s）' % _exp_s2
            return ('AUTH|迅雷登录态 x_token 已过期%s；迅雷 OAuth 无 refresh_token 无法自动续期，'
                    '请在云盘页点「重绑」重新扫码授权。服务端原文：%s' % (_detail, str(raw)[:180]))
        return 'ERR|迅雷列目录请求失败 HTTP %s: %s' % (code, str(raw)[:250])
    payload = pl[1] if isinstance(pl, tuple) else pl
    try:
        j = json.loads(payload)
    except Exception:
        return 'ERR|迅雷列目录返回非 JSON: ' + str(payload)[:250]
    out = []
    for f in (j.get('files') or []):
        is_dir = 'folder' in str(f.get('kind') or '')
        fid = str(f.get('id') or '')
        name = f.get('name') or ''
        size = 0 if is_dir else int(f.get('size') or 0)
        kind = 'dir' if is_dir else _kind_of(name)
        out.append(f'{fid}\t{name}\t{name}\t{size}\t{kind}')
    return '\n'.join(out)


def _xunlei_my_dlink(fid, ck, plat='xunlei'):
    token = _xunlei_token(ck)
    if not token:
        return 'ERR|AUTH|迅雷取链需要 x_token（当前 cookie 没有）'
    hdr = {'User-Agent': BAIDU_UA, 'Authorization': token,
           'Referer': 'https://pan.xunlei.com/'}
    st, pl, rs = _pan.http_get(XUNLEI_API + f'/drive/v1/files/{fid}?space=',
                               timeout=25, headers=hdr)
    if st != 'ok':
        return 'ERR|AUTH|迅雷取链请求失败: ' + str(rs)[:120]
    try:
        j = json.loads(pl)
    except Exception:
        return 'ERR|迅雷取链返回非 JSON: ' + str(pl)[:120]
    url = j.get('WebContentLink') or ''
    if not url:
        for m in (j.get('Medias') or []):
            url = ((m.get('Link') or {}).get('URL') or '')
            if url:
                break
    return url or 'ERR|迅雷未返回下载地址（无法判定）'


def _merge_cookie_freshness(plat, ck, setcookies):
    """v0.5.0 参考实现 Cookie 新鲜度合并（QuarkApi.kt:44-73/806-814）：
    取链响应下发的 __puus/__pus 合并回凭证文件，下次下载带上新鲜值。
    三态：合并有变化才写回；写回失败静默（不影响本次下载）；非 quark/uc 不处理。
    沙箱无真账号，端到端能否续命无法验证——只做可证的合并逻辑。"""
    if plat not in ('quark', 'uc') or not setcookies:
        return ck
    try:
        import dl_engine as _de
        import cred_store as _cs
        merged = _de.merge_from_setcookies(ck, setcookies)
        if merged and merged != ck:
            _cs.save(plat, merged)   # 有变化才写回，失败由 cred_store 内部吞
            return merged
    except Exception:
        pass
    return ck


def download_ve(plat):
    """原生 file/download 的 ve 口径（v0.6.7 参考实现实证，按平台切）：
    UC=1.6.1（UCConstants.kt:116 CLOUD_DOWNLOAD_URL）、夸克=3.23.2（QuarkConstants.kt:63）。
    此前两处入口写死 3.23.2，UC 实际发的是夸克口径 —— 很可能是换片/降级的真因。"""
    return '1.6.1' if plat == 'uc' else '3.23.2'


def _quark_my_dlink(file_id, ck, plat='quark'):
    """夸克/UC 统一取链（同 API 体系）：/1/clouddrive/file/download。
    取链失败多为登录态/出口问题，打 AUTH| 让上层有界重试一次。
    v0.5.0：用 cookie-aware 请求读响应 Set-Cookie，合并 __puus/__pus 新鲜度回写凭证。
    v0.5.2 按既定口径：query 对齐 QuarkConstants.kt:63（补 sys=win32&ve=3.23.2、去空 uc_param_str）。
    v0.6.7：ve 按平台切（UC=1.6.1），所有文件/平台统一走这条指向文件本身的通道。"""
    path = '/1/clouddrive/file/download?pr=ucpro&fr=pc&sys=win32&ve=3.23.2'
    path = path.replace('ve=3.23.2', 've=' + download_ve(plat))
    # cookie-aware 取链只在真身具备该能力时走；mock/旧真身缺能力直接降级 _pan_req（零回归）
    _caware = getattr(_pan, 'http_get_cookie_aware', None)
    _pf = ((getattr(_pan, 'PAN_PLATFORMS', {}) or {}).get(plat)
           or (getattr(_pan, 'PAN_PLATFORMS', {}) or {}).get('quark') or {})
    d = None
    if callable(_caware) and _pf.get('api') and _pf.get('pr'):
        url = _pf['api'] + path.replace('pr=ucpro', 'pr=' + _pf['pr'])
        hdr = {'User-Agent': getattr(_pan, 'PAN_UA', 'Mozilla/5.0'),
               'Referer': _pf.get('referer', 'https://pan.quark.cn/')}
        if ck:
            hdr['Cookie'] = ck
        body = json.dumps({'fids': [file_id]}).encode()
        try:
            _st, _pl, _rs, _sc = _caware(
                url, timeout=30, headers=hdr, method='POST', data=body, err_body=True)
            if _st == 'ok':
                d = json.loads(_pl)
                _merge_cookie_freshness(plat, ck, _sc)
        except Exception:
            d = None
    if d is None:
        # 降级回原 _pan_req（cookie-aware 缺能力/失败，保底不丢功能）
        ok, d = _pan._pan_req(path, {'fids': [file_id]}, platform=plat, cookie=ck)
        if not ok:
            return 'ERR|AUTH|取直链失败（登录态/网络）: ' + str(d)[:120]
    data = (d.get('data') or [])
    if not data:
        return 'ERR|未返回直链（文件可能需 pwd_id/stoken，走分享下载）'
    url = data[0].get('download_url') or ''
    return url or 'ERR|download_url 为空'


# ── P0.36 新增 6 家取链 resolver（全量取证端点 @取链端点取证报告 第二部分）──
# 诚实边界：我方这 6 家无登录通道/列目录，取链需登录态(token/Cookie)或 JS 动态参数。
# resolver 用真实端点尝试，前置条件不满足时返回明确 ERR（不臆造直链、不伪装成功）。
# 登录问题解决后把凭证接进 ck 即激活，无需改取链逻辑。
def _share_key(ref, pat):
    """从 file_ref（分享链接/标识）提取 key，取不到返回 ''。"""
    import re as _re
    m = _re.search(pat, str(ref or ''))
    return m.group(1) if m else ''


def _ref_obj(file_ref):
    """统一取链参数契约：file_ref 可为 JSON（结构化分享元数据）或裸串（兼容旧调用）。
    JSON 字段对齐标准 ShareFile：fid/token(fidToken)/size/name/shareKey/receiveCode/userId/linkId。"""
    import json as _json
    s = str(file_ref or '').strip()
    if s.startswith('{'):
        try:
            o = _json.loads(s)
            if isinstance(o, dict):
                return o
        except Exception:
            pass
    return {'fid': s}


def _123_decode_url(u):
    """123 DownloadURL 解码（参考实现 Pan123Api.kt:805-821，离线可验证）：
    形态1 整段 base64；形态2 download-v2?params=<base64url>。解不出返回原串交上层判。"""
    import base64 as _b64
    s = (u or '').strip()
    if '://' not in s:
        try:
            raw = _b64.b64decode(s + '=' * (-len(s) % 4))
            d = raw.decode('utf-8', 'replace')
            return d if d.lower().startswith('http') else s
        except Exception:
            return s
    if 'params=' in s:
        p = s.split('params=', 1)[1].split('&', 1)[0]
        try:
            return _b64.b64decode(p + '=' * (-len(p) % 4)).decode('utf-8', 'replace')
        except Exception:
            return s
    return s


def _123_my_dlink(file_ref, ck, plat='123'):
    """123 云盘取链（参考实现 Pan123Api.kt:244-280）。需 ShareKey + file.fid + S3KeyFlag|Etag + Bearer token。
    fidToken 编码 'S3KeyFlag|Etag|StorageNode'（参考实现 :774-792）；DownloadURL 走 base64 解码（:805）。
    端点/bodies 与参考实现对齐；真机凭证下验证，缺参返回明确 ERR 不假绿。"""
    import json as _json
    ref = _ref_obj(file_ref)
    key = ref.get('shareKey') or _share_key(file_ref, r'([A-Za-z0-9_-]{8,})$') or str(file_ref or '')
    fid = ref.get('fid') or ''
    tok = ref.get('token') or ''
    parts = (tok.split('|') + ['', '', ''])[:3]
    s3flag, etag = parts[0], parts[1]
    hdr = {'User-Agent': 'Dart/3.12 (dart:io)', 'Content-Type': 'application/json;charset=UTF-8',
           'platform': 'android', 'version': '39'}
    if ck:
        hdr['Authorization'] = 'Bearer ' + ck
    body = {'ShareKey': key, 'platform': 'android', 'version': 39}
    if fid:
        body['FileID'] = fid
    if s3flag:
        body['S3KeyFlag'] = s3flag
    if etag:
        body['Etag'] = etag
    if ref.get('size'):
        body['Size'] = int(ref['size'])
    st, pl, rs = _pan.http_get('https://www.123pan.com/b/api/share/download/info',
                               timeout=20, method='POST', data=_json.dumps(body).encode(), headers=hdr)
    if st == 'ok':
        try:
            j = _json.loads(pl); data = j.get('data') or {}
            url = data.get('DownloadURL') or data.get('DownloadUrl') or j.get('DownloadUrl')
            if url:
                return _123_decode_url(str(url))
        except Exception:
            pass
    return ('ERR|123 取链需登录 Bearer + ShareKey/FileID/S3KeyFlag/Etag（结构化 file_ref）: '
            + str(rs)[:50])


def _115_my_dlink(file_ref, ck, plat='115'):
    """115 取链（参考实现 Pan115Api.kt:600-666）：优先 proapi 电脑端加密通道（支持大文件，绕 50029），
    失败回退 webapi 明文。加密用 pan115_crypto（独立 Python 实现，零 AGPL 传染）。
    参数从结构化 file_ref 取 share_code/receive_code/file_id/user_id；缺凭证明确 ERR。"""
    import json as _json
    import time as _time
    ref = _ref_obj(file_ref)
    share_code = ref.get('shareCode') or ref.get('share_code') or \
        _share_key(file_ref, r'115\.com/s/([A-Za-z0-9]+)') or str(file_ref or '')
    receive_code = ref.get('receiveCode') or ref.get('receive_code') or ''
    file_id = ref.get('fid') or ''
    user_id = ref.get('userId') or ref.get('user_id') or ''
    if not ck:
        return 'ERR|115 取链需登录 Cookie（cred_store 凭证），当前未登录'
    ua = 'Mozilla/5.0 115Browser/36.0.1'
    referer = 'https://115.com/'
    # 优先：电脑端加密通道（参考实现 :608-646）
    if file_id:
        try:
            import pan115_crypto as _c115
            key = _c115.new_key()
            payload = _json.dumps({'share_code': share_code,
                                   'receive_code': receive_code, 'file_id': file_id})
            encoded = _c115.encode(payload, key)
            ts = int(_time.time())
            hdr = {'User-Agent': ua, 'Referer': referer, 'Cookie': ck,
                   'Content-Type': 'application/x-www-form-urlencoded'}
            st, pl, rs = _pan.http_get(
                'https://proapi.115.com/app/share/downurl?t=%d' % ts,
                timeout=25, method='POST',
                data=('data=' + __import__('urllib.parse', fromlist=['quote']).quote(encoded)).encode(),
                headers=hdr)
            if st == 'ok':
                j = _json.loads(pl)
                raw = j.get('data') or ''
                if raw:
                    info = _json.loads(_c115.decode(raw, key))
                    url = ((info.get('url') or {}).get('url') or info.get('file_url_302')
                           or info.get('file_url') or '')
                    if url:
                        return str(url)
        except Exception:
            pass  # 加密通道失败 → 回退明文（参考实现同策略）
    # 回退：webapi 明文（参考实现 :648-666），需 user_id
    if not user_id:
        return 'ERR|115 加密通道未返回直链，且缺 user_id 无法回退明文通道'
    q = ('https://webapi.115.com/share/downurl?dl=1'
         '&user_id=%s&share_code=%s&file_id=%s' % (user_id, share_code, file_id))
    if receive_code:
        q += '&receive_code=' + receive_code
    st, pl, rs = _pan.http_get(q, timeout=20,
                               headers={'User-Agent': ua, 'Referer': referer, 'Cookie': ck})
    if st == 'ok':
        try:
            j = _json.loads(pl); data = j.get('data') or {}
            url = data.get('file_url_302') or data.get('file_url')
            if url:
                return str(url)
        except Exception:
            pass
    return 'ERR|115 取链失败（加密通道+明文通道均未返回直链）: ' + str(rs)[:50]


def _lanzou_acw_sc_v2(arg1):
    """蓝奏 acw_sc__v2 反爬 Cookie（参考实现 LanzouApi.kt:216-237 逐指令 port，纯字符串运算）。

    分享页返回 40 位 hex arg1 → 固定位置表重排 → 与 40 位 mask 逐字节 XOR → 40 位 hex。
    零 JS、零第三方。可离线向量验证（self_check）。
    """
    pos = (15,35,29,24,33,16,1,38,10,9,19,31,40,27,22,23,25,13,6,11,
           39,18,20,8,14,21,32,26,2,30,7,4,17,5,3,28,34,37,12,36)
    mask = '3000176000856006061501533003690027800375'
    s = str(arg1 or '')
    if len(s) < 40:
        return ''
    q = [''] * len(pos)
    for x in range(min(len(s), 40)):
        for z in range(len(pos)):
            if pos[z] == x + 1:
                q[z] = s[x]
    u = ''.join(q)
    out = []
    for i in range(0, 40, 2):
        try:
            a = int(u[i:i+2], 16); b = int(mask[i:i+2], 16)
            out.append('%02x' % (a ^ b))
        except ValueError:
            return ''
    return ''.join(out)


def _lanzou_ajax_params(html):
    """从蓝奏下载页 HTML 解析 downprocess 参数（参考实现 LanzouApi.kt:657-680 data 对象/固定变量名双路）。

    返回 dict：至少含 sign；无密码补 signs/websignkey/websign/kd/ves。
    """
    import re as _re
    h = str(html or '')
    def _js(name):
        m = _re.search(r"(?:var\s+)?%s\s*=\s*['\"]([^'\"]+)['\"]" % _re.escape(name), h)
        return m.group(1) if m else None
    def _inp(name):
        m = _re.search(r"""name\s*=\s*['\"]%s['\"][^>]*value\s*=\s*['\"]([^'\"]*)['\"]""" % _re.escape(name), h, _re.I)
        return m.group(1) if m else None
    sign = _js('wp_sign') or _js('sign') or _inp('sign')
    if not sign:
        return None
    fields = {'action': 'downprocess', 'sign': sign}
    key = _js('ajaxdata') or _js('websignkey') or _inp('websignkey') or ''
    fields['signs'] = _js('signs') or key
    fields['websignkey'] = key
    fields['websign'] = _js('websign') or ''
    fields['kd'] = _js('kdns') or '1'
    fields['ves'] = '1'
    return fields


def _139_encrypt_body(plaintext, key=b'PVGDwmcvfs1uV3d1'):
    """139 分享接口 AES-CBC 加密（参考实现 C139Api.kt:131-138：IV(16B) 随机前置 + PKCS7 → base64）。"""
    import os as _os
    import pan_aes as _aes
    iv = _os.urandom(16)
    raw = plaintext.encode('utf-8') if isinstance(plaintext, str) else bytes(plaintext)
    ct = _aes.cbc_encrypt(key, iv, _aes.pkcs7_pad(raw))
    return _aes.b64e(iv + ct)


def _139_decrypt_body(b64, key=b'PVGDwmcvfs1uV3d1'):
    """139 响应解密：base64 → IV 前置分离 → AES-CBC 解密 → 去 PKCS7 → UTF-8。"""
    import pan_aes as _aes
    raw = _aes.b64d(b64)
    if len(raw) < 32:
        return ''
    pt = _aes.cbc_decrypt(key, raw[:16], raw[16:])
    return _aes.pkcs7_unpad(pt).decode('utf-8', 'replace')


def _ilanzou_aes_timestamp(key=b'lanZouY-disk-app'):
    """蓝奏优享 timestamp = AES-ECB(PKCS7(毫秒时间戳字符串)) hex 小写（参考实现 ILanzouApi buildUrl L11230-11238）。"""
    import time as _time
    import pan_aes as _aes
    ms = str(int(_time.time() * 1000)).encode('ascii')
    return _aes.ecb_encrypt(key, _aes.pkcs7_pad(ms)).hex()


def _139_my_dlink(file_ref, ck, plat='139'):
    """139 取链（参考实现 C139Api.getShareDownloadLink L370-405 port）。

    ck = Authorization（Basic base64(pc:账号:authToken)）；file_ref = linkID（或携带 coID 的 JSON）。
    请求体 AES-CBC 加密（IV 前置），端点 dlFromOutLinkV3 → data.redrUrl（OBS 900s 直链）。
    需真实 coID（列目录 Step1 得到）——无 coID 时明确 UNKNOWN，不造假。
    """
    import json as _json
    if not ck:
        return 'ERR|139 取链需 Authorization 登录态（Basic base64(pc:账号:authToken)）'
    ref = _ref_obj(file_ref)
    link_id = str(ref.get('linkID') or ref.get('linkId') or (file_ref if isinstance(file_ref, str) and file_ref.isdigit() else ''))
    co_id = str(ref.get('coID') or ref.get('coId') or '')
    # 账号从 Authorization 解出（参考实现 accountFromAuthorization L120-126）
    account = ''
    try:
        import base64 as _b64
        dec = _b64.b64decode(ck.replace('Basic', '').strip()).decode('utf-8', 'replace')
        account = dec.split(':')[1] if ':' in dec else ''
    except Exception:
        pass
    if not link_id or not account:
        return 'ERR|139 取链缺 linkID 或账号（Authorization 解不出 pc:账号:authToken），需真机取证 coID'
    req = {'account': account, 'linkID': link_id,
           'coIDLst': {'item': [co_id] if co_id else []},
           'commonAccountInfo': {'account': account, 'accountType': 1}}
    plain = _json.dumps({'dlFromOutLinkReqV3': req}, ensure_ascii=False)
    body = _139_encrypt_body(plain)
    hdr = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://yun.139.com/',
           'Authorization': ck, 'Content-Type': 'application/json;charset=UTF-8',
           'hcy-cool-flag': '1', 'type-factory': '0'}
    st, pl, rs = _pan.http_get('https://share-kd-njs.yun.139.com/yun-share/richlifeApp/devapp/IOutLink/dlFromOutLinkV3',
                               timeout=20, method='POST', headers=hdr, data=body.encode())
    if st == 'ok':
        try:
            txt = pl if isinstance(pl, str) else pl.decode('utf-8', 'replace')
            j = _json.loads(txt)
            data = j.get('data') or {}
            url = data.get('redrUrl') or data.get('url')
            if url:
                return str(url)
            return 'UNKNOWN|139 取链响应无 redrUrl（需真机 coID/账号态）: ' + str(j.get('desc') or j.get('resultCode') or '')[:50]
        except Exception:
            # 响应也可能是同密钥加密的 base64
            try:
                dec = _139_decrypt_body(pl.strip() if isinstance(pl, str) else pl.decode())
                j = _json.loads(dec)
                url = (j.get('data') or {}).get('redrUrl')
                if url:
                    return str(url)
            except Exception:
                pass
    return 'ERR|139 取链失败（需真机 coID/账号态）: ' + str(rs)[:60]


def _guangya_my_dlink(file_ref, ck, plat='guangya'):
    """光雅取链（GuangYaApi @L0037738 分享需先 get_share_access_token）。需 Authorization。"""
    import json as _json
    if not ck:
        return 'ERR|光雅取链需登录 Authorization，当前无光雅登录通道（未就绪）'
    hdr = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://www.guangyapan.com/',
           'Authorization': ck, 'Content-Type': 'application/json'}
    st, pl, rs = _pan.http_get('https://api.guangyapan.com/userres/v1/get_share_download_url',
                               timeout=20, method='POST', headers=hdr,
                               data=_json.dumps({'shareId': str(file_ref or '')}).encode())
    if st == 'ok':
        try:
            j = _json.loads(pl)
            for k in ('signedURL', 'signedUrl', 'downloadUrl', 'download_url', 'url', 'cdnUrl'):
                if j.get(k):
                    return str(j[k])
        except Exception:
            pass
    return 'ERR|光雅取链缺分享凭证/参数，等登录解决: ' + str(rs)[:60]


def _lanzou_my_dlink(file_ref, ck, plat='lanzou'):
    """蓝奏取链（参考实现 LanzouApi.getShareDownloadLink L610-705 port）。

    分享页 → 命中 acw_sc__v2 校验页则算 Cookie 重放 → 解析 downprocess 参数对象 →
    ajaxm.php 提交 → dom/url → CDN 直链。acw_sc__v2 算法已离线落地；参数解析双路
    （data 对象 / 固定变量名）。强依赖真机页面结构与提取码，失败如实 UNKNOWN。
    """
    import re as _re
    import json as _json
    from urllib.parse import urlparse as _urlparse
    url = str(file_ref or '')
    ref = _ref_obj(file_ref)
    pwd = str(ref.get('code') or ref.get('pwd') or ref.get('password') or '')
    if not url.startswith('http'):
        url = 'https://pan.lanzoui.com/' + url
    origin = 'https://' + _urlparse(url).netloc
    hdr = {'User-Agent': 'Mozilla/5.0', 'Referer': url}
    st, html, rs = _pan.http_get(url, timeout=15, headers=hdr)
    if st != 'ok':
        return 'ERR|蓝奏分享页不可达: ' + str(rs)[:60]
    html = html if isinstance(html, str) else html.decode('utf-8', 'replace')
    # ① acw_sc__v2 人机校验页：arg1 → Cookie → 重放（参考实现 L165-172）
    arg1 = _re.search(r"arg1\s*=\s*['\"]([0-9A-Fa-f]{40})['\"]", html)
    if arg1:
        cookie = _lanzou_acw_sc_v2(arg1.group(1))
        if cookie:
            hdr['Cookie'] = 'acw_sc__v2=' + cookie
            st, html, rs = _pan.http_get(url, timeout=15, headers=hdr)
            if st != 'ok':
                return 'ERR|蓝奏 acw_sc__v2 重放失败: ' + str(rs)[:50]
            html = html if isinstance(html, str) else html.decode('utf-8', 'replace')
    # ② 文件页 ajaxm.php?file=ID（目录分享要先进入文件自己的页面；此处从当前页抓）
    file_id = (_re.search(r'(?:ajaxm|ajaxfile)\.php\?file=(\d+)', html)
               or _re.search(r"(?i)\b(?:f_id|fid)\s*=\s*['\"]?(\d+)", html)
               or _re.search(r'file=(\d+)', html))
    if not file_id:
        return 'UNKNOWN|蓝奏分享页未取到 file id（目录分享需真机进入文件页）'
    # ③ downprocess 参数
    fields = _lanzou_ajax_params(html)
    if not fields:
        return 'UNKNOWN|蓝奏下载页缺 sign（需真机确认页面结构/提取码）；fid=%s' % file_id.group(1)
    if pwd:
        fields['p'] = pwd; fields['kd'] = '1'
    ajax_url = origin + '/ajaxm.php?file=' + file_id.group(1)
    form = '&'.join('%s=%s' % (k, _pan.urllib.parse.quote(str(v))) for k, v in fields.items())
    hdr['Content-Type'] = 'application/x-www-form-urlencoded'
    hdr['X-Requested-With'] = 'XMLHttpRequest'
    st2, pl2, rs2 = _pan.http_get(ajax_url, timeout=15, method='POST', headers=hdr, data=form.encode())
    if st2 != 'ok':
        return 'ERR|蓝奏 downprocess 请求失败: ' + str(rs2)[:50]
    try:
        j = _json.loads(pl2)
        if int(j.get('zt', -1)) != 1:
            return 'UNKNOWN|蓝奏 downprocess 未通过（zt=%s，检查提取码）: %s' % (j.get('zt'), str(j.get('inf'))[:40])
        dom, rel = j.get('dom'), j.get('url')
        if dom and rel and not rel.startswith(('http', '/')):
            return str(dom).rstrip('/') + '/file/' + rel
        return str(j.get('url') or '') or 'UNKNOWN|蓝奏响应无直链'
    except Exception:
        return 'UNKNOWN|蓝奏 downprocess 响应解析失败: ' + str(pl2)[:50]


def _ilanzou_my_dlink(file_ref, ck, plat='ilanzou'):
    """蓝奏优享取链（参考实现 ILanzouApi:72-96 + buildUrl L11147-11238 port）。

    需 appToken(uuid) 登录态；timestamp = AES-ECB(毫秒, key lanZouY-disk-app) hex。
    无 appToken/uuid 时明确需真机凭证，不造假。
    """
    import json as _json
    url = str(file_ref or '')
    ref = _ref_obj(file_ref)
    if not url.startswith('http'):
        return 'ERR|蓝奏优享取链需完整分享 URL'
    app_token = str(ref.get('appToken') or ref.get('token') or ck or '')
    uuid = str(ref.get('uuid') or '')
    if not app_token or not uuid:
        return 'ERR|蓝奏优享取链需 appToken+uuid 登录态（真机先走 unproved/getUuid + unproved/login）'
    ts = _ilanzou_aes_timestamp()
    from urllib.parse import quote as _q
    q = 'url=%s&enable=1&uuid=%s&devCode=%s&devType=6&timestamp=%s&appToken=%s' % (
        _q(url, safe=''), _q(uuid, safe=''), _q(uuid, safe=''), _q(ts, safe=''), _q(app_token, safe=':/'))
    hdr = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://www.ilanzou.com/'}
    st, pl, rs = _pan.http_get('https://apis.ilanzou.com/unproved/file/redirect?' + q,
                               timeout=15, headers=hdr)
    if st == 'ok':
        try:
            j = _json.loads(pl); u = (j.get('data') or {}).get('url')
            if u:
                return str(u)
            return 'UNKNOWN|蓝奏优享 redirect 无直链: ' + str(j.get('msg') or '')[:50]
        except Exception:
            pass
    return 'ERR|蓝奏优享 redirect 失败（需真机 appToken/uuid）: ' + str(rs)[:50]


# ── 天翼云盘取链（公开实现 PanTianyi + merge/b/l::h 逐指令取证，P0.39）──────────
# 出处：/workspace 公开实现 取证报告 ali_tianyi_forensics.md §3.2（40 条有出处）
#   · 取链 GET api.cloud.189.cn/open/file/getFileDownloadUrl.action
#       ?fileId=<id>&dt=1&shareId=<shareId>
#   · 签名原文 AccessToken=<token>&Timestamp=<ms>&dt=1&fileId=<id>&shareId=<shareId>
#     → MD5 32 位小写（merge/m/I::a）；头 accesstoken/timestamp/signature/sign-type=1
#   · ck 需含 accessToken + Cookie（公开实现从 /cloud189.txt 读，我方从凭证串解析）
# 边界：无登录凭证/accessToken 时返回明确 ERR，不臆造直链；扫码/账密登录另案。
TIANYI_DL_API = 'https://api.cloud.189.cn/open/file/getFileDownloadUrl.action'
TIANYI_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
             '(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36')
TIANYI_REFERER = 'https://h5.cloud.189.cn/'


def _tianyi_sign(token, ms, file_id, share_id):
    """天翼取链签名：MD5('AccessToken=..&Timestamp=..&dt=1&fileId=..&shareId=..') 32 位小写。
    golden 由 node 跑公开实现原版公式生成：token=TEST_TOKEN_abc123,ms=1770000000123,
    fileId=file-98765,shareId=share-xyz → c65ce64894c41e0f288697f6e78ec37c。"""
    import hashlib
    raw = 'AccessToken=%s&Timestamp=%s&dt=1&fileId=%s&shareId=%s' % (
        token, ms, file_id, share_id)
    return hashlib.md5(raw.encode('utf-8')).hexdigest()


def _tianyi_cred(ck):
    """从凭证串解析 (accessToken, cookie)。支持 accessToken=xxx / accesstoken=xxx。"""
    import re as _re
    m = _re.search(r'(?:accessToken|accesstoken|access_token)=([^;&\s]+)', ck or '')
    token = m.group(1) if m else ''
    return token, (ck or '')


def _tianyi_my_dlink(file_ref, ck, plat='tianyi'):
    """天翼云盘取链：dict{fileId,shareId} 或 'fileId|shareId' 或纯 fileId（shareId 空）。"""
    if not ck:
        return 'AUTH|天翼取链需 accessToken + Cookie（请先登录天翼账号）'
    token, cookie = _tianyi_cred(ck)
    if not token:
        return 'AUTH|天翼凭证缺 accessToken（需从 cloud189 登录态提取）'
    if isinstance(file_ref, dict):
        file_id = str(file_ref.get('fileId') or file_ref.get('id') or file_ref.get('fid') or '')
        share_id = str(file_ref.get('shareId') or file_ref.get('share_id') or '')
    else:
        parts = str(file_ref or '').split('|')
        file_id = parts[0]
        share_id = parts[1] if len(parts) > 1 else ''
    if not file_id:
        return 'ERR|天翼取链缺 fileId（无法判定要取哪个文件）'
    import time as _time
    ms = str(int(_time.time() * 1000))
    sig = _tianyi_sign(token, ms, file_id, share_id)
    url = '%s?fileId=%s&dt=1&shareId=%s' % (TIANYI_DL_API, file_id, share_id)
    hdr = {'accesstoken': token, 'accept': 'application/json;charset=UTF-8',
           'user-agent': TIANYI_UA, 'signature': sig, 'timestamp': ms,
           'sign-type': '1', 'Cookie': cookie, 'Referer': TIANYI_REFERER}
    st, pl, rs = _pan.http_get(url, timeout=20, headers=hdr)
    if st == 'ok':
        try:
            import json as _json
            j = _json.loads(pl)
            if str(j.get('res_code')) == '0' and j.get('fileDownloadUrl'):
                return str(j['fileDownloadUrl'])
            return 'ERR|天翼取链失败：res_code=%s %s' % (
                j.get('res_code'), str(j.get('res_message') or '')[:60])
        except Exception:
            pass
    return 'ERR|天翼取链请求失败: ' + str(rs)[:60]


# ── 阿里云盘取链（公开实现 PanAli + merge/b/i 逐指令取证，P0.39）────────────────
# 出处：ali_tianyi_forensics.md §2（40 条有出处）
#   · 分享 token：POST api.aliyundrive.com/v2/share_link/get_share_token
#       body {share_id, share_pwd}；头 x-share-token / X-Canary / aDrive UA
#   · 取链：POST open.aliyundrive.com/adrive/v1.0/openFile/getVideoPreviewPlayInfo
#       body {file_id, category:'live_transcoding', drive_id}；头 authorization=access_token
# 边界（三态诚实）：access_token 首登依赖第三方中转 api.oplist.org（不可控，脱敏后无法在本地闭合），
#   故缺 token 时明确 AUTH 不臆造；"原画"路径 merge/F/a.c/d() 无明文端点，标无法判定不做。
ALI_SHARE_TOKEN_API = 'https://api.aliyundrive.com/v2/share_link/get_share_token'
ALI_PLAY_API = 'https://open.aliyundrive.com/adrive/v1.0/openFile/getVideoPreviewPlayInfo'
ALI_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')


def _ali_token(ck):
    """从凭证串解析 access_token（阿里 OAuth/refresh 拿到的 token）。
    P0.57 真身 Authorization = token_type + ' ' + access_token（如 Bearer AT），
    故取值允许含空格（到 ; 或 & 为止），不再用 \\s 截断丢掉 Bearer 前缀。"""
    import re as _re
    m = _re.search(r'(?:access_token|accessToken)=([^;&]+)', ck or '')
    return m.group(1).strip() if m else ''


def _ali_share_token(share_id, share_pwd=''):
    """游客取分享 token（无需登录），成功返回 share_token，失败返回 ''。"""
    import json as _json
    hdr = {'User-Agent': ALI_UA, 'Referer': 'https://www.aliyundrive.com/',
           'Content-Type': 'application/json', 'X-Canary': 'client=Android,app=adrive,version=v4.3.1'}
    body = _json.dumps({'share_id': share_id, 'share_pwd': share_pwd or ''}).encode('utf-8')
    st, pl, _rs = _pan.http_get(ALI_SHARE_TOKEN_API, timeout=20, method='POST',
                                headers=hdr, data=body)
    if st == 'ok':
        try:
            j = _json.loads(pl)
            if str(j.get('code')) == '200' or j.get('share_token'):
                return str(j.get('share_token') or '')
        except Exception:
            pass
    return ''


def _ali_my_dlink(file_ref, ck, plat='ali'):
    """阿里取链：dict{fileId,shareId,pwd,driveId} 或 'fileId|shareId|pwd'。
    需 access_token（首登依赖 api.oplist.org 中转，本地无法闭合）+ 分享 token。"""
    import json as _json
    token = _ali_token(ck)
    if not token:
        return 'AUTH|阿里取链需 access_token（首登依赖 api.oplist.org 中转或自备 token，当前无）'
    if isinstance(file_ref, dict):
        file_id = str(file_ref.get('fileId') or file_ref.get('id') or '')
        share_id = str(file_ref.get('shareId') or file_ref.get('share_id') or '')
        pwd = str(file_ref.get('pwd') or '')
        drive_id = str(file_ref.get('driveId') or file_ref.get('drive_id') or '')
    else:
        parts = str(file_ref or '').split('|')
        file_id = parts[0] if parts else ''
        share_id = parts[1] if len(parts) > 1 else ''
        pwd = parts[2] if len(parts) > 2 else ''
        drive_id = ''
    if not file_id:
        return 'ERR|阿里取链缺 fileId（无法判定要取哪个文件）'
    share_token = _ali_share_token(share_id, pwd) if share_id else ''
    hdr = {'User-Agent': ALI_UA, 'Referer': 'https://www.aliyundrive.com/',
           'Content-Type': 'application/json; charset=utf-8',
           'authorization': token}
    if share_token:
        hdr['x-share-token'] = share_token
    body = _json.dumps({'file_id': file_id, 'category': 'live_transcoding',
                        'drive_id': drive_id}).encode('utf-8')
    st, pl, rs = _pan.http_get(ALI_PLAY_API, timeout=20, method='POST',
                               headers=hdr, data=body)
    if st == 'ok':
        try:
            j = _json.loads(pl)
            if str(j.get('code')) == '200':
                # 响应 live_transcoding 下含 url/清晰度，取第一个可用直链
                def _find_url(o):
                    if isinstance(o, dict):
                        if o.get('url'):
                            return str(o['url'])
                        for v in o.values():
                            found = _find_url(v)
                            if found:
                                return found
                    elif isinstance(o, list):
                        for v in o:
                            found = _find_url(v)
                            if found:
                                return found
                    return ''
                url = _find_url(j.get('live_transcoding') or j)
                if url:
                    return url
            return 'ERR|阿里取链失败：code=%s %s' % (j.get('code'), str(j.get('message') or '')[:60])
        except Exception:
            pass
    return 'ERR|阿里取链请求失败: ' + str(rs)[:60]


# ── 统一下载能力表：新网盘接入只加一行，自动获得取链+自愈+指路 ──────────────
# resolver(file_id, ck, plat) -> download_url | 'ERR|...'（鉴权类打 AUTH| 前缀触发自愈）
# meta 集中声明下载头/分片约束：ua/referer/unescape_amp/max_seg/alt_ua。
# 禁止 if plat == 'xxx' 分发：未注册平台明确报错，绝不默认落夸克分支。
DL_SPECS = {
    # B项串行化：并发提交过多触发 CDN 412（alist v5.0.18 实证：串行提交即修复）。
    # max_chunks 钳并发峰值，不改分片边界；403/412 仍由 dl_engine 降级单流兜底。
    'quark':  {'resolve': _quark_my_dlink, 'alt_ua': QUARK_PC_UA, 'max_chunks': 4},
    'uc':     {'resolve': _quark_my_dlink, 'alt_ua': QUARK_PC_UA, 'max_chunks': 4},
    # 百度：取链/下载 UA 各引用本路常量（同值浏览器 UA，独立命名，互不污染）。
    # 11-24 实证「两边相同」才下得动；31326 是风控码，诱因=分片越限/直链过期/请求头不一致，
    # 不是 UA。分片 ≤5MB(max_seg) 已固化在此，配合 dl_engine 降级单流兜底。
    'baidu':  {'resolve': _baidu_my_dlink, 'referer': BAIDU_REF,
               'resolve_ua': BAIDU_RESOLVE_UA, 'ua': BAIDU_DL_UA,
               'unescape_amp': True, 'max_seg': 4 * 1024 * 1024},
    'xunlei': {'resolve': _xunlei_my_dlink, 'referer': 'https://pan.xunlei.com/', 'ua': BAIDU_UA},
    # P0.36 新增 6 家：真实端点已接入，但无登录/JS 参数时 resolver 返回明确 ERR（不假绿）。
    '123':     {'resolve': _123_my_dlink, 'referer': 'https://www.123pan.com/', 'ua': 'Dart/3.12 (dart:io)'},
    '115':     {'resolve': _115_my_dlink, 'referer': 'https://115.com/'},
    '139':     {'resolve': _139_my_dlink, 'referer': 'https://yun.139.com/'},
    'guangya': {'resolve': _guangya_my_dlink, 'referer': 'https://www.guangyapan.com/'},
    'lanzou':  {'resolve': _lanzou_my_dlink, 'referer': 'https://pan.lanzoui.com/'},
    'ilanzou': {'resolve': _ilanzou_my_dlink, 'referer': 'https://www.ilanzou.com/'},
    # P0.39 天翼：真实取链端点 + MD5 签名（公开实现 逐指令取证），无凭证明确 ERR。
    'tianyi':  {'resolve': _tianyi_my_dlink, 'referer': TIANYI_REFERER, 'ua': TIANYI_UA},
    # P0.39 阿里：分享链真实端点（dex 取证），需 access_token，缺则 AUTH 不假绿。
    'ali':     {'resolve': _ali_my_dlink, 'referer': 'https://www.aliyundrive.com/', 'ua': ALI_UA},
}


def _dl_spec(plat):
    """平台能力查询：未注册返回空表，由调用方明确报错（不臆造、不默认夸克）。"""
    return dict(DL_SPECS.get(plat or 'quark') or {})


def _resolve_dlink(file_id, plat, ck):
    """统一取链入口：查 DL_SPECS 表，新平台注册一行即自动接入。
    返回 download_url 或 'ERR|...'；鉴权类失败由 resolver 打 AUTH| 触发上层自愈。"""
    resolve = _dl_spec(plat).get('resolve')
    if not resolve:
        return 'ERR|平台 %s 未注册取链实现（DL_SPECS），无法判定' % plat
    return resolve(file_id, ck, plat)


def _kind_of(name, fmt=''):
    s = (name or '').lower()
    f = (fmt or '').lower()
    if any(x in s for x in ('.mp4', '.m3u8', '.mkv', '.avi', '.mov')) or 'video' in f:
        return 'video'
    if any(x in s for x in ('.mp3', '.m4a', '.flac', '.wav', '.aac')) or 'audio' in f:
        return 'audio'
    if any(x in s for x in ('.jpg', '.png', '.jpeg', '.webp', '.gif')) or 'image' in f:
        return 'image'
    if any(x in s for x in ('.pdf', '.docx', '.doc', '.txt', '.epub')) or 'doc' in f:
        return 'doc'
    if any(x in s for x in ('.zip', '.rar', '.7z')) or 'zip' in f:
        return 'archive'
    return 'other'


# ── v0.5.6 UC 视频原画直链（按参考实现 UCCoudViewModel.kt:272-302 完整链路）────────
# 背景（对应源码实证 UCCoudViewModel.kt:274）：UC 非会员视频「直接取链(OSS/play)会被换成
# 14.6MB 官方宣传片/转码流」。参考实现解法=自动建 1 天分享→解析分享拿 pwd_id/stoken/fid_token
# →video_preview 取原画直链（走播放回调 checkplay 不换片）。夸克侧无 video_preview（全仓搜证），
# 故只对 UC 生效；非视频/夸克/建分享失败一律回退 v0.5.2 原链，零回归。
_UC_VIDEO_EXTS = ('mp4', 'mkv', 'mov', 'avi', 'webm', 'flv', 'ts', 'm3u8', 'wmv', 'rmvb')

# v0.5.7 UC 视频原画直链的**下载头**（按参考实现 UCConstants.kt:28/30/32 + UCCoudViewModel.kt:328-333）。
# 关键：原画 OSS 直链按 Referer/Origin 鉴权，头不对返回错误页（真机 probe 0.0MB）。
# 参考实现下载头用 Chrome/120 普通 UA，不是 Electron 串；但普通路径仍用 QUARK_PC_UA
# （test_dl_engine.py:23 断言 Electron 串才不触发 23018）——所以只对视频原画链覆盖，
# 绝不动普通下载路径，零回归。
UC_VIDEO_DL_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
UC_VIDEO_REFERER = 'https://drive.uc.cn/'
UC_VIDEO_ORIGIN = 'https://drive.uc.cn'


def uc_video_download_headers():
    """UC 视频原画直链专用下载头（UA/Referer/Origin），给 _dl_url 覆盖用。
    Cookie 仍由 _dl_url 从 ck 参数注入，不在此重复。纯函数可离线单测。"""
    return {'User-Agent': UC_VIDEO_DL_UA,
            'Referer': UC_VIDEO_REFERER,
            'Origin': UC_VIDEO_ORIGIN}


def parse_video_preview_size(payload):
    """从 video_preview 响应取 play_info.size（参考实现 UCApi.kt:628）。
    无效/<=0 返回 0（上层保留网盘标注 size，三态诚实不臆造）。纯函数。"""
    try:
        d = json.loads(payload) if isinstance(payload, str) else (payload or {})
    except Exception:
        return 0
    info = ((d.get('data') or {}).get('play_info') or {})
    try:
        n = int(info.get('size') or 0)
    except Exception:
        return 0
    return n if n > 0 else 0


def is_uc_video_name(name):
    """是否 UC 视频文件（参考实现 videoExts 同款 UCCoudViewModel.kt:267）。纯函数。"""
    s = str(name or '').lower()
    return '.' in s and s.rsplit('.', 1)[-1] in _UC_VIDEO_EXTS


# ── v0.6.0 HLS 内联兜底（M7 登记例外）：hls_engine.py 仍是单一真源、import 优先；
# Chaquopy 动态 import 失败时用它，杜绝静默回退到「必败的通用单文件下载」。
# 与 hls_engine.download_hls 同逻辑，诊断同样写 obs 并透传到 'ERR|…｜HLS诊断[…]'。────
def _inline_hls_download(url, dest, headers, state_file=None, timeout=60,
                         expected_size=0, obs=None, chunks=0):
    import re as _re
    import urllib.parse as _up
    import urllib.request as _ur
    import urllib.error as _ue
    # v0.6.4：与 hls_engine 同源——并发分片提速；线程池不可用自动降级串行。
    try:
        _workers = max(1, min(int(chunks), 4)) if chunks else 1
    except Exception:
        _workers = 1
    try:
        from concurrent.futures import ThreadPoolExecutor, as_completed
        _pool_ok = True
    except Exception:
        _pool_ok = False
        _workers = 1

    def _rec(t, v):
        if obs is not None:
            obs[t] = v

    def _err(msg):
        if obs:
            return 'ERR|' + msg + '｜HLS诊断[' + '；'.join('%s:%s' % (k, v) for k, v in obs.items()) + ']'
        return 'ERR|' + msg

    # v0.6.6：内联同源清单特征采集（不能 import hls_engine——本函数就是 import 失败兜底）。
    def _feats_of(_text):
        _f = {'变体数': 0, 'BYTERANGE数': 0, '分片URI数': 0, '去重数': 0, '逐片秒': ''}
        _uris, _durs = [], []
        for _raw in (_text or '').splitlines():
            _ln = _raw.strip()
            if not _ln:
                continue
            _up = _ln.upper()
            if _up.startswith('#EXT-X-STREAM-INF'):
                _f['变体数'] += 1
            elif _up.startswith('#EXT-X-BYTERANGE'):
                _f['BYTERANGE数'] += 1
            elif _up.startswith('#EXTINF:'):
                _m = _re.match(r'#EXTINF:([0-9.]+)', _up)
                if _m:
                    try:
                        _durs.append(float(_m.group(1)))
                    except Exception:
                        pass
            elif not _ln.startswith('#'):
                _uris.append(_ln)
        _f['分片URI数'] = len(_uris)
        _f['去重数'] = len(set(_uris))
        if _durs:
            _f['逐片秒'] = '%.1f~%.1f' % (min(_durs), max(_durs))
        return _f

    def _diag_of(_f):
        if not state_file:
            return
        try:
            _fstr = '变体%d/BR%s/片%d去重%d/逐片%s' % (
                _f['变体数'], '有' if _f['BYTERANGE数'] else '无',
                _f['分片URI数'], _f['去重数'], _f['逐片秒'] or '?')
            _line = 'DIAG|HLS|%d|%d|0|%s' % (_f['分片URI数'], _workers, _fstr)
            _tp = state_file + '.diag.tmp'
            with open(_tp, 'w') as _fh:
                _fh.write(_line)
            os.replace(_tp, state_file + '.diag')
        except Exception:
            pass
        return _fstr

    def _read(u):
        # v0.6.2：与 hls_engine._read_text 同源——IncompleteRead 按字节续传(206 Range)，
        # 对齐标准续传机制；真机 07:24 分片 CDN 提前关连接不再整单失败。
        import http.client as _hc
        _buf = bytearray()
        _total = None
        for _attempt in range(4):
            _hdr = dict(headers or {})
            _start = len(_buf)
            if _start > 0:
                _hdr['Range'] = 'bytes=%d-' % _start
            _incomplete = False
            try:
                r = _ur.urlopen(_ur.Request(u, headers=_hdr), timeout=timeout)
                with r:
                    _status = getattr(r, 'status', 200)
                    _cr = r.headers.get('Content-Range') if hasattr(r, 'headers') else None
                    _cl = r.headers.get('Content-Length') if hasattr(r, 'headers') else None
                    if _cr and '/' in _cr:
                        try:
                            _total = int(_cr.rsplit('/', 1)[1])
                        except Exception:
                            pass
                    elif _status == 200 and _cl:
                        try:
                            _total = int(_cl)
                        except Exception:
                            pass
                    if _status == 200 and _start > 0:
                        _buf = bytearray()
                    try:
                        while True:
                            _part = r.read(65536)
                            if not _part:
                                break
                            _buf.extend(_part)
                    except _hc.IncompleteRead as _ie:
                        _buf.extend(_ie.partial or b'')
                        _incomplete = True
            except _ue.HTTPError as e:
                raise RuntimeError('HTTP %d' % getattr(e, 'code', 0))
            except _hc.IncompleteRead as _ie:
                _buf.extend(_ie.partial or b'')
                _incomplete = True
            except Exception as e:
                raise RuntimeError('连接失败:%s' % type(e).__name__)
            if not _incomplete and (_total is None or len(_buf) >= _total):
                return bytes(_buf)
        raise RuntimeError('分片续传3次仍不完整(已读%d/期望%s)' % (len(_buf), _total))

    def _sw(st, d, t):
        if not state_file:
            return
        try:
            tp = state_file + '.tmp'
            with open(tp, 'w') as f:
                f.write('%s|%d|%d' % (st, int(d), int(t)))
            os.replace(tp, state_file)
        except Exception:
            pass

    try:
        man = _read(url)
    except Exception as e:
        return _err(str(e))
    try:
        text = man.decode('utf-8', 'replace')
        if '\ufffd' in text and man:
            try:
                text = man.decode('gb18030')
            except Exception:
                pass
    except Exception:
        text = ''
    _rec('HLS清单字节', len(man))
    # v0.6.6：清单头 80→200 字节，便于真机取证看到变体/BYTERANGE 标签。
    _rec('HLS清单头', text[:200].replace('\n', ' '))
    if '#EXTM3U' not in text:
        return 'ERR|NOT_HLS|'
    lines = text.splitlines()
    if any(ln.upper().startswith('#EXT-X-KEY') and 'METHOD=AES-128' in ln.upper()
           for ln in lines if ln.startswith('#')):
        return _err('HLS流为AES-128加密，不解密')
    segs = []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        u = line if _re.match(r'^[a-z]+://', line, _re.I) else _up.urljoin(url, line)
        segs.append(u)
    if not segs:
        return _err('m3u8无分片')
    _rec('HLS分片数', len(segs))
    _f = _feats_of(text)
    _rec('HLS清单特征', _diag_of(_f))
    tmp = dest + '.hls.tmp'
    done = 0
    # v0.6.3：与 hls_engine 同源——state 改 DL|done|expected_size，修 UI 进度条恒 0%。
    _dl_total = int(expected_size) if expected_size and int(expected_size) > 0 else 0
    _seg_files = []
    try:
        def _fetch(_i, _u):
            _sf = '%s.seg%d' % (tmp, _i)
            _c = _read(_u)
            with open(_sf, 'wb') as _f:
                _f.write(_c)
            return _i, _sf, len(_c)

        _sw('DL', 0, _dl_total)
        # v0.6.4：与 hls_engine 同源——并发下载各写独立 seg，再按原序拼接。
        if _pool_ok and _workers > 1 and len(segs) > 1:
            _rec('HLS并发', _workers)
            with ThreadPoolExecutor(max_workers=_workers) as _pool:
                _futs = [_pool.submit(_fetch, i, su) for i, su in enumerate(segs)]
                _got = {}
                for _fut in as_completed(_futs):
                    _i, _sf, _n = _fut.result()
                    _got[_i] = (_sf, _n)
                    done += _n
                    _rec('HLS当前片', '%d/%d' % (len(_got), len(segs)))
                    _sw('DL', done, _dl_total)
            if len(_got) != len(segs):
                raise RuntimeError('HLS分片并发结果缺失(%d/%d)' % (len(_got), len(segs)))
            _seg_files = [_got[i][0] for i in range(len(segs))]
        else:
            for _i, su in enumerate(segs):
                _rec('HLS当前片', '%d/%d' % (_i + 1, len(segs)))
                _, _sf, _n = _fetch(_i, su)
                _seg_files.append(_sf)
                done += _n
                _sw('DL', done, _dl_total)
        with open(tmp, 'wb') as out:
            for _sf in _seg_files:
                with open(_sf, 'rb') as _src:
                    while True:
                        _b = _src.read(65536)
                        if not _b:
                            break
                        out.write(_b)
        if done <= 0:
            raise RuntimeError('HLS合并0字节')
        if os.path.exists(dest):
            os.remove(dest)
        os.replace(tmp, dest)
        for _sf in _seg_files:
            try:
                if os.path.exists(_sf):
                    os.remove(_sf)
            except Exception:
                pass
    except Exception as e:
        for _sf in _seg_files:
            try:
                if os.path.exists(_sf):
                    os.remove(_sf)
            except Exception:
                pass
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        _sw('ERR', 0, 0)
        return _err('HLS下载失败:%s' % str(e))
    if expected_size and int(expected_size) > 0:
        _rec('HLS合并字节', done)
        _rec('HLS标注字节', int(expected_size))
    _sw('DONE', done, done)
    return 'ok|%d' % done


def uc_share_create_body(fid, title):
    """建 1 天无提取码分享的 body（参考实现 UCApi.createShare:804-811 逐字段对齐）。
    url_type=1 无提取码、expired_type=2 一天(ShareExpire.ONE_DAY)、public_search=1 无码。"""
    return {'fid_list': [fid], 'title': (title or '').strip() or '分享文件',
            'url_type': 1, 'expired_type': 2, 'public_search': 1}


def uc_video_preview_query(pwd_id, stoken, fid, fid_token):
    """video_preview 的 query（参考实现 UCApi.getVideoPreview:602-608 逐参数对齐）。
    pr=UCBrowser&fr=h5 + 四个凭证，全部 quote 编码。返回 query 串（不含 ?）。"""
    from urllib.parse import quote as _q
    return ('pr=UCBrowser&fr=h5'
            '&pwd_id=%s&stoken=%s&fid=%s&fid_token=%s'
            % (_q(str(pwd_id or ''), safe=''), _q(str(stoken or ''), safe=''),
               _q(str(fid or ''), safe=''), _q(str(fid_token or ''), safe='')))


def parse_video_preview_url(payload):
    """从 video_preview 响应取原画直链 data.play_info.url（参考实现 UCApi:616-622）。
    只认 status=200 或 code=0；url 空白返回 ''（不臆造）。纯函数。"""
    try:
        d = json.loads(payload) if isinstance(payload, str) else (payload or {})
    except Exception:
        return ''
    if not (d.get('status') == 200 or d.get('code') == 0):
        return ''
    info = ((d.get('data') or {}).get('play_info') or {})
    url = info.get('url') or ''
    return url if isinstance(url, str) and url.strip() else ''


def _uc_req(path, body, plat, ck, headers=None, method=None):
    """UC 取链族请求统一入口：走真身 _pan_req（SSO 底层/三态/代理一致），
    path 内 pr=ucpro 由 _pan_req 按平台替换成 UCBrowser。返回 (ok, data)。"""
    ok, d = _pan._pan_req(path, body, platform=plat, cookie=ck)
    return ok, d


def _uc_video_original_dlink(file_id, file_name, ck, plat='uc'):
    """UC 视频原画直链完整链（参考实现 UCCoudViewModel.ucVideoDownloadLinkViaShare）。
    ① 建 1 天分享→task_id ②轮询拿 share_id ③share/password 拿 pwd_id
    ④share/token 拿 stoken ⑤transfer_share/detail 拿 fid_token ⑥video_preview 原画直链。
    任一步失败返回 ''（上层回退原链），绝不臆造直链。file_name 缺省时跳过（无标题也能建，
    但视频判断在调用方做）。"""
    if plat != 'uc' or not ck:
        return '', 0
    import time as _time
    # ① 建分享（POST /1/clouddrive/share，pr=ucpro→UCBrowser）
    body = uc_share_create_body(file_id, file_name)
    ok, d = _uc_req('/1/clouddrive/share?pr=ucpro&fr=pc', body, plat, ck)
    task_id = ''
    if ok and isinstance(d, dict):
        task_id = (((d.get('data') or {}).get('task_id')) or '')
    if not task_id:
        return '', 0
    # ② 轮询 task 拿 share_id（参考实现 pollShareTask:822-840，15 次×1s）
    share_id = ''
    for _ in range(15):
        ok2, d2 = _uc_req('/1/clouddrive/task?pr=ucpro&fr=pc&task_id=%s&retry_index=0'
                          % _pan.quote(str(task_id), safe=''), None, plat, ck)
        if ok2 and isinstance(d2, dict):
            t = d2.get('data') or {}
            if (t.get('finished_at') or 0) > 0 or t.get('status') == 2:
                share_id = t.get('share_id') or ''
                if share_id:
                    break
        _time.sleep(1)
    if not share_id:
        return '', 0
    # ③ share/password 拿对外 pwd_id（参考实现 getShareInfo:843-855；share_id 直接当 pwd_id 会 41006）
    ok3, d3 = _uc_req('/1/clouddrive/share/password?pr=ucpro&fr=pc',
                      {'share_id': share_id}, plat, ck)
    pwd_id = ''
    if ok3 and isinstance(d3, dict):
        pwd_id = ((d3.get('data') or {}).get('pwd_id') or '')
    pwd_id = pwd_id or share_id
    # ④ share/token 拿 stoken（参考实现 getShareToken:131-146，share_for_transfer=true）
    ok4, d4 = _uc_req('/1/clouddrive/share/sharepage/token?pr=ucpro&fr=pc',
                      {'pwd_id': pwd_id, 'passcode': '', 'share_for_transfer': True}, plat, ck)
    stoken = ''
    if ok4 and isinstance(d4, dict):
        stoken = ((d4.get('data') or {}).get('stoken') or '')
    if not stoken:
        return '', 0
    # ⑤ transfer_share/detail 拿 fid_token（参考实现 getTransferShareFiles:157-187）
    ok5, d5 = _uc_req('/1/clouddrive/transfer_share/detail?entry=ft&fr=pc&pr=ucpro'
                      '&pwd_id=%s&pdir_fid=0&fetch_file_list=1&passcode='
                      '&_page=1&_size=50&_fetch_total=1&_fetch_task=1&_fetch_share=1'
                      '&_sort=&stoken=%s'
                      % (_pan.quote(str(pwd_id), safe=''), _pan.quote(str(stoken), safe='')),
                      None, plat, ck)
    fid_token = ''
    if ok5 and isinstance(d5, dict):
        dd = d5.get('data') or {}
        items = dd.get('list') or ((dd.get('detail_info') or {}).get('list') or [])
        for it in items:
            if str(it.get('fid') or '') == str(file_id):
                fid_token = it.get('share_fid_token') or ''
                break
        if not fid_token and items:
            fid_token = items[0].get('share_fid_token') or ''
    if not fid_token:
        return '', 0
    # ⑥ video_preview 原画直链（参考实现 getVideoPreview:593-630；GET + 特定头）
    q = uc_video_preview_query(pwd_id, stoken, file_id, fid_token)
    url = ('https://pc-api.uc.cn/1/clouddrive/share/sharepage/video_preview?' + q)
    hdr = {'User-Agent': QUARK_PC_UA, 'Origin': 'https://drive.uc.cn',
           'Referer': 'https://drive.uc.cn/', 'Content-Type': 'application/json',
           'Cookie': ck}
    st6, pl6, _rs6 = _pan.http_get(url, timeout=30, headers=hdr)
    if st6 != 'ok':
        return '', 0
    return parse_video_preview_url(pl6), parse_video_preview_size(pl6)


def _run_cli(fn, ns):
    """调真身 CLI 函数：重定向 stdout、吞 SystemExit，返回 (rc, 输出文本)。"""
    buf = _io.StringIO()
    rc = 0
    try:
        with contextlib.redirect_stdout(buf):
            fn(ns)
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if not e.code else 1)
    except Exception as e:
        return 2, f'{type(e).__name__}: {e}'
    return rc, buf.getvalue().strip()


# ── Kotlin 侧接口 ──────────────────────────────────────────────────────

# 各平台账号信息接口（来源：竞品 dex 字符串 pan.quark.cn/account/info、
# drive.uc.cn/account/info?st=、pan.baidu.com/api/quota；字段结构未逐行反编译，
# 属"尽力解析 + 拿不到如实标未知"，绝不伪造用户名/会员/空间数字）。
_ACCOUNT_API = {
    'quark': 'https://pan.quark.cn/account/info?fr=pc&platform=pc',
    'uc': 'https://drive.uc.cn/account/info?fr=pc&platform=pc',
    'baidu': 'https://pan.baidu.com/api/quota?checkfree=1&checkexpire=1&web=1',
    'xunlei': '',  # 竞品 dex 未见 xunlei 个人信息接口，不臆造
}
# 会员/到期/空间在独立的 clouddrive/member 接口（真机实测 2026-11-26，竞品 dex 同款）：
# account/info 只有 nickname；member 才有 member_type / super_vip_exp_at /
# vip_exp_at / total_capacity / use_capacity。缺一即读不到，故必须单独请求。
_MEMBER_API = {
    'quark': 'https://drive-pc.quark.cn/1/clouddrive/member?pr=ucpro&fr=pc&uc_param_str=&fetch_subscribe=true&_ch=home&fetch_identity=true',
    'uc': 'https://pc-api.uc.cn/1/clouddrive/member?pr=UCBrowser&fr=pc&fetch_subscribe=true&_ch=home&fetch_identity=true',
    'baidu': 'https://pan.baidu.com/rest/2.0/xpan/nas?method=uinfo',  # 公开实现同款：昵称/uk/vip_type
    'xunlei': '',
}
# 百度会员到期：uinfo 无到期字段；membership/user?method=query 的
# reminder.svip.leftseconds（剩余秒） + currenttime（当前秒）→ 到期。业内公开接口（baiduwp-php 同款）。
_BAIDU_VIP_API = 'https://pan.baidu.com/rest/2.0/membership/user?method=query&channel=chunlei&web=1&app_id=250528&clienttype=0'
_ACCOUNT_REF = {
    'quark': 'https://pan.quark.cn/',
    'uc': 'https://drive.uc.cn/',
    'baidu': BAIDU_REF,
    'xunlei': 'https://pan.xunlei.com/',
}
# 注册引导落地页（官方注册，非竞品返利链）
_REGISTER_URL = {
    'quark': 'https://pan.quark.cn/',
    'uc': 'https://drive.uc.cn/',
    'baidu': 'https://pan.baidu.com/',
    'xunlei': 'https://pan.xunlei.com/',
}


def _pick(d, *keys):
    """从 dict 里按候选 key 取第一个非空值；嵌套点分路径也支持。"""
    for k in keys:
        cur = d
        for seg in k.split('.'):
            if not isinstance(cur, dict):
                cur = None
                break
            cur = cur.get(seg)
        if cur not in (None, '', 0):
            return cur
    return ''


def _fetch_account_json(api, ck, ref):
    """账号接口取 JSON：失败返回 None（不抛），三态不折叠。"""
    if not api:
        return None
    hdr = _xhr(ck, ref, ua=BAIDU_ACCOUNT_UA) if ref == BAIDU_REF else {
        'User-Agent': _pan.PAN_UA, 'Cookie': ck, 'Referer': ref,
        'x-requested-with': 'XMLHttpRequest',
    }
    try:
        st, pl, _rs = _pan.http_get(api, timeout=20, headers=hdr, err_body=True)
    except Exception:
        return None
    if st != 'ok':
        return None
    try:
        j = json.loads(pl) if isinstance(pl, str) else pl
    except Exception:
        return None
    return j if isinstance(j, dict) else None


def _fmt_expire(v):
    """毫秒/秒时间戳 → YYYY-MM-DD HH:MM:SS；非时间戳原样返回。"""
    if not isinstance(v, (int, float)):
        return v
    try:
        import datetime as _dt
        sec = float(v) / 1000 if float(v) > 1e12 else float(v)
        if sec < 1e8:
            return v
        return _dt.datetime.fromtimestamp(sec).strftime('%Y-%m-%d %H:%M:%S')
    except Exception:
        return v


def _fmt_space(used, total):
    """字节 → 自适应单位（TB/GB/MB），保留 2 位；与竞品展示口径一致。"""
    def _gb(v):
        try:
            n = float(v)
        except Exception:
            return str(v) if v not in ('', None) else ''
        for unit, div in (('TB', 1024 ** 4), ('GB', 1024 ** 3), ('MB', 1024 ** 2)):
            if n >= div:
                return '%.2f%s' % (n / div, unit)
        return '%dB' % int(n)
    if total in ('', None) and used in ('', None):
        return ''
    return '%s / %s' % (_gb(used), _gb(total))


def cmd_account_info(platform):
    """返回账号信息 TSV：用户|会员|到期|空间|注册链接。字段拿不到标'未知'，不编造。
    数据源（真机实测）：夸克/UC 昵称在 account/info，会员/到期/空间在 clouddrive/member；
    百度 quota 自带 total/used。两接口独立取数、各自降级，任一异常不影响另一组。"""
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat = platform or 'quark'
    ck = _load_ck(plat)
    if not ck:
        return 'ERR|未绑定 %s 登录态，无法读取账号信息' % plat
    api = _ACCOUNT_API.get(plat, '')
    member_api = _MEMBER_API.get(plat, '')
    reg = _REGISTER_URL.get(plat, '')
    if not api and not member_api:
        return '\n'.join(['未知', '未知', '未知', '未知', reg])
    ref = _ACCOUNT_REF.get(plat, 'https://pan.quark.cn/')
    j_user = _fetch_account_json(api, ck, ref)
    j_member = _fetch_account_json(member_api, ck, ref)

    user = _pick(j_user or {}, 'nickname', 'user_name', 'name', 'uk', 'userid',
                 'data.nickname', 'data.name') if j_user else ''
    # 会员/到期/空间：member 接口真实键名（真机实测 + 竞品 dex 交叉验证）
    vip = ''
    expire = ''
    space = ''
    if j_member:
        d = j_member.get('data') if isinstance(j_member.get('data'), dict) else j_member
        vip = _pick(d, 'member_type', 'vip_type', 'vipType', 'member_type_name',
                    'level', 'data.member_type')
        # 到期字段随会员等级走：SVIP/ZVIP 用 super_vip_exp_at，其余用 vip_exp_at
        # （实测普通号 super_vip_exp_at 是历史过期值，误用会显示假到期）
        vip_upper = vip.upper() if isinstance(vip, str) else ''
        if vip_upper in ('SUPER_VIP', 'Z_VIP', 'SVIP'):
            exp = _pick(d, 'super_vip_exp_at', 'vip_exp_at', 'data.super_vip_exp_at')
        else:
            exp = _pick(d, 'vip_exp_at', 'super_vip_exp_at', 'vip_expire',
                        'expire_time', 'expireTime')
        expire = _fmt_expire(exp)
        used = _pick(d, 'use_capacity', 'used_size', 'used', 'data.use_capacity')
        total = _pick(d, 'total_capacity', 'total_size', 'total', 'data.total_capacity')
        space = _fmt_space(used, total)
    # 百度：uinfo 给 baidu_name/uk/vip_type；quota 给 used/total；
    # membership/user 给 reminder.svip.leftseconds + currenttime → 到期（三接口独立取数）
    if plat == 'baidu':
        if j_member:
            user = _pick(j_member, 'baidu_name', 'netdisk_name', 'nickname', 'user_nickname', 'uk') or user
            vt = _pick(j_member, 'vip_type')
            _vip_map = {'0': '普通用户', '1': 'VIP会员', '2': '超级会员'}
            if vt not in ('', None):
                vip = _vip_map.get(str(vt), 'VIP会员(%s)' % vt)
        if j_user:
            used = _pick(j_user, 'used', 'data.used')
            total = _pick(j_user, 'total', 'data.total')
            space = _fmt_space(used, total)
        # 到期：独立请求 membership，失败不影响其余字段
        j_vip = _fetch_account_json(_BAIDU_VIP_API, ck, ref)
        if j_vip:
            rem = j_vip.get('reminder') if isinstance(j_vip.get('reminder'), dict) else {}
            svip = rem.get('svip') if isinstance(rem.get('svip'), dict) else {}
            left = svip.get('leftseconds') or rem.get('leftseconds')
            cur = j_vip.get('currenttime') or rem.get('serverTime')
            if left not in ('', None) and cur not in ('', None):
                try:
                    expire = _fmt_expire(int(cur) + int(left))
                except Exception:
                    pass
            # membership 也带 current_product.detail_cluster，可兜底 vip（uinfo 缺字段时）
            if vip in ('', '未知') and isinstance(j_vip.get('current_product'), dict):
                dc = j_vip['current_product'].get('detail_cluster')
                if dc == 'svip':
                    vip = '超级会员'
                elif dc == 'vip':
                    vip = 'VIP会员'
    # 会员等级归一化：NORMAL→普通用户（不是"未知"，是真读到非会员）
    if isinstance(vip, str) and vip.upper() == 'NORMAL':
        vip = '普通用户'
    def _s(v):
        return str(v) if v not in ('', None) else '未知'
    return '\n'.join([_s(user), _s(vip), _s(expire), _s(space), reg])


# ── CAS 扫码授权（竞品公开实现同款协议，逐字段实测 2026-11-26）────────────────
# 三方二维码登录链路（夸克/UC，client_id 532/529 为竞品公开值，实测无需凭证即可拿 token）：
#   ① cmd_cas_begin  → getTokenForQrcodeLogin 拿 token，拼 su 短链二维码 URL
#   ② 用户用官方 App 扫二维码、端内确认（"端内登录确认页"）
#   ③ cmd_cas_poll   → getServiceTicketByQrcodeToken 轮询拿 service ticket
#   ④ cmd_cas_exchange → 带 ticket 访问 account/info，服务端 Set-Cookie 下发 __pus 登录态
# 证据：token 接口实测 200；二维码内容由竞品截图解码得到，短链换我方 token 仍返"端内登录确认页"；
#       ticket 轮询未扫码返 50004001(Query result is empty)；account/info?st= 实测下发 Set-Cookie。
# 边界：__pus 是否随真 ticket 下发、二维码跨设备扫码是否放行，需真机验证，拿不到如实 ERR，不编造。
_CAS_TOKEN_API = {
    'quark': 'https://uop.quark.cn/cas/ajax/getTokenForQrcodeLogin?client_id=532&v=1.2',
    'uc': 'https://api.open.uc.cn/cas/ajax/getTokenForQrcodeLogin?pr=UCBrowser&fr=pc&sys=win32&client_id=529&v=1.2&request_id=',
}
# 二维码短链：竞品截图解码得 su.quark.cn/4_eMHBJ，dex 里 UC 有 9_iCI3h/4_fzMj2/1_n0ZCv
_CAS_QR_BASE = {
    'quark': 'https://su.quark.cn/4_eMHBJ?token={t}&client_id=532&ssb=weblogin&uc_param_str=&uc_biz_str=S%3Acustom%7COPT%3ASAREA%400%7COPT%3AIMMERSIVE%401%7COPT%3ABACK_BTN_STYLE%400',
    'uc': 'https://su.uc.cn/9_iCI3h?token={t}&uc_param_str=',
}
_CAS_TICKET_API = {
    'quark': 'https://uop.quark.cn/cas/ajax/getServiceTicketByQrcodeToken?client_id=532&v=1.2&token={t}',
    'uc': 'https://api.open.uc.cn/cas/ajax/getServiceTicketByQrcodeToken?client_id=529&v=1.2&token={t}',
}
_CAS_INFO_API = {
    'quark': 'https://pan.quark.cn/account/info?st={t}',
    'uc': 'https://drive.uc.cn/account/info?st={t}',
}
_CAS_MOBILE_UA = ('Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36')


def _cas_http(url, timeout=20, want_cookies=False):
    """CAS 专用 HTTP：用 urllib 取数；want_cookies=True 时返回 (body, cookie头字符串)。
    pan.http_get 不暴露响应头，而 ticket 换登录态必须读 Set-Cookie，故单独实现。
    三态：成功 return (True, body, cookies)；失败 return (False, 原因, '')。"""
    import urllib.request, urllib.error
    try:
        req = urllib.request.Request(url, headers={
            'User-Agent': _CAS_MOBILE_UA,
            'Referer': 'https://pan.quark.cn/' if 'quark' in url else 'https://drive.uc.cn/',
            'x-requested-with': 'XMLHttpRequest',
        })
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode('utf-8', 'replace')
            cookies = ''
            if want_cookies:
                # SimpleCookie 拉取所有 Set-Cookie
                hdrs = resp.headers.get_all('Set-Cookie') or []
                cookies = '; '.join(h.split(';', 1)[0].strip() for h in hdrs)
            return True, body, cookies
    except urllib.error.HTTPError as e:
        return False, 'http_%d' % e.code, ''
    except Exception as e:
        return False, type(e).__name__ + ': ' + str(e)[:80], ''


# ── 百度 / 迅雷 扫码授权协议（与 CAS 不同，实测 2026-11-26）────────────────────
# 百度：passport getqrcode 拿 sign → wappass 二维码（用百度/百度网盘 App 扫）
#       → channel/unicast 长轮询拿临时 bduss(v) → qrbdusslogin?bduss= Set-Cookie 拿 BDUSS/PTOKEN/STOKEN
# 迅雷：POST device/code 拿 device_code+user_code → verification_uri_complete 二维码（迅雷 App 扫）
#       → POST device/token 轮询拿 access_token → 落库 x_token
# 取证：getqrcode 实测返回 sign；qrbdusslogin?bduss= 实测下发 BDUSS/PTOKEN/STOKEN；
#       device/code 返回的 verification_url 与竞品截图二维码逐字一致；
#       device/token 假 code 返回 invalid_argument（非 invalid_client，证明无需 client_secret）。
# 边界：真机扫码确认后的 ticket→登录态、跨设备放行未实测，拿不到如实 ERR 不编造。
# P0.97 回退 P0.96：ZUB device flow 的扫码页 xluser-ssl.xunlei.com/__/auth/device/ 是 nginx 404
# （真机 1000020251；沙箱实测 ZUB 页 404 / XW 页 i.xunlei.com 200），ZUB 端点虽接受 device/code
# 但无配套授权 UI，扫码这条路走不通。恢复 XW-G4v1H72tgfJym（唯一有可用扫码页的客户端）。
# client_id not match 的真解不在扫码 client_id，而在登录态来源：网页 x_token（P0.94 真机贴 Cookie
# 走到 401 证明与 ZUB captcha 自洽），device flow 的 XW token 才冲突 → 迅雷主推网页登录提取 x_token。
_XL_CLIENT_ID = 'XW-G4v1H72tgfJym'   # 唯一有可用扫码页(client_id 对应 i.xunlei.com 200)
_XL_SCOPE = 'user pan sync offline'


def _qr_http(url, method='GET', data=None, timeout=8, headers=None):
    """百度/迅雷扫码专用 HTTP：支持 POST form、自定义 UA、收集全部 Set-Cookie。
    返回 (True, body, cookies_str) / (False, reason, '')。超时按失败返回，由上层判 WAIT。"""
    import urllib.request, urllib.error, urllib.parse
    try:
        # dict → form-urlencode；str/bytes → 原样发送（光鸭 device flow 需 JSON body）
        if isinstance(data, (str, bytes)):
            body_data = data.encode('utf-8') if isinstance(data, str) else data
        else:
            body_data = urllib.parse.urlencode(data).encode('utf-8') if data else None
        h = {'User-Agent': _CAS_MOBILE_UA, 'Accept': 'application/json, text/plain, */*'}
        if headers:
            h.update(headers)
        req = urllib.request.Request(url, data=body_data, headers=h, method=method)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode('utf-8', 'replace')
            cookies = '; '.join(x.split(';', 1)[0].strip()
                                for x in (resp.headers.get_all('Set-Cookie') or []))
            return True, body, cookies
    except urllib.error.HTTPError as e:
        return False, 'http_%d' % e.code, ''
    except Exception as e:
        return False, type(e).__name__ + ': ' + str(e)[:80], ''


def _qr_http_cookie_chain(url, timeout=12, headers=None, max_redirects=6):
    """天翼扫码 redirectUrl 专用：手动跟 302，逐跳收集并合并 Set-Cookie。
    真机 P0.45 根因：_qr_http 用 urlopen 自动跟随重定向，丢掉中间跳的登录 Cookie
    （沙箱实测 /redirect 302 带 LOGIN_TICKET → /final 200 带 OTHER，只拿到 OTHER）。
    天翼 callbackUnify.action 302 跳最终页时登录态就在中间跳，必须逐跳收集。
    返回 (True, body, cookies_str) / (False, reason, cookies_so_far)。"""
    import urllib.request, urllib.error, urllib.parse

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, hdrs, newurl):
            return None

    opener = urllib.request.build_opener(_NoRedirect)
    h = {'User-Agent': _TY_UA, 'Accept': 'application/json, text/plain, */*'}
    if headers:
        h.update(headers)
    collected = []
    cur = url
    for _ in range(max_redirects + 1):
        if collected:
            h['Cookie'] = '; '.join(collected)   # 浏览器行为：后续跳带上已收 Cookie
        try:
            with opener.open(urllib.request.Request(cur, headers=h), timeout=timeout) as resp:
                collected += [x.split(';', 1)[0].strip()
                              for x in (resp.headers.get_all('Set-Cookie') or [])]
                return True, resp.read().decode('utf-8', 'replace'), '; '.join(collected)
        except urllib.error.HTTPError as e:
            collected += [x.split(';', 1)[0].strip()
                          for x in (e.headers.get_all('Set-Cookie') or [])]
            if e.code not in (301, 302, 303, 307, 308):
                return False, 'http_%d' % e.code, '; '.join(collected)
            nxt = e.headers.get('Location')
            if not nxt:
                return False, 'redirect_no_location', '; '.join(collected)
            cur = urllib.parse.urljoin(cur, nxt)
        except Exception as e:
            return False, type(e).__name__ + ': ' + str(e)[:80], '; '.join(collected)
    return False, 'too_many_redirects', '; '.join(collected)


def _cas_baidu_begin():
    ok, body, cookies = _qr_http(
        'https://passport.baidu.com/v2/api/getqrcode?lp=pc&qrloginfrom=pc', timeout=12)
    if not ok:
        return 'ERR|获取百度扫码 sign 失败: ' + body[:100]
    try:
        _j = json.loads(body)
        sign = _j.get('sign') or ''
        # 百度官方返回 imgurl（passport.baidu.com/v2/api/qrcode?sign=...），它本身就是要给用户扫的
        # 二维码图片。早期自己拼 wappass URL 再 ZXing 编码，百度 App 扫了不认=扫不了。
        # 对齐公开实现已验证做法：直接展示官方 imgurl。
        imgurl = _j.get('imgurl') or ''
        if imgurl and imgurl.startswith('//'):
            imgurl = 'https:' + imgurl
        elif imgurl and not imgurl.startswith('http'):
            imgurl = 'https://' + imgurl
    except Exception:
        sign = ''
        imgurl = ''
    if not sign:
        return 'ERR|百度扫码 sign 返回异常，无法判定'
    # getqrcode 下发的 BAIDUID 必须与 qrbdusslogin 配套：不带它换到的登录态在 pan 域
    # 会被判未登录（errno=-6）。随 token 透传到 poll/exchange，不另存全局状态。
    baiduid = ''
    for item in (cookies or '').split(';'):
        s = item.strip()
        if s.startswith('BAIDUID='):
            baiduid = s
            break
    if not baiduid:
        # 个别响应把 BAIDUID 放在 body 而非 Set-Cookie，兜底读取，避免透传空值
        try:
            _bd = json.loads(body).get('baiduid') or ''
            if _bd:
                baiduid = _bd if _bd.startswith('BAIDUID=') else ('BAIDUID=%s' % _bd)
        except Exception:
            pass
    qr = imgurl  # 官方二维码图片 URL，Kotlin 侧用网络图片展示；失败时兜底 wappass 页
    if not qr:
        qr = ('https://wappass.baidu.com/wp/?qrlogin&sign=%s&cmd=login'
              '&lp=pc&adapter=3&qrloginfrom=pc' % sign)
    return 'QR|%s|%s|%s' % (qr, sign, baiduid)


def _cas_baidu_poll(token):
    sign, baiduid = ((token or '').split('|', 1) + [''])[:2]
    if not sign:
        return 'ERR|sign 为空，无法轮询'
    url = 'https://passport.baidu.com/channel/unicast?channel_id=%s&callback=cb' % sign
    ok, body, _ = _qr_http(url, timeout=8)
    if not ok:
        # 百度 unicast 是长轮询：未扫码会挂起到超时，属正常等待，不折叠成失败
        return 'WAIT|等待百度 App 扫码'
    v = ''
    try:
        inner = body[body.find('(') + 1: body.rfind(')')] if '(' in body else body
        j = json.loads(inner)
        cv = j.get('channel_v')
        if isinstance(cv, str):
            cv = json.loads(cv)
        v = (cv or {}).get('v') or ''
    except Exception:
        return 'WAIT|轮询返回非 JSON: ' + body[:60]
    if v:
        return 'TICKET|%s|%s' % (v, baiduid)
    return 'WAIT|等待扫码或手机端确认'


def _cas_baidu_exchange(token):
    v, baiduid = ((token or '').split('|', 1) + [''])[:2]
    if not v:
        return 'ERR|临时 bduss 为空，无法换取登录态'
    # 对齐公开实现已验证协议：qrbdusslogin?v=<v>&bduss=<v>（它同时有 ?v= 前缀和 &bduss= 拼接）
    url = ('https://passport.baidu.com/v3/login/main/qrbdusslogin'
           '?v=%s&bduss=%s' % (v, v))
    h = {'Referer': 'https://passport.baidu.com/'}
    if baiduid:
        h['Cookie'] = baiduid
    ok, body, cookies = _qr_http(url, timeout=12, headers=h)
    if not ok:
        return 'ERR|换取百度登录态失败: ' + body[:100]
    kv = {}
    for item in cookies.split(';'):
        if '=' in item:
            k, val = item.strip().split('=', 1)
            kv[k.strip()] = val.strip()
    if not kv.get('BDUSS'):
        return 'ERR|未换到 BDUSS（可能未在手机端点确认），请重新扫码'
    # 关键：qrbdusslogin 的 Set-Cookie 只有 BDUSS/PTOKEN/STOKEN，不含 BAIDUID；
    # 而列目录接口必须带 BAIDUID，否则 pan 域判未登录 errno=-6（手贴 CK 能拉目录即因它带全）。
    # 把 begin 透传来的 BAIDUID 并入落库 ck，扫码登录态才与手贴等价。
    if baiduid and '=' in baiduid:
        _bk, _bv = baiduid.strip().split('=', 1)
        kv.setdefault(_bk.strip(), _bv.strip())
    ck = '; '.join('%s=%s' % (k, val) for k, val in kv.items())
    # 落库前探活：写入文件≠有效登录态（实测空 Cookie/假 BDUSS 均 errno=-6），
    # 不探活就报"成功绑定"是假象，用户进去空目录才发现。
    probe = _baidu_my_list('/', ck)
    if probe.startswith('ERR|'):
        return 'ERR|百度登录态未生效：' + probe[4:] + '（请用手机百度/百度网盘 App 重新扫码确认）'
    import cred_store
    return cred_store.save('baidu', ck)


def _cas_xunlei_begin():
    # P0.97：回退 P0.96 的 ZUB UA——device flow 用 XW client 必须配 XW/downloadprovider UA 自洽。
    ok, body, _ = _qr_http('https://xluser-ssl.xunlei.com/v1/auth/device/code',
                           method='POST', timeout=12,
                           data={'client_id': _XL_CLIENT_ID, 'scope': _XL_SCOPE},
                           headers={'Content-Type': 'application/x-www-form-urlencoded'})
    if not ok:
        return 'ERR|获取迅雷设备码失败: ' + body[:100]
    try:
        j = json.loads(body)
    except Exception:
        return 'ERR|迅雷设备码返回非 JSON'
    qr = j.get('verification_uri_complete') or ''
    dc = j.get('device_code') or ''
    if not qr or not dc:
        return 'ERR|迅雷设备码返回异常，无法判定'
    return 'QR|%s|%s' % (qr, dc)


def _cas_xunlei_poll(device_code):
    if not device_code:
        return 'ERR|device_code 为空，无法轮询'
    ok, body, _ = _qr_http(
        'https://xluser-ssl.xunlei.com/v1/auth/token', method='POST', timeout=10,
        data={'client_id': _XL_CLIENT_ID,
              'grant_type': 'urn:ietf:params:oauth:grant-type:device_code',
              'device_code': device_code},
        headers={'Content-Type': 'application/x-www-form-urlencoded'})
    if not ok:
        return 'WAIT|轮询暂未返回: ' + body[:60]
    try:
        j = json.loads(body)
    except Exception:
        return 'WAIT|轮询返回非 JSON: ' + body[:60]
    err = str(j.get('error') or '')
    if err in ('authorization_pending', 'slow_down'):
        return 'WAIT|等待迅雷 App 扫码确认'
    if err == 'expired_token':
        return 'ERR|二维码已过期，请刷新'
    if err == 'access_denied':
        return 'ERR|已拒绝授权'
    tok = j.get('access_token') or ''
    if tok:
        return 'TICKET|%s' % tok
    if err:
        return 'ERR|授权失败: ' + err
    return 'WAIT|等待扫码确认'


def _cas_xunlei_exchange(token):
    if not token:
        return 'ERR|access_token 为空，无法登录'
    import cred_store
    return cred_store.save('xunlei', 'x_token=%s' % token)


# ── 阿里 / 天翼扫码授权（公开实现!classes.dex 取证 + 沙箱实测，2026-11-26）──
# 阿里：passport generate.do 拿 codeContent(二维码URL)+ck(轮询凭据)+t → 官方 App 扫
#       → query.do POST(11 参数) 轮询 qrCodeStatus=NEW/SCANED/CONFIRMED
#       → P0.52 按公开实现真身重写：成功态读 content.data.g（Base64→JSON→登录态），
#         不再读 code、不再走 auth.aliyundrive.com/v2/account/token 换 token（公开实现根本无此步）。
# 实证（P0.52 dex 字节级 + 反编译，strings.txt:14208/14209 + helpers_dump.txt:3559）：
#   generate URL 原文 = .../generate.do?appName=aliyun_drive&fromSite=52&appName=aliyun_drive
#                       &appEntrance=web&isMobile=false&lang=zh_CN&returnUrl=&bizParams=&_bx-v=2.2.3
#   query URL 原文   = .../query.do?appName=aliyun_drive&fromSite=52&_bx-v=2.2.3
#   query POST 11 参数（公开实现 FM/d/d.d()）：t/ck/appName=aliyun_drive/appEntrance=web/
#       isMobile=false/lang=zh_CN/returnUrl=/fromSite=52/bizParams=/navlanguage=zh-CN/navPlatform=MacIntel
#   成功判据（公开实现 y.n()）：qrCodeStatus=="CONFIRMED" && g 非空；g=Base64→Gson→FM/d/a.b()=登录态。
# 边界（B-02 三态诚实）：g 解码 JSON 的键名 dex 静态无法定（FM/d/a 字段 u 经 Gson/@SerializedName，
#   androguard 读不到注解值）；多候选键名尽力取，全取不到如实 ERR + 给出原文摘要供真机抓，绝不编造。
_ALI_QR_GEN = ('https://passport.aliyundrive.com/newlogin/qrcode/generate.do'
               '?appName=aliyun_drive&fromSite=52&appName=aliyun_drive'
               '&appEntrance=web&isMobile=false&lang=zh_CN&returnUrl=&bizParams=&_bx-v=2.2.3')
_ALI_QR_QUERY = ('https://passport.aliyundrive.com/newlogin/qrcode/query.do'
                 '?appName=aliyun_drive&fromSite=52&_bx-v=2.2.3')
# query.do 固定 11 参数中不变的 9 项（t/ck 动态来自 generate）。
_ALI_QUERY_FIXED = {
    'appName': 'aliyun_drive', 'appEntrance': 'web', 'isMobile': 'false',
    'lang': 'zh_CN', 'returnUrl': '', 'fromSite': '52', 'bizParams': '',
    'navlanguage': 'zh-CN', 'navPlatform': 'MacIntel',
}
# P0.54 真机坐实：CONFIRMED 的 data 无 code、无 g，登录态在 bizExt（Base64 JSON，
# 解码前缀 {"penFindIn_result":）。dex 实证 bizExt/accessToken/ali_tk 常量均在。
# token 键名深度递归匹配（不写死单一路径），access 优先、refresh 兜底。
_ALI_LOGIN_KEYS = ('accessToken', 'access_token', 'ali_tk', 'accessTokenValue',
                   'token', 'u')
_ALI_REFRESH_KEYS = ('refreshToken', 'refresh_token')
# P0.53 恢复：code→oauth 换 token（P0.40 真机验证 OK，dex oauth 三件套实证：
#   authorization_code/grant_type/client_id + v2/account/token + alicloud/callback?code=）。
# P0.52 误判「公开实现无换 token 步」删掉此路改读 g，真机 g= 空坐实错路。
_ALI_OAUTH_CLIENT = 'c78079b71f42427b8c899f81fbe36961'   # dex 实证 oplist client_id
_ALI_OAUTH_REDIR = 'https://api.oplist.org/alicloud/callback'

# 天翼：loginUrl.action → appConf.do 取 paramId → getUUID.do 取 uuid/encryuuid（=二维码内容）
#       → qrcodeLoginState.do POST 轮询 status/redirectUrl → redirectUrl 取 sessionKey
#       → api.cloud.189.cn/open/oauth2/getAccessTokenBySsKey.action?sessionKey= (MD5 签名 header) 换 accessToken。
# 实证：端点/参数/referer 全 dex 字符串常量；签名=我方 _tianyi_sign 同款 MD5 无盐，golden 两组 node 验证通过。
# 边界：getUUID 二维码内容真值与 redirectUrl 的 sessionKey 位置需真机确认，拿不到如实 ERR。
_TY_BROWSER_ID = 'be49bf790869632e336aac2d9c7877b8'       # dex 实证固定 browserId
_TY_APP_KEY = '600100422'                                  # dex 实证签名 AppKey
_TY_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36')


def _ty_sign_qr(session_key, timestamp_ms):
    """天翼扫码换 token 的 header signature：同一 MD5 无盐函数，换签名原文。
    golden(1700000000000/ABCDEF1234567890)=45dc915bbd76ba7f0327d3927743ec6a。"""
    import hashlib
    raw = 'AppKey=%s&Timestamp=%s&sessionKey=%s' % (_TY_APP_KEY, timestamp_ms, session_key)
    return hashlib.md5(raw.encode('utf-8')).hexdigest().lower()


def _cas_ali_begin():
    # P0.52：generate URL 已含公开实现全参数（appEntrance/web、isMobile=false、lang 等），空 POST。
    ok, body, _ = _qr_http(_ALI_QR_GEN, method='POST', timeout=12)
    if not ok:
        return 'ERR|获取阿里二维码失败: ' + body[:100]
    try:
        d = ((json.loads(body).get('content') or {}).get('data') or {})
        code_url, ck = d.get('codeContent') or '', d.get('ck') or ''
        t = str(d.get('t') or '')
    except Exception:
        return 'ERR|阿里二维码返回非 JSON: ' + body[:80]
    if not code_url or not ck:
        return 'ERR|阿里二维码返回缺 codeContent/ck，无法判定'
    # token 段拼 ck|t（query 11 参数中的两项动态值），poll 再拆。
    return 'QR|%s|%s|%s' % (code_url, ck, t)


def _ali_b64_decode(s):
    """Base64 容错解码（补 padding + URL_SAFE 归一），失败返回 ''。"""
    import base64 as _b64
    if not s:
        return ''
    v = str(s).replace('-', '+').replace('_', '/')
    v += '=' * (-len(v) % 4)
    try:
        return _b64.b64decode(v).decode('utf-8', 'replace')
    except Exception:
        return ''


def _ali_token_sane(v, maxlen=2048):
    """登录态票据形态校验（P0.55）：非空、单行、非 JSON 容器、长度合理。
    真机「票据形态异常（过长/含换行）」机制修——此前 512 阈值过严，bizExt 真身
    token 可能较长；只拦真正脏数据（换行 / JSON 容器 / 超长），不误杀长 token。"""
    if not isinstance(v, str):
        return False
    s = v.strip()
    if not s or len(s) > maxlen:
        return False
    if '\r' in s or '\n' in s:
        return False
    if s.lstrip().startswith(('{', '[')):
        return False
    return True


def _ali_walk_token(obj, keys, depth=0):
    """深度递归在任意层/嵌套 JSON 字符串里找候选键名的字符串值。
    P0.54 机制修：真机 bizExt 解码是 {"penFindIn_result":{...}}，token 藏在内层，
    不写死单一路径——access/refresh 各候选键全层扫，命中即回。"""
    if depth > 6:
        return ''
    if isinstance(obj, str):
        # 嵌套 JSON 字符串（值本身又是转义 JSON）再解一层。
        if obj.lstrip().startswith(('{', '[')):
            try:
                inner = json.loads(obj)
            except Exception:
                inner = None
            if inner is not None and inner != obj:
                return _ali_walk_token(inner, keys, depth + 1)
        return ''
    if isinstance(obj, dict):
        for k in keys:
            v = obj.get(k)
            if isinstance(v, str) and _ali_token_sane(v):
                return v.strip()
        for v in obj.values():
            got = _ali_walk_token(v, keys, depth + 1)
            if got:
                return got
    elif isinstance(obj, list):
        for v in obj:
            got = _ali_walk_token(v, keys, depth + 1)
            if got:
                return got
    return ''


def _ali_g_to_login(biz):
    """P0.57 按公开实现重建真身完整源码（jadx 反编译 FM/d/d + FM/d/a，@SerializedName 铁证）：
       FM/d/d.e() = Base64.decode(bizExt) → Gson(→FM/d/a) → .a().b()
         FM/d/a.a() = @SerializedName("pds_login_result") → 嵌套 a
         FM/d/a.b() = @SerializedName("refreshToken")     → 字段 u
       ⇒ 登录态 = bizExt解码["pds_login_result"]["refreshToken"]（是 refreshToken，非 accessToken！）
    真身拿 refreshToken 存 ali_tk，取链前 POST v2/account/token {grant_type:refresh_token}
    换 access_token。我方返回 'REF|<refreshToken>' 交 exchange 换 token。全取不到返回 ''。"""
    if not biz:
        return ''
    decoded = _ali_b64_decode(biz)
    raw = decoded or str(biz)
    try:
        j = json.loads(raw)
    except Exception:
        return ''
    if not isinstance(j, dict):
        return ''

    def _clean(v):
        return v.strip().replace('\r', '').replace('\n', '') if isinstance(v, str) else ''

    # ① 真身精确路径：["pds_login_result"]["refreshToken"]
    pds = j.get('pds_login_result')
    if isinstance(pds, dict):
        rt = _clean(pds.get('refreshToken'))
        if rt:
            return 'REF|' + rt
    # ② 兼容：真身结构里 pds_login_result 内也可能直接给 accessToken（少见的已换好态）
    if isinstance(pds, dict):
        at = _clean(pds.get('accessToken'))
        if at:
            return at
    return ''


def _cas_ali_poll(token):
    parts = (token or '').split('|', 1)
    ck = parts[0]
    t = parts[1] if len(parts) > 1 else ''
    if not ck:
        return 'ERR|阿里轮询 ck 为空'
    # P0.52：按公开实现 11 参数表 POST（此前只带 ck+t，协议抄错致确认后拿不到登录态）。
    post = dict(_ALI_QUERY_FIXED)
    post['ck'] = ck
    post['t'] = t
    ok, body, _ = _qr_http(_ALI_QR_QUERY, method='POST', data=post, timeout=10)
    # P0.51 真机根因：urlopen 偶发 [Errno 103] connection abort 是普通网络抖动，
    # 折叠成 ERR 会被 UI 当终止信号（授权失败），而其余 4 平台 poll 同类一律 WAIT。
    # 机制统一：网络/解析失败 → WAIT 继续轮，靠 pollMax 超时兜底，不打断扫码授权。
    if not ok:
        return 'WAIT|阿里轮询网络抖动，继续等待: ' + body[:60]
    try:
        d = ((json.loads(body).get('content') or {}).get('data') or {})
    except Exception:
        return 'WAIT|阿里轮询返回非 JSON，继续等待: ' + body[:60]
    st = str(d.get('qrCodeStatus') or '')
    if st == 'CONFIRMED':
        # P0.54 真机坐实（截图 1000020120）：CONFIRMED data 无 code、无 g，
        # 登录态在 bizExt（Base64 JSON，解码前缀 {"penFindIn_result":）。
        # 三路兜底：① bizExt（真身，深度递归取 accessToken）→ ② code（P0.40 验证路）
        # → ③ g（P0.52 兼容）。全取不到 → 摘要打 bizExt 解码后结构，一次截图定死（S-02）。
        biz = d.get('bizExt') or ''
        if biz:
            login = _ali_g_to_login(biz)
            if login:
                return 'TICKET|%s' % login
        code = d.get('code') or ''
        if code:
            return 'TICKET|CODE|%s' % code
        g = d.get('g') or ''
        if g:
            login = _ali_g_to_login(g)
            if login:
                return 'TICKET|%s' % login
        # 三态诚实：输出整个 data + bizExt 解码后内容，供真机一次截图定死字段，绝不编造。
        keys = sorted(d.keys()) if isinstance(d, dict) else []
        parts = []
        for k in keys:
            v = str(d.get(k))
            if k in ('bizExt', 'g') and v:
                dec = _ali_b64_decode(v)
                parts.append('%s(decoded)=%s' % (k, (dec[:180] + '…') if len(dec) > 180 else dec))
            else:
                parts.append('%s=%s' % (k, (v[:40] + '…') if len(v) > 40 else v))
        summary = '; '.join(parts)
        return 'ERR|阿里已确认但未取到登录态（data字段: %s），请发此截图定位登录态字段' % (summary[:600] or '空')
    if st == 'SCANED':
        return 'WAIT|已扫码待确认'
    if st == 'EXPIRED':
        # P0.52 沙箱实证：无效 ck → EXPIRED，无限空转是次生问题，如实终止让 UI 刷新二维码。
        return 'ERR|阿里二维码已过期，请刷新重新扫码'
    return 'WAIT|等待阿里 App 扫码'   # NEW 及未知态如实 WAIT，不编造


def _cas_ali_exchange(ticket):
    """P0.52 按公开实现真身：poll 已从 query.do 的 g 解出登录态，这里规范化落库。
    公开实现无 v2/account/token 换 token 步（旧实现读 code 换 token 是抄错的另一条路）。
    三态诚实：ticket 空 ERR；已含 access_token= 的完整凭证原样存；裸 token 包一层；
    JSON 票据取 token 字段。落库格式与 _ali_token(ck) 解析闭环。"""
    import cred_store
    t = (ticket or '').strip()
    if not t:
        return 'ERR|阿里登录态票据为空，无法落库'
    import re as _re
    # ⓪-P0.58 真身主路：REF|refreshToken（poll 从 bizExt["pds_login_result"]["refreshToken"] 解出）。
    #   按公开实现 C0/b/p.I() → G()：POST v2/account/token，body = jsonObject.toString()（JSON 字符串）。
    #   P0.57 真机 400 根因（截图 1000020129）：我方发 form 表单 → 服务端 InvalidContentType
    #   "Content type 'application/x-www-form-urlencoded;charset=UTF-8' not supported"；
    #   沙箱真端点实测：form→400 InvalidContentType，JSON→400 InvalidParameter.RefreshToken（格式层已过，只差真 token）。
    #   故 body 必须 json.dumps(...)，Content-Type: application/json（此前 mock 用 dict 掩盖了 bug）。
    #   真身响应 d/h：token_type/access_token/refresh_token；Authorization = token_type + " " + access_token。
    if t.startswith('REF|'):
        rt = t[4:].strip()
        if not rt:
            return 'ERR|阿里 refreshToken 为空，无法换取 access_token'
        payload = json.dumps({'grant_type': 'refresh_token', 'refresh_token': rt})
        ok, body, _ = _qr_http(
            'https://auth.aliyundrive.com/v2/account/token', method='POST',
            data=payload,
            timeout=12, headers={'Content-Type': 'application/json',
                                 'Referer': 'https://www.aliyundrive.com/'})
        if not ok:
            return 'ERR|阿里 refresh 换 token 请求失败: ' + body[:100]
        try:
            j = json.loads(body)
        except Exception:
            return 'ERR|阿里 refresh 换 token 返回非 JSON: ' + body[:80]
        at = j.get('access_token') or ''
        rt_new = j.get('refresh_token') or rt
        if not at:
            return 'ERR|阿里 refresh 未换到 access_token（%s），请用官方 App 扫码确认' % str(j.get('code') or '')[:60]
        tt = j.get('token_type') or ''
        # 真身 Authorization = token_type + " " + access_token（Bearer 时我方取链需带前缀）
        auth = (tt + ' ' + at).strip() if tt else at
        ck = 'access_token=' + auth + '; refresh_token=' + rt_new
        return cred_store.save('ali', ck)
    # ⓪ P0.53：code 路（poll 返回 TICKET|CODE|<code>）——P0.40 真机验证 OK。
    #    code 换 access_token/refresh_token（dex oauth 三件套实证），落库供取链复用。
    if t.startswith('CODE|'):
        code = t[5:].strip()
        if not code:
            return 'ERR|阿里授权 code 为空，无法换取登录态'
        ok, body, _ = _qr_http(
            'https://auth.aliyundrive.com/v2/account/token', method='POST',
            data={'grant_type': 'authorization_code', 'code': code,
                  'client_id': _ALI_OAUTH_CLIENT, 'redirect_uri': _ALI_OAUTH_REDIR},
            timeout=12, headers={'Content-Type': 'application/x-www-form-urlencoded',
                                 'Referer': 'https://www.aliyundrive.com/'})
        if not ok:
            return 'ERR|阿里换取登录态请求失败: ' + body[:100]
        try:
            j = json.loads(body)
        except Exception:
            return 'ERR|阿里换取登录态返回非 JSON: ' + body[:80]
        at = j.get('access_token') or ''
        rt = j.get('refresh_token') or ''
        if not (at or rt):
            return 'ERR|阿里未换到 token（%s），请用官方 App 扫码确认' % str(j.get('code') or '')[:60]
        ck = '; '.join(k + '=' + v for k, v in (('access_token', at), ('refresh_token', rt)) if v)
        return cred_store.save('ali', ck)
    # ① 已是完整凭证串（含 access_token/accessToken=）：原样落库
    if _re.search(r'(?:access_token|accessToken)=', t):
        return cred_store.save('ali', t)
    # ② JSON 票据：取 token 字段（兼容 g 解出 dict 被 str 化的边界）
    if t.startswith('{'):
        try:
            j = json.loads(t)
            for k in _ALI_LOGIN_KEYS:
                v = j.get(k) if isinstance(j, dict) else None
                if isinstance(v, str) and v.strip():
                    return cred_store.save('ali', 'access_token=' + v.strip())
        except Exception:
            pass
        return 'ERR|阿里登录态 JSON 无可识别 token 字段，不落库'
    # ③ 裸 token（P0.56 照真身 y.s("ali", u) 落库原值，无长度/换行校验）。
    #    P0.55 自加的 512/2048+换行校验是臆造门槛，真身没有——去掉。
    #    仅保留最小防呆：整串是 JSON 容器说明取错层（不是 u 值），拒绝不落库。
    if t.startswith('{') or t.startswith('['):
        return 'ERR|阿里登录态票据是 JSON 容器非 token 值，取错层，不落库'
    return cred_store.save('ali', 'access_token=' + t)


def _ty_login_url_final():
    """GET loginUrl.action 跟随 302，返回最终含 lt/reqId 的 URL（公开实现 k()[008]-[014]）。"""
    import urllib.request, urllib.error
    try:
        r = urllib.request.urlopen(urllib.request.Request(
            'https://cloud.189.cn/api/portal/loginUrl.action?redirectURL='
            'https%3A%2F%2Fcloud.189.cn%2Fweb%2Fredirect.html&defaultSaveName=3&'
            'defaultSaveNameCheck=uncheck&browserId=' + _TY_BROWSER_ID,
            headers={'User-Agent': _TY_UA, 'Referer': 'https://cloud.189.cn/web/login.html'}),
            timeout=12)
        r.read()
        return r.geturl()
    except Exception:
        return ''


def _cas_tianyi_begin():
    """天翼扫码①：按公开实现 k()Z（helpers_dump.txt:2166-2281）逐指令还原。
    关键修正（真机 appConf 22001 根因）：appConf.do 必须带 lt+reqId 两个 header、
    Referer=loginUrl 跳转后 URL；二维码内容=decode(encodeuuid)=qrClinentLogin.do URL
    （公开实现 j() 2868-2870），不是 encryuuid（一串 hex）。"""
    import re as _re, urllib.parse as _up
    final = _ty_login_url_final()
    if not final:
        return 'ERR|天翼登录页请求失败（无法判定二维码）'
    lt = (_re.search(r'[?&]lt=([^&]+)', final) or [None, ''])[1]
    rq = (_re.search(r'[?&]reqId=([^&]+)', final) or [None, ''])[1]
    if not lt or not rq:
        return 'ERR|天翼登录页缺 lt/reqId，无法判定'
    base = {'User-Agent': _TY_UA, 'Referer': final, 'X-Requested-With': 'XMLHttpRequest'}
    h1 = dict(base); h1['lt'] = lt; h1['reqId'] = rq
    ok, body, _ = _qr_http('https://open.e.189.cn/api/logbox/oauth2/appConf.do',
                           method='POST', data={'appKey': 'cloud', 'version': '2.0'},
                           timeout=12, headers=h1)
    if not ok:
        return 'ERR|天翼 appConf 请求失败: ' + body[:80]
    p_id = (_re.search(r'"paramId":"([^"]+)"', body) or [None, ''])[1]
    rq2 = (_re.search(r'"reqId":"([^"]+)"', body) or [None, ''])[1]
    if not p_id:
        return 'ERR|天翼 appConf 缺 paramId（%s）' % body[:60]
    h2 = dict(base); h2['lt'] = lt; h2['reqId'] = rq2 or rq
    ok, body, _ = _qr_http('https://open.e.189.cn/api/logbox/oauth2/getUUID.do',
                           method='POST', data={'appKey': 'cloud', 'version': '2.0'},
                           timeout=12, headers=h2)
    if not ok:
        return 'ERR|天翼 getUUID 请求失败: ' + body[:80]
    eu = (_re.search(r'"encodeuuid":"([^"]+)"', body) or [None, ''])[1]
    uu = (_re.search(r'"uuid":"([^"]+)"', body) or [None, ''])[1]
    enc = (_re.search(r'"encryuuid":"([^"]+)"', body) or [None, ''])[1]
    qr = _up.unquote(eu or uu)   # 公开实现 j()：decode(encodeuuid)
    if not qr:
        return 'ERR|天翼 getUUID 缺二维码 URL，无法判定'
    # CasAuth.split('|',3) 取 parts[1]=二维码、parts[2]=token；token 内用 ~ 拼 poll 所需四参数
    tok = '~'.join([p_id, rq2 or rq, uu, enc])
    return 'QR|%s|%s' % (qr, tok)


def _cas_tianyi_poll(token):
    """天翼扫码③：按公开实现 u()Z（2429-2530）——小写 reqid header + 全参数；
    确认后 GET redirectUrl 拿登录 Cookie → getUserBriefInfo → sessionKey 作 ticket。"""
    import re as _re, time as _t
    from datetime import datetime
    parts = (token or '').split('~')
    if len(parts) < 2 or not parts[0]:
        return 'ERR|天翼轮询 paramId 为空'
    p_id, rq = parts[0], parts[1]
    uu = parts[2] if len(parts) > 2 else ''
    enc = parts[3] if len(parts) > 3 else ''
    now = datetime.now()
    body_data = {
        'date': now.strftime('%Y-%m-%d %H:%M:%S.') + '%03d' % (now.microsecond // 1000),
        'timeStamp': str(int(_t.time() * 1000)), 'isOauth2': 'false',
        'clientType': 'appId', 'appId': 'cloud', 'cb_SaveName': '3', 'state': '',
        'returnUrl': ('https://cloud.189.cn/api/portal/callbackUnify.action?browserId='
                      + _TY_BROWSER_ID + '&redirectURL=https%3A%2F%2Fcloud.189.cn%2Fweb%2Fredirect.html'),
        'paramId': p_id, 'uuid': uu, 'encryuuid': enc,
    }
    ok, body, _ = _qr_http('https://open.e.189.cn/api/logbox/oauth2/qrcodeLoginState.do',
                           method='POST', data=body_data, timeout=10,
                           headers={'User-Agent': _TY_UA, 'Referer': 'https://open.e.189.cn',
                                    'reqid': rq})   # 公开实现 u()[052] 用小写 reqid
    if not ok:
        return 'WAIT|天翼轮询失败: ' + body[:60]
    try:
        j = json.loads(body)
    except Exception:
        return 'WAIT|天翼轮询非 JSON'
    # 真机 P0.43 根因：服务端 status 是 JSON 数字 0，旧写法 str(j.get('status') or '')
    # 把 0 当 falsy 吞成空串 → '0' 判据永不成立 → 官方显示登录成功但 app 一直 WAIT。
    # 显式判 None，不用 `or ''`，数字 0 与字符串 '0' 都归一为 '0'。
    _st_raw = j.get('status')
    st = '' if _st_raw is None else str(_st_raw)
    redirect = j.get('redirectUrl') or ''
    if redirect and st == '0':
        # 公开实现 u()[088]：GET redirectUrl（带 reqid）拿登录 Cookie，再走 n() 换 sessionKey
        # P0.45 真机根因：urlopen 自动跟随 302 会丢中间跳的登录 Cookie（沙箱实证），
        # 改手动逐跳收集。登录态就在 redirectUrl 的 302 链上。
        ok2, _, cookies = _qr_http_cookie_chain(
            redirect, timeout=12,
            headers={'Referer': 'https://open.e.189.cn', 'reqid': rq})
        if not ok2 or not cookies:
            return 'ERR|天翼扫码确认后未拿到登录 Cookie，无法判定'
        sk, err = _tianyi_session_key_from_cookie(cookies)
        if err:
            return 'ERR|' + err.replace('ERR|', '')
        return 'TICKET|%s~%s' % (sk, cookies)   # ticket 带 cookie 供 exchange 换 token+落库
    return 'WAIT|等待天翼 App 扫码'   # -106=等待中，如实 WAIT


def _cas_tianyi_exchange(ticket):
    """天翼扫码④：按公开实现 e()（2102-2150）+ n()（2282-2368）——签名带登录 Cookie，
    落库 accessToken + Cookie（取链 _tianyi_cred 两者都要）。ticket 段=sessionKey~cookie。"""
    parts = (ticket or '').split('~', 1)
    sk = parts[0]
    ck = parts[1] if len(parts) > 1 else ''
    if not sk:
        return 'ERR|天翼 sessionKey 为空，无法换取登录态'
    import time as _t
    ts = str(int(_t.time() * 1000))
    sig = _ty_sign_qr(sk, ts)
    h = {'User-Agent': _TY_UA, 'Accept': 'application/json;charset=UTF-8',
         'signature': sig, 'timestamp': ts, 'sign-type': '1', 'appkey': _TY_APP_KEY}
    if ck:
        h['Cookie'] = ck   # 公开实现 e()[011]：换 token header 必带登录 Cookie
    ok, body, _ = _qr_http(
        'https://api.cloud.189.cn/open/oauth2/getAccessTokenBySsKey.action?sessionKey=' + sk,
        timeout=12, headers=h)
    if not ok:
        return 'ERR|天翼换取登录态请求失败: ' + body[:100]
    try:
        j = json.loads(body)
    except Exception:
        return 'ERR|天翼换取登录态返回非 JSON: ' + body[:80]
    at = j.get('accessToken') or ''
    if not at:
        return 'ERR|天翼未换到 accessToken（%s），请用官方 App 扫码确认' % str(j.get('result') or '')[:60]
    import cred_store
    cred = ('accessToken=%s; %s' % (at, ck)) if ck else ('accessToken=%s' % at)
    return cred_store.save('tianyi', cred)


def _tianyi_session_key_from_cookie(cookie):
    """登录 Cookie → getUserBriefInfo.action → sessionKey（公开实现 n() 第016-028指令实证）。
    未登录时服务端返回 {}，此处按无 sessionKey 如实报缺，不臆造。"""
    ok, body, _ = _qr_http(
        'https://cloud.189.cn/api/portal/v2/getUserBriefInfo.action',
        timeout=12,
        headers={'User-Agent': _TY_UA, 'Accept': 'application/json;charset=UTF-8',
                 'Cookie': cookie})
    if not ok:
        return None, 'ERR|天翼读取登录态失败: ' + body[:100]
    try:
        j = json.loads(body)
    except Exception:
        return None, 'ERR|天翼登录态返回非 JSON: ' + body[:80]
    sk = (j.get('sessionKey') or '') if isinstance(j, dict) else ''
    if not sk:
        return None, 'ERR|未从登录态读到 sessionKey（%s），请确认已在 cloud.189.cn 完成登录' % str(
            (j.get('result') or '') if isinstance(j, dict) else '')[:60]
    return sk, None


def cmd_tianyi_token_from_cookie(cookie):
    """P0.41 天翼 WebView 登录后取完整凭证：Cookie → sessionKey → accessToken → 落库。
    全链路按公开实现 n()（helpers_dump.txt:2282-2368）+ e()（2102-2150）逐指令还原；
    换 token 签名复用 _ty_sign_qr（golden 已验），header 必须带登录 Cookie（公开实现 e()[011]）。
    成功 'ok|...'，失败 'ERR|...'；不碰 pan.py 真身。"""
    ck = (cookie or '').strip()
    if not ck:
        return 'ERR|天翼登录 Cookie 为空'
    sk, err = _tianyi_session_key_from_cookie(ck)
    if err:
        return err
    import time as _t
    ts = str(int(_t.time() * 1000))
    sig = _ty_sign_qr(sk, ts)
    ok, body, _ = _qr_http(
        'https://api.cloud.189.cn/open/oauth2/getAccessTokenBySsKey.action?sessionKey=' + sk,
        timeout=12,
        headers={'User-Agent': _TY_UA, 'Accept': 'application/json;charset=UTF-8',
                 'Cookie': ck, 'signature': sig, 'timestamp': ts,
                 'sign-type': '1', 'appkey': _TY_APP_KEY})
    if not ok:
        return 'ERR|天翼换取 accessToken 请求失败: ' + body[:100]
    try:
        j = json.loads(body)
    except Exception:
        return 'ERR|天翼换取 accessToken 返回非 JSON: ' + body[:80]
    at = (j.get('accessToken') or '') if isinstance(j, dict) else ''
    if not at:
        return 'ERR|天翼未换到 accessToken（%s）' % str(
            (j.get('result') or '') if isinstance(j, dict) else '')[:60]
    import cred_store
    return cred_store.save('tianyi', 'accessToken=%s; %s' % (at, ck))


# ── P0.43 天翼账密 RSA 登录（按公开实现 helpers_dump.txt b()/n()/e() 逐指令，2026-11-26）──
# 用户录屏 1000020057.mp4 坐实：公开实现天翼登录是「输入账号密码→登录」+扫码两条路，
# 不是 WebView 提取。账密路 b()（2597-2770）：udb_login.jsp→location.href→+pageKey=normal
# 取 lt/paramId/returnUrl/RSA_KEY/captchaToken→RSA 加密账号密码({RSA}前缀)→POST loginSubmit.do
# (header lt+Referer)→result:0+toUrl→GET toUrl 拿 Cookie→n() 用 Cookie 换 sessionKey→
# e() 换 accessToken（签名与我方 _ty_sign_qr 完全一致）→落库。真身 pan.py 零改。
_TY_LOGIN_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                '(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36')
_TY_LOGIN_START = ('https://m.cloud.189.cn/udb/udb_login.jsp?pageId=1&pageKey=default'
                   '&clientType=wap&redirectURL=https://m.cloud.189.cn/zhuanti/2021/shakeLottery/index.html')


def _ty_rsa_pkcs1(text, key_b64):
    """天翼账密 RSA 加密：X.509 base64 公钥 → PKCS1 v1.5 → base64（公开实现 merge/m/c.a）。
    纯标准库实现（Chaquopy 未装 rsa/cryptography）：der 解 n/e，EM=00 02 PS 00 M，c=pow(m,e,n)。
    失败返回 ''（不臆造密文），由上层如实 ERR。"""
    import base64 as _b64
    import os as _os
    try:
        der = _b64.b64decode(key_b64)
    except Exception:
        return ''
    def _tlv(buf, i):
        tag = buf[i]; i += 1; ln = buf[i]; i += 1
        if ln & 0x80:
            nb = ln & 0x7f; ln = int.from_bytes(buf[i:i + nb], 'big'); i += nb
        return tag, buf[i:i + ln], i + ln
    try:
        _, top, _ = _tlv(der, 0)                       # SEQUENCE(SubjectPublicKeyInfo)
        i, bit = 0, None
        while i < len(top):                            # 找 BIT STRING
            t, v, i = _tlv(top, i)
            if t == 0x03: bit = v; break
        if bit is None: return ''
        _, rsa, _ = _tlv(bit[1:], 0)                   # 跳过 unused-bits → RSAPublicKey SEQUENCE
        j, nums = 0, []
        while j < len(rsa):
            t, v, j = _tlv(rsa, j)
            if t == 0x02: nums.append(int.from_bytes(v, 'big'))
        if len(nums) < 2: return ''
        n, e = nums[0], nums[1]
        k = (n.bit_length() + 7) // 8
        m = text.encode('utf-8')
        if len(m) > k - 11: return ''
        ps = bytearray()
        while len(ps) < k - len(m) - 3:
            x = _os.urandom(1)
            if x != b'\x00': ps += x
        em = b'\x00\x02' + bytes(ps) + b'\x00' + m
        ct = pow(int.from_bytes(em, 'big'), e, n)
        return _b64.b64encode(ct.to_bytes(k, 'big')).decode()
    except Exception:
        return ''


def cmd_tianyi_login(account, password):
    """P0.43 天翼账密登录：按公开实现 b()（helpers_dump.txt:2597-2770）逐指令。
    成功 'ok|...'（落库 accessToken+cookie），失败 'ERR|...'。不碰 pan.py 真身。"""
    import re as _re
    acc = (account or '').strip()
    pwd = (password or '').strip()
    if not acc or not pwd:
        return 'ERR|天翼账号或密码为空'
    # b()[005-026] GET udb_login.jsp → 正则 location.href='...' → &amp;还原
    ok, body, _ = _qr_http(_TY_LOGIN_START, timeout=12,
                           headers={'User-Agent': _TY_LOGIN_UA})
    if not ok:
        return 'ERR|天翼登录页请求失败: ' + body[:80]
    m = _re.search(r"location\.href\s*=\s*'([^']+)'", body)
    if not m:
        return 'ERR|天翼登录页缺 location.href，无法判定'
    loc = m.group(1).replace('&amp;', '&')
    # b()[034-038] LOC + &pageKey=normal → 取含 lt/paramId/RSA_KEY 的登录页
    ok, body, _ = _qr_http(loc + '&pageKey=normal', timeout=12,
                           headers={'User-Agent': _TY_LOGIN_UA})
    if not ok:
        return 'ERR|天翼账密页请求失败: ' + body[:80]
    def _grab(pat):
        mm = _re.search(pat, body)
        return mm.group(1) if mm else ''
    lt = _grab(r'lt\s*=\s*"([0-9A-Fa-f]{16,})"')
    param_id = _grab(r'paramId\s*=\s*"([0-9A-Fa-f]{16,})"')
    rsa_key = _grab(r"RSA_KEY\s*=\s*'([^']+)'")
    return_url = _grab(r"returnUrl\s*=\s*'([^']+)'")
    captcha = _grab(r'picCaptcha\.do\?token=([^&"\']+)')
    if not (lt and param_id and rsa_key and return_url):
        return 'ERR|天翼账密页缺关键参数（lt/paramId/RSA_KEY/returnUrl），无法判定'
    # b()[080-106] RSA 加密账号密码，"{RSA}"+base64
    u_enc = '{RSA}' + _ty_rsa_pkcs1(acc, rsa_key)
    p_enc = '{RSA}' + _ty_rsa_pkcs1(pwd, rsa_key)
    if u_enc == '{RSA}' or p_enc == '{RSA}':
        return 'ERR|天翼 RSA 加密失败，无法判定'
    # b()[084-132] POST loginSubmit.do：form 全参数 + header lt/Referer
    form = {'userName': u_enc, 'password': p_enc, 'accountType': '01',
            'validateCode': '', 'appKey': 'cloud', 'mailSuffix': '@189.cn',
            'captchaToken': captcha, 'returnUrl': return_url, 'paramId': param_id}
    ok, body, _ = _qr_http('https://open.e.189.cn/api/logbox/oauth2/loginSubmit.do',
                           method='POST', data=form, timeout=12,
                           headers={'User-Agent': _TY_LOGIN_UA,
                                    'lt': lt, 'Referer': 'https://open.e.189.cn/'})
    if not ok:
        return 'ERR|天翼 loginSubmit 请求失败: ' + body[:80]
    if '"result":0' not in body.replace(' ', ''):
        msg = _grab(r'"msg":"([^"]+)"')
        return 'ERR|天翼账密登录失败: ' + (msg or body[:80])
    to_url = _grab(r'"toUrl":"([^"]+)"')
    if not to_url:
        return 'ERR|天翼登录成功但未返回 toUrl，无法判定'
    # b()[149-156] GET toUrl（header lt/Referer）→ 拿登录 Cookie
    ok, body, cookies = _qr_http(to_url, timeout=12,
                                 headers={'User-Agent': _TY_LOGIN_UA,
                                          'lt': lt, 'Referer': 'https://open.e.189.cn/'})
    if not ok:
        return 'ERR|天翼登录态回调请求失败: ' + body[:80]
    if not cookies:
        return 'ERR|天翼登录后未拿到 Cookie，无法判定'
    # n()[016-036] Cookie → getUserBriefInfo → sessionKey；e() → accessToken（复用已有函数）
    return cmd_tianyi_token_from_cookie(cookies)


# ── 123 云盘账密登录（公开实现!classes.dex b/m.j 逐指令 + 沙箱实测，2026-11-26）──
# 证据：b/m.j(String,String)Z —— POST login.123pan.com/api/user/sign_in
#       body {passport,password,remember:true}；header e()=referer/origin=www.123pan.com、
#       platform=open_platform、user-agent=Dart/2.19(dart:io)、app-version=3。
#       响应 message=success → data.token → Authorization: Bearer <token>
#       GET open-api.123pan.com/api/v1/user/info 探活 message=ok → 落库 /cloud123.txt。
# 二维码真相：截图解码 = http://192.168.0.104:9978/proxy?do=push&operate=web（公开实现内网推送页），
#       非 123 官方 OAuth——扫码本质是"浏览器开推送页输账号密码"，故我方只接账密真身。
# 沙箱实测：假号 sign_in 返回业务错「账号不存在」，证明接口通/参数格式被接受。
_P123_HDR = {
    'referer': 'https://www.123pan.com',
    'origin': 'https://www.123pan.com',
    'platform': 'open_platform',
    'user-agent': 'Dart/2.19(dart:io)',
    'app-version': '3',
    'Content-Type': 'application/json; charset=utf-8',
}


def cmd_123_login(account, password):
    """123 云盘账密登录：按公开实现 b/m.j（helpers_dump cmd cloud123 + dex b/m.j）逐指令。
    成功 'ok|...'（落库裸 token，供 _123_my_dlink 的 Bearer 取链闭环），失败 'ERR|...'。"""
    import json as _json
    acc = (account or '').strip()
    pwd = (password or '').strip()
    if not acc or not pwd:
        return 'ERR|123 账号或密码为空'
    # b/m.j[000-015] body {passport,password,remember:true} → POST sign_in（header e()）
    body = _json.dumps({'passport': acc, 'password': pwd, 'remember': True})
    ok, resp, _ = _qr_http('https://login.123pan.com/api/user/sign_in',
                           method='POST', data=body, timeout=15, headers=_P123_HDR)
    if not ok:
        return 'ERR|123 登录请求失败: ' + resp[:80]
    try:
        j = _json.loads(resp)
    except Exception:
        return 'ERR|123 登录响应非 JSON: ' + resp[:80]
    if j.get('message') != 'success':
        return 'ERR|123 登录失败: ' + str(j.get('message') or resp[:60])
    data = j.get('data') or {}
    tok = data.get('token') or ''
    if not tok:
        return 'ERR|123 登录成功但未返回 token，无法判定'
    # b/m.j[048-070] Authorization: Bearer <token> → GET user/info 探活（message=ok）
    hdr = dict(_P123_HDR)
    hdr['Authorization'] = 'Bearer ' + tok
    ok2, resp2, _ = _qr_http('https://open-api.123pan.com/api/v1/user/info',
                             timeout=12, headers=hdr)
    if not ok2:
        return 'ERR|123 探活请求失败: ' + resp2[:80]
    try:
        j2 = _json.loads(resp2)
    except Exception:
        return 'ERR|123 探活响应非 JSON: ' + resp2[:80]
    if j2.get('message') != 'ok':
        return 'ERR|123 探活失败: ' + str(j2.get('message') or resp2[:60])
    # 落库裸 token：_123_my_dlink 用 Authorization: Bearer <ck>，闭环
    import cred_store
    cred_store.save('123', tok)
    return 'ok|123 登录成功并验证登录态有效'


# ── 123 云盘 Open Token 导入（公开实现!classes.dex 取证，2026-11-26）──
# 证据：dex 字符串 oauth_url + https://oauth.litepan.top/quick-start?driver_type=123云盘Open&server_use=true
#       + 复制Open Token / 粘贴Open Token JSON / Open Token已配置 / Open Token无效。
#       公开实现流程：浏览器开授权链接 → 123 App 扫码确认 → litepan 回调页出 Open Token JSON
#       → 用户复制 JSON 粘贴回 App → 取 access_token 当 Bearer 落库 → 复用账密同款取链闭环。
# 与账密的差别只在「拿 token 的途径」：扫码走第三方 OAuth 中转拿 JSON，账密走 sign_in 拿 token；
# 探活端点(open-api user/info)、落库格式(裸 token)、取链(_123_my_dlink Bearer)三者完全一致。
def cmd_123_open_token(token_json):
    """导入用户粘贴的 Open Token JSON：解析 access_token → Bearer 探活 → 落库裸 token。
    成功 'ok|...'，失败 'ERR|...' 且不落半成品凭证（三态诚实）。"""
    import json as _json
    raw = (token_json or '').strip()
    if not raw:
        return 'ERR|123 Open Token JSON 为空'
    # 兼容三种粘贴形态：① 整段 JSON；② Bearer xxxxx；③ 裸 token。
    tok = ''
    if raw.startswith('{'):
        try:
            j = _json.loads(raw)
        except Exception:
            return 'ERR|123 Open Token JSON 解析失败，请复制完整的 JSON'
        if not isinstance(j, dict):
            return 'ERR|123 Open Token JSON 格式不对'
        # token_type 非 Bearer 时不猜、不落库：避免取链固定 Bearer 前缀拼错（三态诚实）
        tt = str(j.get('token_type') or 'Bearer').strip().lower()
        if tt not in ('bearer', ''):
            return 'ERR|123 Open Token 的 token_type=%s 不受支持（取链仅认 Bearer）' % tt[:20]
        tok = str(j.get('access_token') or j.get('token') or '').strip()
    else:
        tok = raw
        if tok.lower().startswith('bearer '):
            tok = tok[7:].strip()
    if not tok:
        return 'ERR|123 Open Token JSON 里没有 access_token'
    # 与账密 cmd_123_login 同款探活：Authorization: Bearer <tok> → user/info message=ok
    hdr = dict(_P123_HDR)
    hdr['Authorization'] = 'Bearer ' + tok
    ok, resp, _ = _qr_http('https://open-api.123pan.com/api/v1/user/info', timeout=12, headers=hdr)
    if not ok:
        return 'ERR|123 Open Token 探活请求失败: ' + resp[:80]
    try:
        j2 = _json.loads(resp)
    except Exception:
        return 'ERR|123 Open Token 探活响应非 JSON: ' + resp[:80]
    if j2.get('message') != 'ok':
        return 'ERR|123 Open Token 无效或已过期: ' + str(j2.get('message') or resp[:60])
    # 落库裸 token：与账密同格式，_123_my_dlink 取链闭环
    import cred_store
    cred_store.save('123', tok)
    return 'ok|123 Open Token 已导入并验证登录态有效'


# ── 123 云盘「App 内二维码」生成（公开实现 真身 + 视频 1000020098.mp4 取证，2026-11-26）──
# 视频铁证：公开实现在 App 内直接弹二维码，下方文案「手机扫码后登录123并允许授权」；
#   视频 o_05/06/08 帧解码二维码 = https://yun.123pan.com/auth?client_id=o5brs84o7axpds0322gbvap0gog0ysry
#     &redirect_uri=https://oauth.litepan.top/callback-popup&scope=user:base,file:all:read,file:all:write&state=<uuid>
# 沙箱实调：POST https://oauth.litepan.top/start (driver_type=123云盘Open) → 302 到上述 auth URL，
#   state 由服务端注册；callback-popup?state=<S>&code=<code> 服务端用 code 换 token（假 code 实测 401）。
# 模式选择：不加 server_use（=web 模式）→ 授权后 callback 页展示 Open Token JSON 供复制粘贴；
#   server_use=true 会把 token 推给「主程序本地服务」（公开实现靠本地服务 127.0.0.1:9978 接收），
#   手机 App 无此本地推送通道，故走 web 模式 + 粘贴兜底，不自造回调抓取。
_P123_OAUTH_START = 'https://oauth.litepan.top/start'


def cmd_123_qr():
    """生成 123 官方授权二维码 URL（App 内 ZXing 绘制 + 手机 123 App 扫码）。
    返回 'QR|<auth URL>|<state>'；失败 'ERR|...'（三态诚实，不编造 state）。"""
    import uuid as _uuid
    import re as _re
    import urllib.request, urllib.error, urllib.parse
    try:
        # 禁跟随重定向，取 302 Location（state 由 litepan 服务端注册，callback 才有 session）
        class _NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None
        op = urllib.request.build_opener(_NoRedirect)
        req = urllib.request.Request(
            _P123_OAUTH_START,
            data=('driver_type=%s' % urllib.parse.quote('123云盘Open')).encode('ascii'),
            headers={'User-Agent': 'Mozilla/5.0',
                     'Content-Type': 'application/x-www-form-urlencoded'},
            method='POST')
        try:
            resp = op.open(req, timeout=12)
            loc = resp.headers.get('Location') or ''
        except urllib.error.HTTPError as he:
            loc = (he.headers.get('Location') or '') if he.code in (301, 302, 303, 307) else ''
    except Exception as e:
        return 'ERR|123 授权二维码生成请求失败: %s' % str(e)[:80]
    if not loc or 'yun.123pan.com/auth' not in loc:
        return 'ERR|123 授权二维码未拿到官方 auth URL（无法判定）'
    m = _re.search(r'[?&]state=([0-9a-fA-F-]{8,})', loc)
    state = m.group(1) if m else str(_uuid.uuid4())
    return 'QR|%s|%s' % (loc, state)


# ── 光鸭扫码授权（公开实现!classes.dex 取证 + 沙箱实测，2026-11-26）──
# 标准 OAuth 2.0 device flow（同迅雷）：
#   POST account.guangyapan.com/v1/auth/device/code (JSON client_id/scope) → device_code + verification_uri_complete
#   → 光鸭 App 扫码授权 → POST /v1/auth/token (device_code + grant_type=urn:ietf:...:device_code)
#   → token_type+access_token → GET /v1/user/me (Authorization: <token_type> <access_token>) 探活 → 落库供 _guangya_my_dlink 取链。
# 实证：client_id=aMe-8VSlkrbQXpUR/scope=user 为 dex 字面量；端点/header/grant_type 全 dex 常量；
#       沙箱实调 device/code 返回真 device_code+verification_uri_complete(expires=120,interval=2)。
_GY_CLIENT_ID = 'aMe-8VSlkrbQXpUR'                   # dex 实证 buildGuangyaQrInfo 字面量
_GY_SCOPE = 'user'                                    # dex 实证
_GY_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36')
_GY_JSON_HDR = {'User-Agent': _GY_UA, 'Content-Type': 'application/json; charset=utf-8'}


def _cas_guangya_begin():
    ok, body, _ = _qr_http('https://account.guangyapan.com/v1/auth/device/code',
                           method='POST', timeout=12,
                           data=json.dumps({'client_id': _GY_CLIENT_ID, 'scope': _GY_SCOPE}),
                           headers=_GY_JSON_HDR)
    if not ok:
        return 'ERR|获取光鸭设备码失败: ' + body[:100]
    try:
        j = json.loads(body)
    except Exception:
        return 'ERR|光鸭设备码返回非 JSON'
    qr = j.get('verification_uri_complete') or j.get('verification_url') or ''
    dc = j.get('device_code') or ''
    if not qr or not dc:
        return 'ERR|光鸭设备码返回异常，无法判定'
    # token 段需 device_code；expires_in/interval 供 UI 参考，塞进 token 串尾（'|' 分隔）
    return 'QR|%s|%s' % (qr, dc)


def _cas_guangya_poll(device_code):
    if not device_code:
        return 'ERR|device_code 为空，无法轮询'
    ok, body, _ = _qr_http(
        'https://account.guangyapan.com/v1/auth/token', method='POST', timeout=10,
        data=json.dumps({'client_id': _GY_CLIENT_ID, 'device_code': device_code,
                         'grant_type': 'urn:ietf:params:oauth:grant-type:device_code'}),
        headers=_GY_JSON_HDR)
    if not ok:
        return 'WAIT|轮询暂未返回: ' + body[:60]
    try:
        j = json.loads(body)
    except Exception:
        return 'WAIT|轮询返回非 JSON: ' + body[:60]
    err = str(j.get('error') or '')
    if err in ('authorization_pending', 'slow_down'):
        return 'WAIT|等待光鸭 App 扫码确认'
    if err == 'expired_token':
        return 'ERR|二维码已过期，请刷新'
    if err == 'access_denied':
        return 'ERR|已拒绝授权'
    tok = j.get('access_token') or ''
    if tok:
        # 关键：全额照公开实现 Ga.a()=token_type+' '+access_token 拼 Authorization。
        # 只传裸 access_token 会让 /v1/user/me 探活与取链都 401（真机 1000020069 实证）。
        # token_type 从响应动态取，缺省补 Bearer（标准 OAuth device flow）。
        tt = str(j.get('token_type') or 'Bearer').strip()
        return 'TICKET|%s %s' % (tt, tok)
    if err:
        return 'ERR|授权失败: ' + err
    return 'WAIT|等待扫码确认'


def _cas_guangya_exchange(token):
    if not token:
        return 'ERR|access_token 为空，无法登录'
    # 探活：Authorization=<token_type> <access_token>（公开实现 Ga.a() 实证，poll 已拼好）GET /v1/user/me
    # token 现为 'Bearer xxx' 拼接串；只传裸 token 会 401。
    ok, body, _ = _qr_http('https://account.guangyapan.com/v1/user/me', timeout=10,
                           headers={'User-Agent': _GY_UA, 'Authorization': token})
    if not ok:
        return 'ERR|光鸭登录态探活失败: ' + body[:80]
    try:
        j = json.loads(body)
    except Exception:
        return 'ERR|光鸭探活返回非 JSON: ' + body[:80]
    if not (j.get('sub') or j.get('name')):
        return 'ERR|光鸭 access_token 无效（user/me 无 sub/name）'
    import cred_store
    # 落库格式：cred_store 存原文，_load_ck 读出即 Authorization 值；与 _guangya_my_dlink(hdr=Authorization:ck) 闭环
    return cred_store.save('guangya', token)


def cmd_cas_begin(platform):
    """扫码授权①：返回 'QR|<二维码URL>|<token>'；不支持/失败返回 ERR|。"""
    plat = platform or 'quark'
    if plat == 'baidu':
        return _cas_baidu_begin()
    if plat == 'guangya':
        return _cas_guangya_begin()
    if plat == 'xunlei':
        return _cas_xunlei_begin()
    if plat == 'ali':
        return _cas_ali_begin()
    if plat == 'tianyi':
        return _cas_tianyi_begin()
    if plat == '123':
        # App 内二维码：/start 302 拿 123 官方 auth URL（公开实现真身），本地 ZXing 绘制
        return cmd_123_qr()
    api = _CAS_TOKEN_API.get(plat)
    if not api:
        return 'ERR|平台 %s 暂无扫码授权支持' % plat
    ok, body, _ = _cas_http(api)
    if not ok:
        return 'ERR|获取扫码 token 失败: ' + body[:120]
    try:
        j = json.loads(body)
        tok = ((j.get('data') or {}).get('members') or {}).get('token') or ''
    except Exception:
        tok = ''
    if not tok:
        return 'ERR|扫码 token 返回异常（无 token 字段），无法判定'
    return 'QR|%s|%s' % (_CAS_QR_BASE[plat].format(t=tok), tok)


def cmd_cas_poll(platform, token):
    """扫码授权③：轮询票据。WAIT|（未扫码/处理中）/ TICKET|<ticket> / ERR|。"""
    plat = platform or 'quark'
    if plat == 'baidu':
        return _cas_baidu_poll(token)
    if plat == 'guangya':
        return _cas_guangya_poll(token)
    if plat == 'xunlei':
        return _cas_xunlei_poll(token)
    if plat == 'ali':
        return _cas_ali_poll(token)
    if plat == 'tianyi':
        return _cas_tianyi_poll(token)
    api_tpl = _CAS_TICKET_API.get(plat)
    if not api_tpl:
        return 'ERR|平台 %s 暂无扫码授权支持' % plat
    if not token:
        return 'ERR|token 为空，无法轮询'
    ok, body, _ = _cas_http(api_tpl.format(t=token))
    # P0.51 同阿里：网络/解析抖动一律 WAIT（与百度/迅雷/天翼 poll 一致），
    # ERR 保留给真正的参数/协议错误，避免误打断扫码授权流程。
    if not ok:
        return 'WAIT|轮询票据网络抖动，继续等待: ' + body[:80]
    try:
        j = json.loads(body)
    except Exception:
        return 'WAIT|轮询票据返回非 JSON，继续等待: ' + body[:80]
    status = j.get('status')
    msg = str(j.get('message') or '')
    # 实测未扫码：status=50004001 message='Query result is empty'
    if status in (50004001, '50004001') or 'empty' in msg.lower() or status in (50004002, '50004002'):
        return 'WAIT|' + (msg or '等待扫码')
    # ticket 字段候选（dex 未见确切键名，按常见命名尽力取，拿不到如实 WAIT 不编造）
    ticket = _pick(j, 'data.ticket', 'data.st', 'ticket', 'st',
                   'data.serviceTicket', 'data.service_ticket', 'data.members.ticket')
    if ticket:
        return 'TICKET|%s' % ticket
    if status in (2000000, '2000000') or ('success' in msg.lower()):
        return 'WAIT|已确认但票据字段未识别，无法判定'
    return 'WAIT|' + (msg or '等待扫码确认')


def cmd_cas_exchange(platform, ticket):
    """扫码授权④：ticket 换登录态并落库。成功 'ok|...' / ERR|。
    夸克/UC 只认 __pus（ctoken 是 CSRF token，假 ticket 也下发，不算登录）；
    百度验 BDUSS、迅雷存 access_token 为 x_token。"""
    plat = platform or 'quark'
    if plat == 'baidu':
        return _cas_baidu_exchange(ticket)
    if plat == 'guangya':
        return _cas_guangya_exchange(ticket)
    if plat == 'xunlei':
        return _cas_xunlei_exchange(ticket)
    if plat == 'ali':
        return _cas_ali_exchange(ticket)
    if plat == 'tianyi':
        return _cas_tianyi_exchange(ticket)
    api_tpl = _CAS_INFO_API.get(plat)
    if not api_tpl:
        return 'ERR|平台 %s 暂无扫码授权支持' % plat
    if not ticket:
        return 'ERR|ticket 为空，无法换取登录态'
    ok, body, cookies = _cas_http(api_tpl.format(t=ticket), want_cookies=True)
    if not ok:
        return 'ERR|票据换取登录态请求失败: ' + body[:100]
    # 从 Set-Cookie 里挑真登录态：__pus / __puus / __pus_s；只有 ctoken 视为失败
    kv = {}
    for item in cookies.split(';'):
        item = item.strip()
        if '=' in item:
            k, v = item.split('=', 1)
            kv[k.strip()] = v.strip()
    pus = None
    for k in ('__pus', '__puus', '__pus_s'):
        if kv.get(k):
            pus = kv
            break
    if pus is None:
        return ('ERR|票据未换到登录态（仅收到 ctoken 或无 Set-Cookie），'
                '请确认已用官方 App 扫码并在端内点确认')
    # 落库：把整组 cookie（含 __pus + ctoken）交给 cred_store，权限 600
    import cred_store
    cookie_str = '; '.join('%s=%s' % (k, v) for k, v in kv.items() if k != 'Path')
    return cred_store.save(plat, cookie_str)


def cmd_pan_info(url, passcode=''):
    """列分享清单：复用真身 cmd_pan_info 的 BFS 列树。返回 TSV: id name path size kind。"""
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    ns = Namespace(url=url, passcode=passcode or '', limit=500, json=False)
    rc, out = _run_cli(_pan.cmd_pan_info, ns)
    if rc != 0:
        return 'ERR|' + out[:200]
    # 真身非 json 输出是中文清单，解析成 TSV 风险高；给 Kotlin 返回可读摘要
    lines = [ln for ln in out.splitlines() if ln.strip()]
    rows = []
    for ln in lines:
        # 真身清单行形如 "  1.2G  mp4  六年级数学.mp4"，取末段当文件名
        parts = ln.split()
        if len(parts) >= 3 and (parts[0].endswith(('B', 'KB', 'MB', 'GB'))):
            name = parts[-1]
            rows.append(f'{name}\t{name}\t{name}\t0\t{_kind_of(name)}')
    return '\n'.join(rows) if rows else out[:500]


def cmd_verify_login(platform):
    """保存登录态后的探活：只判服务端是否接受，不返回目录内容。
    成功 'ok|...' / 失败 'ERR|...'；避免"写入文件即报成功"的假绑定。"""
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat = platform or 'quark'
    try:
        ck = _load_ck(plat)
    except Exception as e:
        return 'ERR|读取 %s 登录态失败: %s' % (plat, str(e)[:80])
    if not ck:
        return 'ERR|缺少 %s 登录态，请先绑定' % plat
    # P0.64 机制级：探活统一查 LIST_SPECS，不再按 _EXTRA_PLATS 硬编码谎报"已验证有效"。
    # 有列目录能力 → 真实列根目录探活（401/业务失败如实报错）；
    # 未注册列目录能力 → 只认"凭证已落库"，明确标注未验证列目录（三态诚实，不假绿）。
    # 新平台注册 LIST_SPECS 一行即自动获得真实探活，不再逐个改本函数。
    if not _list_spec(plat).get('verify'):
        return 'ok|%s 登录态已保存（该平台未注册列目录探活，有效性请在取链/下载时验证）' % plat
    r = cmd_pan_list('/', plat)
    return ('ERR|' + r[4:]) if r.startswith('ERR|') else 'ok|%s 登录态有效' % plat


# P0.66 取证：HTTP 错误原文的最后一发（脱敏只留 body，不含 header）。
# 真机 400/401 的服务端 message 此前被丢弃，导致沙箱无凭证只能盲猜契约。
_LAST_LIST_RAW = {'url': '', 'body': ''}


def _list_http_json(url, headers, body=None, timeout=20):
    """列目录统一 HTTP+JSON 取数：返回 (ok, dict|err_str)。
    err_body=True 保留服务端 4xx/5xx 原文（P0.66），不再只报 http_400/401 让真机看不到原因。"""
    import json as _json
    hdr = dict(headers or {})
    data = None
    method = 'GET'
    if body is not None:
        # P0.67：空 dict {} 表示 POST 但不带 data（getDriveInfo 场景）。
        # P0.73：字面字符串 '{}' 是哨兵，发官方 AList 的字面 body `{}`（util.go:107
        #   req.SetBody("{}")）——阿里 v2/user/get 必须带这个 body，否则服务端报
        #   InvalidRequestJSONFormat "request body is invalid Json format"（真机 1000020236）。
        method = 'POST'
        if body == '{}':
            data = b'{}'
            hdr.setdefault('Content-Type', 'application/json')
        elif body:
            data = _json.dumps(body).encode('utf-8')
            hdr.setdefault('Content-Type', 'application/json; charset=utf-8')
    st, pl, rs = _pan.http_get(url, timeout=timeout, method=method, headers=hdr, data=data,
                               err_body=True, return_status=True)
    # 成功 pl=(status,body)，HTTP 错误 pl=(code,err_body)，网络错误 pl=None
    code, raw = (pl if isinstance(pl, tuple) else (200, pl)) if st == 'ok' else (
        (pl if isinstance(pl, tuple) else (rs, '')))
    _LAST_LIST_RAW['url'] = url.split('?')[0]
    _LAST_LIST_RAW['body'] = str(raw)[:600]
    if st != 'ok':
        return False, 'HTTP %s: %s' % (code, str(raw)[:250])
    payload = pl[1] if isinstance(pl, tuple) else pl
    try:
        return True, _json.loads(payload)
    except Exception:
        return False, '非 JSON 响应: ' + str(payload)[:250]


# 阿里列目录：对齐 AList **web 版** drivers/aliyundrive（2026-11-27 官方真身取证）
# 根因：App 存的是 web token（auth.aliyundrive.com/v2/account/token 换的 access_token），
#   与开放平台 access_token 是两套体系。上一版用开放平台域名/端点打 web token → AUTH 失败。
# 官方/业内真身（2026-11-27 P0.75 纠正——域名与路径必须配套）：
#   ① POST https://api.alipan.com/v2/user/get {} 直接取 default_drive_id
#      —— 阿里云盘 PDS 官方 GetUser 文档 + 公开 SDK 一致：v2/user/get 响应含 default_drive_id；
#      P0.74 把 open 平台路径 /adrive/v1.0/user/getDriveInfo 套到 web 域名 api.alipan.com → 真机 404 uri not exist；
#      P0.68-73 误用 SHA256(user_id)（ECC 签名私钥种子/deviceID，非 drive_id）→ 真机 InvalidParameter.DriveId。
#      P0.73 已证 v2/user/get 在此域名通（那次拿到 user_id 才走到 sha256 报错）。
#   ② POST https://api.alipan.com/v2/file/list，body{drive_id,parent_file_id,limit,marker,...}
#   ③ Authorization: "Bearer\t"+token（官方是 Bearer+Tab；空格亦兼容，这里沿用规范空格）
ALI_WEB_API = 'https://api.alipan.com'
_ali_drive_id_cache = {}
_ali_uid_cache = {}   # P0.76: ck -> user_id，供 file/list 算 X-Device-Id=sha256(user_id)

# P0.71 阿里 access_token 过期自愈（真机 1000020234 原文坐实）：
#   凭证串本就存 `access_token=...; refresh_token=...`（扫码 exchange 落库格式），
#   但列目录遇 AccessTokenExpired 时没用 refresh_token，让用户干瞪眼去重绑。
#   按真机原文 code/message 判定过期 → 自动 refresh 换 token + 写回凭证 + 重试列目录。
_ALI_EXPIRED_CODES = ('AccessTokenInvalid', 'AccessTokenExpired', 'InvalidAccessToken')


def _ali_token_expired(j):
    """仅按服务端原文判 token 过期，不猜。
    P0.72：j 可为 dict（HTTP 200 解析后）或原始 body 字符串（HTTP 401 err_body=True 保留的原文）。
    真机 1000020235 是 401+JSON body，_list_http_json 返回 (False, 'HTTP 401: {...}')，
    必须直接看原文判定，不能被 ok=False 吞掉——否则 P0.71 自愈链路根本不触发。"""
    if isinstance(j, dict):
        if str(j.get('code') or '') in _ALI_EXPIRED_CODES:
            return True
        s = str(j.get('message') or '')
    else:
        s = str(j or '')
    return any(k in s for k in _ALI_EXPIRED_CODES)


def _ali_refresh_access_token(ck):
    """凭证串里的 refresh_token 换新 access_token 并写回；失败返回 ''（不臆造）。"""
    import re as _re
    import json as _json
    m = _re.search(r'(?:refresh_token|refreshToken)=([^;&]+)', ck or '')
    rt = m.group(1).strip() if m else ''
    if not rt:
        return ''
    payload = _json.dumps({'grant_type': 'refresh_token', 'refresh_token': rt})
    ok, body, _ = _qr_http('https://auth.aliyundrive.com/v2/account/token',
                           method='POST', data=payload, timeout=12,
                           headers={'Content-Type': 'application/json',
                                    'Referer': 'https://www.aliyundrive.com/'})
    if not ok:
        return ''
    try:
        j = _json.loads(body)
    except Exception:
        return ''
    at = j.get('access_token') or ''
    if not at:
        return ''
    rt_new = j.get('refresh_token') or rt
    tt = j.get('token_type') or ''
    auth = (tt + ' ' + at).strip() if tt else at
    new_ck = 'access_token=' + auth + '; refresh_token=' + rt_new
    try:
        import cred_store
        cred_store.save('ali', new_ck)   # 写回，避免下次列目录又过期
    except Exception:
        pass
    return new_ck


def _ali_drive_id_ex(auth, ck):
    """取 drive_id=v2/user/get.default_drive_id；返回 (did, expired)。
    P0.75：P0.74 把 open 平台路径 /adrive/v1.0/user/getDriveInfo 套到 web 域名
    api.alipan.com → 真机 404 `uri(/v1.0/user/getDriveInfo) not exist`（1000020238）。
    域名与路径必须配套：web token 场景（api.alipan.com）用 /v2/*，官方文档与
    公开实现 SDK 一致证明 POST /v2/user/get 响应直接含 default_drive_id。
    P0.68-73 误用 SHA256(user_id)（ECC 签名私钥种子/deviceID，非 drive_id）→ 真机 InvalidParameter.DriveId。"""
    if ck in _ali_drive_id_cache:
        return _ali_drive_id_cache[ck], False
    hdr = {'Authorization': auth, 'Content-Type': 'application/json',
           'User-Agent': ALI_UA, 'Referer': 'https://www.alipan.com/',
           'Origin': 'https://www.alipan.com', 'X-Canary': 'client=Android,app=adrive,version=v4.1.0'}
    # P0.75：drive_id 真源 = web 域名自己的 /v2/user/get.default_drive_id（非 open 平台路径、非 sha256）；
    # body '{}'（P0.73 官方 SetBody("{}")，P0.73 真机已证此端点通）。
    ok, j = _list_http_json(ALI_WEB_API + '/v2/user/get', hdr, '{}')
    if not ok:
        # P0.72：401+JSON body 时 j='HTTP 401: {...}' 字符串，err_body 原文在 _LAST_LIST_RAW。
        # 必须按原文判过期，否则 ok=False 直接吞掉信号（真机 1000020235 就是这样）。
        return '', bool(_ali_token_expired(_LAST_LIST_RAW['body']))
    if _ali_token_expired(j):
        return '', True
    did = str(j.get('default_drive_id') or '')
    if not did:
        return '', False
    # P0.76：v2/user/get 同时带 user_id，缓存下来算 X-Device-Id（AList driver.go:71 = sha256(user_id)）
    uid = str(j.get('user_id') or '')
    if uid:
        _ali_uid_cache[ck] = uid
    _ali_drive_id_cache[ck] = did
    return did, False


def _ali_drive_id(auth, ck):
    """兼容旧调用：只返回 did。"""
    return _ali_drive_id_ex(auth, ck)[0]


def _ali_list_once(dir_id, ck):
    """单次列目录尝试；token 过期时返回 EXPIRED| 交由外层 refresh 自愈。"""
    token = _ali_token(ck)
    if not token:
        return 'AUTH|阿里列目录需 access_token（请先绑定），无法判定'
    auth = token if token.lower().startswith('bearer ') else ('Bearer ' + token)
    did, expired = _ali_drive_id_ex(auth, ck)
    if expired:
        return 'EXPIRED|' + _LAST_LIST_RAW['body'][:300]
    if not did:
        # P0.70：带出 v2/user/get 的服务端原文（成功无 user_id / HTTP 错误两种都覆盖），
        # 用户点刷新即可看到真实返回，不用抓包。
        _raw = _LAST_LIST_RAW['body'][:400].replace('\n', ' ').replace('\r', ' ')
        return ('AUTH|阿里取不到 user_id/drive_id，%s 原文: %s'
                % (_LAST_LIST_RAW['url'], _raw))
    parent = 'root' if _fid(dir_id) in ('', '0', 'root') else _fid(dir_id)
    # P0.76：一次对齐 AList aliyundrive/util.go getFiles 完整契约（真机 items 空 = 缺 fields:"*"/设备头）：
    #   ① header 必带 X-Device-Id(=sha256 user_id)、x-request-id(uuid)、X-Canary、Referer=alipan.com/；
    #      X-Signature 是 ECC 设备会话签名，列目录不校验（业内 PoC 明确「列目录可不校验，取下载链接才要」），
    #      且 Chaquopy 无 ecdsa 库，不强造；缺它真机仍能进 file/list（已证 P0.75 返回成功空 items）。
    #   ② body 必带 fields:"*" 及 4 个 thumbnail/expire 字段——新版阿里云盘无 fields 时 items 不填充，
    #      这正是真机 1000020239 返回 items:[] 的直接原因。
    import hashlib as _hl
    import uuid as _uuid
    uid = _ali_uid_cache.get(ck, '')
    dev_id = _hl.sha256(uid.encode('utf-8')).hexdigest() if uid else ''
    hdr = {'Authorization': auth, 'Content-Type': 'application/json',
           'User-Agent': ALI_UA, 'Referer': 'https://alipan.com/',
           'Origin': 'https://www.alipan.com', 'X-Canary': 'client=Android,app=adrive,version=v4.1.0',
           'x-request-id': str(_uuid.uuid4())}
    if dev_id:
        hdr['X-Device-Id'] = dev_id
    ok, j = _list_http_json(ALI_WEB_API + '/v2/file/list', hdr,
                            {'drive_id': did, 'parent_file_id': parent, 'limit': 200,
                             'marker': '', 'order_by': 'name', 'order_direction': 'ASC',
                             'fields': '*',
                             'image_thumbnail_process': 'image/resize,w_400/format,jpeg',
                             'image_url_process': 'image/resize,w_1920/format,jpeg',
                             'video_thumbnail_process': 'video/snapshot,t_0,f_jpg,ar_auto,w_300',
                             'url_expire_sec': 14400})
    if not ok:
        # P0.72：file/list 也可能 401+JSON body，同样按 err_body 原文判过期并自愈。
        if _ali_token_expired(_LAST_LIST_RAW['body']):
            return 'EXPIRED|' + _LAST_LIST_RAW['body'][:300]
        return 'ERR|阿里列目录失败: ' + str(j)[:250]
    if _ali_token_expired(j):
        return 'EXPIRED|' + str(j)[:300]
    if str(j.get('code') or '') not in ('', '200'):
        return 'AUTH|阿里列目录业务失败(code=%s): %s' % (j.get('code'), str(j.get('message') or '')[:100])
    out = []
    for f in (j.get('items') or []):
        is_dir = str(f.get('type')) == 'folder'
        fid = str(f.get('file_id') or '')
        name = f.get('name') or ''
        size = 0 if is_dir else int(f.get('size') or 0)
        out.append('%s\t%s\t%s\t%d\t%s' % (fid, name, name, size, 'dir' if is_dir else _kind_of(name)))
    if not out:
        return 'DIAG|阿里列目录空 items，原始响应=%s' % _LAST_LIST_RAW['body'][:300]
    return '\n'.join(out)


def _ali_my_list(dir_id, ck):
    """列目录：token 过期自动用 refresh_token 换新并写回凭证，再重试一次（P0.71）。"""
    r = _ali_list_once(dir_id, ck)
    if not r.startswith('EXPIRED|'):
        return r
    new_ck = _ali_refresh_access_token(ck)
    if not new_ck:
        return ('AUTH|阿里 access_token 已过期，凭证中无可用 refresh_token，'
                '需在账号里重新扫码绑定（不是列目录契约问题）；原文: ' + r[len('EXPIRED|'):][:250])
    r2 = _ali_list_once(dir_id, new_ck)
    if r2.startswith('EXPIRED|'):
        return 'AUTH|阿里 refresh 后仍过期，需重新扫码绑定；原文: ' + r2[len('EXPIRED|'):][:250]
    return r2


# 123 web 版列目录（AList drivers/123 util.go 真身，2026-11-27 官方取证）
# 病灶：上一版拿 web token 打 open-api.123pan.com/api/v2/file/list → 真机 code=200020
#   「OpenAPI 仅限购买开发者权益包用户使用」。App 存的 token 来自 login.123pan.com
#   sign_in（web token），不是开放平台 token，两个体系不通用。
# 真身：GET yun.123pan.com/b/api/file/list/new，头 platform:web/app-version:3 +
#   Authorization: Bearer；URL 必须带 signPath(crc32 防重放) 否则业务拒绝；返回
#   data.InfoList[]（Type=1 目录），Next=-1 为末页，翻页用 Page 参数。
P123_WEB_API = 'https://yun.123pan.com/b/api'


def _123_sign_url(url):
    """AList 123/util.go GetApi + signPath：给 URL 追加 crc32 防重放 query（web 版必需）。"""
    import random as _rd
    import time as _tm
    import zlib as _zlib
    from urllib.parse import urlparse, parse_qsl, urlencode
    table = b'adefghlmyijnopkrstubcvwsz'
    rand = str(int(round(1e7 * _rd.random())))
    now = _tm.time() + 8 * 3600  # CST=UTC+8，对齐 AList time.FixedZone("CST",8*3600)
    ts = str(int(now))
    now_str = bytearray(_tm.strftime('%Y%m%d%H%M', _tm.gmtime(now)).encode('ascii'))
    for i in range(len(now_str)):
        now_str[i] = table[now_str[i] - 48]
    time_sign = str(_zlib.crc32(bytes(now_str)) & 0xffffffff)
    path = urlparse(url).path
    data = '|'.join([ts, rand, path, 'web', '3', time_sign])
    data_sign = str(_zlib.crc32(data.encode('utf-8')) & 0xffffffff)
    u = urlparse(url)
    q = dict(parse_qsl(u.query))
    q[time_sign] = '%s-%s-%s' % (ts, rand, data_sign)
    return u._replace(query=urlencode(q)).geturl()


def _123_my_list(dir_id, ck):
    if not ck:
        return 'AUTH|123 列目录需 Bearer token（请先绑定）'
    from urllib.parse import urlencode
    auth = ck if ck.lower().startswith('bearer ') else ('Bearer ' + ck)
    parent = 0 if _fid(dir_id) in ('', '0', 'root') else _fid(dir_id)
    hdr = {'origin': 'https://yun.123pan.com', 'referer': 'https://yun.123pan.com/',
           'authorization': auth, 'user-agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)',
           'platform': 'web', 'app-version': '3'}
    out = []
    for page in range(1, 51):  # 防死循环上限
        q = urlencode({'driveId': '0', 'limit': '100', 'next': '0',
                       'orderBy': 'file_id', 'orderDirection': 'desc',
                       'parentFileId': parent, 'trashed': 'false', 'SearchData': '',
                       'Page': page, 'OnlyLookAbnormalFile': '0',
                       'event': 'homeListFile', 'operateType': '4', 'inDirectSpace': 'false'})
        ok, j = _list_http_json(_123_sign_url(P123_WEB_API + '/file/list/new?' + q), hdr)
        if not ok:
            return 'ERR|123 列目录失败: ' + str(j)[:150]
        if j.get('code') not in (0, '0', 200, '200'):
            return 'AUTH|123 列目录业务失败(code=%s): %s' % (j.get('code'), str(j.get('message') or '')[:100])
        data = j.get('data') or {}
        for f in (data.get('InfoList') or []):
            is_dir = int(f.get('Type') or 0) == 1
            fid = str(f.get('FileId') or '')
            name = f.get('FileName') or ''
            size = 0 if is_dir else int(f.get('Size') or 0)
            out.append('%s\t%s\t%s\t%d\t%s' % (fid, name, name, size, 'dir' if is_dir else _kind_of(name)))
        nxt = str(data.get('Next') or '-1')
        if nxt == '-1' or not (data.get('InfoList') or []):
            break
    if not out:
        return 'DIAG|123 列目录空 InfoList，原始响应=%s' % _LAST_LIST_RAW['body'][:300]
    return '\n'.join(out)


# 天翼列目录（AList drivers/189 getFiles 真身，2026-11-27 取证）
# 病灶：上一版参数 parentId/limit/offset 全错 → 400。真身 GET listFiles.action，
#   参数 folderId/pageSize/pageNum/mediaType/iconOption/orderBy；返回 fileListAO 下
#   folderList(目录) + fileList(文件) 两个数组；根 folderId=-11。
def _tianyi_my_list(dir_id, ck):
    from urllib.parse import urlencode
    token, cookie = _tianyi_cred(ck)
    if not token:
        return 'AUTH|天翼列目录需 accessToken（请先绑定）'
    hdr = {'accesstoken': token, 'Cookie': cookie, 'User-Agent': TIANYI_UA,
           'Referer': TIANYI_REFERER, 'Accept': 'application/json;charset=UTF-8',
           'X-Requested-With': 'XMLHttpRequest'}
    parent = '-11' if _fid(dir_id) in ('', '0', 'root', '-11') else _fid(dir_id)
    out = []
    for page in range(1, 51):  # 防死循环上限
        q = urlencode({'folderId': parent, 'pageSize': 100, 'pageNum': page,
                       'mediaType': 0, 'iconOption': 5, 'orderBy': 'lastOpTime', 'descending': 'true'})
        ok, j = _list_http_json('https://cloud.189.cn/api/open/file/listFiles.action?' + q, hdr)
        if not ok:
            return 'ERR|天翼列目录失败: ' + str(j)[:150]
        if str(j.get('res_code')) not in ('', '0'):
            return 'AUTH|天翼列目录业务失败(res_code=%s): %s' % (j.get('res_code'), str(j.get('res_message') or '')[:100])
        ao = j.get('fileListAO') or {}
        folders = ao.get('folderList') or []
        files = ao.get('fileList') or []
        for f in folders:
            out.append('%s\t%s\t%s\t%d\tdir' % (str(f.get('id') or ''), f.get('name') or '', f.get('name') or '', 0))
        for f in files:
            name = f.get('name') or ''
            out.append('%s\t%s\t%s\t%d\t%s' % (str(f.get('id') or ''), name, name, int(f.get('size') or 0), _kind_of(name)))
        if not folders and not files:
            break
    if not out:
        return 'DIAG|天翼列目录空 fileListAO，原始响应=%s' % _LAST_LIST_RAW['body'][:300]
    return '\n'.join(out)


def _115_my_list(dir_id, ck):
    """115 列自己网盘：GET webapi.115.com/files（公开契约），Cookie 整串（含 UID/SEID）。
    根 cid=0。取证来源：参考实现6家登录报告 + 115 webapi（P0.64），沙箱无真凭证未端到端验证。"""
    if not ck:
        return 'AUTH|115 列目录需含 UID/SEID 的 Cookie（请先绑定）'
    hdr = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://115.com/',
           'X-Requested-With': 'XMLHttpRequest', 'Cookie': ck}
    cid = '0' if _fid(dir_id) in ('', '0', 'root') else _fid(dir_id)
    ok, j = _list_http_json('https://webapi.115.com/files?aid=1&cid=%s&opener=folder&offset=0&limit=100&order=name&asc=1' % cid, hdr)
    if not ok:
        return 'ERR|115 列目录失败: ' + str(j)[:150]
    if not j.get('state'):
        return 'AUTH|115 列目录业务失败(state=%s)' % j.get('state')
    out = []
    for f in (j.get('data') or []):
        is_dir = int(f.get('cat') or 0) == 0 or bool(f.get('folder'))
        fid = str(f.get('fid') or f.get('n') or '')
        name = f.get('n') or ''
        size = 0 if is_dir else int(f.get('s') or 0)
        out.append('%s\t%s\t%s\t%d\t%s' % (fid, name, name, size, 'dir' if is_dir else _kind_of(name)))
    return '\n'.join(out)


# ── P0.102 移动云盘(139/yidong)列目录（公开实现 web139.py 真机跑通契约复刻）──
# 取证：公开实现（2026-11-02 真机跑通
# 目录枚举/上传/改名/删除）+ docs/web-api-analysis.md + AListGo/alist drivers/139 + 139pan-tmdb 契约。
# POST {host}/file/list，body 紧凑 JSON，mcloud-sign=URL编码body字符排序→base64→md5 + md5(ts:rand) → md5 大写。
# 鉴权 Authorization: Basic <base64(prefix:account:payload)>——用户从 yun.139.com DevTools 复制 Basic 后值。
# 凭证形态是 Authorization（不是 Cookie），与 _139_my_dlink 一致；列表/取链同源。
def _139_mcloud_sign(body, ts, rand):
    import hashlib as _hl, base64 as _b64, urllib.parse as _up
    encoded = _up.quote(body, safe="-_.!~*'()")
    shuffled = ''.join(sorted(encoded))
    d = _hl.md5(_b64.b64encode(shuffled.encode('utf-8'))).hexdigest()
    d += _hl.md5(('%s:%s' % (ts, rand)).encode('utf-8')).hexdigest()
    return _hl.md5(d.encode('utf-8')).hexdigest().upper()


def _139_my_list(dir_id, ck):
    """移动云盘列自己的文件：POST /file/list（hcy web API），分页 nextPageCursor。
    ck = 浏览器 yun.139.com 的 Authorization（Basic 后面的 base64 值，可带 Basic 前缀）。"""
    import json as _json, time as _t, random as _rd, string as _st
    auth = ck.strip()
    if auth.lower().startswith('basic '):
        auth = auth[6:].strip()
    if not auth:
        return 'AUTH|移动云盘列目录需 Authorization（yun.139.com DevTools 复制 Basic 后值）'
    host = 'https://yun.139.com/hcy'   # 官方回退 host（路由 qryRoutePolicy 可拿 personal 域名，此处用回退值）
    headers_base = {
        'Accept': 'application/json, text/plain, */*',
        'Authorization': 'Basic ' + auth, 'Caller': 'web', 'Cms-Device': 'default',
        'Content-Type': 'application/json;charset=UTF-8', 'Mcloud-Channel': '1000101',
        'Mcloud-Client': '10701', 'Mcloud-Route': '001', 'Mcloud-Version': '7.14.0',
        'x-DeviceInfo': '||9|7.14.0|chrome|120.0.0.0|||windows 10||zh-CN|||',
        'x-huawei-channelSrc': '10000034', 'x-inner-ntwk': '2', 'x-m4c-caller': 'PC',
        'x-m4c-src': '10002', 'x-SvcType': '1', 'X-Yun-Api-Version': 'v1',
        'X-Yun-App-Channel': '10000034', 'X-Yun-Channel-Source': '10000034',
        'X-Yun-Client-Info': '||13|7.14.0|chrome|120.0.0.0|||windows 10||zh-CN|||dW5kZWZpbmVk||',
        'X-Yun-Module-Type': '100', 'X-Yun-Svc-Type': '1',
    }
    out, cursor = [], ''
    root = _fid(dir_id)
    if root in ('', '0', 'root'):
        root = '/'
    for _ in range(100):   # 防无限翻页
        body = _json.dumps({
            'orderBy': 'updated_at', 'orderDirection': 'DESC',
            'pageInfo': {'pageCursor': cursor, 'pageSize': 500},
            'parentFileId': root,
        }, ensure_ascii=False, separators=(',', ':'))
        ts = _t.strftime('%Y-%m-%d %H:%M:%S', _t.localtime())
        rand = ''.join(_rd.choice(_st.ascii_letters + _st.digits) for _ in range(16))
        hdr = dict(headers_base)
        hdr['Mcloud-Sign'] = '%s,%s,%s' % (ts, rand, _139_mcloud_sign(body, ts, rand))
        st, pl, rs = _pan.http_get(host + '/file/list', timeout=25, method='POST',
                                   headers=hdr, data=body.encode('utf-8'),
                                   err_body=True, return_status=True)
        code, raw = (pl if isinstance(pl, tuple) else (200, pl)) if st == 'ok' else (
            (pl if isinstance(pl, tuple) else (rs, '')))
        _LAST_LIST_RAW['url'] = host + '/file/list'
        _LAST_LIST_RAW['body'] = str(raw)[:600]
        if st != 'ok':
            if str(code) in ('401', '403'):
                return 'AUTH|移动云盘登录态失效(HTTP %s)，请重新复制 Authorization 绑定' % code
            return 'ERR|移动云盘列目录失败 HTTP %s: %s' % (code, str(raw)[:200])
        payload = pl[1] if isinstance(pl, tuple) else pl
        try:
            doc = _json.loads(payload)
        except Exception:
            return 'ERR|移动云盘列目录返回非 JSON: ' + str(payload)[:200]
        if doc.get('success') is False:
            return 'AUTH|移动云盘列目录被拒(%s): %s' % (doc.get('code'), str(doc.get('message'))[:100])
        data = doc.get('data') if isinstance(doc.get('data'), dict) else {}
        for f in (data.get('items') or []):
            is_dir = f.get('type') == 'folder'
            fid = str(f.get('fileId') or '')
            name = f.get('name') or ''
            size = 0 if is_dir else int(f.get('size') or 0)
            out.append('%s\t%s\t%s\t%d\t%s' % (fid, name, name, size, 'dir' if is_dir else _kind_of(name)))
        cursor = str(data.get('nextPageCursor') or '')
        if not cursor:
            break
    return '\n'.join(out)


def _quark_my_list(dir_id, ck, plat='quark'):
    """夸克/UC 列自己网盘目录（从 cmd_pan_list 抽出，按能力表注册，行为不变）。"""
    from urllib.parse import quote
    fid = _fid(dir_id)
    q = (f'/1/clouddrive/file?pr=ucpro&fr=pc&pdir_fid={quote(fid, safe="")}'
         f'&_page=1&_size=200&_fetch_total=1&_fetch_sub_count=1')
    # P0.63: 列目录单请求超时 30s→8s。同步编排全局预算 20s，30s 单请求会撞穿预算
    # 被误记为 timeout（云盘页单次浏览无预算所以能通）。8s 仍远大于正常列目录耗时，
    # 且只影响列目录路径，不改分享/转存/下载（那些仍用 _pan_req 默认 30s）。
    ok, d = _pan._pan_req(q, platform=plat, cookie=ck, timeout=8)
    if not ok:
        return 'ERR|列目录失败: ' + str(d)[:200]
    if d.get('status') != 200:
        # 业务失败（登录态失效/无权限）不能吞成空目录——三态不折叠
        return 'ERR|列目录业务失败(status=%s): %s' % (d.get('status'), str(d.get('message') or '')[:120])
    out = []
    for f in ((d.get('data') or {}).get('list') or []):
        fid = f.get('fid') or ''
        name = f.get('file_name') or ''
        is_dir = bool(f.get('dir'))
        size = 0 if is_dir else int(f.get('size') or 0)
        kind = 'dir' if is_dir else _kind_of(name, f.get('format_type') or '')
        out.append(f'{fid}\t{name}\t{name}\t{size}\t{kind}')
    return '\n'.join(out)


# ── 列目录能力表（对齐 DL_SPECS；P0.64 从源头根治「登录成功却 guest 401」共性）──
# 病灶：旧 cmd_pan_list 硬编码 baidu/xunlei/quark 三分支，其余平台静默 fallback 到
# 夸克协议（_pan_req → PAN_PLATFORMS['quark']），拿别家 token 打夸克域名 → 服务端判 guest → 401。
# 机制：统一查表分发 + fail-closed；新增平台只在表里注册一行，不再改 cmd_pan_list 分支；
# 未注册平台明确报错，绝不静默串协议（对齐 DL_SPECS 的 _dl_spec fail-closed 口径）。
# 各平台真身列目录实现需逐家 dex/抓包取证（同 DL_SPECS），注册即自动获得列目录+探活。
LIST_SPECS = {
    'quark':  {'list': lambda d, ck: _quark_my_list(d, ck, 'quark'), 'verify': True},
    'uc':     {'list': lambda d, ck: _quark_my_list(d, ck, 'uc'), 'verify': True},
    'baidu':  {'list': lambda d, ck: _baidu_my_list(_baidu_root_fix(d or '/'), ck), 'verify': True},
    'xunlei': {'list': lambda d, ck: _xunlei_my_list(_fid(d), ck), 'verify': True},
    # P0.64 首批补入：4 家公开列目录契约（沙箱无真凭证，需真机验证；失败明确报 AUTH/ERR 不假绿）。
    'ali':    {'list': _ali_my_list, 'verify': True},
    '123':    {'list': _123_my_list, 'verify': True},
    'tianyi': {'list': _tianyi_my_list, 'verify': True},
    '115':    {'list': _115_my_list, 'verify': True},
    # P0.102 移动云盘(139)：hcy/file/list + mcloud-sign（公开实现 真机跑通契约复刻）
    '139':    {'list': _139_my_list, 'verify': True},
    # 光雅/蓝奏/蓝奏优享：暂无公开列目录契约（取链已有），fail-closed 明确提示，不静默串夸克。
}


def _list_spec(plat):
    """列目录能力查询：未注册返回空表（fail-closed，不默认夸克）。"""
    return dict(LIST_SPECS.get(plat or 'quark') or {})


def cmd_pan_list(dir_id, platform):
    """列自己网盘目录：查 LIST_SPECS 能力表分发，返回 TSV: id\tname\tpath\tsize\tkind。
    未注册平台明确报错（不再静默 fallback 夸克报假 401）——新增平台只加表项即自动接入。"""
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat = platform or 'quark'
    spec = _list_spec(plat)
    lister = spec.get('list')
    if not lister:
        return ('ERR|%s 未注册列目录能力（LIST_SPECS），不能用夸克协议代列；'
                '请在该平台 dex/抓包取证后注册一行，或从列表走取链' % plat)
    ck = _load_ck(plat)
    if not ck:
        return 'ERR|缺少 %s 登录态（写 ~/.codebuddy/.%s_cookie 或设 %s_COOKIE）' % (plat, plat, plat.upper())
    try:
        raw = lister(dir_id, ck)
    except Exception as e:
        return 'ERR|%s 列目录异常: %s' % (plat, str(e)[:120])
    # v0.4.3 排序扩展：给每行追加第6列 platform（来源盘真值）。mtime 真身无数据源，
    # 不伪造——Kotlin 侧时间排序检测到全 0 时如实降级按名称，不骗人。
    if raw.startswith('ERR|') or not raw.strip():
        return raw
    out = []
    for ln in raw.splitlines():
        if not ln.strip():
            continue
        cols = ln.split('\t')
        out.append('\t'.join(cols[:5] + [plat]))
    return '\n'.join(out)


def cmd_pan_save(url, code, target_dir, platform):
    """转存分享到网盘：复用真身 cmd_pan_save（fid 数组/轮询/快照全是真身逻辑）。

    v0.7.95：真身默认按文件名剔除确定垃圾（share_clean 判据），本包装不关它——
    净化到转存的闭环默认生效；要整包转再显式传 no_clean=True。
    """
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat = (_pan.pan_parse_share_ex(url)[1] or platform or 'quark')
    _m = _cap_mode(plat, '转存')
    if _m != 'native':
        return 'WEB|%s 暂不支持应用内转存（能力表 mode=%s），请用网页端或换支持的平台' % (plat, _m)
    ns = Namespace(url=url, passcode=code or '', fid='', match='', fids='',
                   no_clean=False,
                   to=target_dir or '0', json=False)
    rc, out = _run_cli(_pan.cmd_pan_save, ns)
    return ('ok|' if rc == 0 else 'ERR|') + out[:600]


def cmd_pan_save_sel(url, code, target_dir, platform, fids_csv):
    """按 UI 勾选的 fid 白名单转存（v0.7.95）。

    fids_csv 为空 → 等价 cmd_pan_save；不为空 → 真身取「净化后 ∩ 白名单」，
    所以勾选也绕不过判据，不会因为手滑把引流文件转进来。
    """
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat = (_pan.pan_parse_share_ex(url)[1] or platform or 'quark')
    _m = _cap_mode(plat, '转存')
    if _m != 'native':
        return 'WEB|%s 暂不支持应用内转存（能力表 mode=%s），请用网页端或换支持的平台' % (plat, _m)
    # v0.7.98 暂存前预检：百度链接先过免登录快检，-21/140 死链直接拦截，避免白搬
    if plat == 'baidu':
        try:
            from probe_alive import _baidu_fast
            _sid = _pan.pan_parse_share_ex(url)[0]
            if _sid:
                _st, _detail, _owner = _baidu_fast(_sid)
                if _st == 'dead':
                    return 'ERR|分享已失效（%s），取消转存' % _detail
        except ImportError:
            pass   # probe_alive 不可用时别挡转存，让原生判据兜底
    ns = Namespace(url=url, passcode=code or '', fid='', match='',
                   fids=(fids_csv or '').strip(), no_clean=False,
                   to=target_dir or '0', json=False)
    rc, out = _run_cli(_pan.cmd_pan_save, ns)
    return ('ok|' if rc == 0 else 'ERR|') + out[:600]


def cmd_pan_share_ls(url, code='', platform=''):
    """分享文件清单 + 逐项净化判定（JSON 字符串），给 App 清单预览用。

    ok=false 表示列不了（平台不支持 / 分享不可用），调用方必须如实展示，不得当空列表。
    """
    if not _ready():
        return json.dumps({'ok': False, 'reason': 'pan.py 真身未打包: ' + _IMPORT_ERR},
                          ensure_ascii=False)
    plat = (_pan.pan_parse_share_ex(url)[1] or platform or 'quark')
    ns = Namespace(url=url, passcode=code or '', limit=500)
    rc, out = _run_cli(_pan.cmd_pan_share_ls, ns)
    out = (out or '').strip()
    if out.startswith('{'):
        return out
    return json.dumps({'ok': False, 'reason': out or ('清单为空（rc=%s）' % rc)},
                      ensure_ascii=False)


# ── v0.7.14 P0-2 游客取链（按参考实现 getGuestShareDownloadLink，复用 pan.py 现成四步）──
# 证据：参考实现 QuarkApi.kt:496-535（DOWNLOAD_URL + fids/fids_token/pwd_id/stoken/speedup_session/token，
# 响应 Set-Cookie 取 __pugs 回带 CDN；23018 超 50MB、31001 需登录）；
# pan.py:347/364/433/444 已有 sharepage/token + detail 的现成四步（不传 cookie=游客态）。
# 本函数只把这些现成能力串起来 + 捕获 __pugs，不新造 HTTP 层（http_get_cookie_aware 同 SSRF 防护）。
GUEST_MAX_BYTES = 50 * 1024 * 1024  # 夸克游客上限约 50MB（参考实现实测，23018）

# ── v0.7.94 分享元信息旁路（名称/文件数/大小/分享者）──
# 为什么用 thread-local：批量测活是 ThreadPool 并发 3 条，全局变量会把 A 分享的名字
# 串到 B 分享的卡片上。thread-local 保证「谁取的链、谁读到的就是谁的元信息」。
# 为什么不改返回签名：成功 4 元组 / 失败 3 元组已被多处索引访问，加一项要全量改调用方；
# 旁路读取对现有调用零影响，失败分支也能带出已解析到的名字（需登录时卡片照样有名字）。
_meta_local = threading.local()


def _meta_reset(keep_sid=None):
    """清空元信息。keep_sid 给了且与上次同一分享时，保留标题/分享者——
    游客链失败转登录链会在中间 reset 一次，不能把刚拿到的名字冲掉。"""
    old = getattr(_meta_local, 'v', None) or {}
    if keep_sid and old.get('sid') == keep_sid:
        _meta_local.v = {k: old[k] for k in ('sid', 'title', 'owner', 'name') if old.get(k)}
    else:
        _meta_local.v = {}


def _meta_update(**kw):
    cur = getattr(_meta_local, 'v', None) or {}
    cur.update({k: v for k, v in kw.items() if v not in (None, '')})
    _meta_local.v = cur


def share_meta():
    """最近一次取链解析到的分享元信息（同线程）。
    字段：title=分享标题、name=展示名（标题或首个文件）、files=文件数、size=总字节、owner=分享者。"""
    return dict(getattr(_meta_local, 'v', None) or {})


def _meta_top(items):
    """记录顶层目录信息。夸克 detail 不返回 total/size（实测 data 只有 is_owner/list），
    文件数取顶层文件夹的 include_items（实测=6，与网页「共 7 个文件」同源），散文件取 len。"""
    first = items[0] if items else {}
    is_dir = bool(first.get('dir'))
    files = int(first.get('include_items') or 0) if is_dir else len(items)
    size = 0 if is_dir else sum(int(it.get('size') or 0) for it in items)
    _meta_update(files=files, size=size,
                 name=(getattr(_meta_local, 'v', {}) or {}).get('title')
                      or (first.get('file_name') or first.get('name') or ''))


def _pugs_from_setcookies(cookies):
    """从 Set-Cookie 列表取 __pugs=值（参考实现 QuarkApi.kt:546-549 口径），返回可直接当 Cookie 头用。"""
    for kv in (cookies or []):
        if kv.startswith('__pugs=') and len(kv) > len('__pugs='):
            return kv
    return ''


def _guest_share_dlink(share_id, plat, code='', file_ref=''):
    """游客取链：用分享参数（不带账号 Cookie）换直链 + 服务端下发的 __pugs。
    返回 (url, headers, size, name)；失败 return ('ERR|...', {}, 0, '') 交上层三态透传。
    输入 share_id=pwd_id；file_ref 可空——空则取分享里第一个文件（解析整段链接场景）。
    v0.7.33：name 取 detail items[].file_name（真实文件名）——旧版丢名字导致落盘用 shareId hash。"""
    if plat not in ('quark', 'uc'):
        return ('ERR|游客取链当前仅夸克/UC 支持（该平台通用限制），平台=%s' % plat, {}, 0, '')
    if not _ready():
        return ('ERR|pan.py 真身未打包: ' + _IMPORT_ERR, {}, 0, '')
    try:
        _meta_reset()   # v0.7.94：每次取链从空开始，避免复用上一条的标题
        # 步1：sharepage/token 拿 stoken（pan.py 现成端点，游客不传 cookie）
        # v0.7.21 对齐标准 getShareToken（QuarkApi.kt:131-142）：body 补
        # support_visit_limit_private_share=true（私有分享游客可取的关键开关），
        # UA 用 API_USER_AGENT（我方 QUARK_PC_UA 与之逐字相同），URL 去掉 uc_param_str。
        ok, r = _pan._pan_req('/1/clouddrive/share/sharepage/token?pr=ucpro&fr=pc',
                              {'pwd_id': share_id, 'passcode': code or '',
                               'support_visit_limit_private_share': True},
                              platform=plat, ua=QUARK_PC_UA)
        if not ok:
            return ('ERR|游客取链 stoken 失败(网络): %s' % str(r)[:60], {}, 0)
        if r.get('status') != 200 or not (r.get('data') or {}).get('stoken'):
            ec = r.get('code')
            msg = r.get('message') or ''
            if ec == 31001:
                return ('ERR|该分享需登录夸克网盘后才能下载（31001）', {}, 0)
            return ('ERR|游客 stoken 失败 code=%s %s' % (ec, msg[:40]), {}, 0)
        stoken = r['data']['stoken']
        # v0.7.94：token 响应里就有分享标题与分享者（实测 data 含 title/author.nick_name），
        # 先记下来——后面即便取链失败（需登录/超限），卡片照样能显示这是哪条分享。
        _tk = r.get('data') or {}
        _meta_update(sid=share_id, title=_tk.get('title') or '',
                     owner=((_tk.get('author') or {}).get('nick_name') or ''),
                     name=_tk.get('title') or '')
        # 步2：sharepage/detail 拿 fid + share_fid_token（游客不传 cookie）
        fid, fid_token = '', ''
        if file_ref:
            fid = file_ref
        # v0.7.21 对齐标准 getShareFiles（QuarkApi.kt:163-195）：补 ver=2 等固定参数 +
        # Origin 头（参考实现注释「否则可能返回 400」）+ API_USER_AGENT；size 100 与参考实现一致。
        pf0 = (_pan.PAN_PLATFORMS.get(plat) or _pan.PAN_PLATFORMS['quark'])

        def _ls(pdir_fid):
            """列一层分享目录。返回 (True, items) 或 (False, 错误串)。"""
            ok2, d2 = _pan._pan_req(
                '/1/clouddrive/share/sharepage/detail?pr=ucpro&fr=pc'
                '&pwd_id=%s&stoken=%s&pdir_fid=%s&ver=2&force=0&_page=1&_size=100'
                '&_fetch_banner=0&_fetch_share=0&fetch_relate_conversation=0'
                '&_fetch_total=1&_sort=file_type:asc,file_name:asc'
                % (share_id, __import__('urllib.parse', fromlist=['quote']).quote(stoken, safe=''),
                   pdir_fid),
                # v0.7.23：CORS Origin 无 path——referer 带尾斜杠会 403 Invalid CORS request
                # （参考实现 QuarkApi.kt:196/296 硬编码无斜杠 https://pan.quark.cn）
                platform=plat, ua=QUARK_PC_UA, origin=pf0['referer'].rstrip('/'))
            if not ok2:
                # v0.7.23：不再把失败折叠成空列表——真 403/网络错必须透进 E3 detail
                return False, '游客取链 detail 请求失败: %s' % str(d2).strip()[:200]
            if d2.get('status') != 200:
                return False, ('游客取链 detail 业务失败 code=%s %s'
                               % (d2.get('code'), str(d2.get('message') or '')[:120]))
            _items = ((d2.get('data') or {}).get('list') or [])
            if str(pdir_fid) == '0':
                _meta_top(_items)   # v0.7.94 顶层目录：文件数/大小/首个名字
            return True, _items

        # v0.7.93 目录型分享：根目录常常只放一个文件夹（资料包），旧逻辑跳过 dir 直接
        # 判「没有可下载文件」→ 批量测活把有效分享全判死。改为 BFS 下钻，找到第一个
        # 真文件再取链；层数/目录数双上限，避免深目录把测活拖死。
        fname, size = '', 0
        top_items, frontier, seen_dirs, scanned = [], ['0'], set(), 0
        while frontier and not fid and scanned < 12:
            nxt = []
            for pd in frontier:
                scanned += 1
                ok2, items = _ls(pd)
                if not ok2:
                    return ('ERR|' + items, {}, 0)
                if pd == '0':
                    top_items = items
                for it in items:
                    if it.get('dir'):
                        dfid = it.get('fid') or ''
                        if dfid and dfid not in seen_dirs:
                            nxt.append(dfid)
                        continue
                    if file_ref and it.get('fid') != file_ref:
                        continue
                    fid = it.get('fid') or ''
                    fid_token = it.get('share_fid_token') or ''
                    fname = it.get('file_name') or it.get('name') or ''
                    size = int(it.get('size') or 0)
                    break
                if fid:
                    break
            if fid:
                break
            seen_dirs.update(frontier)
            frontier = nxt
        # 步3：file/download（参考实现 DOWNLOAD_URL 口径），body 带分享参数，游客不传账号 Cookie
        if not fid:
            if not top_items:
                return ('ERR|游客取链未找到可下载文件（分享为空）', {}, 0)
            return ('ERR|分享含文件夹但未发现可下载文件（目录可能为空或层数过深）', {}, 0)
        pf = (_pan.PAN_PLATFORMS.get(plat) or _pan.PAN_PLATFORMS['quark'])
        url = pf['api'] + '/1/clouddrive/file/download?pr=ucpro&fr=pc&sys=win32&ve=' + download_ve(plat)
        body = json.dumps({
            'fids': [fid], 'fids_token': [fid_token], 'pwd_id': share_id,
            'stoken': stoken, 'speedup_session': '', 'token': '',
        }).encode('utf-8')
        hdr = {'User-Agent': QUARK_PC_UA, 'Referer': pf['referer'],
               'Content-Type': 'application/json'}
        st, payload, rs, setcookies = _pan.http_get_cookie_aware(
            url, timeout=30, headers=hdr, method='POST', data=body, err_body=True)
        pugs = _pugs_from_setcookies(setcookies)
        if st != 'ok':
            # v0.7.20：err_body=True 时 payload=(code, body)，把服务端正文带进 detail
            # 风控/失效/需登录在 E3 一眼可辨，不再只剩 http_401 一个码
            body_hint = ''
            if isinstance(payload, tuple) and len(payload) >= 2 and payload[1]:
                body_hint = str(payload[1]).strip().replace('\r', ' ').replace('\n', ' ')[:160]
            detail = (' | ' + body_hint) if body_hint else ''
            return ('ERR|游客取链 download 请求失败(%s)%s' % (rs, detail), {}, 0)
        try:
            j = json.loads(payload)
        except Exception:
            return ('ERR|游客取链响应非 JSON（风控页/HTTP 错误）', {}, 0)
        ec = j.get('code')
        if j.get('status') != 200 and ec != 0:
            if ec == 23018:
                return ('ERR|该文件超出游客可获取大小上限（约 50MB，23018），请登录后再试', {}, 0)
            if ec == 31001:
                return ('ERR|该分享需登录后下载（31001）', {}, 0)
            return ('ERR|游客取链失败 code=%s %s' % (ec, (j.get('message') or '')[:40]), {}, 0)
        data = j.get('data') or []
        if not data:
            return ('ERR|游客取链未返回直链', {}, 0)
        durl = data[0].get('download_url') or ''
        if not durl:
            return ('ERR|游客取链 download_url 为空', {}, 0)
        dsize = int(data[0].get('size') or size or 0)
        if dsize > GUEST_MAX_BYTES:
            return ('ERR|文件大小 %d 超过游客上限 50MB，请登录后再试' % dsize, {}, 0)
        # 下载头：必须带 __pugs（缺它 CDN 412），且不带账号 Cookie
        headers = {'Referer': pf['referer'], 'User-Agent': QUARK_PC_UA}
        if pugs:
            headers['Cookie'] = pugs
        return (durl, headers, dsize, fname)
    except Exception as _e:
        return ('ERR|游客取链异常(%s): %s' % (type(_e).__name__, str(_e)[:60]), {}, 0, '')


def _login_share_dlink(share_id, plat, ck, code='', file_ref=''):
    """v0.7.25 登录态取链（参考实现真源照搬）：免转存优先，失败回退转存。
    参考实现 QuarkApi.kt:565-603 免转存=游客同六字段(fids/fids_token/pwd_id/stoken/
    speedup_session/token)＋账号 Cookie；token/detail/download 三步全带 CK
    (getShareToken :137 / getShareFiles :193 / getDownloadLink :581)。
    21001 根因=旧登录态把分享短码当 fid 打只发 fids 的 file/download(pan_shim:594/613)，
    本函数改用 detail 拿到的真 fid+share_fid_token，与游客链同源只多带 CK。
    免转存失败(31001/需登录/空直链)→参考实现 KernelProvisioner.kt:455-463 回退：
    sharepage/save 转存拿新 fid(QuarkApi.kt:359-368)→task 轮询 save_as_top_fids[0]
    (:377-394)→再取链。返回 (url, headers, size) 或 ('ERR|...', {}, 0)，三态不假绿。
    """
    if plat not in ('quark', 'uc'):
        return ('ERR|登录取链当前仅夸克/UC 支持（该平台通用限制），平台=%s' % plat, {}, 0)
    if not _ready():
        return ('ERR|pan.py 真身未打包: ' + _IMPORT_ERR, {}, 0)
    try:
        from urllib.parse import quote as _q
        _meta_reset(share_id)   # v0.7.94：与游客链同一分享则保留已取到的标题，不清空

        # 步1 stoken（参考实现 getShareToken :131-144，登录态带 CK）
        ok, r = _pan._pan_req('/1/clouddrive/share/sharepage/token?pr=ucpro&fr=pc',
                              {'pwd_id': share_id, 'passcode': code or '',
                               'support_visit_limit_private_share': True},
                              platform=plat, cookie=ck, ua=QUARK_PC_UA)
        if not ok or r.get('status') != 200 or not (r.get('data') or {}).get('stoken'):
            ec = r.get('code') if isinstance(r, dict) else None
            return ('ERR|登录取链 stoken 失败 code=%s %s'
                    % (ec, str(r.get('message') if isinstance(r, dict) else r)[:60]), {}, 0)
        stoken = r['data']['stoken']
        _tk = r.get('data') or {}
        _meta_update(sid=share_id, title=_tk.get('title') or '',
                     owner=((_tk.get('author') or {}).get('nick_name') or ''),
                     name=_tk.get('title') or '')

        # 步2 detail 拿 fid + share_fid_token（参考实现 getShareFiles :163-195，登录态带 CK）
        fid, fid_token = '', ''
        if file_ref:
            fid = file_ref
        pf0 = (_pan.PAN_PLATFORMS.get(plat) or _pan.PAN_PLATFORMS['quark'])

        def _ls2(pdir_fid):
            ok2, d2 = _pan._pan_req(
                '/1/clouddrive/share/sharepage/detail?pr=ucpro&fr=pc'
                '&pwd_id=%s&stoken=%s&pdir_fid=%s&ver=2&force=0&_page=1&_size=100'
                '&_fetch_banner=0&_fetch_share=0&fetch_relate_conversation=0'
                '&_fetch_total=1&_sort=file_type:asc,file_name:asc'
                % (share_id, _q(stoken, safe=''), pdir_fid),
                platform=plat, cookie=ck, ua=QUARK_PC_UA, origin=pf0['referer'].rstrip('/'))
            if not ok2 or d2.get('status') != 200:
                return False, '登录取链 detail 失败: %s' % str(d2)[:120]
            _items = ((d2.get('data') or {}).get('list') or [])
            if str(pdir_fid) == '0':
                _meta_top(_items)   # v0.7.94 顶层目录：文件数/大小/首个名字
            return True, _items

        # v0.7.93 与游客链同修：目录型分享（根目录只有文件夹）必须下钻，否则登录后同样误判
        fname, size = '', 0
        top_items, frontier, seen_dirs, scanned = [], ['0'], set(), 0
        while frontier and not fid and scanned < 12:
            nxt = []
            for pd in frontier:
                scanned += 1
                ok2, items = _ls2(pd)
                if not ok2:
                    return ('ERR|' + items, {}, 0, '')
                if pd == '0':
                    top_items = items
                for it in items:
                    if it.get('dir'):
                        dfid = it.get('fid') or ''
                        if dfid and dfid not in seen_dirs:
                            nxt.append(dfid)
                        continue
                    if file_ref and it.get('fid') != file_ref:
                        continue
                    fid = it.get('fid') or ''
                    fid_token = it.get('share_fid_token') or ''
                    fname = it.get('file_name') or it.get('name') or ''
                    size = int(it.get('size') or 0)
                    break
                if fid:
                    break
            if fid:
                break
            seen_dirs.update(frontier)
            frontier = nxt
        if not fid:
            if not top_items:
                return ('ERR|登录取链未找到可下载文件（分享为空）', {}, 0, '')
            return ('ERR|分享含文件夹但未发现可下载文件（目录可能为空或层数过深）', {}, 0, '')

        # 步3 免转存直取（参考实现 :565-603）：六字段 + CK
        def _direct(f, ft):
            _pf = (_pan.PAN_PLATFORMS.get(plat) or _pan.PAN_PLATFORMS['quark'])
            url = _pf['api'] + '/1/clouddrive/file/download?pr=ucpro&fr=pc&sys=win32&ve=' + download_ve(plat)
            body = json.dumps({
                'fids': [f], 'fids_token': [ft], 'pwd_id': share_id,
                'stoken': stoken, 'speedup_session': '', 'token': '',
            }).encode('utf-8')
            hdr = {'User-Agent': QUARK_PC_UA, 'Content-Type': 'application/json'}
            if ck:
                hdr['Cookie'] = ck
            st, payload, rs, setcookies = _pan.http_get_cookie_aware(
                url, timeout=30, headers=hdr, method='POST', data=body, err_body=True)
            if st != 'ok':
                hint = ''
                if isinstance(payload, tuple) and len(payload) >= 2 and payload[1]:
                    hint = str(payload[1]).strip().replace('\r', ' ').replace('\n', ' ')[:120]
                return ('ERR|登录取链 download 请求失败(%s)%s' % (rs, ' | ' + hint if hint else ''), {}, 0)
            try:
                j = json.loads(payload)
            except Exception:
                return ('ERR|登录取链响应非 JSON（风控/HTTP 错误）', {}, 0)
            ec = j.get('code')
            if j.get('status') != 200 and ec != 0:
                return ('ERR|登录取链失败 code=%s %s' % (ec, (j.get('message') or '')[:40]), {}, 0)
            data = j.get('data') or []
            if not data or not (data[0].get('download_url') or ''):
                return ('ERR|登录取链未返回直链（可回退转存）', {}, 0)
            durl = data[0]['download_url']
            dsize = int(data[0].get('size') or size or 0)
            merged = _merge_cookie_freshness(plat, ck, setcookies)
            hdrs = {'User-Agent': QUARK_PC_UA}
            if merged:
                hdrs['Cookie'] = merged
            return (durl, hdrs, dsize, fname)

        res = _direct(fid, fid_token)
        # 免转存成功直接返回
        if not res[0].startswith('ERR|'):
            return res
        # 回退转存（参考实现 :359-394）：save → task 轮询新 fid → 再取链
        ok, sv = _pan._pan_req('/1/clouddrive/share/sharepage/save?pr=ucpro&fr=pc',
                               {'pwd_id': share_id, 'stoken': stoken,
                                'fid_list': [fid], 'fid_token_list': [fid_token],
                                'to_pdir_fid': '0', 'pdir_fid': '0', 'scene': 'link'},
                               platform=plat, cookie=ck, ua=QUARK_PC_UA)
        if not ok or sv.get('status') != 200:
            return ('ERR|登录免转存失败且转存被拒: %s（免转存=%s）'
                    % (str(sv)[:80], res[0][:80]), {}, 0)
        task_id = ((sv.get('data') or {}).get('task_id') or '')
        new_fid = ''
        for _i in range(10):
            ok2, t2 = _pan._pan_req(
                '/1/clouddrive/task?pr=ucpro&fr=pc&task_id=%s&retry_index=%d'
                % (_q(task_id, safe=''), _i), platform=plat, cookie=ck, ua=QUARK_PC_UA)
            td = ((t2.get('data') or {}) if ok2 and isinstance(t2, dict) else {})
            finished = (td.get('finished_at') or 0) > 0 or td.get('status') == 2 or td.get('task_status') == 2
            if finished:
                sa = td.get('save_as') or {}
                top = sa.get('save_as_top_fids') or []
                new_fid = str(top[0]) if top else ''
                break
            import time as _t
            _t.sleep(1)
        if not new_fid:
            return ('ERR|登录转存未完成/未拿到新 fid（免转存=%s）' % res[0][:80], {}, 0)
        res2 = _direct(new_fid, '')
        if res2[0].startswith('ERR|'):
            return ('ERR|转存后取链仍失败: %s' % res2[0][:100], {}, 0)
        return res2
    except Exception as _e:
        return ('ERR|登录取链异常(%s): %s' % (type(_e).__name__, str(_e)[:60]), {}, 0)


# ── v0.7.14 P0-1 统一下载门面薄包装（不新造通道，全部复用现成能力）──────────
# Kotlin 侧 PanDownload.kt 只认这三个 cmd + LINK|base64 契约；底层仍走 DL_SPECS/_resolve_dlink。
def cmd_pan_parse(share_text):
    """嗅探：复用真身 pan_parse_share_ex。返回 'platform|shareId|code'，无法判定返回 ERR。"""
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    try:
        sid, plat = _pan.pan_parse_share_ex(share_text or '')
    except Exception as _e:
        return 'ERR|嗅探失败: ' + type(_e).__name__
    if not sid or not plat:
        return 'ERR|认不出分享链接（platform/shareId 为空）'
    # 提取码：复用 share_parser 的正则口径（[?&]pwd=xxxx）
    import re as _re
    m = _re.search(r'[?&#](?:pwd|passcode|password)=([A-Za-z0-9]{4})', share_text or '')
    code = m.group(1) if m else ''
    return '%s|%s|%s' % (plat, sid, code)


def cmd_pan_coverage():
    """覆盖度：读 DL_SPECS 注册表，返回已注册平台逗号串（UI 覆盖度标注从此自动生成）。"""
    return ','.join(sorted(DL_SPECS.keys()))


def cmd_share_clean_check():
    """云盘净化判据自检门面（v0.2.37）：跑 share_clean.selftest 的判据向量，
    返回 'OK|n/n'（判据健康）或 'FAIL|...'（判据异常）。供诊断中心 ShareCleanProbe
    只读汇总，不触发任何转存/删除，不联网、不写文件。判据单一真源在 share_clean。
    """
    try:
        import io
        from contextlib import redirect_stdout
        import share_clean as _sc
        buf = io.StringIO()
        with redirect_stdout(buf):
            ok = _sc.selftest()
        tail = buf.getvalue().strip().splitlines()
        last = tail[-1] if tail else ""
        return ("OK|" if ok else "FAIL|") + last
    except Exception as _e:                                  # noqa: BLE001
        return 'FAIL|净化判据门面异常: %s: %s' % (type(_e).__name__, str(_e)[:120])


# ── 音乐取链门面（P1 接线：music_shim 七源内核 -> 现成 Media3/dl_engine 消费链）──────────
# 设计：不改音乐内核、不改网盘主流程；本层只做「转发 + LINK|base64 协议适配」。
# 上游 music_shim 只给直链；播放/下载仍走知源现成引擎（StreamLink.parse / cmd_pan_fetch_direct）。
# 契约：
#   cmd_music_search(kw)                       -> music_shim.search_all 的 TSV（首行 ok|N，行 row|platform|...）
#   cmd_music_url(platform,songid,extras...)   -> 'LINK|' + base64(json{url,ua,ref,cookie}) 或 ERR|
#   cmd_music_best(kw,artist)                  -> 端到端搜歌+逐源取链 -> 'LINK|base64' 或 ERR|

def _music_mod():
    """懒加载 music_shim：缺席/损坏时明确报错，不拖垮网盘主流程。"""
    try:
        import music_shim as _m
        return _m, None
    except Exception as _e:                                  # noqa: BLE001
        return None, 'music_shim 不可用: %s' % str(_e)[:100]


def _music_link(addr):
    """把 'ok|<直链>' 转成 LINK|base64（与 cmd_pan_link 同协议，喂 StreamLink.parse）。"""
    import base64 as _b64
    if not addr or not addr.startswith('ok|'):
        return addr if addr and (addr.startswith('ERR|') or addr.startswith('UNKNOWN|')) \
            else 'ERR|取链返回格式异常: %s' % str(addr)[:80]
    u = addr[3:]
    try:
        import dl_engine
        u = dl_engine._clean_url(u)
    except Exception:                                        # noqa: BLE001 - 清洗失败用原链
        pass
    payload = {'url': u, 'ua': 'Mozilla/5.0', 'ref': '', 'cookie': ''}
    raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    return 'LINK|' + _b64.b64encode(raw).decode('ascii')


def cmd_music_cookie_set(plat='', cookie=''):
    """P2 v0.2.52：保存音乐平台登录 Cookie 到独立凭证库（600，不回显明文），并注入 shim 内存。"""
    try:
        import music_cookie_store as _cs
        r = _cs.save(plat, cookie)
        if r.startswith('ok|'):
            import music_shim as _m
            _m.set_music_cookie(plat, (cookie or '').strip())
        return r
    except Exception as _e:                              # noqa: BLE001
        return 'ERR|保存登录态失败: %s' % str(_e)[:80]


def cmd_music_cookie_get(plat=''):
    """查询是否已绑定（yes/no，绝不回显明文）。供 UI 回显「已绑定」。"""
    try:
        import music_cookie_store as _cs
        return _cs.has(plat)
    except Exception:
        return 'no'


def cmd_music_cookie_list():
    """列出各平台绑定状态（platform|yes|no）。"""
    try:
        import music_cookie_store as _cs
        return 'OK|' + _cs.list_all()
    except Exception as _e:                              # noqa: BLE001
        return 'ERR|%s' % str(_e)[:80]


def cmd_music_cookie_clear(plat=''):
    """清除某平台登录态，回落匿名。"""
    try:
        import music_cookie_store as _cs
        r = _cs.clear(plat)
        import music_shim as _m
        _m.set_music_cookie(plat, '')
        return r
    except Exception as _e:                              # noqa: BLE001
        return 'ERR|%s' % str(_e)[:80]


def cmd_music_cookie_load():
    """进程启动时把已保存的 Cookie 载入 shim 内存（不回显）。"""
    try:
        import music_cookie_store as _cs
        import music_shim as _m
        n = 0
        for p in ('netease', 'qq', 'kugou', 'kuwo', 'migu'):
            c = _cs.get(p)
            if c:
                _m.set_music_cookie(p, c)
                n += 1
        return 'OK|已载入 %d 个平台登录态' % n
    except Exception as _e:                              # noqa: BLE001
        return 'ERR|%s' % str(_e)[:80]


def cmd_music_blacklist_set(user_json=''):
    """P0 v0.2.52：注入用户自定义黑名单规则 JSON（端侧 SP 传来）。返回 OK|。
       规则只在本进程内存生效，不落盘、不回显明文；坏 JSON 由过滤模块回落内置。"""
    m, err = _music_mod()
    if err:
        return 'ERR|' + err
    m.set_blacklist_rules(user_json or '')
    return 'OK|黑名单规则已更新'


def cmd_music_blacklist_rules():
    """读内置默认规则 JSON（供 UI 展示/用户参考）。"""
    try:
        import music_blacklist as _bl
        return 'OK|' + json.dumps(_bl.default_rules(), ensure_ascii=False)
    except Exception as _e:                              # noqa: BLE001
        return 'ERR|读规则失败: %s' % str(_e)[:80]


def cmd_music_search(kw):
    """七源聚合搜歌 -> TSV（首行 ok|N，filter|N 计数行，后续 row|...）。"""
    m, err = _music_mod()
    if err:
        return 'ERR|' + err
    return m.search_all(kw or '')


def cmd_music_rank(platform, board):
    """官方榜单门面：platform(netease/qq/kugou) + 榜ID -> 与 search_all 同构 TSV。
    Kotlin parseTracks/playTrack 零改动，榜单曲点歌走现成 url_auto 取链。"""
    m, err = _music_mod()
    if err:
        return 'ERR|' + err
    return m.rank(platform, board)


def cmd_music_url(platform, songid, copyright_id='', resource_type='2', album_id='', tone='PQ'):
    """指定源取链 -> LINK|base64 或 ERR|。extra 字段对齐 search_all 的 row 列顺序。"""
    m, err = _music_mod()
    if err:
        return 'ERR|' + err
    return _music_link(m.url_auto(platform, songid, copyright_id, resource_type, album_id, tone))


def cmd_music_best(kw, artist=''):
    """端到端：关键词搜歌 + 逐源逐曲试链，首个有效直链 -> LINK|base64 或 ERR|。"""
    m, err = _music_mod()
    if err:
        return 'ERR|' + err
    r = m.url_best(kw or '', artist or '')
    # url_best 成功时首行 ok|<链>，后跟 SRC|/TITLE|；只取首行转 LINK，附平台信息在 LOG 层可见
    first = r.splitlines()[0] if r else ''
    return _music_link(first)


def cmd_music_lyrics(name, artist=''):
    """歌词门面：歌名(+歌手) -> OK|<行数>\\nLINE|<毫秒>|<文本>... 或 ERR/UNKNOWN。
    透传 music_shim.lyrics（lrclib 公共歌词库），不写文件、不碰其他模块。"""
    m, err = _music_mod()
    if err:
        return 'ERR|' + err
    return m.lyrics(name or '', artist or '')


def cmd_music_podcast_episodes(feed_url, limit='30'):
    """播客 RSS 门面（v0.2.53）：feedUrl -> ok|N\\nEP|标题|直链|时长|日期...
    透传 music_shim.podcast_episodes，三态诚实，不写文件、不碰凭证。"""
    m, err = _music_mod()
    if err:
        return 'ERR|' + err
    try:
        n = int(limit)
    except (ValueError, TypeError):
        n = 30
    return m.podcast_episodes(feed_url or '', n)


def cmd_music_verify(url, ref=''):
    """验活门面（v0.2.31 插件链接线）：给一条直链做 Range+帧头+Referer 验活。

    复用 music_shim._verify_media_url（与内置七源同一判据，单一真源，不重造）。
    Kotlin 侧 LxPluginRepo 在 h.url() 拿到插件直链后调本门面，坏链换下一个插件。
    返回协议（对齐 cmd_music_* 首行风格）：
      OK|<final_url>          验活通过，可播
      ERR|dead:<死因>         确认坏链（假音频/404/HTML假活），应换源
      UNKNOWN|unknown:<原因>  无法判定（超时/403/5xx），交上层按三态降级策略处理
    ref 为插件脚本提供的 Referer（防盗链），非空时作为本次验活的 Referer（优先于按 host 映射）。
    三态：OK|直链=可播；ERR|dead:<死因>=确认坏链换源；UNKNOWN|<原因>=无法判定交上层降级。
    """
    m, err = _music_mod()
    if err:
        return 'ERR|' + err
    url = (url or '').strip()
    if not url.startswith(('http://', 'https://')):
        return 'ERR|dead:非HTTP直链'
    ok, reason = m._verify_media_url(url, ref_override=(ref or '').strip())
    if ok:
        final = str(reason if str(reason).startswith('http') else url)
        # 回填 Referer：插件链脚本取不到 header，播放器请求头需要它防盗链（PlayerScreen 用 ref 字段）。
        # 优先用传入 ref，否则按 host 映射。OK|<url>|<ref> 三字段，Kotlin 侧 split('|',2) 兼容旧两字段。
        try:
            effective_ref = (ref or '').strip() or m._referer_for(final)
        except Exception:                                    # noqa: BLE001
            effective_ref = ''
        return 'OK|' + final + '|' + effective_ref
    reason = str(reason or '坏链')
    if reason.startswith('dead:'):
        return 'ERR|' + reason[5:]
    return 'UNKNOWN|' + reason.split(':', 1)[-1]


def cmd_music_health():
    """源健康台账只读快照（v0.2.34 诊断中心接入）：纯内存、不联网、不取链、不改数据。

    暴露 music_shim._SRC_HEALTH（运行时自愈台账），给 App「i Music 探针」看真机哪些源被熔断、
    成功/失败计数——治「沙箱跑通真机没跑通」。返回协议：
      OK|<src>:<state>/<ok>/<fail>;<src>...   state=CLOSED(正常)/OPEN(熔断中)/HALF-OPEN(已到期半开)
      ERR|<原因>  内核不可用（探针据此 FAIL，不假绿）
    只报计数不报链、不报凭证，天然脱敏。
    """
    m, err = _music_mod()
    if err:
        return 'ERR|' + err
    try:
        import time as _t
        now = _t.time()
        health = getattr(m, '_SRC_HEALTH', {}) or {}
        url_srcs = getattr(m, '_URL_SOURCES', ())
        parts = []
        for src in url_srcs:
            s = health.get(src) or {}
            open_until = float(s.get('open_until') or 0)
            state = 'OPEN' if open_until > now else ('HALF-OPEN' if open_until else 'CLOSED')
            parts.append('%s:%s/%d/%d' % (src, state, int(s.get('ok') or 0), int(s.get('fail') or 0)))
        return 'OK|' + ';'.join(parts) if parts else 'OK|（台账空：本会话尚未取链）'
    except Exception as _e:                                  # noqa: BLE001
        return 'ERR|health快照失败: %s' % type(_e).__name__


def cmd_music_diagnose(name='', artist='', quick='0'):
    """i Music 全链诊断门面（v0.2.34）：诊断中心「全链诊断」按钮直接调本函数。

    跑 source_doctor.diagnose_text（搜索→取链验活→歌词→源健康→建议→情况清单），
    返回完整报告字符串。用户不用描述现象，点一下就把具体原因摆出来。
    quick='1' 只跑搜索（快）；默认全链（联网，数秒~数十秒，Kotlin 侧须在 IO 线程调）。
    不写文件、不碰凭证、只读网络（继承 source_doctor 边界）。
    """
    try:
        import source_doctor as d
        return d.diagnose_text(name or '', artist or '', quick=str(quick).lower() in ('1', 'true', 'yes'))
    except Exception as _e:                                  # noqa: BLE001
        return 'ERR|诊断门面异常: %s: %s' % (type(_e).__name__, str(_e)[:120])


def cmd_music_diagnose_json(name='', artist='', quick='0'):
    """i Music 深诊结构化门面（v0.2.37）：调 source_doctor.diagnose_json 出 JSON。
    Kotlin MusicProbe.deep 解析此 JSON 出准确 state/死因/置信度/deepTier，
    取代 P0 从文本正则猜字段的脆弱做法。判据单一真源仍在 source_doctor.run。
    quick='1' 只跑搜索；不写文件、不碰凭证。异常返回 'ERR|...'。
    """
    try:
        import source_doctor as d
        return d.diagnose_json(name or '', artist or '', quick=str(quick).lower() in ('1', 'true', 'yes'))
    except Exception as _e:                                  # noqa: BLE001
        return 'ERR|诊断JSON门面异常: %s: %s' % (type(_e).__name__, str(_e)[:120])


def cmd_pan_fetch_direct(direct_url, dest_path, headers_json, expected_size='0', name=''):
    """直链下载执行（v0.7.14 P1-1）：门面 PanDownload 已取好直链+请求头（含游客 __pugs），
    本函数只把直链交给现成 dl_engine.download 执行——不取链、不新造引擎/通道。
    headers_json = JSON 字符串 {Cookie,Referer,User-Agent,...}；返回 'ok|<bytes>' 或 'ERR|...'。"""
    import json as _json
    if not direct_url or not str(direct_url).startswith('http'):
        return 'ERR|直链无效（非 http/https）'
    try:
        headers = _json.loads(headers_json) if headers_json else {}
        if not isinstance(headers, dict):
            return 'ERR|请求头格式异常'
    except Exception as _e:
        return 'ERR|请求头解析失败: %s' % type(_e).__name__
    try:
        import dl_engine
        return dl_engine.download(
            direct_url, dest_path, headers, resume=True,
            expected_size=int(expected_size or 0), owner='direct|' + (name or 'guest'))
    except Exception as _e:
        return 'ERR|直链下载异常(%s): %s' % (type(_e).__name__, str(_e)[:80])


def _b64_link(payload):
    import base64 as _b64
    return 'LINK|' + _b64.b64encode(payload.encode('utf-8')).decode('ascii')


def cmd_pan_resolve(share_id, platform, mode='login', file_ref='', code=''):
    """模式化取链：复用 DL_SPECS/_resolve_dlink（不改算法）。
    mode=guest 调 _guest_share_dlink（游客 __pugs，不传账号 Cookie）；mode=login/transfer 走注册 resolver。
    返回 'LINK|' + base64({url,headers,mode,size}) 或 'ERR|...'。"""
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat = platform or 'quark'
    mode = (mode or 'login').lower()
    try:
        name = ''
        if mode == 'guest':
            res = _guest_share_dlink(share_id, plat, code, file_ref)
            url, headers, size = res[0], res[1], res[2]
            name = res[3] if len(res) > 3 else ''
        else:
            # login/transfer：ck 取自现成凭证入口（不新造凭证通道）
            ck = _load_ck(plat)
            if not ck and mode == 'login':
                return 'ERR|缺少 %s 登录态，无法用登录态取链（可切游客模式）' % plat
            # v0.7.25：夸克/UC 登录态走参考实现免转存链（stoken+detail+六字段+CK，
            # 失败回退转存）——不再把分享短码当 fid 打只发 fids 的 _quark_my_dlink（21001 根因）。
            if plat in ('quark', 'uc'):
                res = _login_share_dlink(share_id, plat, ck, code, file_ref)
                url, headers, size = res[0], res[1], res[2]
                name = res[3] if len(res) > 3 else ''
                if url.startswith('ERR|'):
                    return url
            else:
                # 非夸克族：保留现成注册表路径（各家 resolver 自有登录契约）
                url = _resolve_dlink(file_ref or share_id, plat, ck)
                headers = {}
                size = 0
                if not url or url.startswith('ERR|'):
                    return url if url and url.startswith('ERR|') else 'ERR|取链返回空'
                spec = _dl_spec(plat)
                if spec.get('referer'):
                    headers['Referer'] = spec['referer']
                if spec.get('ua'):
                    headers['User-Agent'] = spec['ua']
                elif spec.get('resolve_ua'):
                    headers['User-Agent'] = spec['resolve_ua']
        if not url or url.startswith('ERR|'):
            return url if url and url.startswith('ERR|') else 'ERR|取链返回空 url'
        return _b64_link(json.dumps({
            'url': url, 'headers': headers, 'mode': mode, 'size': size, 'name': name,
        }, ensure_ascii=False))
    except Exception as _e:
        # 三态：异常不当成成功，也不折叠成空串
        return 'ERR|取链异常(%s): %s' % (type(_e).__name__, str(_e)[:80])


def cmd_pan_dl(file_id, platform):
    """取文件直链/下载：pan.py 无此命令，用真身底层按 /1/clouddrive/file/download 实现。
    需登录态；返回 download_url 或明确错误。"""
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat = platform or 'quark'
    ck = _load_ck(plat)
    if not ck:
        return 'ERR|缺少 %s 登录态，无法取直链' % plat
    # 统一入口：四平台查表取链（含新平台），不再分夸克族/非夸克族两套代码。
    return _resolve_dlink(file_id, plat, ck)


def cmd_pan_link(file_id, platform, alt='0'):
    """流式预览取链：只取直链+请求头，不下载。返回 'LINK|' + base64(json)，
    Kotlin 端用 Media3 DefaultHttpDataSource 带同一份 header 边下边播。

    关键点：直链含空格/鉴权串，绝不能过系统 Uri.parse；这里用 dl_engine._clean_url
    只把空白转 %20、签名一个字节不动，再 base64 包一层跨进程无损传。失败返 ERR|。

    alt='1' 备用取链通道：换夸克 app 移动 UA 走同一 file/download 接口，抗主路
    PC UA 偶发 23018/412；备用仍失败则回退主路 PC UA。仅取链兜底，不做加速。"""
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    import base64
    import dl_engine
    plat = platform or 'quark'
    ck = _load_ck(plat)
    if not ck:
        return 'ERR|缺少 %s 登录态，无法流式预览' % plat
    # 有能力表 meta 的平台（非夸克族 + 未来新平台）：统一取链后按 meta 构造 LINK。
    # 夸克族靠 alt_ua 备用 UA 通道，走下方专门分支；新平台注册 meta 即自动接入。
    spec = _dl_spec(plat)
    if spec.get('referer'):
        url = _resolve_dlink(file_id, plat, ck)
        if url.startswith('ERR|'):
            return url
        if spec.get('unescape_amp'):
            url = (url or '').replace('&amp;', '&')   # 百度签名串 &amp; 还原，否则 CDN 403
        payload = {'url': dl_engine._clean_url(url),
                   'ua': spec.get('ua') or QUARK_PC_UA,  # 观看路 UA：与本路 spec.ua 同源（浏览器 UA）
                   'ref': spec['referer'], 'cookie': ck}
        raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        return 'LINK|' + base64.b64encode(raw).decode('ascii')
    # v0.5.2 按既定口径：query 对齐 QuarkConstants.kt:63（补 sys=win32&ve=3.23.2）
    # v0.6.7：ve 按平台切（UC=1.6.1 / 夸克=3.23.2，见 download_ve），与 _quark_my_dlink 同源
    path = '/1/clouddrive/file/download?pr=ucpro&fr=pc&sys=win32&ve=3.23.2'
    path = path.replace('ve=3.23.2', 've=' + download_ve(plat))
    body = {'fids': [file_id]}
    pc_ua = QUARK_PC_UA
    used_ua = pc_ua
    ok, d = False, None
    if str(alt) == '1':
        # 备用：夸克 app 移动 UA（真实客户端 UA，非浏览器）
        app_ua = ('Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/110.0.0.0 Mobile Safari/537.36 '
                  'Quark/6.6.0.318')
        old_ua = getattr(_pan, 'PAN_UA', pc_ua)
        _pan.PAN_UA = app_ua
        try:
            ok, d = _pan._pan_req(path, body, platform=plat, cookie=ck)
            used_ua = app_ua
        finally:
            _pan.PAN_UA = old_ua
        if not ok or not (d.get('data') if isinstance(d, dict) else None):
            ok, d = False, None   # 备用失败，下面回主路
    if not ok:
        _pan.PAN_UA = pc_ua
        used_ua = pc_ua
        ok, d = _pan._pan_req(path, body, platform=plat, cookie=ck)
    if not ok:
        return 'ERR|取直链失败: ' + str(d)[:200]
    data = (d.get('data') or [])
    if not data:
        return 'ERR|未返回直链（文件可能需 pwd_id/stoken）'
    url = data[0].get('download_url') or ''
    if not url:
        return 'ERR|download_url 为空'
    ref = ((getattr(_pan, 'PAN_PLATFORMS', {}) or {}).get(plat) or {}).get(
        'referer', 'https://pan.quark.cn/')
    payload = {'url': dl_engine._clean_url(url),
               'ua': used_ua, 'ref': ref, 'cookie': ck}
    raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    return 'LINK|' + base64.b64encode(raw).decode('ascii')


def cmd_pan_pause(state_file, on):
    """控制暂停标志：on='1' 暂停，'0' 继续。分片线程每块检查；state 文件落 PAUSE。"""
    import dl_engine
    dl_engine.pause(state_file or '', str(on) == '1')
    return 'ok|pause=%s' % on


def _dl_ua_for(plat):
    """下载 UA 单一来源：DL_SPECS[plat].ua（与取链一致），缺省 fallback PAN_UA。"""
    return (_dl_spec(plat).get('ua') or getattr(_pan, 'PAN_UA', 'Mozilla/5.0'))


def _ua_fallback_ok(plat):
    """MD4 UA 降级只在 quark/uc 生效（参考实现 TurboDownloadManager 针对这两家）。"""
    return plat in ('quark', 'uc')


def _link_meta_path(dest_path):
    return dest_path + '.linkmeta'


def _bind_link_meta(dest_path, plat, url, cookie, ua, header_override=None):
    """MD2：取链时刻把头绑定固化到 .linkmeta（参考实现 requestHeadersJson 落库等价）。
    换链 rebind_cookie 只换 Cookie、保留 UA/Referer；size 来自取链 API 固化值，
    重试重绑不覆盖（参考实现 expectedSize 双校验依赖它）。写失败静默（不拖垮下载）。
    v0.5.7：视频原画链传 header_override，固化 Chrome UA + drive.uc.cn 头，
    否则 403 换链后沿用 Electron 头会再 0.0MB。"""
    try:
        import dl_engine
        spec = _dl_spec(plat)
        hdr = {'User-Agent': ua, 'Referer': spec.get('referer') or
               ((getattr(_pan, 'PAN_PLATFORMS', {}) or {}).get(plat) or {}).get(
                   'referer', 'https://pan.quark.cn/')}
        if header_override:
            hdr.update(header_override)
        old_size = _link_meta_size(dest_path)   # 保留已固化的取链 size（重试不冲掉）
        meta = dl_engine.bind_link_headers(url, hdr, cookie, size=old_size, fid='')
        with open(_link_meta_path(dest_path), 'w') as f:
            json.dump(meta, f)
    except Exception:
        pass


def _link_meta_size(dest_path):
    """读 .linkmeta 里固化的 size（换链 size 双校验用）；读不到返回 0=未知。"""
    try:
        with open(_link_meta_path(dest_path)) as f:
            return int((json.load(f) or {}).get('size') or 0)
    except Exception:
        return 0


def _dl_url(url, dest_path, plat='quark', timeout=120, cookie='', resume=True, chunks=None, owner='', ua_override=None, expected_size=0, header_override=None):
    """一步下载：取到的 download_url 交给 dl_engine（分片并发下载引擎 v2）。

    下载 CDN 与取链 API 是两道独立鉴权——取链带 cookie 成功不代表下载带 cookie 成功。
    v2 引擎：全请求头(Cookie/Referer/UA) + Range 分片(part 独立文件) + 进度 state +
    断点续传(resume) + 失败回退 + 抓 X-Quark-Error。state 与 resume 共用 part 数据。
    成功返 'ok|<字节数>'；失败返 'ERR|...'（不回显签名 URL）。三态不折叠。"""
    import dl_engine
    # 下载头/分片约束统一从 DL_SPECS 读，不再写 if plat=='xxx'。
    # 新平台只需在 DL_SPECS 加一行 meta，自动获得正确的 UA/Referer/&amp;/分片约束。
    # 百度四要素（Referer/&amp;/≤4MB 分片/UA 与取链一致）已固化在其 meta 里。
    spec = _dl_spec(plat)
    # 下载 UA 单一来源=本路 spec.ua（浏览器 UA）；MD4 403 重试可由 ua_override 降级（参考实现骨架）。
    ua = ua_override or (spec.get('ua') or getattr(_pan, 'PAN_UA', 'Mozilla/5.0'))
    ref = spec.get('referer') or ((getattr(_pan, 'PAN_PLATFORMS', {}) or {}).get(plat) or {}).get(
        'referer', 'https://pan.quark.cn/')
    max_seg = int(spec.get('max_seg') or 0)
    if spec.get('unescape_amp'):
        url = (url or '').replace('&amp;', '&')
    hdr = {'User-Agent': ua, 'Referer': ref}
    # v0.5.7 UC 视频原画链：参考实现下载头（Chrome UA + drive.uc.cn Referer/Origin）覆盖。
    # 仅当调用方显式传入 header_override（即原画链成功）时生效；普通路径零影响。
    if header_override:
        hdr.update(header_override)
    if cookie:
        hdr['Cookie'] = cookie   # ★ 关键：下载 CDN 必须带登录态，否则 412/403
    state_file = dest_path + '.state'
    # B项串行化：平台并发上限钳制（quark/uc=4，防并发提交触发 CDN 412）。
    # 钳制后的值才用于分片/目录，保证「目录名=实际分片档位」，换档旧片不串。
    eff_chunks = dl_engine.clamp_chunks(chunks, spec.get('max_chunks')) if chunks else chunks
    # part 目录按线程档位隔离：换档后分片边界变了，旧片不能再续（否则大片被当成
    # 已完成、合并损坏）。不同 chunks 用不同目录，天然不串。
    part_dir = dest_path + '.parts' + str(eff_chunks or 16)
    kw = dict(timeout=timeout, resume=resume, state_file=state_file, part_dir=part_dir, owner=owner)
    if eff_chunks:
        kw['chunks'] = int(eff_chunks)
    if max_seg:
        kw['max_seg'] = max_seg
    if expected_size and int(expected_size) > 0:
        kw['expected_size'] = int(expected_size)
    return dl_engine.download(url, dest_path, hdr, **kw)


def _clear_stale_parts(dest_path, chunks, plat=''):
    """鉴权失败后清掉陈旧分片/进度：这些 part 属于已失效的旧直链，
    留着会被下次 resume 当成有效进度复用→合并出错文件。只删本文件隔离目录。
    目录名须与 _dl_url 的钳制后档位一致（B项串行化），否则清不到旧片。"""
    import shutil
    import dl_engine
    eff = dl_engine.clamp_chunks(chunks, _dl_spec(plat).get('max_chunks')) if chunks else chunks
    pd = dest_path + '.parts' + str(eff or 16)
    try:
        shutil.rmtree(pd)          # 分片目录按 dest+chunks 隔离，删它不碰别的文件
    except Exception:
        pass
    try:
        os.remove(dest_path + '.state')   # 失败态进度作废，下次从头重取链重下
    except Exception:
        pass


def _is_auth_err(r):
    """鉴权类失败判定：结构化 AUTH| 标记优先（取链层 errno/token 无 HTTP 码），
    HTTP 码/文本关键字兜底（下载层 403/412）。其它错误不重试，三态不折叠。
    v0.6.5：成功帧/非下载帧先排除——ok|44035804 的字节数含 403 子串，曾被裸子串匹配
    误判成鉴权失败，成功的 44MB 被包装成『登录态失效』红字（真机 08:28 取证）。
    403/412 改单词边界：独立 HTTP 码/errno 仍识别，纯数字字节流不再命中。"""
    if not isinstance(r, str):
        return False
    if r.startswith(('ok|', 'PAUSE|', 'WEB|', 'QR|')):  # 成功/非下载帧绝不可能是鉴权错误
        return False
    if 'AUTH|' in r:                      # resolver 显式标记，覆盖百度 errno/迅雷 token
        return True
    if any(k in r for k in ('鉴权', '登录态', 'Cookie', 'cookie')):
        return True
    import re as _re
    return bool(_re.search(r'\b(?:403|412)\b', r))


def _trim_err(r):
    """错误文案截短，避免把整段诊断塞进指引里；保留诊断头供真机定真因（限长 160）。"""
    return str(r).replace('ERR|', '', 1)[:160]


def _diag_head(r):
    """D项文案收敛：只抽诊断头（X-Quark-Error=... / errno=...），供真机定真因。
    不再把 classify_http 整段人话重复拼进外层指引（三层嵌套的根因）。"""
    import re as _re
    s = str(r or '')
    m = _re.search(r'(X-Quark-Error=[^）)\s]{1,60})', s, _re.I)
    if m:
        return m.group(1)
    m = _re.search(r'(errno=\d+)', s)
    if m:
        return m.group(1)
    return ''


# CDN 通道类故障短句。31326=风控码(hitcode 104/119)，头号诱因是单片超 5MB
# 硬限、其次直链过期/请求头不一致——不是"要求 pan.baidu.com"（上轮 mock 出来的假因果）。
# 这些与登录态无关，重绑 Cookie 无效，不能再用"登录态失效请重绑"误导用户。
_BAIDU_CDN_ERRNOS = {'31326': '风控拦截(分片超限/请求头不一致)，非登录态问题',
                     '31360': '直链已过期，需重新取链',
                     '31362': '直链签名异常（检查 &amp; 是否还原为 &）'}
# 非百度平台（uc/quark/xunlei）CDN 403/412 签名/鉴权类：与登录态无关（列目录成功已证明
# Cookie 对 API 有效），重绑 Cookie 无效。新增平台自动受益，不逐平台打补丁（B-15）。
_CDN_CHANNEL_HINT = '直链签名/鉴权被 CDN 拒绝（签名时效或风控，非登录态）'


def _cdn_errno_hint(plat, r):
    """从错误串识别 CDN 通道类故障，返回短句；非通道类返回空串。
    百度走 errno 精确映射；其它平台走 403/412 + 签名/鉴权关键词（通道类）。"""
    s = str(r or '')
    if plat == 'baidu':
        for code, desc in _BAIDU_CDN_ERRNOS.items():
            if code in s:
                return desc
        return ''
    if ('403' in s or '412' in s) and any(k in s for k in ('鉴权', '签名', '风控', '直链')):
        return _CDN_CHANNEL_HINT
    return ''


def cmd_pan_fetch(file_id, platform, dest_path, chunks='', expected_size='0', file_name=''):
    """取链 + 下载一步完成（解决直链跨进程传递致鉴权/空格解析失败）。
    v0.5.5：expected_size=网盘列表标注字节数（Kotlin 从 NetFile.size 传入），
    下载前与直链实际 total 比对，差异>10% 判试看片段/受限文件，不落盘不误报完成。
    dest_path 为 Kotlin 传入的 app 私有缓存绝对路径；成功返 'ok|<字节数>'。
    进度写 dest_path+'.state'，Kotlin 轮询显示；part 文件保留供断点续传。

    自愈闭环：鉴权/通道类失败 → 清旧分片+state → 重新取链重试一次
    （直链签名偶发错配/时效过期可自愈）；分片级风控由 dl_engine 降级单流兜底。
    仍失败返回明确指路文案。errno 已由 dl_engine.classify_http 解析，精准可判。

    UA 三路隔离：下载 UA 单一来源=DL_SPECS['baidu'].ua（浏览器 UA，与取链同值、
    独立命名），不再有 pan.baidu.com / ua_fallback 假配置（上轮 mock 假因果已废）。"""
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat = platform or 'quark'
    ck = _load_ck(plat)
    # v0.5.1 纠正：按既定口径——参考实现只有网页 Cookie 路线（/1/clouddrive/file/download
    # 取链 + __puus/__pus 新鲜度 + 头绑定 + 403/410 换链续传 + UA 降级），没有
    # OAuth 开放平台通道。v0.4.7 自造的 OAuth 优先是偏离，真机取链 errno 404 实证。
    # 官方 token 代码保留但默认不走（开关常量），真机若证官方通道可用再开。
    _open_tok = ''
    _token_diag = ''
    if OAUTH_FIRST and plat in ('quark', 'uc'):
        try:
            import quark_openapi as _qo
            _open_tok = _qo._valid_token(plat)
            if not _open_tok:
                _token_diag = '官方token未生效(过期或缺失)'
        except Exception as e:
            _token_diag = 'token读取异常:%s:%s' % (type(e).__name__, str(e)[:40])
    if not ck and not _open_tok:
        return 'ERR|缺少 %s 登录态（网页 Cookie 与官方授权都无），请到「云盘」页绑定后重试' % plat
    # 分片归属 = 平台 + 文件 id：不同文件的 part/dest 缓存互不复用，杜绝串味
    owner = '%s|%s' % (plat, file_id)

    # v0.4.9 诊断：官方通道每步失败留痕，真机点一次即可定真因（原来 except:pass 全吞）。
    # 每次 _attempt 重置，只保留最终那次（自愈重试后）的失败原因，避免红字堆两次重复。
    _open_diag = []

    _attempt_no = [0]   # MD4：403 UA 降级用，同一次 cmd 内两次尝试计数

    import dl_engine

    def _attempt():
        nonlocal _open_diag
        _open_diag = []
        _attempt_no[0] += 1
        # v0.5.1 按既定口径：网页 Cookie 取链 + 网页 Cookie 下载（唯一默认路线）。
        # MD1 已在 _quark_my_dlink 合并 __puus/__pus 新鲜度回写凭证。
        use_ua = _dl_ua_for(plat)
        # v0.5.6 UC 视频原画直链（按参考实现 UCCoudViewModel.kt:272-302）：
        # UC 非会员视频裸取链会被换成 14.6MB 宣传片；先走"建分享→video_preview 原画"
        # 拿完整直链，失败回退原链（_resolve_dlink）。非视频/夸克零影响。
        # v0.5.7：原画链成功时，按引擎 downloadHeaders 覆盖下载头（Chrome UA +
        # drive.uc.cn Referer/Origin），并用 play_info.size 替换网盘标注做 expected_size。
        # v0.6.7 统一通道（用户「下载=网盘里的文件本身，与平台/格式无关」）：
        # 所有平台、所有格式一律走 file/download 原生直链（apk 已真机走通该通道）。
        # 删除 UC 视频 video_preview 原画链优先分支——真机证伪该链返回 20s 试看片头
        # （640x1422/2Mbps），非 1.32GB 原文件；且 play_info.size 覆盖网盘标注 size
        # 正是「标注1.32GB/成品42MB」错位的直接根源。
        # 原生直链若真换片，size 一致性校验（expected_size=网盘标注）会明确拦截，不冒充成功。
        dl_headers = None
        eff_expected = expected_size
        url = _resolve_dlink(file_id, plat, ck)
        if url.startswith('ERR|'):
            return url
        # MD2：取链时刻把头（UA/Referer/Cookie）与直链绑定固化到 .linkmeta，
        # 换链时只换 Cookie、保留 UA/Referer（参考实现 requestHeadersJson 等价）。
        _bind_link_meta(dest_path, plat, url, ck, use_ua, header_override=dl_headers)
        # MD4：403 重试降级 UA（参考实现 TurboDownloadManager:498-502；具体串无法判定，
        # 用通用公开 curl UA 骨架）。首次用原 UA，重试降至 curl UA；非 quark/uc 不降。
        dl_ua = dl_engine.fallback_ua(use_ua, _attempt_no[0] - 1) if _ua_fallback_ok(plat) else use_ua
        if OAUTH_FIRST and _open_tok:
            # 仅对照实验开关：真机若证官方通道可用再开，默认 False 不拖垮主路。
            try:
                import quark_openapi as _qo
                rr = _qo.cmd_quark_open_dlink(file_id, plat)
                if rr.startswith('ok|'):
                    cdn_ck = _qo.cdn_auth_cookie(_open_tok)
                    return _dl_url(rr[3:], dest_path, plat=plat, cookie=cdn_ck,
                                   resume=True, chunks=chunks, owner=owner, ua_override=dl_ua,
                                   expected_size=expected_size)
                _open_diag.append('取链:' + _trim_err(rr)[:60])
            except Exception as e:
                _open_diag.append('官方通道异常:%s:%s' % (type(e).__name__, str(e)[:50]))
        # v0.6.7 统一通道：删除按文件格式强制 HLS 的分支（真机证伪该路拿回的是试看 m3u8，
        # 拼出 42MB 片头）。所有平台、所有格式走同一条 file/download 原生下载：
        # 网盘存的是啥就下啥，不因扩展名/平台/会员态分流去拉官方转码流。
        # HLS 引擎模块及内联兜底函数保留但不再从下载主链调用；
        # 万一原生直链真返回试看流，size 一致性校验（expected_size=网盘标注）会明确 ERR 拦截，
        # 不静默标「完成」（比 v0.6.6 拼片头冒充成功更诚实，杜绝三档不符）。
        return _dl_url(url, dest_path, plat=plat, cookie=ck,
                       resume=True, chunks=chunks, owner=owner, ua_override=dl_ua,
                       expected_size=eff_expected, header_override=dl_headers)

    r = _attempt()
    # v0.6.5 双保险：成功/非下载帧直接返回，绝不进鉴权重试（与 _is_auth_err 源头修复互为兜底）
    if not isinstance(r, str) or r.startswith(('ok|', 'PAUSE|', 'WEB|', 'QR|')):
        return r
    if not _is_auth_err(r):
        return r
    # v0.5.1 改标准口径：鉴权时效失败不清片，按已下载字节续传（参考实现 stable key 复用
    # 分片目录 + expectedSize 双校验）。size 未知(0)按同一文件处理不清片；只有明确
    # size 变化才清——真机 35.3MB apk 两次取链 size 应一致，清片反丢已下字节。
    state = dl_engine.state_read(dest_path + '.state')
    old_total = state[2] if state else 0
    new_total = _link_meta_size(dest_path) or old_total
    if dl_engine.should_clear_parts(old_total, new_total, True):
        _clear_stale_parts(dest_path, chunks, plat)
    r2 = _attempt()
    if _is_auth_err(r2):
        # 通道类 errno（风控/直链过期/签名）与登录态无关：重绑 Cookie 无效，
        # 给精准指路，不再让红字前后自相矛盾（真机 31326 取证结论）。
        hint = _cdn_errno_hint(plat, r2)
        # v0.4.9 诊断：官方通道为何没走通写进红字，真机一次即可定真因（取链 errno / CDN 状态 / token 态）。
        # 只在 quark/uc 且诊断非空时拼，其它平台/成功路径零影响；限长不堆整段。
        odiag = ('｜官方通道诊断[%s]' % '；'.join(([_token_diag] if _token_diag else []) + _open_diag)) \
            if (_token_diag or _open_diag) else ''
        if hint:
            # D项文案收敛：一句人话+诊断头，绝不重复拼 _trim_err 整段（那是三层嵌套）。
            # 保留"非登录态/重绑 Cookie 无效"关键词（测试锁+真机取证结论）。
            diag = _diag_head(r2)
            return ('ERR|%s 下载通道被拒：%s，重绑 Cookie 无效，'
                    '请换网络或稍后重试%s%s' % (plat, hint, ('（%s）' % diag) if diag else '', odiag))
        return ('ERR|登录态已失效或直链鉴权失败，请到「云盘」页对 %s 重新绑定 Cookie 后重试（%s）%s'
                % (plat, _trim_err(r2), odiag))
    return r2


def cmd_pan_rm(file_id, platform):
    """删除网盘文件：复用真身 cmd_pan_rm（破坏性门禁/删前备份全复用）。
    真身默认预演，这里传 --yes 才真删（Kotlin 侧已做二次确认）。"""
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat = platform or 'quark'
    # 破坏性操作查能力表；web/guide 降级到网页端，绝不在未取证平台伪造成功（B-02 三态诚实）
    if _cap_mode(plat, '删除') != 'native':
        return 'WEB|%s 删除请用网页端操作（能力表判定 mode=%s）' % (plat, _cap_mode(plat, '删除'))
    ns = Namespace(pdir='0', recursive=False, match='', fid=file_id,
                   platform=plat, yes=True, since='', undo='')
    rc, out = _run_cli(_pan.cmd_pan_rm, ns)
    return 'ok' if rc == 0 else 'ERR|' + out[:400]


def cmd_pan_mv(file_id, dest_fid, platform):
    """移动文件/文件夹到目标目录（pan.py 无此命令，用真身底层 _pan_req 实现）。

    夸克/UC 移动 API：/1/clouddrive/file/move，body {filelist:[fid], to_pdir_fid: 目标fid}。
    防环：目标不能是自身或其后代——BFS 列 file_id 子树判断 dest 是否在内（限深 8、限 500 项）。
    与删除同级写操作，需登录态；Kotlin 侧已做角色门禁 + 目录选择器二次确认。
    """
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat = platform or 'quark'
    if _cap_mode(plat, '移动') != 'native':
        return 'WEB|%s 移动请用网页端操作（能力表判定 mode=%s）' % (plat, _cap_mode(plat, '移动'))
    ck = _load_ck(plat)
    if not ck:
        return 'ERR|缺少 %s 登录态，无法移动' % plat
    src, dst = _fid(file_id), _fid(dest_fid)
    if src == dst:
        return 'ERR|目标目录不能是自身'
    # 防环：列 src 子树，若 dst 是后代则拒绝（文件夹移动才有意义；文件会列空，跳过）
    from urllib.parse import quote
    queue = [(src, 0)]
    seen = set()
    while queue and len(seen) < 500:
        node, depth = queue.pop(0)
        if node in seen or depth > 8:
            continue
        seen.add(node)
        q = (f'/1/clouddrive/file?pr=ucpro&fr=pc&pdir_fid={quote(node, safe="")}'
             f'&_page=1&_size=200&_fetch_total=1&_fetch_sub_count=1')
        ok, d = _pan._pan_req(q, platform=plat, cookie=ck)
        if not ok or d.get('status') != 200:
            continue  # 文件不是目录：列不出来，跳过防环
        for f in ((d.get('data') or {}).get('list') or []):
            child = f.get('fid') or ''
            if child == dst:
                return 'ERR|目标目录是自身的子目录，禁止移动（防环）'
            if f.get('dir') and child not in seen:
                queue.append((child, depth + 1))
    ok, d = _pan._pan_req('/1/clouddrive/file/move?pr=ucpro&fr=pc&uc_param_str=',
                          {'filelist': [src], 'to_pdir_fid': dst}, platform=plat, cookie=ck)
    if not ok:
        return 'ERR|移动请求失败: ' + str(d)[:200]
    code = d.get('status') or d.get('code')
    if code not in (200, 0, 'ok', None):
        return 'ERR|移动被拒：code=%s %s' % (code, str(d.get('message') or '')[:120])
    return 'ok'


# ── 扩展写操作：重命名 / 新建文件夹 / 创建分享 / 上传本机文件 ──────────────
# 统一路径：quark/uc 同构走真身 _pan_req（pr=ucpro/UCBrowser 自动切换），
# baidu/xunlei 写端点未见公开可验证契约，明确 ERR 禁用（同 cmd_pan_rm/mv 口径，
# B-02 三态诚实：做不到就说做不到，绝不伪造成功）。
# 端点出处：Pandre 开发文档 §4「夸克网盘接口」+ libquarkpan 0.2.0 api.rs，
# 两者对 file/rename、file(create)、share 三步链、上传五段链完全一致。

def _baidu_share_pset(path, name, plat='baidu'):
    """百度创建公开永久分享（公开实现 取证契约）：
      POST https://pan.baidu.com/share/pset
        path_list=["<完整网盘路径>"]  schannel=4  channel_list=[]
        period=0（永久）  pwd=<4位提取码>  share_type=9
      返回 {'errno':0,'link':'https://pan.baidu.com/s/xxx',...}；link 直接是短链。
    path 必须完整（NetFile.path，百度列目录首列就是它）；拿不到明确 ERR。
    提取码本地生成 4 位字母数字并随链接返回 ?pwd=（与夸克 passcode 口径一致）。"""
    import random, string, json as _json
    ck = _load_ck(plat)
    if not ck:
        return 'ERR|缺少 baidu 登录态，无法创建分享'
    p = (path or '').strip()
    if not p:
        return 'ERR|缺少文件路径，无法创建百度分享（请用列表页重新进入）'
    if not p.startswith('/'):
        p = '/' + p
    bt = _baidu_bdstoken(ck)
    if not bt:
        return 'ERR|取不到 baidu bdstoken（登录态失效或需重新绑定，请用网页端）'
    pwd = ''.join(random.choice(string.ascii_lowercase + string.digits) for _ in range(4))
    data = {
        'path_list': _json.dumps([p], ensure_ascii=False),
        'schannel': '4', 'channel_list': '[]',
        'period': '0', 'pwd': pwd, 'share_type': '9',
    }
    try:
        d = _pan._baidu_req('https://pan.baidu.com/share/pset', ck, data, timeout=25)
    except Exception as e:
        return 'ERR|百度创建分享请求失败: ' + str(e)[:160]
    errno = d.get('errno', d.get('err_no'))
    if str(errno) not in ('0', 'None'):
        return 'ERR|百度创建分享被拒: errno=%s %s' % (errno, str(d.get('errmsg') or d.get('error_msg') or '')[:100])
    link = str(d.get('link') or d.get('shorturl') or '').strip()
    if not link:
        return 'ERR|百度创建分享未返回 link（契约可能已变，需真机联调）'
    if '?' not in link:
        link += '?pwd=' + pwd
    return 'ok|' + link


# 能力表同源：Kotlin 启动时把 assets/rules/harvest/capabilities.json 原文 push 进来，
# 三端（UI / Kotlin 门禁 / shim）读同一张表；未 push 或解析失败一律 fail-closed 走 web 降级，
# 绝不硬编码白名单、绝不伪造成功态（三态诚实 / B-02）。
_CAPABILITIES = None          # dict: platform -> {act: mode}；mode ∈ native/web/guide


def set_capabilities(json_text):
    """由 Kotlin 经 PythonBridge 注入能力表；解析失败保留旧表（fail-closed）。返回 ok/ERR。"""
    global _CAPABILITIES
    try:
        obj = json.loads(json_text) if isinstance(json_text, str) else json_text
        plats = obj.get('platforms')
        if not isinstance(plats, dict):
            return 'ERR|能力表缺 platforms'
        _CAPABILITIES = plats
        return 'ok|%d' % len(plats)
    except Exception as e:
        return 'ERR|能力表解析失败: %s' % str(e)[:100]


def _cap_mode(platform, act):
    """查能力表返回 native/web/guide；未登记或表未注入 → web（降级），不硬放行。"""
    if not isinstance(_CAPABILITIES, dict):
        return 'web'
    plats = _CAPABILITIES
    row = plats.get(platform or 'quark') or plats.get('__default__') or {}
    mode = row.get(act, 'web')
    return mode if mode in ('native', 'web', 'guide') else 'web'


def _write_guard(platform, act):
    """写操作平台门禁：查能力表。native 放行；web/guide 返回降级提示（非「尚未接入真身」硬禁）。"""
    plat = platform or 'quark'
    mode = _cap_mode(plat, act)
    if mode == 'native':
        return plat, None
    if mode == 'guide':
        return None, 'GUIDE|%s 的%s暂不支持应用内操作，请用网页端并按 App 内指引完成' % (plat, act)
    return None, 'WEB|%s 的%s请用网页端操作（能力表判定 mode=%s）' % (plat, act, mode)


def _ck_of(plat, act):
    ck = _load_ck(plat)
    return ck if ck else None


def _baidu_rename(path, new_name, plat='baidu'):
    """百度重命名真身：web 契约 /api/filemanager?opera=rename（bdstoken 认证）。
      POST https://pan.baidu.com/api/filemanager?opera=rename&async=0&onnest=fail&channel=chunlei&web=1&bdstoken=<bt>
      body: filelist=[{"path":"<完整网盘路径>","newname":"<新名>","ondup":"fail"}]
    百度列目录首列就是完整路径（见 _baidu_my_list），file_id 直接当 path 用。
    返回 'ok|<新名>'；errno 非 0 带中文提示，不吞业务码；缺凭证/路径/bdstoken 明确 ERR。
    v0.7.45：原 /xpan/file?method=filemanager&op=rename 属开放平台路径（缺 access_token → 真机 http_404），
             改走 web 端 /api/filemanager + opera/onnest/channel/web 全套契约。"""
    import json as _json
    ck = _load_ck(plat)
    if not ck:
        return 'ERR|缺少 baidu 登录态，无法重命名'
    p = (path or '').strip()
    if not p:
        return 'ERR|缺少文件路径，无法重命名百度文件（请用列表页重新进入）'
    if not p.startswith('/'):
        p = '/' + p
    name = (new_name or '').strip()
    if not name:
        return 'ERR|新名称不能为空'
    bt = _baidu_bdstoken(ck)
    if not bt:
        return 'ERR|取不到 baidu bdstoken（登录态失效或需重新绑定，请用网页端）'
    data = {
        'filelist': _json.dumps(
            [{'path': p, 'newname': name, 'ondup': 'fail'}], ensure_ascii=False),
    }
    url = ('https://pan.baidu.com/api/filemanager?opera=rename&async=0'
           '&onnest=fail&channel=chunlei&web=1&bdstoken=' + bt)
    try:
        d = _pan._baidu_req(url, ck, data, timeout=25)
    except Exception as e:
        return 'ERR|百度重命名请求失败: ' + str(e)[:160]
    errno = d.get('errno', d.get('err_no'))
    if str(errno) not in ('0', 'None'):
        return 'ERR|百度重命名被拒: errno=%s %s' % (errno, _baidu_errno_hint(errno))
    return 'ok|' + name


def cmd_pan_rename(file_id, new_name, platform):
    """重命名统一入口：
      · quark/uc → POST /1/clouddrive/file/rename {fid, file_name}
      · baidu    → POST /api/filemanager?opera=rename {path, newname, ondup}（web 契约）
    同步返回（无 task 轮询）；空名拒绝；失败返 ERR|，不吞业务 code。"""
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat, err = _write_guard(platform, '重命名')
    if err: return err
    name = (new_name or '').strip()
    if not name: return 'ERR|新名称不能为空'
    if plat == 'baidu':
        return _baidu_rename(file_id, name, plat)
    ck = _ck_of(plat, '重命名')
    if not ck: return 'ERR|缺少 %s 登录态，无法重命名' % plat
    ok, d = _pan._pan_req('/1/clouddrive/file/rename?pr=ucpro&fr=pc&uc_param_str=',
                          {'fid': _fid(file_id), 'file_name': name}, platform=plat, cookie=ck)
    if not ok: return 'ERR|重命名请求失败: ' + str(d)[:200]
    code = d.get('status') or d.get('code')
    if code not in (200, 0, 'ok', None):
        return 'ERR|重命名被拒: code=%s %s' % (code, str(d.get('message') or '')[:120])
    return 'ok'


def _baidu_mkdir(parent_path, name, plat='baidu'):
    """百度新建文件夹真身：web 契约 /api/create?a=commit（bdstoken 认证）。
      POST https://pan.baidu.com/api/create?a=commit&channel=chunlei&web=1&app_id=250528&bdstoken=<bt>&clienttype=0
      body: path=<含新名的完整目标路径>&isdir=1&block_list=[]
    百度列目录首列是完整路径（见 _baidu_my_list），parent_path 直接当父目录用；
    根目录 '0'/'root' 由 _baidu_root_fix 归一为 '/'。返回 'ok|<新名>'；
    errno 非 0 带中文提示、不吞业务码；缺凭证/路径/bdstoken 明确 ERR。
    v0.7.53：v0.7.52 误用 /api/filemanager?opera=mkdir（该 opera 非新建契约，真机 errno=2），
             改走 web 端实际新建接口 /api/create?a=commit；path 必须是「父目录/新名」完整路径。"""
    import json as _json
    ck = _load_ck(plat)
    if not ck:
        return 'ERR|缺少 baidu 登录态，无法新建文件夹'
    parent = _baidu_root_fix(parent_path)
    name = (name or '').strip()
    if not name:
        return 'ERR|文件夹名不能为空'
    bt = _baidu_bdstoken(ck)
    if not bt:
        return 'ERR|取不到 baidu bdstoken（登录态失效或需重新绑定，请用网页端）'
    # /api/create 的 path 是「要新建的完整路径」= 父目录 + 新文件夹名（根目录不要双斜杠）
    base = '' if parent == '/' else parent.rstrip('/')
    full = base + '/' + name
    data = {
        'path': full,
        'isdir': '1',
        'block_list': _json.dumps([]),
    }
    url = ('https://pan.baidu.com/api/create?a=commit&channel=chunlei&web=1'
           '&app_id=250528&bdstoken=' + bt + '&clienttype=0')
    try:
        d = _pan._baidu_req(url, ck, data, timeout=25)
    except Exception as e:
        return 'ERR|百度新建文件夹请求失败: ' + str(e)[:160]
    errno = d.get('errno', d.get('err_no'))
    if str(errno) not in ('0', 'None'):
        return 'ERR|百度新建文件夹被拒: errno=%s %s' % (errno, _baidu_errno_hint(errno))
    return 'ok|' + name


def cmd_pan_mkdir(parent_fid, name, platform):
    """新建文件夹统一入口：
      · quark/uc → POST /1/clouddrive/file {pdir_fid, file_name, dir_path, dir_init_lock}
      · baidu    → POST /api/create?a=commit {path(完整), isdir=1, block_list}（web 契约）
    同步返回；空名拒绝。v0.7.53：百度真身改 /api/create，parent_fid 为百度完整父目录路径。"""
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat, err = _write_guard(platform, '新建文件夹')
    if err: return err
    name = (name or '').strip()
    if not name: return 'ERR|文件夹名不能为空'
    if plat == 'baidu':
        return _baidu_mkdir(parent_fid, name, plat)
    ck = _ck_of(plat, '新建文件夹')
    if not ck: return 'ERR|缺少 %s 登录态，无法新建文件夹' % plat
    ok, d = _pan._pan_req('/1/clouddrive/file?pr=ucpro&fr=pc&uc_param_str=',
                          {'pdir_fid': _fid(parent_fid), 'file_name': name,
                           'dir_path': '', 'dir_init_lock': False}, platform=plat, cookie=ck)
    if not ok: return 'ERR|新建请求失败: ' + str(d)[:200]
    code = d.get('status') or d.get('code')
    if code not in (200, 0, 'ok', None):
        return 'ERR|新建被拒: code=%s %s' % (code, str(d.get('message') or '')[:120])
    return 'ok|' + str((d.get('data') or {}).get('fid') or '')


def _blacklist_key(x):
    """条目统一键（v0.7.104 两类）：字符串='n|'+文件名归一化；dict.path='p|'+路径归一化。"""
    if isinstance(x, dict):
        pp = ''.join((x.get('path') or '').strip().strip('/').split()).lower()
        return 'p|' + pp
    return 'n|' + _pan._blacklist_norm(x)


def _blacklist_disp(x):
    """条目展示串：文件名原样；路径条目加【按路径】前缀（list 给 App，remove 原样传回可对上）。"""
    if isinstance(x, dict):
        return '【按路径】' + (x.get('path') or '').strip().strip('/')
    return x


def cmd_blacklist(action, name=''):
    """黑名单库管理（v0.7.102 起 / v0.7.104 扩两类条目）：list / add / addp / remove / clear。
    add=按文件名（同名全拦）；addp=按分享内完整路径（目录连子树拦，不误杀同名）。
    库文件 ~/.codebuddy/blacklist.json（JSON 数组：字符串=文件名条目，dict.path=路径条目）。
    归一化键统一走真身 _blacklist_norm——与 share_ls 的拦截判定同源（pan.py:_blacklist_filter）。"""
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    p = os.path.expanduser('~/.codebuddy/blacklist.json')
    os.makedirs(os.path.dirname(p), exist_ok=True)
    try:
        with open(p, encoding='utf-8') as f:
            cur = json.load(f)
        if not isinstance(cur, list):
            cur = []
    except Exception:
        cur = []
    a = (action or '').strip().lower()
    if a == 'list':
        return json.dumps({'ok': True, 'items': [_blacklist_disp(x) for x in cur]}, ensure_ascii=False)
    if a == 'clear':
        open(p, 'w', encoding='utf-8').write('[]\n')
        return 'ok|黑名单已清空'
    nm = (name or '').strip()
    if not nm:
        return 'ERR|名称不能为空'
    if a == 'add':
        key = 'n|' + _pan._blacklist_norm(nm)
        if any(_blacklist_key(x) == key for x in cur):
            return 'ok|已在黑名单'
        cur.append(nm)
    elif a == 'addp':
        pp = nm.strip().strip('/')
        key = 'p|' + ''.join(pp.split()).lower()
        if any(_blacklist_key(x) == key for x in cur):
            return 'ok|已在黑名单'
        cur.append({'path': pp})
    elif a == 'remove':
        key = ('p|' + ''.join(nm.replace('【按路径】', '').strip().strip('/').split()).lower()
               if nm.startswith('【按路径】') else 'n|' + _pan._blacklist_norm(nm))
        cur = [x for x in cur if _blacklist_key(x) != key]
    else:
        return 'ERR|未知 action: ' + a
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(cur, f, ensure_ascii=False, indent=1)
    return 'ok|黑名单 %d 条' % len(cur)


def cmd_pan_share(file_id, name, platform, path=''):
    """创建公开永久分享（统一入口）：
      · quark/uc → 三步链 POST share → 轮询 task → POST share/password（file_id=fid）
      · baidu    → POST share/pset，需完整网盘路径（path 由 NetFile.path 下传）
    返回 'ok|<分享链接>' 或 'ERR|...'。新网盘只要实现真身即可在此分流，UI/桥零改。"""
    import time as _t
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat, err = _write_guard(platform, '创建分享')
    if err: return err
    if plat == 'baidu':
        return _baidu_share_pset(path, name, plat)
    ck = _ck_of(plat, '创建分享')
    if not ck: return 'ERR|缺少 %s 登录态，无法创建分享' % plat
    fid = _fid(file_id)
    title = (name or '').strip()[:100] or fid
    ok, d = _pan._pan_req('/1/clouddrive/share?pr=ucpro&fr=pc&uc_param_str=',
                          {'fid_list': [fid], 'title': title,
                           'url_type': 1, 'expired_type': 1}, platform=plat, cookie=ck)
    if not ok: return 'ERR|创建分享请求失败: ' + str(d)[:200]
    code = d.get('status') or d.get('code')
    if code not in (200, 0, 'ok', None):
        return 'ERR|创建分享被拒: code=%s %s' % (code, str(d.get('message') or '')[:120])
    task_id = (d.get('data') or {}).get('task_id') or ''
    share_id = ''
    if task_id:
        from urllib.parse import quote as _q
        for i in range(12):
            _t.sleep(2)
            ok2, t2 = _pan._pan_req(
                '/1/clouddrive/task?pr=ucpro&fr=pc&task_id=%s&retry_index=%d' % (_q(task_id, safe=''), i),
                platform=plat, cookie=ck)
            td = (t2.get('data') or {}) if ok2 and isinstance(t2, dict) else {}
            if td.get('status') == 2:
                share_id = str(td.get('share_id') or ''); break
            if td.get('status') == 3:
                return 'ERR|创建分享任务失败: ' + str(td.get('message') or '')[:120]
    if not share_id:
        return 'ERR|创建分享未确认（无 share_id，任务超时或需真机联调）'
    ok3, d3 = _pan._pan_req('/1/clouddrive/share/password?pr=ucpro&fr=pc&uc_param_str=',
                            {'share_id': share_id}, platform=plat, cookie=ck)
    if not ok3: return 'ERR|取分享链接失败: ' + str(d3)[:200]
    sd = d3.get('data') or {}
    url = sd.get('share_url') or ''
    pwd = sd.get('passcode') or ''
    if not url: return 'ERR|分享链接为空（需真机联调 share/password）'
    return 'ok|' + url + (('?pwd=' + pwd) if pwd else '')


# 上传细节来自 quarkpan 1.0.5（PyPI 开源实现）；OSS 域名/UA 必须成对出现在
# 签名 auth_meta 与请求头里，改一处就要改另一处，否则 OSS 返回 403 SignatureDoesNotMatch。
_OSS_UA_PUT = 'aliyun-sdk-js/1.0.0 Chrome Mobile 139.0.0.0 on Google Nexus 5 (Android 6.0)'
_OSS_UA_POST = 'aliyun-sdk-js/1.0.0 Chrome 139.0.0.0 on OS X 10.15.7 64-bit'


def _oss_host_ok(url):
    """OSS 直传地址白名单：只放夸克/UC/阿里云 OSS 域，杜绝服务端响应被篡改打内网。"""
    from urllib.parse import urlparse
    h = (urlparse(url).hostname or '').lower()
    return h.endswith('.aliyuncs.com') or h.endswith('.quark.cn') or h.endswith('.uc.cn')


def _http_raw(url, method, body, headers, timeout=180):
    """上传专用：读响应头（ETag 在头里，pan.http_get 不返回头）。返回 (ok, status, headers, body)。"""
    import urllib.request, urllib.error
    if not _oss_host_ok(url):
        return False, 0, {}, b'OSS host not allowed'
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            h = {k.lower(): v for k, v in resp.headers.items()}
            return True, getattr(resp, 'status', 200), h, b''
    except urllib.error.HTTPError as e:
        h = {k.lower(): v for k, v in e.headers.items()}
        return False, e.code, h, (e.read()[:300] if hasattr(e, 'read') else b'')
    except Exception as e:
        return False, 0, {}, str(e).encode('utf-8', 'replace')


def _incremental_hash_ctx(file_path, part_number, chunk_size):
    """分片 2+ 的 X-Oss-Hash-Ctx：SHA1 增量中间态（不做 padding 的 h0..h4 + 位数）。
    移植 quarkpan 1.0.5 getHashCtx；已声明为近似实现——多分片上传未经真机联调，
    失败会明确 ERR，不伪造成功（B-02）。"""
    import hashlib, struct, base64, json
    processed = (part_number - 1) * chunk_size
    with open(file_path, 'rb') as f:
        data = f.read(processed)
    h = [0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0]
    for i in range(0, len(data) - (len(data) % 64), 64):
        w = list(struct.unpack('>16I', data[i:i + 64]))
        for t in range(16, 80):
            x = w[t - 3] ^ w[t - 8] ^ w[t - 14] ^ w[t - 16]
            w.append(((x << 1) | (x >> 31)) & 0xFFFFFFFF)
        a, b, c, d, e = h
        for t in range(80):
            if t < 20:
                fn, k = (b & c) | ((~b) & d), 0x5A827999
            elif t < 40:
                fn, k = b ^ c ^ d, 0x6ED9EBA1
            elif t < 60:
                fn, k = (b & c) | (b & d) | (c & d), 0x8F1BBCDC
            else:
                fn, k = b ^ c ^ d, 0xCA62C1D6
            temp = (((a << 5) | (a >> 27)) + fn + e + k + w[t]) & 0xFFFFFFFF
            e, d, c, b, a = d, c, ((b << 30) | (b >> 2)) & 0xFFFFFFFF, a, temp
        h = [(h[0] + a) & 0xFFFFFFFF, (h[1] + b) & 0xFFFFFFFF,
             (h[2] + c) & 0xFFFFFFFF, (h[3] + d) & 0xFFFFFFFF,
             (h[4] + e) & 0xFFFFFFFF]
    ctx = {'hash_type': 'sha1', 'h0': str(h[0]), 'h1': str(h[1]), 'h2': str(h[2]),
           'h3': str(h[3]), 'h4': str(h[4]), 'Nl': str(processed * 8),
           'Nh': '0', 'data': '', 'num': '0'}
    return base64.b64encode(json.dumps(ctx, separators=(',', ':')).encode()).decode()


def cmd_pan_upload(local_path, parent_fid, platform):
    """上传本机文件到当前网盘目录（quark/uc 五段式）：
    pre → update/hash（秒传即止）→ 逐片 auth+PUT OSS → complete auth+POST 合并 → finish。
    local_path 为 Kotlin 复制到 app 私有目录后的绝对路径（Python 侧可读）。
    成功 'ok|文件名'；任何一步失败 ERR|，不伪造。多分片 hash_ctx 为近似实现，
    未经真机联调——失败如实报，可改用单分片（文件 ≤ part_size）。"""
    import hashlib, base64, json as _json, mimetypes, os, time
    from datetime import datetime, timezone
    if not _ready():
        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR
    plat, err = _write_guard(platform, '上传')
    if err: return err
    ck = _ck_of(plat, '上传')
    if not ck: return 'ERR|缺少 %s 登录态，无法上传' % plat
    if not local_path or not os.path.isfile(local_path):
        return 'ERR|本机文件不存在: %s' % str(local_path)[:120]
    size = os.path.getsize(local_path)
    name = os.path.basename(local_path)
    mime = mimetypes.guess_type(name)[0] or 'application/octet-stream'
    md5h, sha1h = hashlib.md5(), hashlib.sha1()
    with open(local_path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            md5h.update(chunk); sha1h.update(chunk)
    md5s, sha1s = md5h.hexdigest(), sha1h.hexdigest()
    now = int(time.time() * 1000)
    pre_body = {'file_name': name, 'size': size, 'pdir_fid': _fid(parent_fid),
                'format_type': mime, 'l_created_at': now, 'l_updated_at': now,
                'dir_name': '', 'ccp_hash_update': True, 'parallel_upload': False}
    ok, d = _pan._pan_req('/1/clouddrive/file/upload/pre?pr=ucpro&fr=pc&uc_param_str=',
                          pre_body, platform=plat, cookie=ck)
    if not ok: return 'ERR|预上传失败: ' + str(d)[:200]
    code = d.get('status') or d.get('code')
    if code not in (200, 0, 'ok', None):
        return 'ERR|预上传被拒: code=%s %s' % (code, str(d.get('message') or '')[:120])
    data = d.get('data') or {}
    if data.get('finish'):
        return 'ok|' + name   # 秒传：pre 命中同名同哈希
    task_id = data.get('task_id') or ''
    auth_info = data.get('auth_info') or ''
    upload_id = data.get('upload_id') or ''
    obj_key = data.get('obj_key') or ''
    bucket = data.get('bucket') or 'ul-zb'
    callback = data.get('callback') or {}
    oss_base = data.get('upload_url') or ('https://%s.oss-cn-shenzhen.aliyuncs.com' % bucket)
    part_size = int((data.get('metadata') or {}).get('part_size') or 4 * 1024 * 1024)
    if part_size < 65536: part_size = 4 * 1024 * 1024
    if not task_id: return 'ERR|预上传未返回 task_id（需真机联调）'
    # 第二步：提交哈希，命中秒传即止
    ok, d = _pan._pan_req('/1/clouddrive/file/update/hash?pr=ucpro&fr=pc&uc_param_str=',
                          {'task_id': task_id, 'md5': md5s, 'sha1': sha1s}, platform=plat, cookie=ck)
    if ok and (d.get('data') or {}).get('finish'):
        return 'ok|' + name
    # 第三步：逐片授权 + PUT
    n_parts = max(1, (size + part_size - 1) // part_size)
    if n_parts > 1 and size > 200 * 1024 * 1024:
        return 'ERR|文件过大(%s MB)，分片上传需真机联调，暂限制 200MB以内' % (size // 1048576)
    uploaded = []
    for idx in range(n_parts):
        pno = idx + 1
        cur = min(part_size, size - idx * part_size)
        with open(local_path, 'rb') as f:
            f.seek(idx * part_size)
            payload = f.read(cur)
        oss_date = datetime.now(timezone.utc).strftime('%a, %d %b %Y %H:%M:%S GMT')
        hash_ctx = '' if pno == 1 else _incremental_hash_ctx(local_path, pno, part_size)
        meta = 'PUT\n\n%s\n%s\nx-oss-date:%s\n%s/%s/%s?partNumber=%d&uploadId=%s' % (
            mime, oss_date, oss_date,
            ('x-oss-hash-ctx:%s\n' % hash_ctx) if hash_ctx else '',
            'x-oss-user-agent:%s\n' % _OSS_UA_PUT, bucket, obj_key, pno, upload_id)
        ok, d = _pan._pan_req('/1/clouddrive/file/upload/auth?pr=ucpro&fr=pc',
                              {'task_id': task_id, 'auth_info': auth_info, 'auth_meta': meta},
                              platform=plat, cookie=ck)
        auth_key = ((d.get('data') or {}) if isinstance(d, dict) else {}).get('auth_key', '') if ok else ''
        if not auth_key:
            return 'ERR|分片 %d 授权失败: %s' % (pno, str(d)[:160])
        put_url = '%s/%s?partNumber=%d&uploadId=%s' % (oss_base.rstrip('/'), obj_key, pno, upload_id)
        hdr = {'Authorization': auth_key, 'Content-Type': mime,
               'x-oss-date': oss_date, 'x-oss-user-agent': _OSS_UA_PUT,
               'Referer': 'https://pan.quark.cn/'}
        if hash_ctx: hdr['X-Oss-Hash-Ctx'] = hash_ctx
        ok, status, rhdr, rbody = _http_raw(put_url, 'PUT', payload, hdr)
        if not ok or status != 200:
            return 'ERR|分片 %d 上传失败(status=%s): %s' % (pno, status, (rbody or b'')[:120].decode('utf-8', 'replace'))
        etag = (rhdr.get('etag') or '').strip('"')
        if not etag: return 'ERR|分片 %d 未返回 ETag' % pno
        uploaded.append((pno, etag))
    # 第四步：POST 合并分片
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<CompleteMultipartUpload>\n' + '\n'.join(
        '<Part>\n<PartNumber>%d</PartNumber>\n<ETag>"%s"</ETag>\n</Part>' % (p, e)
        for p, e in uploaded) + '\n</CompleteMultipartUpload>'
    xml_md5 = base64.b64encode(hashlib.md5(xml.encode('utf-8')).digest()).decode()
    cb_b64 = base64.b64encode(_json.dumps(callback, separators=(',', ':')).encode('utf-8')).decode()
    oss_date = datetime.now(timezone.utc).strftime('%a, %d %b %Y %H:%M:%S GMT')
    merge_meta = 'POST\n%s\napplication/xml\n%s\nx-oss-callback:%s\nx-oss-date:%s\nx-oss-user-agent:%s\n/%s/%s?uploadId=%s' % (
        xml_md5, oss_date, cb_b64, oss_date, _OSS_UA_POST, bucket, obj_key, upload_id)
    ok, d = _pan._pan_req('/1/clouddrive/file/upload/auth?pr=ucpro&fr=pc',
                          {'task_id': task_id, 'auth_info': auth_info, 'auth_meta': merge_meta},
                          platform=plat, cookie=ck)
    merge_key = ((d.get('data') or {}) if isinstance(d, dict) else {}).get('auth_key', '') if ok else ''
    if not merge_key:
        return 'ERR|合并授权失败: ' + str(d)[:160]
    merge_url = '%s/%s?uploadId=%s' % (oss_base.rstrip('/'), obj_key, upload_id)
    mhdr = {'Authorization': merge_key, 'Content-Type': 'application/xml',
            'x-oss-callback': cb_b64, 'x-oss-date': oss_date,
            'x-oss-user-agent': _OSS_UA_POST, 'Content-MD5': xml_md5,
            'Referer': 'https://pan.quark.cn/'}
    ok, status, _rh, rbody = _http_raw(merge_url, 'POST', xml.encode('utf-8'), mhdr)
    if not ok or status not in (200, 203):
        return 'ERR|合并分片失败(status=%s): %s' % (status, (rbody or b'')[:120].decode('utf-8', 'replace'))
    # 第五步：finish 通知服务端
    ok, d = _pan._pan_req('/1/clouddrive/file/upload/finish?pr=ucpro&fr=pc&uc_param_str=',
                          {'task_id': task_id, 'obj_key': obj_key}, platform=plat, cookie=ck)
    if not ok: return 'ERR|完成上传请求失败: ' + str(d)[:200]
    code = d.get('status') or d.get('code')
    if code not in (200, 0, 'ok', None):
        return 'ERR|完成上传被拒: code=%s %s' % (code, str(d.get('message') or '')[:120])
    return 'ok|' + name


# ── v0.4.3 压缩/解压（纯 Python 标准库，不引第三方依赖）──
# 支持格式：zip / tar / tar.gz / tar.bz2（打包+解压）；7z/rar 需第三方库，不做也不谎报。
# 只处理 App 私有目录内的本地文件（路径白名单），不接触网盘协议——网盘上传/下载复用 cmd_pan_upload/cmd_pan_fetch。
_ARCHIVE_ALLOWED = ('zip', 'tar', 'tar.gz', 'tgz', 'tar.bz2')
import tarfile as _tarfile, zipfile as _zipfile

def _safe_local(p):
    """只接受绝对路径且位于 App 私有目录（cache/data），拒绝路径穿越。"""
    import os as _os
    try:
        ap = _os.path.abspath(p)
    except Exception:
        return None
    if not _os.path.isabs(ap):
        return None
    if '/data/data/' not in ap and '/data/user/' not in ap and '/cache/' not in ap:
        return None
    return ap

def cmd_pan_archive(local_paths_json, dest_path, fmt='zip'):
    """本机文件列表打包。local_paths_json=JSON数组字符串；dest_path=目标绝对路径；fmt ∈ zip/tar/tar.gz/tar.bz2。
    成功 'ok|路径\\t大小'；失败 ERR|，三态不伪造。"""
    import json as _json, os as _os
    f = (fmt or 'zip').lower()
    if f not in _ARCHIVE_ALLOWED:
        return 'ERR|不支持的打包格式 %s（支持 %s）' % (f, '/'.join(_ARCHIVE_ALLOWED))
    try:
        paths = _json.loads(local_paths_json)
    except Exception as e:
        return 'ERR|文件列表 JSON 非法: %s' % str(e)[:80]
    if not isinstance(paths, list) or not paths:
        return 'ERR|文件列表为空'
    dest = _safe_local(dest_path)
    if not dest:
        return 'ERR|目标路径不在 App 私有目录'
    # C项打包降级：多文件入参时，单个源文件缺失/越界不毁掉整包——跳过它、继续打
    # 其余文件，返回成功条目数 + 跳过清单（三态诚实：跳过项明确列出，不静默吞）。
    # 单文件入参行为不变：唯一文件缺失即 ERR（跳过=空包，不能伪造成功）。
    try:
        included, skipped = [], []
        for p in paths:
            sp = _safe_local(p)
            if sp and _os.path.isfile(sp):
                included.append((sp, _os.path.basename(sp)))
            else:
                skipped.append(str(p)[:80])
        if not included:
            return 'ERR|无可用源文件（%d 个缺失/越界）：%s' % (len(skipped), '；'.join(skipped[:3]))
        if f == 'zip':
            with _zipfile.ZipFile(dest, 'w', _zipfile.ZIP_DEFLATED) as z:
                for sp, name in included:
                    z.write(sp, name)
        else:
            mode = 'w:gz' if f in ('tar.gz', 'tgz') else ('w:bz2' if f == 'tar.bz2' else 'w')
            with _tarfile.open(dest, mode) as t:
                for sp, name in included:
                    t.add(sp, arcname=name, recursive=False)
        tail = ('\t跳过%d个：%s' % (len(skipped), '；'.join(skipped[:3]))) if skipped else ''
        return 'ok|%s\t%d\t已打包%d个%s' % (dest, _os.path.getsize(dest), len(included), tail)
    except Exception as e:
        return 'ERR|打包失败: %s' % str(e)[:140]

def cmd_pan_extract(archive_path, dest_dir):
    """解压本机压缩包到 App 私有目录（zip/tar/tar.gz/tar.bz2）。防路径穿越。
    成功 'ok|文件数'；失败 ERR|。7z/rar 明确不接收。"""
    import os as _os
    src = _safe_local(archive_path)
    dest = _safe_local(dest_dir)
    if not src or not dest:
        return 'ERR|路径不在 App 私有目录'
    if not _os.path.isfile(src):
        return 'ERR|压缩包不存在'
    low = src.lower()
    try:
        count = 0
        if low.endswith('.zip'):
            with _zipfile.ZipFile(src) as z:
                for m in z.namelist():
                    target = _os.path.abspath(_os.path.join(dest, m))
                    if not target.startswith(dest + _os.sep) and target != dest:
                        return 'ERR|压缩包含越界成员: %s' % m[:60]
                z.extractall(dest); count = len(z.namelist())
        elif low.endswith(('.tar', '.tar.gz', '.tgz', '.tar.bz2')):
            with _tarfile.open(src, 'r:*') as t:
                for m in t.getmembers():
                    target = _os.path.abspath(_os.path.join(dest, m.name))
                    if not target.startswith(dest + _os.sep) and target != dest:
                        return 'ERR|压缩包含越界成员: %s' % m.name[:60]
                t.extractall(dest); count = len(t.getmembers())
        else:
            return 'ERR|不支持的压缩格式（仅 zip/tar/tar.gz/tar.bz2；7z/rar 不支持）'
        return 'ok|%d' % count
    except Exception as e:
        return 'ERR|解压失败: %s' % str(e)[:140]


def self_check():
    """离线自检：真身可 import、平台表/纯函数齐备。不联网、不碰凭证。"""
    if not _ready():
        return 'FAIL|pan.py 真身未打包: ' + _IMPORT_ERR
    need = ('_pan_req', '_load_pan_cookie', 'pan_parse_share_ex',
            'cmd_pan_info', 'cmd_pan_save', 'cmd_pan_rm', 'cmd_self_check')
    miss = [n for n in need if not hasattr(_pan, n)]
    if miss:
        return 'FAIL|真身缺函数: ' + ','.join(miss)
    # 取链 UA 必须是夸克 PC 客户端串，否则 /1/clouddrive/file/download 返回 23018
    ua = getattr(_pan, 'PAN_UA', '')
    if 'quark-cloud-drive' not in ua:
        return 'FAIL|取链 UA 非夸克 PC 客户端（会 23018）: ' + ua[:60]
    pid, plat = _pan.pan_parse_share_ex('https://pan.quark.cn/s/abc123XYZ')
    if (pid, plat) != ('abc123XYZ', 'quark'):
        return 'FAIL|解析分享不符: %s/%s' % (pid, plat)
    # shim 自有能力：真身无这些命令，shim 必须提供（含本轮五个扩展功能里的四个写操作）
    for fn in ('cmd_pan_mv', 'cmd_pan_fetch', 'cmd_pan_rm',
               'cmd_pan_rename', 'cmd_pan_mkdir', 'cmd_pan_share', 'cmd_pan_upload',
               'cmd_blacklist',
               '_baidu_share_pset', '_oss_host_ok', '_incremental_hash_ctx'):
        if not callable(globals().get(fn)):
            return 'FAIL|shim 缺能力: ' + fn
    # 上传白名单必须挡住内网/元数据，放行走公域 OSS
    if _oss_host_ok('https://xx.oss-cn-shenzhen.aliyuncs.com/a'):
        pass
    else:
        return 'FAIL|上传白名单误拒合法 OSS 域'
    for bad in ('http://169.254.169.254/x', 'https://127.0.0.1/a', 'https://10.0.0.1/a'):
        if _oss_host_ok(bad): return 'FAIL|上传白名单放行内网: ' + bad
    # 统一能力表：每个注册平台必须有 resolver，且取链入口在位
    if not isinstance(globals().get('DL_SPECS'), dict):
        return 'FAIL|shim 缺统一下载能力表 DL_SPECS'
    for plat, spec in DL_SPECS.items():
        if not callable(spec.get('resolve')):
            return 'FAIL|平台 %s 未注册 resolver' % plat
    for fn in ('_baidu_my_list', '_xunlei_my_list', '_resolve_dlink'):
        if not callable(globals().get(fn)):
            return 'FAIL|shim 缺平台能力: ' + fn
    # v0.7.14 P0-1/P0-2：统一下载门面三 cmd + 游客取链必须就位
    for fn in ('cmd_pan_parse', 'cmd_pan_resolve', 'cmd_pan_coverage', '_guest_share_dlink'):
        if not callable(globals().get(fn)):
            return 'FAIL|shim 缺统一下载门面能力: ' + fn
    # 音乐门面（P1 接线）：三 cmd 必须就位，且 LINK 协议适配正确（离线纯函数验证）
    for fn in ('cmd_music_search', 'cmd_music_url', 'cmd_music_best', 'cmd_music_lyrics', 'cmd_music_rank', '_music_link'):
        if not callable(globals().get(fn)):
            return 'FAIL|shim 缺音乐门面: ' + fn
    # v0.2.45 榜单门面：离线校验契约（rank 空榜 ID 必 ERR，不假绿）
    if not cmd_music_rank('netease', '').startswith('ERR|'):
        return 'FAIL|cmd_music_rank 空榜 ID 未 fail-closed'
    if not _music_link('ok|https://cdn.example.com/a.mp3').startswith('LINK|'):
        return 'FAIL|音乐 LINK 协议适配失败'
    if not _music_link('ERR|test').startswith('ERR|'):
        return 'FAIL|音乐 ERR 未透传'
    # 门面纯函数离线验证（不联网）：嗅探契约 + 覆盖度 + 无凭证游客不假绿
    _ps = cmd_pan_parse('https://pan.quark.cn/s/abc123XYZ?pwd=a1b2')
    if not _ps.startswith('quark|abc123XYZ|'):
        return 'FAIL|cmd_pan_parse 契约不符: ' + _ps[:60]
    if 'quark' not in cmd_pan_coverage():
        return 'FAIL|cmd_pan_coverage 缺 quark'
    _bad = _guest_share_dlink('x', 'baidu')  # 非夸克/UC 必须明确 ERR，不假绿
    if not _bad[0].startswith('ERR|'):
        return 'FAIL|游客取链非夸克平台未 fail-closed'
    # P0-3：115 加密协议 + 123 直链解码，离线可验证部分
    try:
        import pan115_crypto as _c115
        _c = _c115.self_check()
        if not _c.startswith('OK|'):
            return 'FAIL|115 crypto: ' + _c[:60]
    except Exception as _e:
        return 'FAIL|115 crypto 模块不可用: %s' % _e
    _b64url = __import__('base64').b64encode(b'https://cdn.example.com/f').decode()
    if not _123_decode_url(_b64url).startswith('http'):
        return 'FAIL|123 DownloadURL base64 解码失败'
    if not _123_decode_url('https://x.com/download-v2?params=' + _b64url).startswith('http'):
        return 'FAIL|123 download-v2 params 解码失败'
    # P0-3 续：4 家取链算法离线向量（蓝奏 acw_sc__v2 / 139 AES-CBC / 优享 AES-ECB 时间戳）
    _acw = _lanzou_acw_sc_v2('0123456789abcdef0123456789abcdef01234567')
    if _acw != 'd2c7186598ab1a508a4f6064e4fa746323ab17c6':
        return 'FAIL|蓝奏 acw_sc__v2 向量不符: ' + _acw
    _139p = '{"dlFromOutLinkReqV3":{"linkID":"abc"}}'
    if _139_decrypt_body(_139_encrypt_body(_139p)) != _139p:
        return 'FAIL|139 AES-CBC body 往返不符'
    if len(_ilanzou_aes_timestamp()) != 32:
        return 'FAIL|优享 AES-ECB 时间戳长度非 32hex'
    try:
        import pan_aes as _aes
        if not _aes.self_check().startswith('OK|'):
            return 'FAIL|pan_aes 标准向量未过'
    except Exception as _e:
        return 'FAIL|pan_aes 模块不可用: %s' % _e
    # 光雅设备签名/captcha 未入 dump → 必须明确 ERR，不许假绿
    if not _guangya_my_dlink('x', '').startswith('ERR|'):
        return 'FAIL|光雅未取证平台未 fail-closed'
    # 防劫持层：装失败不判 FAIL（它是增强，非登录/下载能力本身），如实附带状态。
    ng = _NET_GUARD_STATUS if '_NET_GUARD_STATUS' in globals() else '未接入'
    return ('OK|pan.py 真身就位(%d行) + shim 适配层就绪'
            '(统一 DL_SPECS 入口: %s，新平台注册即接入；防劫持: %s)'
            % (1685, '/'.join(sorted(DL_SPECS)), ng))


if __name__ == '__main__':
    print(self_check())
