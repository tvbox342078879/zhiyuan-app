#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
宝藏·云盘知识库 —— SOP 自动安装/验证脚本（人和机器都能照抄执行）。

设计（对应 README P0.24 / B-18 可溯源）：
  - 声明式补丁表 SOP_PATCHES：每条登记 marker（幂等检测）+ ops（源码逐字补丁）+ checks（验证断言）+ steps（可照抄步骤）。
  - op 三型（文本全部与 pan_shim.py 逐字一致，可回退可应用）：
      swap  (old, new)      —— 把未修复态 old 精确换成已修复态 new
      after (anchor, text)  —— 在 anchor 首次出现处之后插入 text
      before(anchor, text)  —— 在 anchor 首次出现处之前插入 text
  - 三态诚实：APPLIED（marker 在位，跳过）/ NOT_APPLIED（锚点在，可打）/ UNDETERMINED（锚点缺失，不硬改）/ FAILED。
  - 幂等可重跑：已应用 SOP 再跑只 SKIP；打补丁用原子写 + .sop.bak 备份。
  - 零明文凭证：只改源码文本，不读写任何 cookie/token。

用法（项目根执行）：
  python3 scripts/apply_sop.py list                      # 列出全部 SOP 状态
  python3 scripts/apply_sop.py show  BD-08               # 打印可照抄操作步骤
  python3 scripts/apply_sop.py verify [ID|all]           # 验证补丁断言是否到位
  python3 scripts/apply_sop.py apply  [ID|all] [--dry-run] # 应用补丁（幂等；已应用跳过）
  python3 scripts/apply_sop.py gate   [ID|all]           # 真机确认闸：无账本 verified=yes 工单不许宣布 SOP 完成

真机确认闸（gate）：
  SOP 代码写对≠用户确认修好。verify 只证明代码断言在位（沙箱层），
  gate 证明有用户真机确认（账本层 verified=yes）。两者都过才允许宣布完成。
  这是「用户确认后才做 SOP」的机检落点——防沙箱跑通就抢跑宣布完成。

退出码：0=全部达成 / 1=存在 UNDETERMINED 或 FAILED（gate：存在未真机确认的候选 SOP）。
"""
import os
import sys
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHIM = os.path.join(ROOT, 'app', 'src', 'main', 'python', 'pan_shim.py')
LOGIN_KT = os.path.join(ROOT, 'app', 'src', 'main', 'java', 'com', 'netdisk', 'app', 'ui', 'CloudLoginSheet.kt')

SOP_PATCHES = {
    'BD-01': {
        'domain': '扫码登录',
        'title': '百度扫码用官方 imgurl，不自拼二维码',
        'file': SHIM,
        'marker': "imgurl = _j.get('imgurl')",
        'ops': [('swap',
            "        sign = _j.get('sign') or ''\n",
            "        sign = _j.get('sign') or ''\n"
            "        # 百度官方返回 imgurl（passport.baidu.com/v2/api/qrcode?sign=...），它本身就是要给用户扫的\n"
            "        # 二维码图片。早期自己拼 wappass URL 再 ZXing 编码，百度 App 扫了不认=扫不了。\n"
            "        # 对齐公开实现已验证做法：直接展示官方 imgurl。\n"
            "        imgurl = _j.get('imgurl') or ''\n"
            "        if imgurl and imgurl.startswith('//'):\n"
            "            imgurl = 'https:' + imgurl\n"
            "        elif imgurl and not imgurl.startswith('http'):\n"
            "            imgurl = 'https://' + imgurl\n")],
        'checks': ['getqrcode?lp=pc&qrloginfrom=pc', "imgurl = _j.get('imgurl')",
                   'channel/unicast', 'qrbdusslogin'],
        'steps': [
            "getqrcode 请求带 lp=pc&qrloginfrom=pc，从返回取 sign + imgurl",
            "imgurl 是百度官方二维码图片，补 https: 前缀后直接展示（不自拼 wappass）",
            "返回 'QR|imgurl|sign|baiduid'，Kotlin 用网络图片加载",
            "轮询走 channel/unicast，换登录态走 qrbdusslogin?v=&bduss="],
    },
    'BD-02': {
        'domain': '登录态校验',
        'title': "errno=-6 实为未登录，保存前必须探活",
        'file': SHIM,
        'marker': 'def cmd_verify_login(platform):',
        'ops': [('before',
            "def cmd_pan_list(dir_id, platform):\n",
            "def cmd_verify_login(platform):\n"
            "    \"\"\"保存登录态后的探活：只判服务端是否接受，不返回目录内容。\n"
            "    成功 'ok|...' / 失败 'ERR|...'；避免\"写入文件即报成功\"的假绑定。\"\"\"\n"
            "    if not _ready():\n"
            "        return 'ERR|pan.py 真身未打包: ' + _IMPORT_ERR\n"
            "    plat = platform or 'quark'\n"
            "    try:\n"
            "        ck = _pan._load_pan_cookie(plat)\n"
            "    except Exception as e:\n"
            "        return 'ERR|读取 %s 登录态失败: %s' % (plat, str(e)[:80])\n"
            "    if not ck:\n"
            "        return 'ERR|缺少 %s 登录态，请先绑定' % plat\n"
            "    r = _baidu_my_list('/', ck) if plat == 'baidu' else cmd_pan_list('/', plat)\n"
            "    return ('ERR|' + r[4:]) if r.startswith('ERR|') else 'ok|%s 登录态有效' % plat\n"
            "\n\n")],
        'checks': ['def cmd_verify_login', "_baidu_my_list('/', ck)", '登录态有效'],
        'steps': [
            "errno=-6 含义是未登录，不是空目录——保存成功≠登录有效",
            "新增 cmd_verify_login()：读本地 ck，请求一次根目录，只判服务端是否接受",
            "CloudLoginSheet.doSave() 保存前先 verify，ERR 不落库、不报成功",
            "errno 表补 -6=登录态无效/未登录"],
    },
    'BD-03': {
        'domain': '凭证完整性',
        'title': '扫码拿到 BDUSS 还不够，必须透传 BAIDUID',
        'file': SHIM,
        'marker': 'kv.setdefault(_bk.strip(), _bv.strip())',
        'ops': [('swap',
            "    ck = '; '.join('%s=%s' % (k, val) for k, val in kv.items())\n",
            "    # 关键：qrbdusslogin 的 Set-Cookie 只有 BDUSS/PTOKEN/STOKEN，不含 BAIDUID；\n"
            "    # 而列目录接口必须带 BAIDUID，否则 pan 域判未登录 errno=-6（手贴 CK 能拉目录即因它带全）。\n"
            "    # 把 begin 透传来的 BAIDUID 并入落库 ck，扫码登录态才与手贴等价。\n"
            "    if baiduid and '=' in baiduid:\n"
            "        _bk, _bv = baiduid.strip().split('=', 1)\n"
            "        kv.setdefault(_bk.strip(), _bv.strip())\n"
            "    ck = '; '.join('%s=%s' % (k, val) for k, val in kv.items())\n")],
        'checks': ['BAIDUID', 'kv.setdefault(_bk.strip(), _bv.strip())', "h['Cookie'] = baiduid"],
        'steps': [
            "_cas_baidu_begin() 从 getqrcode 的 Set-Cookie/body 提取 BAIDUID，随 token 透传",
            "_cas_baidu_exchange() 换取登录态后，把 BAIDUID 并入落库 ck",
            "落库前 _baidu_my_list() 探活，失败直接报 ERR 不落库"],
    },
    'BD-04': {
        'domain': '目录加载',
        'title': '四平台统一下载能力表 DL_SPECS',
        'file': SHIM,
        'marker': 'DL_SPECS = {',
        'ops': [('after',
            "# 禁止 if plat == 'xxx' 分发：未注册平台明确报错，绝不默认落夸克分支。\n",
            "DL_SPECS = {\n"
            "    'quark':  {'resolve': _quark_my_dlink, 'alt_ua': QUARK_PC_UA},\n"
            "    'uc':     {'resolve': _quark_my_dlink, 'alt_ua': QUARK_PC_UA},\n"
            "    'baidu':  {'resolve': _baidu_my_dlink, 'referer': BAIDU_REF, 'ua': BAIDU_UA,\n"
            "               'unescape_amp': True, 'max_seg': 4 * 1024 * 1024},\n"
            "    'xunlei': {'resolve': _xunlei_my_dlink, 'referer': 'https://pan.xunlei.com/', 'ua': BAIDU_UA},\n"
            "}\n\n\n"
            "def _dl_spec(plat):\n"
            "    \"\"\"平台能力查询：未注册返回空表，由调用方明确报错（不臆造、不默认夸克）。\"\"\"\n"
            "    return dict(DL_SPECS.get(plat or 'quark') or {})\n")],
        'checks': ['DL_SPECS = {', 'def _dl_spec', 'def cmd_pan_fetch'],
        'steps': [
            "把散落的 ua/referer/unescape_amp/max_seg 收进 DL_SPECS 一张表",
            "新平台只在表里加一行，自动获得正确取链参数",
            "cmd_pan_fetch() 统一从 _dl_spec() 读表，不再写 if plat=='xxx'"],
    },
    'BD-05': {
        'domain': '用户信息',
        'title': '个人中心昵称未知：漏接 uinfo',
        'file': SHIM,
        'marker': "'baidu': 'https://pan.baidu.com/rest/2.0/xpan/nas?method=uinfo'",
        'ops': [('swap',
            "    'baidu': '',\n    'xunlei': '',\n",
            "    'baidu': 'https://pan.baidu.com/rest/2.0/xpan/nas?method=uinfo',  # 公开实现同款：昵称/uk/vip_type\n    'xunlei': '',\n")],
        'checks': ['_MEMBER_API = {', 'xpan/nas?method=uinfo', 'baidu_name'],
        'steps': [
            "百度账号信息接口改用 xpan/nas?method=uinfo（公开实现同款）",
            "cmd_account_info() 百度分支用 uinfo 的 baidu_name/netdisk_name 取昵称",
            "quota 单独取 used/total，membership 单独取到期——三接口独立降级"],
    },
    'BD-06': {
        'domain': '会员等级',
        'title': '会员态不显示：vip_type 映射',
        'file': SHIM,
        'marker': "_vip_map = {'0': '普通用户'",
        'ops': [('swap',
            "            vt = _pick(j_member, 'vip_type')\n",
            "            vt = _pick(j_member, 'vip_type')\n"
            "            _vip_map = {'0': '普通用户', '1': 'VIP会员', '2': '超级会员'}\n"
            "            if vt not in ('', None):\n"
            "                vip = _vip_map.get(str(vt), 'VIP会员(%s)' % vt)\n")],
        'checks': ['_vip_map', "'2': '超级会员'", 'vip_type'],
        'steps': [
            "uinfo 返回 vip_type：0 普通 / 1 VIP / 2 超会",
            "cmd_account_info() 百度分支把 vip_type 映射成中文会员等级",
            "未知值保留 'VIP会员(<原值>)'，不吞数据"],
    },
    'BD-07': {
        'domain': '会员到期',
        'title': '到期空白：补 membership 接口（纠 P0.21 误判）',
        'file': SHIM,
        'marker': '_BAIDU_VIP_API = ',
        'ops': [('after',
            "# reminder.svip.leftseconds（剩余秒） + currenttime（当前秒）→ 到期。业内公开接口（baiduwp-php 同款）。\n",
            "_BAIDU_VIP_API = 'https://pan.baidu.com/rest/2.0/membership/user?method=query&channel=chunlei&web=1&app_id=250528&clienttype=0'\n")],
        'checks': ['membership/user?method=query', 'leftseconds', 'currenttime'],
        'steps': [
            "到期字段不在 uinfo/quota，在 membership/user?method=query",
            "读 reminder.svip.leftseconds + currenttime，按当前秒推算到期日",
            "纠正 README P0.21「百度无到期字段」的误判"],
    },
    'BD-08': {
        'domain': '容量',
        'title': '容量未知根因：Windows UA → Android UA',
        'file': SHIM,
        'marker': 'BAIDU_ACCOUNT_UA = ',
        'ops': [
            ('after',
             "            '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')\n",
             "# 账号信息专用 UA：实测 quota 接口在「仅 BDUSS（扫码落库无 STOKEN）+ Windows UA」时 errno=-6，\n"
             "# 换 Android UA 即 errno=0 有空间；uinfo/membership 对 UA 不敏感仍正常。\n"
             "# 公开实现使用 Android UA——用它兼容扫码登录态（只有 BDUSS/BAIDUID）。\n"
             "BAIDU_ACCOUNT_UA = ('Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 '\n"
             "                    '(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36')\n"),
            ('swap',
             "    hdr = _xhr(ck, ref) if ref == BAIDU_REF else {\n",
             "    hdr = _xhr(ck, ref, ua=BAIDU_ACCOUNT_UA) if ref == BAIDU_REF else {\n"),
        ],
        'checks': ['BAIDU_ACCOUNT_UA = (', 'ua=BAIDU_ACCOUNT_UA', 'Linux; Android 13'],
        'steps': [
            "控制变量实测：仅 BDUSS 时，Windows UA → quota errno=-6；Android UA → errno=0 有空间",
            "新增 BAIDU_ACCOUNT_UA（Android 13，标准 Android UA）",
            "_fetch_account_json() 的百度分支改用它；列目录/取链路径不变",
            "回归哨兵：quota 请求 UA 必须含 Android，防改回 Windows"],
    },
    'BD-09': {
        'domain': '失败自愈',
        'title': '下载失败自愈：清片/重取链/鉴权指路',
        'file': SHIM,
        'marker': 'def _is_auth_err(r):',
        'ops': [('before',
            "def _trim_err(r):\n",
            "def _is_auth_err(r):\n"
            "    \"\"\"鉴权类失败判定：结构化 AUTH| 标记优先（取链层 errno/token 无 HTTP 码），\n"
            "    HTTP 码/文本关键字兜底（下载层 403/412）。其它错误不重试，三态不折叠。\"\"\"\n"
            "    if not isinstance(r, str):\n"
            "        return False\n"
            "    if 'AUTH|' in r:                      # resolver 显式标记，覆盖百度 errno/迅雷 token\n"
            "        return True\n"
            "    return any(k in r for k in ('403', '412', '鉴权', '登录态', 'Cookie', 'cookie'))\n"
            "\n\n")],
        'checks': ['def _is_auth_err', "'AUTH|' in r", 'def cmd_pan_fetch', 'DL_SPECS'],
        'steps': [
            "失败分类：_is_auth_err() 认 AUTH| 标记 + 403/412/登录态关键字",
            "cmd_pan_fetch() 统一入口：鉴权失败清陈旧分片 → 重取链 → 再失败给指路文案",
            "失败卡提供「重新取链/重新登录」自助按钮，不再每次找作者"],
    },
    # ── 夸克 Quark（3 条）─────────────────────────────────────────────
    'QK-01': {
        'domain': '扫码登录',
        'title': '登录落到下载页：改官方 App 扫码 CAS，不再 WebView 裸登',
        'file': SHIM,
        'marker': "getTokenForQrcodeLogin?client_id=532",
        'ops': [('swap',
            "    'quark': '',  # CAS 接入前为空\n",
            "    'quark': 'https://uop.quark.cn/cas/ajax/getTokenForQrcodeLogin?client_id=532&v=1.2',\n")],
        'checks': ['getTokenForQrcodeLogin?client_id=532', 'getServiceTicketByQrcodeToken?client_id=532',
                   'su.quark.cn/4_eMHBJ', 'account/info?st={t}'],
        'steps': [
            "根因：CloudLoginSheet.loginUrlOf(quark) 加载网页根 pan.quark.cn，裸 WebViewClient 无授权完成信号，扫码后网页自己落地文件页（非授权）",
            "照搬竞品官方 App 扫码 CAS 四步：① getTokenForQrcodeLogin?client_id=532 拿 token（实测 200/status=2000000）",
            "② 拼 su.quark.cn 短链二维码，用户用夸克 App 扫；③ getServiceTicketByQrcodeToken 轮询（未扫码返 50004001 Query result is empty）",
            "④ 带 ticket 访问 account/info?st=，服务端 Set-Cookie 下发 __pus 登录态；只认 __pus 不认 ctoken（csrf）",
            "UC 同构：client_id=529，token 端点 api.open.uc.cn，短链 su.uc.cn/9_iCI3h——同一套 cmd_cas_* 按 platform 分派"],
    },
    'QK-02': {
        'domain': '账号信息',
        'title': '会员/到期/空间未知：account/info 之外必须再调 member',
        'file': SHIM,
        'marker': 'drive-pc.quark.cn/1/clouddrive/member',
        'ops': [('swap',
            "    'quark': '',  # member 接口接入前为空\n",
            "    'quark': 'https://drive-pc.quark.cn/1/clouddrive/member?pr=ucpro&fr=pc&uc_param_str=&fetch_subscribe=true&_ch=home&fetch_identity=true',\n")],
        'checks': ['drive-pc.quark.cn/1/clouddrive/member', 'pc-api.uc.cn/1/clouddrive/member',
                   'total_capacity', 'super_vip_exp_at', 'vip_exp_at'],
        'steps': [
            "根因：cmd_account_info 只调 pan.quark.cn/account/info，仅拿到 data.nickname（实测'彧韫'）；会员/到期/空间全空",
            "竞品 dex + 真机 cookie 实测：另调 drive-pc.quark.cn/1/clouddrive/member（UC 为 pc-api.uc.cn/1/clouddrive/member）",
            "member.data 字段：member_type（NORMAL/PRO/...）、use_capacity、total_capacity、super_vip_exp_at(ms)、vip_exp_at(ms)",
            "cmd_account_info 双接口合并：昵称取 account/info，会员/到期/空间取 member，缺一降级标未知不伪造",
            "到期取 vip_exp_at 不误用历史 super_vip_exp_at；NORMAL→普通用户"],
    },
    'QK-03': {
        'domain': '取链下载',
        'title': '取链报 23018 size limit：换夸克 PC 客户端 UA',
        'file': SHIM,
        'marker': 'QUARK_PC_UA = (',
        'ops': [('swap',
            "QUARK_PC_UA = ''  # 取链 UA 未接入前为空\n",
            "QUARK_PC_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '\n"
            "               'quark-cloud-drive/2.5.20 Chrome/100.0.4896.160 Electron/18.3.5.4 Safari/537.36 Channel/395ed7d3')\n")],
        'checks': ['QUARK_PC_UA = (', 'quark-cloud-drive/2.5.20', 'code=23018', '_pan.PAN_UA = QUARK_PC_UA'],
        'steps': [
            "根因：取链接口 /1/clouddrive/file/download 强校验「夸克 PC 客户端」UA；普通浏览器 UA（含 Chrome 120/131）一律返 code=23018 download file size limit，与文件大小无关（实测 900MB 也报）",
            "换夸克 PC 客户端 UA：quark-cloud-drive/2.5.20 Chrome/100.0.4896.160 Electron/18.3.5.4 Channel/395ed7d3",
            "来源：公开实现 src/config.js DEFAULT_USER_AGENT，与 clawhub czyyr008/batch-downloader 一致",
            "运行时覆盖 _pan.PAN_UA = QUARK_PC_UA，不改 pan.py 一行，保持真身同源",
            "回归哨兵：test_dl_engine.py 断言 UA 含 quark-cloud-drive 且不含 Chrome/120（防改回浏览器 UA）"],
    },
    # ── UC（2 条：与夸克同构，作分例）────────────────────────────────
    'UC-01': {
        'domain': '扫码登录',
        'title': 'UC 同构 CAS：client_id=529 + su.uc.cn 短链',
        'file': SHIM,
        'marker': "getTokenForQrcodeLogin?pr=UCBrowser&fr=pc&sys=win32&client_id=529",
        'ops': [('swap',
            "    'uc': '',  # UC CAS 接入前为空\n",
            "    'uc': 'https://api.open.uc.cn/cas/ajax/getTokenForQrcodeLogin?pr=UCBrowser&fr=pc&sys=win32&client_id=529&v=1.2&request_id=',\n")],
        'checks': ['client_id=529', 'su.uc.cn/9_iCI3h', 'getServiceTicketByQrcodeToken?client_id=529',
                   'drive.uc.cn/account/info?st={t}'],
        'steps': [
            "UC 与夸克同构 CAS，cmd_cas_begin/poll/exchange 按 platform 分派，不另写一套",
            "token 端点：api.open.uc.cn/cas/ajax/getTokenForQrcodeLogin?pr=UCBrowser&fr=pc&sys=win32&client_id=529&v=1.2",
            "二维码短链：su.uc.cn/9_iCI3h（dex 还见 4_fzMj2/1_n0ZCv）；ticket 端点 getServiceTicketByQrcodeToken?client_id=529",
            "换登录态走 drive.uc.cn/account/info?st=，Set-Cookie 下发 __pus（与夸克同）"],
    },
    'UC-02': {
        'domain': '账号信息',
        'title': 'UC 空间/到期：member.data 真实字段与单位',
        'file': SHIM,
        'marker': 'pc-api.uc.cn/1/clouddrive/member',
        'ops': [('swap',
            "    'uc': '',  # UC member 接口接入前为空\n",
            "    'uc': 'https://pc-api.uc.cn/1/clouddrive/member?pr=UCBrowser&fr=pc&fetch_subscribe=true&_ch=home&fetch_identity=true',\n")],
        'checks': ['pc-api.uc.cn/1/clouddrive/member', 'use_capacity', 'total_capacity', 'vip_exp_at'],
        'steps': [
            "UC member 接口 pc-api.uc.cn/1/clouddrive/member（pr=UCBrowser），与 account/info 双接口合并",
            "本地真实 cookie 解出 member.data：member_type=NORMAL、use_capacity=195319039101(≈181.9GB)、total_capacity=3309272301568(≈3.01TB)",
            "super_vip_exp_at=1738512000000(ms)、vip_exp_at=1775836800000(ms)——时间戳是毫秒，需 /1000 再格式化",
            "到期取 vip_exp_at 不误用历史 super_vip_exp_at；NORMAL→普通用户"],
    },
    'UC-03': {
        'kind': 'verify', 'domain': '下载 403', 'title': 'UC 大文件 CDN 403：UA/取链 query 未对齐既定的硬编码常量',
        'file': SHIM, 'marker': 'QUARK_PC_UA = (', 'ops': [],
        'checks': ['Electron/18.3.5.12-a038f7b798', 'Channel/pckk_other_ch',
                   '/1/clouddrive/file/download?pr=ucpro&fr=pc&sys=win32&ve=3.23.2',
                   'OAUTH_FIRST = False'],
        'steps': [
            "UA 对齐标准 QuarkConstants.kt:28-30：QUARK_PC_UA 换 Electron/18.3.5.12-a038f7b798 ... Channel/pckk_other_ch，取链下载共用一个 PAN_UA",
            "取链 query 对齐 QuarkConstants.kt:63：两处入口补 sys=win32&ve=3.23.2、去空 uc_param_str，UC 的 pr=UCBrowser 由 replace 保留",
            "砍 OAuth 优先：OAUTH_FIRST=False，默认只走网页 Cookie 路；自造 OAuth 端点 HTTP 404 已废弃",
            "真机验收：v0.5.2 点 35.3MB apk 下载 100%、满屏 HTTP 206 分片生效——403 根治；B 项 skipProbe 未启用（取链未带出 size、probe 是 total 唯一通道）"],
    },
    # ── 迅雷 Xunlei（3 条）───────────────────────────────────────────
    'XL-01': {
        'domain': '扫码登录',
        'title': '迅雷 OAuth Device Code Flow（非 CAS）',
        'file': SHIM,
        'marker': "xluser-ssl.xunlei.com/v1/auth/device/code",
        'ops': [('swap',
            "    ok, body, _ = _qr_http('https://XUNLEI_DEVICE_CODE_ENDPOINT',\n",
            "    ok, body, _ = _qr_http('https://xluser-ssl.xunlei.com/v1/auth/device/code',\n")],
        'checks': ['_XL_CLIENT_ID', 'XW-G4v1H72tgfJym', 'xluser-ssl.xunlei.com/v1/auth/device/code',
                   'grant_type', 'access_token'],
        'steps': [
            "竞品二维码用 cv2 QRCodeDetector 解码得 verification_url：i.xunlei.com/center/account/personal/qrcode-login/?client_id=XW-G4v1H72tgfJym&scope=user pan sync offline&user_code=...",
            "机制判定：OAuth 2.0 Device Code Flow（RFC8628），非夸克/UC 的 CAS——不能套 CMD_CAS 那套",
            "① POST xluser-ssl.xunlei.com/v1/auth/device/code，data={client_id:XW-G4v1H72tgfJym, scope:'user pan sync offline'}，拿 device_code/user_code/verification_uri_complete",
            "② 展示 verification_uri_complete 二维码（迅雷 App 扫）；③ POST /v1/auth/token，grant_type=urn:ietf:params:oauth:grant-type:device_code 轮询拿 access_token",
            "假 code 返回 bad device code version（非 invalid_client）→ token 端点只需 client_id、无需 client_secret；落库 x_token=access_token（非 __pus）"],
    },
    'XL-02': {
        'domain': '轮询差异',
        'title': '迅雷 expires_in=120/interval=2，轮询上限单独适配',
        'file': SHIM,
        'marker': "return 'WAIT|等待迅雷 App 扫码确认'",
        'ops': [('swap',
            "        return 'WAIT|待适配迅雷轮询'\n",
            "        return 'WAIT|等待迅雷 App 扫码确认'\n")],
        'checks': ["return 'WAIT|等待迅雷 App 扫码确认'", 'authorization_pending', 'expired_token', 'access_denied',
                   'verification_uri_complete'],
        'steps': [
            "实测 device/code 返回 expires_in=120（秒）、interval=2，比夸克/UC 的 180s 短——二维码寿命和轮询间隔要按平台分别设",
            "_cas_xunlei_poll：error=authorization_pending/slow_down → 返 WAIT 继续轮询；expired_token → 提示二维码过期请刷新；access_denied → 已拒绝授权",
            "begin 取 verification_uri_complete（不是 verification_url），缺 device_code 明确 ERR 不臆造",
            "Kotlin 层轮询上限按 120s 设，别沿用夸克 180s，否则过期后仍空转"],
    },
    'XL-03': {
        'domain': '凭证来源',
        'title': '迅雷列目录需 x_token（localStorage JWT），贴 Cookie 不够',
        'file': SHIM,
        'marker': "def _xunlei_token(ck):",
        'ops': [('swap',
            "def _xunlei_token_PLACEHOLDER(ck):\n",
            "def _xunlei_token(ck):\n")],
        'checks': ['def _xunlei_token', 'XUNLEI_TOKEN', "'x_token', 'token', 'access_token'",
                   'localStorage JWT', '迅雷需要 x_token'],
        'steps': [
            "根因：迅雷 drive/v1 列目录/取链走 x_token（网页 localStorage 的 JWT），不在 cookie 里——只贴 cookie 拿不到",
            "_xunlei_token 支持三种来源：环境变量 XUNLEI_TOKEN、cookie 中 x_token/token/access_token 字段",
            "都没有返回空串，调用方明确 ERR「迅雷需要 x_token（网页 localStorage 的 JWT）」不臆造",
            "扫码成功后 _cas_xunlei_exchange 把 access_token 落库为 x_token，之后列目录/取链自动带上",
            "竞品 dex 未见 xunlei 个人信息接口 → _ACCOUNT_API/_MEMBER_API 的 xunlei 留空，标未知不伪造"],
    },
    # ── 本轮对照公开实现发现的「尚未修复」两处（Kotlin 层）────────────────────
    'QK-04': {
        'domain': '账密登录UA',
        'title': '账密 tab WebView 用浏览器 UA → 取链 23018',
        'file': LOGIN_KT,
        'marker': 'settings.userAgentString = if (plat == "quark" || plat == "uc")',
        'ops': [('swap',
            '                                    settings.userAgentString =\n'
            '                                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"\n',
            '                                    // 取链接口强校验「夸克 PC 客户端」UA：浏览器 UA 会触发 code=23018\n'
            '                                    // download file size limit（与文件大小无关）。账密 tab 也用同款 UA，\n'
            '                                    // 避免登录态拿到后取链踩坑。UC 同 API 体系一并覆盖。\n'
            '                                    settings.userAgentString = if (plat == "quark" || plat == "uc")\n'
            '                                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) quark-cloud-drive/2.5.20 Chrome/100.0.4896.160 Electron/18.3.5.4 Safari/537.36 Channel/395ed7d3"\n'
            '                                    else\n'
            '                                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"\n')],
        'checks': ['settings.userAgentString = if (plat == "quark" || plat == "uc")',
                   'quark-cloud-drive/2.5.20', 'code=23018'],
        'steps': [
            "缺陷：账密/Cookie tab 的 WebView UA 是 Chrome/120 浏览器串，取链接口 /1/clouddrive/file/download 强校验夸克 PC 客户端 UA",
            "实测：浏览器 UA（含 Chrome 120/131）一律 code=23018 download file size limit，与文件大小无关（900MB 也报）",
            "CloudLoginSheet.kt 的 WebView.settings.userAgentString 按平台分派：quark/uc 用 quark-cloud-drive/2.5.20 PC 客户端串",
            "其余平台保留原 Chrome UA；改后账密登录态取链不再触发 23018",
            "回归：test_dl_engine.py UA 哨兵 + 本条 checks 断言"],
    },
    'XL-04': {
        'domain': '轮询上限',
        'title': '迅雷二维码 120s 过期，轮询上限不能沿用 180s',
        'file': LOGIN_KT,
        'marker': 'val pollMax = if (plat == "xunlei") 60 else 90',
        'ops': [
            ('before',
             '    LaunchedEffect(qrToken) {\n',
             '    val pollMax = if (plat == "xunlei") 60 else 90\n'),
            ('swap',
             '        while (tries < 90) {  // 90×2s=180s\n',
             '        while (tries < pollMax) {\n'),
            ('swap',
             '        hint = "授权超时（3 分钟），请点「刷新二维码」重试"\n',
             '        hint = "授权超时（${pollMax * 2 / 60} 分钟），请点「刷新二维码」重试"\n'),
        ],
        'checks': ['val pollMax = if (plat == "xunlei") 60 else 90', 'while (tries < pollMax)',
                   'pollMax * 2 / 60'],
        'steps': [
            "缺陷：CloudLoginSheet 轮询上限硬编码 90×2s=180s，但迅雷 device/code 实测 expires_in=120s、interval=2",
            "沿用 180s 会在二维码过期后继续空转 60s，用户看到「等待扫码」却永远等不到",
            "按平台设上限：pollMax = if (plat == 'xunlei') 60 else 90",
            "超时提示文案随 pollMax 动态算分钟数（迅雷 2 分钟 / 其余 3 分钟）",
            "间隔保持 2s（与迅雷 interval=2 一致），不快不慢"],
    },
    # ── 新四家网盘（天翼/光鸭/123/阿里，验证型：登录链已落地，无未修复→已修复补丁可打）──
    'TY-01': {
        'kind': 'verify', 'domain': '账密登录', 'title': '天翼账密走 RSA 直登，不用内嵌 WebView 抓 Cookie',
        'file': SHIM, 'marker': 'def cmd_tianyi_login(account, password):', 'ops': [],
        'checks': ['cmd_tianyi_login', '_ty_rsa_pkcs1', 'loginSubmit.do', 'getAccessTokenBySsKey.action'],
        'steps': ["udb_login.jsp→+pageKey=normal 取 lt/paramId/RSA_KEY/captchaToken", "纯 Python RSA-PKCS1 加密账号密码（_ty_rsa_pkcs1，{RSA}前缀）", "POST loginSubmit.do 带 lt+Referer→result:0+toUrl→GET 拿 Cookie", "getUserBriefInfo→sessionKey→getAccessTokenBySsKey.action（MD5 签名同 _ty_sign_qr）换 accessToken 落库"],
    },
    'TY-02': {
        'kind': 'verify', 'domain': '扫码轮询', 'title': 'status 是数字 0 不是空串：登录成功却一直 WAIT',
        'file': SHIM, 'marker': "def _cas_tianyi_poll(token):", 'ops': [],
        'checks': ['_cas_tianyi_poll', '_st_raw', 'qrcodeLoginState.do'],
        'steps': ["str(j.get('status') or '') 把数字 0 吞成空串——显式判 None 不用 or ''", "数字 0 与字符串 '0' 都归一为 '0'", "test 用 json.dumps 覆盖双形态；反向验旧写法 old(0)='' vs 新 new(0)='0'"],
    },
    'TY-03': {
        'kind': 'verify', 'domain': '扫码凭证', 'title': '扫码成功却未拿到登录 Cookie：禁跟随 302 逐跳收 Set-Cookie',
        'file': SHIM, 'marker': 'def _qr_http_cookie_chain(', 'ops': [],
        'checks': ['_qr_http_cookie_chain', 'LOGIN_TICKET', '_cas_tianyi_poll'],
        'steps': ["urlopen 自动跟随 302 丢中间跳 Set-Cookie——callbackUnify.action 的登录 Cookie 恰在中间跳", "新增 _qr_http_cookie_chain：禁自动重定向 opener，逐跳收集合并 Set-Cookie，后续跳带已收 Cookie", "poll 改用它；本地 server 实证两跳都收齐，多跳 302 与单跳 200 边界全绿"],
    },
    'TY-04': {
        'kind': 'verify', 'domain': '取链签名', 'title': '取链 accesstoken 头 + MD5 签名换 accessToken',
        'file': SHIM, 'marker': "def _tianyi_my_dlink(file_ref, ck, plat='tianyi'):", 'ops': [],
        'checks': ['_tianyi_my_dlink', 'getAccessTokenBySsKey.action', 'accesstoken'],
        'steps': ["Cookie 调 getUserBriefInfo.action 拿 sessionKey", "getAccessTokenBySsKey.action 带 MD5 签名（AppKey=600100422&Timestamp&sessionKey 无盐）换 accessToken", "_tianyi_my_dlink 用落库凭证取链，签名 golden 45dc915b/2e05847a 验过"],
    },
    'GY-01': {
        'kind': 'verify', 'domain': '扫码登录', 'title': '光鸭扫码走 OAuth device flow，不是手贴 Cookie',
        'file': SHIM, 'marker': 'def _cas_guangya_begin():', 'ops': [],
        'checks': ['_cas_guangya_begin', 'auth/device/code', 'aMe-8VSlkrbQXpUR', 'urn:ietf:params:oauth:grant-type:device_code'],
        'steps': ["POST account.guangyapan.com/v1/auth/device/code（client_id=aMe-8VSlkrbQXpUR、scope=user，JSON body）拿 verification_uri_complete+device_code", "展示 verification_uri_complete 二维码（expires_in=120/interval=2）", "POST /v1/auth/token grant_type=urn:ietf:params:oauth:grant-type:device_code 轮询拿 access_token", "Authorization 探活 /v1/user/me 取 sub/name 落 .guangya_cookie"],
    },
    'GY-02': {
        'kind': 'verify', 'domain': '凭证完整性', 'title': '探活 401：token_type 必须拼进 Authorization',
        'file': SHIM, 'marker': 'def _cas_guangya_exchange(token):', 'ops': [],
        'checks': ['_cas_guangya_poll', 'token_type', 'user/me', 'TICKET|%s'],
        'steps': ["poll 只返裸 access_token 丢 token_type 致探活 401——公开实现 d/y 把 token_type+' '+access_token 拼接", "_cas_guangya_poll 取 token_type（缺省 Bearer）拼入 TICKET", "exchange 探活与落库、取链全用拼接串，不再用裸 access_token"],
    },
    'P123-01': {
        'kind': 'verify', 'domain': '账密登录', 'title': '123 账密 sign_in + Bearer 探活，按公开实现 b/m.j',
        'file': SHIM, 'marker': 'def cmd_123_login(account, password):', 'ops': [],
        'checks': ['cmd_123_login', 'login.123pan.com/api/user/sign_in', 'open_platform', 'Dart/2.19'],
        'steps': ["POST login.123pan.com/api/user/sign_in（passport/password/remember）", "headers: referer/origin=www.123pan.com、platform=open_platform、UA=Dart/2.19(dart:io)、app-version=3", "message=success 取 data.token→Bearer 探活 open-api.123pan.com/api/v1/user/info→落库裸 token 供 _123_my_dlink"],
    },
    'P123-02': {
        'kind': 'verify', 'domain': '扫码登录', 'title': '123 App 内二维码 + 粘贴 Open Token JSON 兜底',
        'file': SHIM, 'marker': 'def cmd_123_qr():', 'ops': [],
        'checks': ['cmd_123_qr', 'cmd_123_open_token', 'yun.123pan.com/auth', '_123_my_dlink'],
        'steps': ["cmd_123_qr POST /start 禁跟随→302 拿 123 官方 auth URL+state（yun.123pan.com/auth?...state=<uuid>）", "app 内 ZXing 出码+刷新+粘贴 Open Token JSON 兜底（123 账密为准，扫码路真机相册识别受限）", "cmd_123_open_token 三形态→token_type 非 Bearer 拒绝→user/info Bearer 探活→落库→_123_my_dlink"],
    },
    'ALI-01': {
        'kind': 'verify', 'domain': '扫码凭证', 'title': '阿里确认后登录态在 bizExt 的 pds_login_result.refreshToken',
        'file': SHIM, 'marker': 'def _ali_g_to_login(biz):', 'ops': [],
        'checks': ['_ali_g_to_login', 'pds_login_result', 'refreshToken', 'bizExt', 'CONFIRMED'],
        'steps': ["generate.do 全参→query.do 11 参→qrCodeStatus==CONFIRMED 且 bizExt 非空", "Base64(bizExt)→['pds_login_result']['refreshToken']，返回 REF|rt（是 refreshToken 非 accessToken）", "照搬完整 dex 真身（FM/o.y/d.d/d.a/C0/b.p），@SerializedName 铁证，不逐字段猜、不自造格式门槛"],
    },
    'ALI-02': {
        'kind': 'verify', 'domain': 'token 换取', 'title': 'refresh 换 token 用 JSON body，不是 form',
        'file': SHIM, 'marker': 'def _cas_ali_exchange(ticket):', 'ops': [],
        'checks': ['_cas_ali_exchange', 'application/json', 'json.dumps', 'v2/account/token', 'grant_type'],
        'steps': ["REF| 分支 data=dict 发 form 被拒（http_400 InvalidContentType）——真身用 jsonObject.toString() 发 JSON", "payload=json.dumps({'grant_type':'refresh_token','refresh_token':rt})+Content-Type: application/json，POST v2/account/token", "落库 access_token=Bearer AT; refresh_token=RT；单测锁死 JSON 字符串 body 防 form 回归"],
    },
    'ALI-03': {
        'kind': 'verify', 'domain': '轮询容错', 'title': '网络抖动是 WAIT 不是 ERR，别当终止信号',
        'file': SHIM, 'marker': 'def _cas_ali_poll(token):', 'ops': [],
        'checks': ['_cas_ali_poll', 'WAIT', 'pollMax'],
        'steps': ["URLError Software caused connection abort 被折叠成 ERR→UI 判授权失败；其余四平台同类一律 WAIT", "网络失败/非 JSON 改 WAIT 继续轮靠 pollMax 超时兜底；参数错 ck 空仍 ERR，三态不折叠", "单测新增网络抖动→WAIT 判据，64 项全绿"],
    },
    # ── 全量过程补齐：账号/会员/下载/授权/工坊/更多（验证型，功能已落地）──
    'AC-01': {
        'kind': 'verify',
        'domain': "账号体系",
        'title': "凭证只存本机私有目录、权限 600、绝不上报",
        'file': "/workspace/netdisk-app/app/src/main/python/cred_store.py",
        'marker': "def save(plat, cookie):",
        'ops': [],
        'checks': ["def save(plat, cookie):", "os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)", "def has(plat):"],
        'steps': ["cred_store.save() 把 cookie 写到 app 私有目录，chmod 600（stat.S_IRUSR|S_IWUSR）", "has()/list_all() 只读本机文件，凭证出网只经 pan.py 真身的请求头", "上报 MonitorReporter 只含 url 哈希+三态+匿名设备号，绝不带 cookie"],
    },
    'AC-02': {
        'kind': 'verify',
        'domain': "账号体系",
        'title': "设备号用真实 ANDROID_ID，不用假号",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/MainActivity.kt",
        'marker': "        val deviceId = Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID) ?: \"unknown\"",
        'ops': [],
        'checks': ["Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID)"],
        'steps': ["旧版 demo-device-001 是写死假号——授权码按 ANDROID_ID 验签，假号必然 DEVICE_MISMATCH", "改为 Settings.Secure.getString(contentResolver, ANDROID_ID)，拿不到降级 'unknown'", "换机后 ANDROID_ID 变化→旧码失效，需重签（设计如此，见 AU-02）"],
    },
    'AC-03': {
        'kind': 'verify',
        'domain': "账号体系",
        'title': "三态登录融合：扫码/账密/Cookie 一个面板切换",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/CloudLoginSheet.kt",
        'marker': "fun CloudLoginSheet(",
        'ops': [],
        'checks': ["fun CloudLoginSheet(", "localStorage", "Cookie 为粘贴兜底"],
        'steps': ["网盘卡登录按钮弹一个面板，三个 tab：扫码 / 账密 / Cookie 粘贴", "账密 tab 内嵌 WebView 官方登录页，点「提取登录态」从 CookieManager 读 cookie", "迅雷额外从 localStorage 异步取 x_token；三者统一写 CredentialStore.save"],
    },
    'AC-04': {
        'kind': 'verify',
        'domain': "账号体系",
        'title': "作者口令豁免同设备注册绑定",
        'file': "/workspace/交付/signer_fn/account_store.py",
        'marker': "def register(self, account, pwd_hash_hex, salt_hex, invite, device, max_check=True, admin_bypass=False):",
        'ops': [],
        'checks': ["admin_bypass=False", "not admin_bypass and bound",
                   "@/workspace/交付/signer_fn/index.py::bypass = bool(ADMIN_TOKEN)",
                   "@/workspace/交付/signer_fn/index.py::admin_bypass=bypass"],
        'steps': ["register 加 admin_bypass=False，设备检查改 if not admin_bypass and bound...（account_store.py:207/222）",
                  "index.py register 分支比对 token==SIGN_ADMIN_TOKEN 得 bypass（:111），口令错不豁免也不报错、普通用户不填限制不变",
                  "账号密码邀请链/每码50照旧，仅放行设备锁；真机三点：作者口令可注册第二号/普通用户仍被拦/口令错也拦"],
    },
    'AC-05': {
        'kind': 'verify',
        'domain': "账号体系",
        'title': "零成本账号系统：PBKDF2+SCF+GitHub 账本注册登录",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/AccountClient.kt",
        'marker': "fun register(account: String, pwdHash: String, salt: String, invite: String, device: String,",
        'ops': [],
        'checks': ["fun salt(account: String): Result = try {", "fun login(account: String, pwdHash: String): Result = try {",
                   '@/workspace/交付/signer_fn/index.py::if op == \"register\":',
                   '@/workspace/交付/signer_fn/account_store.py::def register(self, account, pwd_hash_hex, salt_hex, invite, device, max_check=True, admin_bypass=False):'],
        'steps': ["注册：客户端本地 PBKDF2-HmacSHA256(salt,100000) 算 hash 过网，云端 register 只存 hash（account_store.py:207）",
                  "登录/换机：login 只验账号+hash；本地无 salt 时先 salt() 取回再算 hash，换机重登资料不丢（AccountClient.kt:84/115）",
                  "账本走 SCF+GitHub 私有仓 accounts/invite-codes/devices，不碰隔离 PG；新账号自动获 I-{账号} 邀请码，同设备防刷"],
    },
    'AC-06': {
        'kind': 'verify',
        'domain': "账号体系",
        'title': "用户自助邀请+邀请数据看板+公告种子码发布",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/AccountClient.kt",
        'marker': "fun published(): Result = try {",
        'ops': [],
        'checks': ["fun inviteSeed(account: String, pwdHash: String, max: Int = 50): Result = try {",
                   "fun myInvites(account: String, pwdHash: String): Result = try {",
                   '@/workspace/交付/signer_fn/index.py::if op == \"invite-seed\":',
                   '@/workspace/交付/signer_fn/index.py::if op == \"published\":',
                   '@/workspace/交付/signer_fn/account_store.py::state/published.json'],
        'steps': ["用户凭本地 hash 自证调 invite-seed 生成好友码（owner=本人、每码50、不进公告），my-invites 扫 invite-codes+accounts 聚合邀请数据",
                  "权益页 AccountCard 加「我的邀请」入口 → InviteCenterDialog 列我的码/已邀人数/剩余名额",
                  "作者中台 seed 写 state/published.json（免 token 读取），公告温馨提示后加独立种子码发布卡跨端同步"],
    },
    'MB-01': {
        'kind': 'verify',
        'domain': "权益门禁",
        'title': "四级角色门禁集中到 RoleGate 单一真源",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/RoleGate.kt",
        'marker': "    fun canDeleteAny(role: Role) = role == Role.AUTHOR                // 删任意资源：仅作者",
        'ops': [],
        'checks': ["object RoleGate", "fun canDeleteAny(role: Role)", "fun canSeeConsole(role: Role)", "fun canChangeThreads(role: Role)"],
        'steps': ["所有权限判定收敛到 RoleGate（canMove/canDelete/canSeeConsole/canDeleteAny/canChangeThreads…）", "青铜：浏览/下载/预览/复制/群聊；黄金：云盘写；钻石：删文件/中台只读；星耀：签发/删任意/编辑", "新增角色只改 RoleGate 一处 + Role 枚举，不在各 Screen 散写 role==Role.X"],
    },
    'MB-02': {
        'kind': 'verify',
        'domain': "签到权益",
        'title': "签到只抬 Tier 配额，永不写 Role",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/Tier.kt",
        'marker': "enum class Tier(val label: String, val dailyQuota: Int) {",
        'ops': [],
        'checks': ["enum class Tier(val label: String, val dailyQuota: Int) {", "BRONZE(\"青铜\", 5)", "GOLD(\"黄金\"", "DIAMOND(\"钻石\""],
        'steps': ["直接扩 Role 枚举会破坏大量 role==Role.X 判断——改为新增 Tier 映射层", "CheckInEngine 半分制：正常+2/补签+1；连续7天临时解锁、30天转永久、断签归零", "铁律：签到/积分只改 Tier.dailyQuota，绝不写 Role；钻石付费、星耀仅作者码"],
    },
    'MB-03': {
        'kind': 'verify',
        'domain': "云端账本",
        'title': "账本从本地切 CloudBase 云 PG",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/CloudLedger.kt",
        'marker': "object CloudLedger {",
        'ops': [],
        'checks': ["object CloudLedger {", "Tier.valueOf(d.optString(\"tier\", \"BRONZE\"))", "baseTier"],
        'steps': ["签到/积分/解锁状态需要多端一致，本地 JSONL 不够——引入 CloudLedger 读云 PG", "云端字段 baseTier/unlockedTier 用 Tier.valueOf 解析，缺省 BRONZE 防脏数据", "本地 LedgerStore 保留离线兜底，云读失败降级本地，不阻塞主流程"],
    },
    'DL-01': {
        'kind': 'verify',
        'domain': "下载引擎",
        'title': "直链绝不跨进程：Python 侧一步 fetch 到文件",
        'file': "/workspace/netdisk-app/app/src/main/python/pan_shim.py",
        'marker': "def cmd_pan_fetch(file_id, platform, dest_path, chunks='', expected_size='0', file_name=''):",
        'ops': [],
        'checks': ["def cmd_pan_fetch(file_id, platform, dest_path, chunks='', expected_size='0', file_name=''):", "def _dl_url(", "url = (url or '').replace('&amp;', '&')"],
        'steps': ["旧实现 Python 取 download_url 抛给 Kotlin 重新请求，auth_key/token/ork 含未编码空格经 Uri.parse 被破坏", "实测 403 denied by req auth: invalid url arg auth_key；改为 cmd_pan_fetch 在 Python 内取链后立刻 urllib 落地", "URL 只把空白转 %20、签名字节不动、带 UA+Referer；Kotlin 只拿本地路径"],
    },
    'DL-02': {
        'kind': 'verify',
        'domain': "下载引擎",
        'title': "下载 CDN 独立鉴权：必须带 Cookie/Referer/UA",
        'file': "/workspace/netdisk-app/app/src/main/python/pan_shim.py",
        'marker': "    hdr = {'User-Agent': ua, 'Referer': ref}",
        'ops': [],
        'checks': ["hdr = {'User-Agent': ua, 'Referer': ref}", "hdr['Cookie'] = cookie", "url = (url or '').replace('&amp;', '&')"],
        'steps': ["取链 API 带 cookie 成功不代表下载 CDN 带 cookie 成功——两道独立鉴权", "412/403 根因常是漏 Cookie：hdr['Cookie']=cookie 补上；公开实现真机实证全请求头直链不再 403", "dl_engine.download 统一发 Cookie+Referer+UA，三处预览共用同一 fetchLocal"],
    },
    'DL-03': {
        'kind': 'verify',
        'domain': "下载引擎",
        'title': "断点续传+进度：part 分片与 .state 原子写",
        'file': "/workspace/netdisk-app/app/src/main/python/dl_engine.py",
        'marker': "def download(url, dest, headers, timeout=DEF_TIMEOUT, chunks=DEF_CHUNKS,",
        'ops': [],
        'checks': ["def download(url, dest, headers", "state_write(self.state_file, 'DONE', self.total, self.total)", "def pause(state_file, on=True):"],
        'steps': ["version2 引擎每片独立 part 文件，state 每 0.3s 原子写已下/总量/状态", "续传按 fid 稳定命名，resume 时 part 大小吻合跳过已完成片，重取链用 total 校验一致性", "暂停写 PAUSE 保留所有 part；不同 chunks 用不同 part 目录防换档串味"],
    },
    'DL-04': {
        'kind': 'verify',
        'domain': "后台下载",
        'title': "前台 Service + WakeLock 保后台/锁屏下载不中断",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/DownloadService.kt",
        'marker': "class DownloadService : Service() {",
        'ops': [],
        'checks': ["class DownloadService : Service() {", "private var wakeLock: PowerManager.WakeLock", "return START_STICKY"],
        'steps': ["旧实现下载绑 Composable scope.launch，页面销毁 cancel，Python 线程还在跑但 Kotlin 不收结果", "改为前台 Service（START_STICKY）+ PARTIAL_WAKE_LOCK，用 application 级 CoroutineScope", "同一下载按 hid 去重，不因多次点按新增重复历史"],
    },
    'DL-05': {
        'kind': 'verify',
        'domain': "下载引擎",
        'title': "线程档位可配置，GUEST/黄金锁上限",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/Prefs.kt",
        'marker': "    const val DEFAULT_CHUNKS = 32              // 默认档：青铜/黄金锁 32",
        'ops': [],
        'checks': ["const val DEFAULT_CHUNKS = 32", "val OPTIONS = listOf(8, 16, 32, 64)", "getInt(KEY_CHUNKS, DEFAULT_CHUNKS)"],
        'steps': ["dl_engine.download(chunks=..) 不写死，cmd_pan_fetch 第4参透传", "默认 32（青铜/黄金锁），RoleGate.threadCap：钻石/星耀 64", "换档即换 part 目录，避免旧分片边界不匹配导致合并损坏"],
    },
    'AU-01': {
        'kind': 'verify',
        'domain': "授权码",
        'title': "ECDSA P-256 离线授权码：公钥烧录+验签降级",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/LicenseManager.kt",
        'marker': "    fun checkCode(deviceId: String, raw: String): LicenseInfo {",
        'ops': [],
        'checks': ["fun checkCode(deviceId: String, raw: String): LicenseInfo {", "Signature.getInstance(\"SHA256withECDSA\")", "LicenseStatus.DEVICE_MISMATCH", "AUTHOR_PUBLIC_KEY_B64"],
        'steps': ["作者机生成 EC P-256 密钥对，私钥 0600 绝不入库；公钥 DER→Base64 烧录进 AUTHOR_PUBLIC_KEY_B64", "码式 base64(dev|expire|role[|plan]|sig)，sig=SHA256withECDSA over dev|expire|role[|plan]", "4段旧码兼容、5段新码带套餐；失败降级 GUEST / DEVICE_MISMATCH / EXPIRED"],
    },
    'AU-02': {
        'kind': 'verify',
        'domain': "授权码",
        'title': "云端 signer 受控签发：口令+审计+限频",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/SignClient.kt",
        'marker': "    fun sign(token: String, device: String, role: String, plan: String, caller: String): SignResult = try {",
        'ops': [],
        'checks': ["fun sign(token: String, device: String, role: String, plan: String, caller: String)", "permanent"],
        'steps': ["SCF 函数 signer：私钥仅环境变量 AUTHOR_PRIV_B64，口令 SIGN_ADMIN_TOKEN 鉴权，401 未授权", "审计表 license_sign_audit 记 device/role/plan/caller/ts；限频 60s 同设备≤3 次（429）", "plan 含 permanent=36500 天；吊销=换环境变量 token；私钥绝不进交付目录"],
    },
    'AU-03': {
        'kind': 'verify',
        'domain': "授权码",
        'title': "换机：私钥密文+恢复密码分开存，内存还原不落盘",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/LicenseManager.kt",
        'marker': "        if (dev != deviceId) return LicenseInfo(LicenseStatus.DEVICE_MISMATCH, detail = \"此码绑定设备 $dev\")",
        'ops': [],
        'checks': ["LicenseStatus.DEVICE_MISMATCH", "fun checkCode"],
        'steps': ["授权码绑设备号，换机/重装 ANDROID_ID 变化→验签 DEVICE_MISMATCH→需重签", "一键换机包：私钥 author_private.pem.enc + 恢复密码分开存（勿同放一个 zip 外传）", "restore_key.py 内存还原私钥不落盘；新机抄设备号→带口令调 signer→录 App"],
    },
    'WK-01': {
        'kind': 'verify',
        'domain': "社区三池",
        'title': "资源卡复制+删除：一处改三池全生效",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/MainActivity.kt",
        'marker': "        val canDelete = RoleGate.canDeleteAny(license.role ?: Role.GUEST) || p.deviceHash == myHash",
        'ops': [],
        'checks': ["val canDelete = RoleGate.canDeleteAny", "链接和提取码已复制"],
        'steps': ["p.link 即发布时填的完整串（链接+提取码同存，无独立提取码字段），复制直接给 p.link", "删除权限 canDeleteAny（仅作者）或 p.deviceHash==myHash（本人）；二次确认", "PostCard 为网盘/网站/官池共用组件，改一处三池全生效"],
    },
    'WK-02': {
        'kind': 'verify',
        'domain': "群聊",
        'title': "群聊真 IM：TIM SDK + 云端 UserSig 签票",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/im/ImHub.kt",
        'marker': "        V2TIMManager.getInstance().initSDK(ctx.applicationContext, UserSigClient.SDK_APP_ID, config)",
        'ops': [],
        'checks': ["V2TIMManager.getInstance().initSDK", "MessageDigest.getInstance(\"SHA-256\")", "object ImHub"],
        'steps': ["竞品 E4A 包无真 IM SDK（仅友盟统计），聊天无后端——我方接 imsdk-plus + TIM", "userID 取 ANDROID_ID 的 SHA-256 前24位小写十六进制（符合 isalnum）", "SecretKey 只在 SCF 环境变量，App 拿匿名 userID 换 7 天 UserSig 登录 TIM"],
    },
    'WK-03': {
        'kind': 'verify',
        'domain': "工坊",
        'title': "流水线改名工坊：中文文案替换不动英文标识符",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/MainActivity.kt",
        'marker': "fun PipelineScreen(deviceId: String) {",
        'ops': [],
        'checks': ["fun PipelineScreen(deviceId: String)", "fun FeedbackCard()"],
        'steps': ["中文文案「流水线」批量 replace 为「工坊」，英文标识符 PipelineScreen 不受影响", "四步止于自动转存，预览/下载移到网盘页按文件操作", "反馈通道 FeedbackCard：QQ群号+公众号一键复制，接在首页搜索板块下"],
    },
    'MO-01': {
        'kind': 'verify',
        'domain': "底座",
        'title': "Chaquopy 运行时全局唯一初始化点",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/NetDiskApp.kt",
        'marker': "            Python.start(AndroidPlatform(this))",
        'ops': [],
        'checks': ["Python.start(AndroidPlatform(this))", "if (!Python.isStarted())"],
        'steps': ["漏掉则 Python.getInstance() 落 GenericPlatform，所有 Python 调用抛 Cannot use GenericPlatform", "在 NetDiskApp.onCreate() 里 if(!Python.isStarted()) Python.start(AndroidPlatform(this))，全局唯一点", "cookie 保存只是最先暴露的点，根因在运行时没初始化——别在凭证模块打补丁"],
    },
    'MO-02': {
        'kind': 'verify',
        'domain': "目录加载",
        'title': "根目录 fid 归一：root→0，别当空目录",
        'file': "/workspace/netdisk-app/app/src/main/python/pan_shim.py",
        'marker': "def _fid(dir_id):",
        'ops': [],
        'checks': ["def _fid(dir_id):", "return '0' if v in ('', 'root', '/', '根目录', '0') else v", "def cmd_pan_list(dir_id, platform):"],
        'steps': ["夸克/UC 根目录 fid 固定 '0'（pan.py --pdir/--to 默认值），不是 'root'", "Kotlin 曾传 'root'，API 对非法 fid 返回空 data.list，UI 误显示『目录为空』", "_fid() 把 'root'/'/'/''/'根目录' 归一到 '0'，cmd_pan_list 补 status!=200 显式报错不吞登录失效"],
    },
    'MO-03': {
        'kind': 'verify',
        'domain': "文件夹导航",
        'title': "文件夹归一 DIR 并支持进/退子目录",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/MainActivity.kt",
        'marker': "                        FileKind.DIR -> enterDir(f)      // 文件夹：进入子目录",
        'ops': [],
        'checks': ["FileKind.DIR -> enterDir(f)", "dirStack = dirStack + (f.id to f.name)", "dirStack = dirStack.dropLast(1)"],
        'steps': ["pan_shim 按 f.get('dir') 返 kind='dir'，但 parseKind 漏映射全落 OTHER，UI 谎报不支持预览", "Model.FileKind 加 DIR，parseKind 映射 dir/folder/directory，NetDiskScreen 加 dirStack 目录栈", "点 DIR 压栈进子目录、back() 弹栈回上级；其他类型取真直链交系统打开"],
    },
    'MO-04': {
        'kind': 'verify',
        'domain': "中台",
        'title': "中台合并历史 + 权益冲突：历史全开放、中台分级",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/MainActivity.kt",
        'marker': "fun ConsoleScreen(deviceId: String, role: Role = Role.AUTHOR) {",
        'ops': [],
        'checks': ["fun ConsoleScreen(deviceId: String", "HistoryStore(ctx, \"preview\").all()", "HistoryStore(ctx, \"download\").all()"],
        'steps': ["撤底部「历史」tab，预览历史+下载历史并入中台统一展开/收起卡（标题带条数默认折叠）", "冲突：查看历史全开放(canViewHistory=true)、中台原仅钻石可见——合并会让游客看不到历史，先请用户拍板", "解：历史两卡对全员开放、中台管理卡按 canSeeConsole 门禁；删旧 HistoryScreen 保留 DownloadDetail"],
    },
    'MO-05': {
        'kind': 'verify',
        'domain': "底部导航",
        'title': "悬浮水晶胶囊导航 + 矢量图标去单字",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/MainActivity.kt",
        'marker': "private fun NavGlyph(name: String, tint: Color) {",
        'ops': [],
        'checks': ["private fun NavGlyph(name: String, tint: Color)", "add(\"首页\"); add(\"云盘\"); add(\"工坊\")", "\"宝藏\" -> TreasureScreen()"],
        'steps': ["全宽 NavigationBar 改悬浮水晶胶囊（离底12dp、白玻璃+描边），去掉「首/盘/流/史/控/我」单字", "每个 tab 用 NavGlyph 画矢量图标+小字，选中态紫蓝渐变高亮", "视频参考是白底黑图标与水晶紫蓝冲突——采用胶囊白玻璃、选中紫蓝融合；六 tab 含新增宝藏"],
    },
    'MB-04': {
        'kind': 'verify',
        'domain': "签到归零",
        'title': "签到归零三根因：读失败别当0、role变化别写回、按北京时间算天",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/LedgerStore.kt",
        'marker': "class CheckInLoadFailed(reason: String)",
        'ops': [],
        'checks': ["class CheckInLoadFailed", "throw CheckInLoadFailed", "fun loadCheckIn(): CheckInEngine.State"],
        'steps': ["loadCheckIn 读失败抛 CheckInLoadFailed，禁止当 0（无法判定≠真0）", "CheckInCard state 可空、读失败保留空且不写回云端；role 变化只内存同步不 save", "localEpochDay()=(now+8h)/86400 与云函数 day() 同 UTC+8 口径"],
    },
    'BD-10': {
        'kind': 'verify',
        'domain': "观看态",
        'title': "App 内起播走 cmd_pan_link + Media3，直链带同一份鉴权头",
        'file': "/workspace/netdisk-app/app/src/main/python/pan_shim.py",
        'marker': "def cmd_pan_link(file_id, platform, alt='0'):",
        'ops': [],
        'checks': ["def cmd_pan_link(file_id, platform", "Media3 DefaultHttpDataSource", "return 'LINK|'"],
        'steps': ["cmd_pan_link 返回 LINK|base64(json)，json 含 url/ua/ref/cookie", "Kotlin 端用 Media3 DefaultHttpDataSource 带同一份 header 边下边播，不落盘", "url/ua/ref/cookie 空白只转 %20，不丢字段"],
    },
    'WK-04': {
        'kind': 'verify',
        'domain': "云盘净化",
        'title': "工坊一级宫格：图标按权益同构写法，不套超宽白卡",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/MainActivity.kt",
        'marker': "fun PipelineGrid",
        'ops': [],
        'checks': ["fun PipelineGrid", "云盘净化"],
        'steps': ["宫格项改 weight(1f) 均分，不用 fillMaxWidth 撑满整行", "repeat(4 - row.size){ Spacer } 补齐空位保持四列", "内层图标复用公共 IconTile（彩色圆角块+大emoji+单行标签+统一高度84dp）"],
    },
    'WK-05': {
        'kind': 'verify',
        'domain': "违禁词检测",
        'title': "违禁词检测一条龙：公开 git 真源 + 本地引擎 + 三态降级",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/MainActivity.kt",
        'marker': "private fun WordCheckScreen",
        'ops': [],
        'checks': ["private fun WordCheckScreen",
                   '@app/src/main/java/com/netdisk/app/control/WordCheckEngine.kt::object WordCheckEngine',
                   '@app/src/main/java/com/netdisk/app/control/WordCheckClient.kt::object WordCheckClient',
                   '@app/src/main/java/com/netdisk/app/control/LinkContentFetcher.kt::object LinkContentFetcher',
                   '@app/src/main/java/com/netdisk/app/control/WordCheckEngine.kt::fun check(text: String, platform: String'],
        'steps': ["词库真源走 GitHub 公开仓 contents API（免 token）+ raw 备选，meta.version 比新才落 SP 缓存，失败用 assets 底座并标降级",
                  "WordCheckEngine 分层匹配 L1–L4+变体还原+平台权重+上下文建议，报告绑输入 hash+平台+词库版本防串",
                  "两种输入：粘贴文本直接扫；粘贴链接抓 js_content/article 正文再扫，抓失败记「无法判定」不伪造"],
    },
    'MO-06': {
        'kind': 'verify',
        'domain': "返回栈",
        'title': "二级页返回用全局栈，左边缘右滑=后退，栈空不误退 tab",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/NavPad.kt",
        'marker': "fun popIfPresent(): Boolean {",
        'ops': [],
        'checks': ["fun popIfPresent(): Boolean", "fun PageNavBack("],
        'steps': ["NavPad 加 push/pop/popIfPresent/remove + PageNavBack(DisposableEffect 注册返回)", "AppShell BackHandler{AppNav.pop()}、底座 ◀ 改 popIfPresent()；左边缘右滑=后退", "栈空 popIfPresent 返回 false 不误退 tab；三处二级页注册"],
    },
    'MO-07': {
        'kind': 'verify',
        'domain': "拖动丝滑",
        'title': "拖动跟手位移+让位补间，不再瞬间跳变",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/Reorder.kt",
        'marker': "fun Modifier.reorderDrag(",
        'ops': [],
        'checks': ["fun Modifier.reorderDrag(", "Animatable", ".graphicsLayer {"],
        'steps': ["拖动项 graphicsLayer 跟手位移 translationX/Y + 抬升缩放1.09/阴影18/alpha0.93", "其余项 Animatable snapTo→animateTo(0,tween200) 让位补间", "阈值 0.55 格、拖动项跟手基准回退整格；签名加 ns 默认 null 兼容 8 处"],
    },
    'MO-08': {
        'kind': 'verify',
        'domain': "隐藏图标",
        'title': "拖到顶部静默隐藏，重启不复活，密码箱可恢复",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/Reorder.kt",
        'marker': "fun hide(ctx: Context, ns: String, id: String) {",
        'ops': [],
        'checks': ["fun hide(ctx: Context, ns: String, id: String)", "hidden:$ns", "VaultState.bump()"],
        'steps': ["拖动结束 dragY<-96dp 且 |dragY|>|dragX| 即 OrderStore.hide()，不画隐藏区只 Toast", "hidden:<ns> 存 id@原槽，恢复时插回原槽；read 校准跳过 hidden", "nav 底部导航 + cloudstate 五态 tab 不隐藏，其余 6 处启用"],
    },
    'MO-09': {
        'kind': 'verify',
        'domain': "密码箱",
        'title': "权益密码箱：纯本地、作者也要输密码、改密/重置不碰积分",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/VaultStore.kt",
        'marker': "const val INITIAL_PWD = \"DmaxPro908\"",
        'ops': [],
        'checks': ["const val INITIAL_PWD = \"DmaxPro908\"", "fun isOpenFor(", "fun isExempt("],
        'steps': ["VaultStore 纯本地 SP，INITIAL_PWD=DmaxPro908 长期有效不强制改密", "作者 isExempt 免开通免扣分，但 isOpenFor 仍要求密码校验（不豁免密码）", "60积分/钻石开通；改密/重置不扣积分"],
    },
    'MO-10': {
        'kind': 'verify',
        'domain': "忘记密码",
        'title': "忘密=答对安全问答重置到初始码，不扣任何积分",
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/MainActivity.kt",
        'marker': "重置成功（未扣积分）",
        'ops': [],
        'checks': ["verifyAnswer(ctx, ansInput)", "setPwd(ctx, VaultStore.INITIAL_PWD)", "重置成功（未扣积分）"],
        'steps': ["未设安全问题→提示无法重置；答错→答案错误，不扣分", "答对→setPwd(INITIAL_PWD)，重置成功（未扣积分）", "重置后不强制改密（用户拍版）"],
    },
    'SPEC-CLOUD-01': {
        'kind': 'verify',
        'domain': "编写规范",
        'title': "云盘领域 SOP 编写规范（发给新模型即可照写）",
        'file': "/workspace/netdisk-app/SOP编写规范.md",
        'marker': "# 知源·宝藏 SOP 五态分类与编写规范",
        'ops': [],
        'checks': ["云盘板块按五态分", "新增一条云盘 SOP 的固定流程", "platform", "CLOUD_STATE_OF"],
        'steps': ["五态定义按修复手法不按平台；判定问句归态，二义按动作层", "十字段齐全含 platform；新增 6 步：定态→定id→写条目→登记CLOUD_STATE_OF→同步apply_sop.py→验证", "evidence 写文件+行号/P0编号/APK名；两处同步纪律：TreasureScreen↔apply_sop.py"],
    },
    'MO-11': {
        'kind': 'verify',
        'domain': '诊断框架',
        'title': '全功能通用诊断：崩溃栈+环形轨迹+脱敏诊断包',
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/DiagRegistry.kt",
        'marker': 'object DiagRegistry',
        'ops': [],
        'checks': ['@app/src/main/java/com/netdisk/app/control/DiagProbe.kt::interface DiagProbe',
                   'object DiagRegistry',
                   '@app/src/main/java/com/netdisk/app/ui/DiagCenter.kt::fun DiagCenterScreen',
                   '@app/src/main/java/com/netdisk/app/control/CrashCapture.kt::UncaughtExceptionHandler'],
        'steps': ["DiagProbe 接口 + DiagRegistry 注册表：当前和未来所有功能都接入自检，未接入显式标注", "TraceLog 30 步环形轨迹 + DiagLog 分级脱敏 + CrashCapture 全局捕获落盘", "DiagReport 聚合崩溃栈+轨迹+环境+自检，脱敏后一键复制——用户发文本不用录屏", "入口公开、授权码本地计次、作者免码"],
    },
    'MO-12': {
        'kind': 'verify',
        'domain': '稳定性',
        'title': 'Compose 嵌套 verticalScroll 无限高崩溃：内层滚动交回外层 + 机检闸防复发',
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/MainActivity.kt",
        'marker': 'Modifier.verticalScroll(pageScroll)',
        'ops': [],
        'checks': ['fun AppShell', 'Modifier.verticalScroll(pageScroll)',
                   '@app/src/main/java/com/netdisk/app/ui/MainActivity.kt::滚动交 AppShell 外层 pageScroll',
                   '@scripts/check_scroll.py::ALLOW = {',
                   '@scripts/check_scroll.py::def selftest'],
        'steps': ["全局 CrashCapture 拿到栈：ScrollingLayoutNode.measure + 两层 Column.measure", "内层滚动统一交 AppShell 外层 pageScroll；WordCheckScreen 等二级页不再套 verticalScroll", "新建 scripts/check_scroll.py 机检闸：每处 verticalScroll/LazyColumn 按文件+顶层函数登记白名单，未登记报红 rc=1，把规矩从人记变构建机检，防所有后续新页复发"],
    },
    'MO-13': {
        'kind': 'verify',
        'domain': '台账',
        'title': '台账上私有仓 + 换机从仓找回（端到端加密）',
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/LedgerBackup.kt",
        'marker': 'object LedgerBackup',
        'ops': [],
        'checks': ['object LedgerBackup',
                   '@app/src/main/java/com/netdisk/app/control/LedgerCrypto.kt::object LedgerCrypto',
                   '@app/src/main/java/com/netdisk/app/ui/DataRecoveryScreen.kt::fun DataRecoveryScreen',
                   '@app/src/main/java/com/netdisk/app/control/LedgerCrypto.kt::PBKDF2WithHmacSHA256',
                   'ledger.json.enc'],
        'steps': ["LedgerBackup 聚合 8 类台账；绝不传 cookie/token/链接原文/密码明文", "LedgerCrypto PBKDF2+AES/GCM，口令只有用户知道，仓里只有密文", "GitHub 私有仓 devices/设备指纹/ledger.json.enc，token 手贴 MODE_PRIVATE", "换机列全设备→选旧→输口令解密→按时间戳合并"],
    },
    'MO-14': {
        'kind': 'verify',
        'domain': '台账',
        'title': '备份台账时提示输口令却没有输入框（已设口令分支死循环）',
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/DataRecoveryScreen.kt",
        'marker': 'fun DataRecoveryScreen',
        'ops': [],
        'checks': ['backupPass', '输入已设置的恢复口令（仅本次校验，不存本机）', '恢复口令不正确'],
        'steps': ["备份口令输入与①区设置/更换解耦：新增独立 backupPass 状态", "passSet=true 时在③备份区显式渲染口令输入框", "备份按钮按 passSet 分流取值：已设→backupPass 校验，未设→pass 校验长度"],
    },
    'MO-15': {
        'kind': 'verify',
        'domain': '台账',
        'title': '更换口令点按钮必弹「口令不正确」（换口令复用空 pass，与 MO-14 同型）',
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/DataRecoveryScreen.kt",
        'marker': 'fun DataRecoveryScreen',
        'ops': [],
        'checks': ['changeOldPass', 'changingPass', '输入当前恢复口令以验证（仅本次校验，不存本机）',
                   '@app/src/main/java/com/netdisk/app/ui/DataRecoveryScreen.kt::LedgerBackup.clearVerifier(ctx)',
                   '@app/src/main/java/com/netdisk/app/control/LedgerBackup.kt::fun clearVerifier(ctx: Context)',
                   '当前口令不正确'],
        'steps': ["新增独立 changeOldPass + changingPass 状态，换口令验证值绝不复用 pass（passSet=true 时 pass 恒空）",
                  "点「更换口令」展开独立旧口令输入框，用 changeOldPass 校验，通过才 clearVerifier + 进入重设",
                  "LedgerBackup 新增 clearVerifier：校验通过后清旧校验串，避免内存态已清但重启后又变「已设置」"],
    },
    'MO-16': {
        'kind': 'verify',
        'domain': '稳定性',
        'title': '首屏首次点板块卡顿：启动网络副作用从 Main 移到 IO',
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/MainActivity.kt",
        'marker': '    fun refresh() {',
        'ops': [],
        'checks': ['@app/src/main/java/com/netdisk/app/ui/MainActivity.kt::val result = withContext(Dispatchers.IO) { runCatching { ledger.loadPosts() } }',
                   '@app/src/main/java/com/netdisk/app/ui/MainActivity.kt::val r = withContext(Dispatchers.IO) { AccountClient.published() }',
                   '@app/src/main/java/com/netdisk/app/ui/MainActivity.kt::PublishedSeedState.publish',
                   'withContext(Dispatchers.IO)'],
        'steps': ["首屏 refresh() 改 withContext(Dispatchers.IO){ ledger.loadPosts() } 取数，回主线程只更新 posts/historyErr",
                  "公告 published() 同改 IO 取数，回主线程 PublishedSeedState.publish",
                  "保留 refresh() 供 6 处提交后刷新调用不变；根因是两处 LaunchedEffect 内 runBlocking(IO) 网络阻塞 Main，Unit 只触发一次故只卡首次"],
    },
    'MO-17': {
        'kind': 'verify',
        'domain': '稳定性',
        'title': '历史页网络超时崩溃根治：网络异常转 Failed + 调用方补 catch',
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/control/GitLedger.kt",
        'marker': '    private fun req(method: String, path: String, token: String, body: String? = null): Resp {',
        'ops': [],
        'checks': ['@app/src/main/java/com/netdisk/app/control/GitLedger.kt::catch (e: java.io.IOException)',
                   '@app/src/main/java/com/netdisk/app/control/GitLedger.kt::throw Failed("网络失败',
                   '@app/src/main/java/com/netdisk/app/control/GitLedger.kt::conn?.disconnect()',
                   '@app/src/main/java/com/netdisk/app/ui/MainActivity.kt::需求汇总读取失败'],
        'steps': ["GitLedger.req 整个请求体包 try-catch-finally，IOException 统一 throw Failed 网络失败，disconnect 挪 finally",
                  "历史页需求汇总 loadPosts 补 try-catch，失败只显示「需求汇总读取失败」不闪退",
                  "根因：conn.responseCode 裸奔读响应头超时抛 SocketTimeoutException；LedgerStore GIT 后端 fail-closed 抛异常；历史页 launch 无 catch 冒泡主线程"],
    },
    'MO-18': {
        'kind': 'verify',
        'domain': '反馈通道',
        'title': '反馈卡 QQ群/公众号一键直达：scheme 优先 + 网页/复制兜底',
        'file': "/workspace/netdisk-app/app/src/main/java/com/netdisk/app/ui/MainActivity.kt",
        'marker': '/** 反馈通道：QQ群 + 公众号（一键直达 + 长按复制兜底），首页搜索板块「温馨提示」下方。 */',
        'ops': [],
        'checks': ['@app/src/main/java/com/netdisk/app/ui/MainActivity.kt::mqqapi://card/show_pslcard',
                   '@app/src/main/java/com/netdisk/app/ui/MainActivity.kt::qun.qq.com/join.html',
                   '@app/src/main/java/com/netdisk/app/ui/MainActivity.kt::weixin://',
                   '@app/src/main/java/com/netdisk/app/ui/MainActivity.kt::mp.weixin.qq.com/s/3fS7ZWiExK2ZPYSz8cqFkQ',
                   '@app/src/main/AndroidManifest.xml::<queries>'],
        'steps': ["QQ群 openQQGroup 优先 mqqapi://card/show_pslcard 拉加群卡片，未装 QQ 回退 qun.qq.com 网页",
                  "公众号 openOfficial 有文章链接先 ACTION_VIEW 跳文章，失败回退 weixin:// + 复制名称粘贴搜索",
                  "Manifest 加 <queries> 声明 com.tencent.mobileqq/com.tencent.mm，解决 targetSdk 35 包可见性；两栏长按仍可复制"],
    },
    # ── 新线留痕补全（v0.1.x~v0.2.22 全过程，验证型：修复已落地）──
    'AC-07': {
        'kind': 'verify', 'domain': '账号门禁', 'title': '两种锁+体验档：云端 device state 为真源，时间轴只用云端 serverNow',
        'file': os.path.join(ROOT, 'app/src/main/java/com/netdisk/app/control/AccessGate.kt'),
        'marker': 'val remain = ds.trialStart + TRIAL_MS - ds.serverNow', 'ops': [],
        'checks': ['deviceBanned', '@app/src/main/java/com/netdisk/app/control/AccountClient.kt::accountBanned', 'trialStart + TRIAL_MS - ds.serverNow',
                   '@app/src/main/java/com/netdisk/app/ui/MainActivity.kt::体验档固定 24h'],
        'steps': ["云端 device state 为计时/封禁真源：账号锁+设备锁两种锁分立（AccountClient.kt:27/246）",
                  "体验档 24h 用 trialStart+serverNow 同一时间轴，改本地时间无效（AccessGate.kt:39）",
                  "到期未注册锁设备、注册解锁青铜；同设备仅领一次，重复签发被服务端拒绝（MainActivity.kt:6772）"],
    },
    'AC-08': {
        'kind': 'verify', 'domain': '离线三态', 'title': '云端查询失败=无法判定：不误锁、不误放、不误报最新版',
        'file': os.path.join(ROOT, 'app/src/main/java/com/netdisk/app/control/AccessGate.kt'),
        'marker': 'if (ds == null) return Decision(Verdict.TRIAL, "离线宽限体验档（联网后校准）")', 'ops': [],
        'checks': ['if (ds == null) return Decision(Verdict.TRIAL', '离线宽限体验档（联网后校准）',
                   '@app/src/main/java/com/netdisk/app/control/UpdateClient.kt::检查更新无法判定'],
        'steps': ["门禁离线宽限：ds==null → TRIAL 不误锁（联网后校准），贴码仍强制联网（AccessGate.kt:29/33）",
                  "UpdateClient 查询失败一律 Err(无法判定)：HTTP 非200/缺 data/版本无效/网络异常全归无法判定，绝不折叠成已是最新（UpdateClient.kt:89/99-107）",
                  "新增云端接口照此三态：确认失败路径返回无法判定，B-02 三态不折叠"],
    },
    'AU-04': {
        'kind': 'verify', 'domain': '内置解锁', 'title': 'builtin 码独立标志：不写 license.code 不改角色，通用入口拒收',
        'file': os.path.join(ROOT, 'app/src/main/java/com/netdisk/app/ui/MainActivity.kt'),
        'marker': '内置解锁码请到 i Music 页右上角', 'ops': [],
        'checks': ['info.plan == "builtin"', '内置解锁码请到 i Music 页右上角',
                   '@app/src/main/java/com/netdisk/app/ui/MusicScreen.kt::仅 builtin 套餐写独立解锁标志',
                   '@app/src/main/java/com/netdisk/app/ui/MusicScreen.kt::强制联网验注册+未封禁'],
        'steps': ["plan=builtin 独立标志：仅写音乐内置解锁标志，不写 license.code、不改 role（MusicScreen.kt:400）",
                  "通用入口收到 VALID+builtin → 返回 INVALID+引导文案，不落角色不落盘（MainActivity.kt:211-215）",
                  "贴 builtin 码仍强制联网验注册+未封禁，与普通贴码同规（MusicScreen.kt:369）"],
    },
    'WK-06': {
        'kind': 'verify', 'domain': '发布链', 'title': 'COS 新对象必须补公共读 ACL，否则匿名下载 403',
        'file': os.path.join(ROOT, 'publish.sh'),
        'marker': "c.put_object_acl(Bucket=b, Key=key, ACL='public-read')", 'ops': [],
        'checks': ["put_object_acl", "ACL='public-read'", '补公共读 ACL + 匿名 HEAD 验证'],
        'steps': ["发布第3步 put_object_acl(ACL='public-read') 补公共读（publish.sh:88）",
                  "紧跟匿名 HEAD 复核，失败即 FAIL 中断发布，不许静默过（publish.sh:78-90）",
                  "COS .bin 为主链、GitHub Releases 兜底；新对象每次都要补，无桶级默认公共读假设"],
    },
    'WK-07': {
        'kind': 'verify', 'domain': '发布链', 'title': 'GitHub 原生直链国内超时：清单带 ghfast 镜像备链双链尝试',
        'file': os.path.join(ROOT, 'app/src/main/java/com/netdisk/app/control/UpdateClient.kt'),
        'marker': 'val urls = listOf(info.apkUrl, info.apkFallback)', 'ops': [],
        'checks': ['val urls = listOf(info.apkUrl, info.apkFallback)', 'apkFallback = d.optString',
                   '@release/update.json::ghfast.top'],
        'steps': ["update.json 带 apkFallback=ghfast.top/https://github.com/… 镜像备链（update.json:5）",
                  "UpdateClient 下载双链顺序尝试，主链失败自动切备链用户无感（UpdateClient.kt:148）",
                  "验收用 ghfast 链 206 Range 验证可达，不用原生直链判生死"],
    },
    'WK-08': {
        'kind': 'verify', 'domain': '发布链', 'title': '出包/发布两道门：pkg.sh 门1 本地出包，publish.sh 门2 才动线上',
        'file': os.path.join(ROOT, 'publish.sh'),
        'marker': '=== [3/7] 补公共读 ACL + 匿名 HEAD 验证 ===', 'ops': [],
        'checks': ['=== [3/7] 补公共读 ACL + 匿名 HEAD 验证 ===', 'put_object_acl',
                   '@PROGRESS.md::发版门（门 2）唯一入口'],
        'steps': ["门1：bash pkg.sh 零参数（预编译→dry-run 机检→出包→md5 复核），本地动作不动线上",
                  "门2：bash publish.sh 零参数（COS+ACL→GH Release→切清单→push→端到端），--dry-run 只校验不上传，幂等可重跑",
                  "禁止手工逐条敲发版动作；每轮 APK 交付必问是否跑门2（纪律 I-01），点头才动线上"],
    },
    'WK-09': {
        'kind': 'verify', 'domain': '机检锚点', 'title': '改账号卡关键文案先查 account_gate 锚点，否则 dry-run ACCOUNT_GATE FAIL',
        'file': os.path.join(ROOT, 'verify/account_gate.py'),
        'marker': "'Text(\"高级 · 恢复作者身份\"'", 'ops': [],
        'checks': ["'Text(\"高级 · 恢复作者身份\"'"],
        'steps': ["改「当前身份/当前权益/恢复作者身份」等门禁文案前，先 grep verify/account_gate.py 是否有该串锚点",
                  "有则两处同改：App 文案 + 锚点（如 G3 account_gate.py:61）",
                  "pkg.sh dry-run 全绿才出包，锚点红不许手工跳过机检"],
    },
    'WK-10': {
        'kind': 'verify', 'domain': '图标', 'title': 'adaptive 图标主体落 66% 安全区+几何中心对中，foreground 不铺满整图',
        'file': os.path.join(ROOT, 'app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml'),
        'marker': '<foreground android:drawable="@mipmap/ic_launcher_foreground"/>', 'ops': [],
        'checks': ['<foreground android:drawable="@mipmap/ic_launcher_foreground"/>',
                   '<background android:drawable="@mipmap/ic_launcher_background"/>'],
        'steps': ["主体按 66% 安全区缩放；legacy/round 同图或裁圆，background 纯色底",
                  "以粉框几何中心(458,512)对中后再缩至背景边长 1/3（341/1024），五密度四层重做",
                  "最终拍板回归材料原图整图（v0.1.8），消除羽化发虚（PROGRESS.md:15/22/23/24 四轮迭代）"],
    },
    'MO-19': {
        'kind': 'verify', 'domain': '统一入口', 'title': '宫格功能一律整页顶部铺开：open==null 只渲染宫格后 return',
        'file': os.path.join(ROOT, 'app/src/main/java/com/netdisk/app/ui/MainActivity.kt'),
        'marker': 'if (open == null) {', 'ops': [],
        'checks': ['if (open == null) {', 'PageNavBack { open = null }',
                   '@PROGRESS.md::统一入口纪律'],
        'steps': ["open==null 时只渲染宫格，渲染完 return，不画任何详情（MainActivity.kt:6372）",
                  "open 非空 → PageNavBack + ◀返回 + 标题，详情从顶部排列（MainActivity.kt:6399）",
                  "卡内折叠（每盘看细节/步骤卡展开/帮助折叠）属另一类交互不受此限；新增板块照此实现"],
    },
    'SPEC-02': {
        'kind': 'verify', 'domain': '版本纪律', 'title': '版本三联动+末位+0.01：version.properties 单真源，release_check 机检',
        'file': os.path.join(ROOT, 'version.properties'),
        'marker': '版本号唯一真源（M1）', 'ops': [],
        'checks': ['版本号唯一真源（M1）', '@verify/release_check.py::version'],
        'steps': ["改版本只改 version.properties（M1 单真源），versionName/versionCode 两字段",
                  "v0.2.21 起 versionName 末位 +0.01（不回退到 0.2.3），versionCode 每次 +1",
                  "RELEASES 表顶加行（≥7 列）+ claims/vX.json 五项承诺，release_check.py 绿才算版本就绪"],
    },
    'DL-06': {
        'kind': 'verify', 'domain': '列目录契约', 'title': 'LIST_SPECS 能力表 fail-closed + 官方源码 web 真身，不串协议不盲猜',
        'file': SHIM, 'marker': 'LIST_SPECS', 'ops': [],
        'checks': ['LIST_SPECS', '_123_sign_url', '@app/src/main/java/com/netdisk/app/ui/TreasureScreen.kt::LIST_SPECS 能力表 fail-closed',
                   '@archive/pre-0.1/PROGRESS-old.md::P0.67 真机原文定位精确修'],
        'steps': ["建 LIST_SPECS 列目录能力表对齐 DL_SPECS，未注册平台 fail-closed 禁止串夸克（PROGRESS-old L727）",
                  "web 真身对齐官方源码：阿里 api.alipan.com/v2/*、123 web 版+crc32 signPath、迅雷三头（L754/765）",
                  "凭证体系匹配第一判据：web token 配 web 域名，混 open 平台必 AUTH"],
    },
    'DL-07': {
        'kind': 'verify', 'domain': '刷新可感知', 'title': '失败带服务端原文 + 即时反馈：刷新「看着不动」根治',
        'file': SHIM, 'marker': 'err_body', 'ops': [],
        'checks': ['err_body', 'DIAG|', '@app/src/main/java/com/netdisk/app/adapters/NetDiskAdapter.kt::DIAG|',
                   '@app/src/main/java/com/netdisk/app/ui/MainActivity.kt::正在刷新'],
        'steps': ["http_get 错误路径 err_body=True + return_status，错误带服务端原文（P0.66）",
                  "空/异常结果回 DIAG|+原文前300字，UI 显示【抓包】",
                  "loadDir 即时反馈「⟳ 正在刷新 …」（P0.70）"],
    },
    'ALI-04': {
        'kind': 'verify', 'domain': '列目录契约', 'title': '契约六层链一次对齐 + token 过期自愈按原文判定：不逐层挤牙膏',
        'file': SHIM, 'marker': '_ali_token_expired', 'ops': [],
        'checks': ['_ali_token_expired', '_ALI_EXPIRED_CODES', 'default_drive_id', 'X-Device-Id',
                   "@app/src/main/java/com/netdisk/app/ui/TreasureScreen.kt::契约六层链一次对齐"],
        'steps': ["过期判定按服务端原文（_ALI_EXPIRED_CODES），dict/HTTP 401 body 两形态（P0.72）",
                  "refresh 换新写回 cred_store + 重试一次；无 refresh 明确提示重绑（P0.71）",
                  "v2/user/get 发字面 '{}'；drive_id=default_drive_id 非 sha256；file/list 补 fields+X-Device-Id（P0.73~76）"],
    },
    'XL-06': {
        'kind': 'verify', 'domain': 'captcha令牌', 'title': 'captcha/init 动态申请 + 双 client_id 死结 + JWT 过期预检引导重绑',
        'file': SHIM, 'marker': '_xunlei_jwt_exp', 'ops': [],
        'checks': ['captcha/init', 'captcha_sign', '_xunlei_jwt_exp',
                   "@app/src/main/java/com/netdisk/app/ui/TreasureScreen.kt::双 client_id 死结"],
        'steps': ["captcha/init 动态申请，sign=逐盐 md5 前缀「1.」，失败四态带原文（P0.77）",
                  "client_id 必须与登录 token 同源；缺指纹发取证版不盲改（P0.78/79/94）",
                  "JWT exp 本地预检快速失败；401 过期→AUTH 引导重新扫码（device flow 无 refresh_token）（P0.95）"],
    },
    'MB-05': {
        'kind': 'verify', 'domain': '本机化', 'title': 'CHECKIN_MODE=LOCAL 独立开关 + 版本串 BuildConfig 联动真版本号',
        'file': os.path.join(ROOT, 'app/src/main/java/com/netdisk/app/control/LedgerStore.kt'),
        'marker': 'CHECKIN_MODE', 'ops': [],
        'checks': ['CHECKIN_MODE', 'K_CHECKIN', '@app/build.gradle.kts::APP_VERSION',
                   '@app/src/main/java/com/netdisk/app/ui/TreasureScreen.kt::CHECKIN_MODE=LOCAL 独立开关'],
        'steps': ["独立 CHECKIN_MODE=LOCAL 分流四方法，不动全局 MODE（P0.104）",
                  "LOCAL 走 SP 留最近 200 条流水；CheckInLoadFailed 语义保留",
                  "build.gradle 注入 BuildConfig.APP_VERSION，版本串单真源"],
    },
    'WK-11': {
        'kind': 'verify', 'domain': '取证方法', 'title': '字符串实证≠协议结构实证：真机原文+官方源码+dex 三路取证，不猜',
        'file': os.path.join(ROOT, 'app/src/main/java/com/netdisk/app/ui/TreasureScreen.kt'),
        'marker': '字符串实证≠协议结构实证', 'ops': [],
        'checks': ['字符串实证≠协议结构实证', 'androguard', '@archive/pre-0.1/PROGRESS-old.md::P0.40 扫码链路静态取证',
                   '@archive/pre-0.1/PROGRESS-old.md::P0.99 迅雷 dex 全链路还原'],
        'steps': ["三路取证交叉：真机原文/官方源码/dex 反编译",
                  "结构级实证标准：参数表/字段路径/签名盐逐字对齐（P0.40 教训）",
                  "信息边界诚实标注：查不到标无法判定，等真机原文再定位（P0.78 先例）"],
    },
}


def read(path):
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()


def write_atomic(path, text):
    bak = path + '.sop.bak'
    shutil.copy2(path, bak)
    tmp = path + '.sop.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text)
    os.replace(tmp, path)
    return bak


def all_anchors(p):
    out = []
    for op in p['ops']:
        if op[0] == 'swap':
            out.append((op[1], op[2]))  # old, new
        else:
            out.append((op[1], op[1] + op[2]))  # anchor, anchor+text
    return out


def status(sid, text=None):
    p = SOP_PATCHES[sid]
    if text is None:
        text = read(p['file'])
    if p['marker'] in text:
        return 'APPLIED', text
    # marker 不在：每条 op 至少要能找到"已修复形态"或"锚点"，否则 UNDETERMINED
    for old, new in all_anchors(p):
        if old in text:
            continue
        if new in text:
            continue
        return 'UNDETERMINED', text
    return 'NOT_APPLIED', text


def apply_to_text(p, text):
    """对内存文本应用补丁，返回 (新文本, 状态, 说明)。不落盘。"""
    out = text
    for op in p['ops']:
        kind, a, b = op
        if kind == 'swap':
            if a in out:
                out = out.replace(a, b, 1)
            elif b in out:
                pass
            else:
                return out, 'UNDETERMINED', 'swap 的 old/new 都不在源码'
        elif kind == 'after':
            idx = out.find(a)
            if idx < 0:
                return out, 'UNDETERMINED', 'after 锚点缺失'
            pos = idx + len(a)
            out = out[:pos] + b + out[pos:]
        elif kind == 'before':
            idx = out.find(a)
            if idx < 0:
                return out, 'UNDETERMINED', 'before 锚点缺失'
            out = out[:idx] + b + out[idx:]
    return out, 'OK', ''


def apply_sop(sid, dry_run=False):
    p = SOP_PATCHES[sid]
    if p.get('kind') == 'verify':
        # 验证型：功能是新写的、已落地，没有「从坏到好」的补丁可打。
        # 不在源码插任何哨兵（那会伪造修复、甚至破坏 Python 语法）；只做验证。
        vst, info = verify_sop(sid)
        if vst != 'PASS':
            return 'FAILED', '验证型断言不全: ' + ' / '.join(info)
        return 'NOOP', '验证型：功能已落地，无需打补丁（%d 项断言全在位）' % len(p['checks'])
    st, text = status(sid)
    if st == 'APPLIED':
        return 'SKIP', '已应用（marker 在位），幂等跳过'
    if st == 'UNDETERMINED':
        return 'UNDETERMINED', '锚点缺失，未改动——请人工核对源码版本'
    p = SOP_PATCHES[sid]
    out, st2, msg = apply_to_text(p, text)
    if st2 != 'OK':
        return st2, msg + '，未改动'
    if dry_run:
        return 'DRY_RUN', '预演通过，补丁可应用（未落盘）'
    bak = write_atomic(p['file'], out)
    return 'APPLIED', '补丁已应用，备份 ' + os.path.basename(bak)


def verify_sop(sid):
    """断言可跨文件：普通 check 在 p['file'] 里找；'@相对路径::串' 在指定文件里找。

    跨模块 SOP（诊断/找回）的证据分散在多个文件，单文件断言会造成假失败——
    扩展为带路径前缀，而非把断言砍到只剩单文件（那是打补丁，不是机制）。
    """
    p = SOP_PATCHES[sid]
    try:
        base = read(p['file'])
    except Exception as e:
        return 'FAILED', ['读文件失败: %s' % e]
    missed, cache = [], {}
    for c in p['checks']:
        text, needle = base, c
        if c.startswith('@'):
            rel, sep, needle = c[1:].partition('::')
            path = os.path.join(ROOT, rel)
            if not sep or not os.path.exists(path):
                missed.append(c + '（路径不存在）')
                continue
            if path not in cache:
                try:
                    cache[path] = read(path)
                except Exception as e:
                    missed.append('%s 读失败: %s' % (rel, e))
                    continue
            text = cache[path]
        if needle not in text:
            missed.append(c)
    if missed:
        return 'FAILED', missed
    return 'PASS', ['全部 %d 项断言在位' % len(p['checks'])]


def confirm_gate(targets):
    """真机确认闸：SOP 若已有修复工单（status=fixed），必须有账本 verified=yes 才算确认真机修好。

    三态诚实（B-02）：
      - 无工单绑定 → UNKNOWN（历史条目，无法判定是否需真机验，不硬拦）
      - 有工单 verified=yes → PASS（用户真机确认）
      - 有工单 verified!=yes → HARD（已修未真机验，不许宣布完成，rc=1）
    真源：LEDGER.jsonl（work_ledger.load 折叠态），不复制账本内容到 SOP。
    """
    sys.path.insert(0, os.path.join(ROOT, 'scripts'))
    import work_ledger  # noqa: E402 —— 复用折叠，单一真源
    recs, malformed = work_ledger.load()
    # 一条 SOP 可能绑多个工单；只要有一个 verified=yes 即视为真机确认
    sop_verified = {}
    for wid, r in recs.items():
        sid = r.get('sopId')
        if not sid:
            continue
        cur = sop_verified.get(sid, False)
        sop_verified[sid] = cur or (r.get('status') == 'fixed' and r.get('verified') == 'yes')
    bound = {r.get('sopId') for r in recs.values() if r.get('sopId')}

    hard, passed, unknown = [], [], []
    for sid in targets:
        if sid not in bound:
            unknown.append(sid)
        elif sop_verified.get(sid):
            passed.append(sid)
        else:
            hard.append(sid)
    for sid in passed:
        print('[PASS] %s 有账本 verified=yes 工单（真机已确认）' % sid)
    for sid in unknown:
        print('[UNKNOWN] %s 无修复工单绑定（历史条目，无法判定是否需真机验）' % sid)
    for sid in hard:
        print('[HARD] %s 已写 SOP 但无真机确认工单（verified!=yes）—— 不许宣布完成' % sid)
    if malformed:
        print('[UNKNOWN] %d 行账本无法解析' % malformed)
    print('---')
    print('真机确认 %d / 未确认 %d / 无法判定 %d' % (len(passed), len(hard), len(unknown)))
    return 1 if hard else 0


def sync_kotlin():
    """校验型双向差集：SOP_PATCHES ↔ TreasureScreen.kt 的 SopEntry id。

    刻意不覆盖生成：SopEntry 含 symptom/cause/evidence/fixedIn 等 SOP_PATCHES 没有的字段，
    自动覆盖会丢字段=静默降级（B-10 禁止）。只报差集，由人补齐后重跑。
    """
    import re
    kt = os.path.join(ROOT, 'app', 'src', 'main', 'java', 'com', 'netdisk', 'app', 'ui', 'TreasureScreen.kt')
    ids = set(re.findall(r'"([A-Z][A-Z0-9-]*-\d+)",\s*"', read(kt)))
    only_script = sorted(set(SOP_PATCHES) - ids)
    only_app = sorted(ids - set(SOP_PATCHES))
    for sid in only_script:
        print('[HARD] 脚本有/app无: %s' % sid)
    for sid in only_app:
        print('[HARD] app有/脚本无: %s' % sid)
    print('---')
    print('脚本 %d / app %d / 双向差集 %d' % (len(SOP_PATCHES), len(ids), len(only_script) + len(only_app)))
    if not (only_script or only_app):
        print('[PASS] 零差集（校验型，不覆盖：SopEntry 多出 symptom/cause/evidence/fixedIn 字段）')
    return 1 if (only_script or only_app) else 0


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 0
    cmd = args[0]
    if cmd == 'sync-kotlin':
        return sync_kotlin()
    ids = [a for a in args[1:] if not a.startswith('--')]
    if cmd == 'gate':
        gtargets = ids or list(SOP_PATCHES.keys())
        if gtargets == ['all']:
            gtargets = list(SOP_PATCHES.keys())
        for sid in gtargets:
            if sid not in SOP_PATCHES:
                print('[FAILED] %s 未登记' % sid)
                return 1
        return confirm_gate(gtargets)
    dry = '--dry-run' in args
    targets = ids or list(SOP_PATCHES.keys())
    if targets == ['all']:
        targets = list(SOP_PATCHES.keys())
    for sid in targets:
        if sid not in SOP_PATCHES:
            print('[FAILED] %s 未登记' % sid)
            return 1

    if cmd == 'list':
        print('%-7s %-13s %-10s %s' % ('ID', '状态', '问题域', '标题'))
        print('-' * 70)
        for sid in SOP_PATCHES:
            st, _ = status(sid)
            p = SOP_PATCHES[sid]
            print('%-7s %-13s %-10s %s' % (sid, st, p['domain'], p['title']))
        return 0

    if cmd == 'show':
        for sid in targets:
            p = SOP_PATCHES[sid]
            print('\n=== %s %s ===' % (sid, p['title']))
            for i, s in enumerate(p['steps'], 1):
                print('  %d. %s' % (i, s))
            print('  验证断言: ' + ' | '.join(p['checks']))
        return 0

    bad = False
    if cmd == 'verify':
        for sid in targets:
            st, info = verify_sop(sid)
            print('[%s] %s %s' % (st, sid, ' / '.join(info)))
            if st != 'PASS':
                bad = True
        return 1 if bad else 0

    if cmd == 'apply':
        for sid in targets:
            st, info = apply_sop(sid, dry)
            print('[%s] %s %s' % (st, sid, info))
            if st in ('UNDETERMINED', 'FAILED'):
                bad = True
        return 1 if bad else 0

    print('未知命令: %s（可用 list / show / verify / apply / gate / sync-kotlin）' % cmd)
    return 1


if __name__ == '__main__':
    sys.exit(main())
