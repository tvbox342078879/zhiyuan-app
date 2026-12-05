package com.netdisk.app.ui

import com.netdisk.app.core.Role
import com.netdisk.app.control.RightsTable
import com.netdisk.app.control.PanelActions

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.widget.Toast
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

// ── 宝藏 · 云盘知识库（可照抄 runbook）──────────────────────────────────
// 每条 SOP = 症状/根因 + 编号操作步骤(含代码片段与预期) + 一键修复脚本 + 验证命令与期望 + 证据锚点。
// 脚本可执行体在 scripts/apply_sop.py（SOP_PATCHES 表），与此处 steps/checks 一一对应；改一处须同步两处。
data class SopStep(
    val text: String,
    val code: String = "",
    val expect: String = "",
)

data class SopEntry(
    val id: String,
    val platform: String,   // 具体网盘名（百度/夸克/UC/迅雷/天翼/光鸭/123/阿里；通用条目填所属板块）
    val domain: String,     // 问题域（扫码登录/账密登录UA/…），与 platform 正交：一个标"哪个盘"，一个标"哪类问题"
    val title: String,
    val symptom: String,
    val cause: String,
    val steps: List<SopStep>,
    val checks: List<String>,
    val evidence: String,
    val fixedIn: String,
) {
    val applyCmd get() = "python3 scripts/apply_sop.py apply $id"
    val verifyCmd get() = "python3 scripts/apply_sop.py verify $id"
    val checkCount get() = checks.size
}

private val T_PRIMARY = Color(0xFF6D5BD0)
private val T_PRIMARY_LIGHT = Color(0xFF9B8AE8)
private val T_BG_TOP = Color(0xFFEAF6EE)
private val T_BG_BOTTOM = Color(0xFFE4F0F7)
private val T_GRAY = Color(0xFF777790)
private val T_CODE_BG = Color(0xFF1E1E2E)
private val T_CODE_FG = Color(0xFFD7D7E8)
private val T_OK = Color(0xFF2E7D32)
private val T_WARN = Color(0xFFB8860B)

private val BAIDU_SOPS = listOf(
    SopEntry(
        "BD-01", "百度", "扫码登录", "百度扫码用官方 imgurl，不自拼二维码",
        "自拼 wappass 二维码，百度 App 扫不动或提示无法识别，登录走不通。",
        "百度不认自拼的 wappass 链接码。反编译公开实现 classes.dex 取证：其 getqrcode 返回官方 imgurl 图片 + sign，直接展示该图片给 App 扫。",
        listOf(
            SopStep("getqrcode 请求带 lp=pc&qrloginfrom=pc，从返回取 sign + imgurl",
                "https://passport.baidu.com/v2/api/getqrcode?lp=pc&qrloginfrom=pc"),
            SopStep("imgurl 是官方二维码图片，补 https: 前缀后直接展示（不自拼 wappass）",
                "imgurl = _j.get('imgurl') or ''\nif imgurl.startswith('//'): imgurl = 'https:' + imgurl",
                "返回 QR|imgurl|sign|baiduid，Kotlin 用网络图片加载"),
            SopStep("轮询走 channel/unicast，换登录态走 qrbdusslogin?v=&bduss="),
        ),
        listOf("getqrcode?lp=pc&qrloginfrom=pc", "imgurl = _j.get('imgurl')", "channel/unicast", "qrbdusslogin"),
        "pan_shim.py:_cas_baidu_begin · 公开实现 classes.dex 取证 · APK 知源-百度扫码按公开实现重建-debug",
        "P0.20",
    ),
    SopEntry(
        "BD-02", "百度", "登录态校验", "'成功绑定'但进不去：errno=-6 实为未登录",
        "扫码或贴 CK 后提示成功绑定，进网盘却没有目录。",
        "百度 errno=-6 = 登录态无效/未登录。旧逻辑只把 cookie 写文件就报成功，不探活，坏凭证也落库。",
        listOf(
            SopStep("errno=-6 含义是未登录，不是空目录——保存成功≠登录有效"),
            SopStep("新增 cmd_verify_login()：读本地 ck，请求一次根目录，只判服务端是否接受",
                "r = _baidu_my_list('/', ck) if plat == 'baidu' else cmd_pan_list('/', plat)\nreturn ('ERR|'+r[4:]) if r.startswith('ERR|') else 'ok|...'"),
            SopStep("CloudLoginSheet.doSave() 保存前先 verify，ERR 不落库、不报成功",
                expect = "errno 表补 -6=登录态无效/未登录"),
        ),
        listOf("def cmd_verify_login", "_baidu_my_list('/', ck)", "登录态有效"),
        "pan_shim.py:cmd_verify_login · test_dl_engine.py 探活失败用例 · README P0 登录校验段",
        "P0 登录校验",
    ),
    SopEntry(
        "BD-03", "百度", "凭证完整性", "扫码拿到 BDUSS 还不够，必须透传 BAIDUID",
        "扫码拿到了 BDUSS，仍然拉不到目录；贴 CK 却可以。",
        "扫码链路只保存 BDUSS，漏掉了 BAIDUID 和响应里的可用 Set-Cookie，百度接口要求两者配合。",
        listOf(
            SopStep("_cas_baidu_begin() 从 getqrcode 的 Set-Cookie/body 提取 BAIDUID，随 token 透传",
                "if s.startswith('BAIDUID='): baiduid = s"),
            SopStep("_cas_baidu_exchange() 换取登录态后，把 BAIDUID 并入落库 ck",
                "if baiduid and '=' in baiduid:\n    _bk, _bv = baiduid.strip().split('=', 1)\n    kv.setdefault(_bk.strip(), _bv.strip())"),
            SopStep("落库前 _baidu_my_list() 探活，失败直接报 ERR 不落库"),
        ),
        listOf("BAIDUID", "kv.setdefault(_bk.strip(), _bv.strip())", "h['Cookie'] = baiduid"),
        "pan_shim.py:_cas_baidu_exchange · APK 知源-百度扫码BAIDUID补全-debug",
        "P0 凭证完整性",
    ),
    SopEntry(
        "BD-04", "百度", "目录加载", "四平台统一下载能力表 DL_SPECS",
        "贴 CK 能拉目录、扫码不能；取链参数散落多处，新平台接入要改主流程。",
        "凭证不完整导致链路分叉，且 ua/referer/unescape_amp/max_seg 此前散落在各 if 分支。",
        listOf(
            SopStep("把散落的 ua/referer/unescape_amp/max_seg 收进 DL_SPECS 一张表",
                "DL_SPECS = {\n  'quark':  {'resolve': _quark_my_dlink, 'alt_ua': QUARK_PC_UA},\n  'baidu':  {'resolve': _baidu_my_dlink, 'referer': BAIDU_REF, 'ua': BAIDU_UA,...},\n  'xunlei': {...},\n}"),
            SopStep("新平台只在表里加一行，自动获得正确取链参数"),
            SopStep("cmd_pan_fetch() 统一从 _dl_spec() 读表，不再写 if plat=='xxx'",
                expect = "四平台目录树递归遍历一致"),
        ),
        listOf("DL_SPECS = {", "def _dl_spec", "def cmd_pan_fetch"),
        "pan_shim.py:DL_SPECS/_dl_spec/cmd_pan_fetch · README P0.12",
        "P0.12",
    ),
    SopEntry(
        "BD-05", "百度", "用户信息", "个人中心昵称未知：漏接 uinfo",
        "个人中心昵称显示'未知'。",
        "账号信息只接了 quota，漏掉 xpan/nas?method=uinfo 这个真正返回昵称/会员的接口。",
        listOf(
            SopStep("百度账号信息接口改用 xpan/nas?method=uinfo（公开实现同款）",
                "'baidu': 'https://pan.baidu.com/rest/2.0/xpan/nas?method=uinfo'"),
            SopStep("cmd_account_info() 百度分支用 uinfo 的 baidu_name/netdisk_name 取昵称",
                "user = _pick(j_member, 'baidu_name', 'netdisk_name', 'nickname', 'uk') or user"),
            SopStep("quota 单独取 used/total，membership 单独取到期——三接口独立降级"),
        ),
        listOf("_MEMBER_API = {", "xpan/nas?method=uinfo", "baidu_name"),
        "pan_shim.py:_MEMBER_API/cmd_account_info · control/AccountInfo.kt · APK 知源-百度个人中心信息修复-debug",
        "P0.21",
    ),
    SopEntry(
        "BD-06", "百度", "会员等级", "会员态不显示：vip_type 映射",
        "个人中心会员等级空白或显示错误。",
        "uinfo 返回 vip_type：0 普通用户 / 1 VIP 会员 / 2 超级会员，此前未做映射。",
        listOf(
            SopStep("uinfo 返回 vip_type：0 普通 / 1 VIP / 2 超会"),
            SopStep("cmd_account_info() 百度分支把 vip_type 映射成中文会员等级",
                "_vip_map = {'0': '普通用户', '1': 'VIP会员', '2': '超级会员'}\nvip = _vip_map.get(str(vt), 'VIP会员(%s)' % vt)"),
            SopStep("未知值保留 VIP会员(<原值>)，不吞数据"),
        ),
        listOf("_vip_map", "'2': '超级会员'", "vip_type"),
        "pan_shim.py:cmd_account_info(vip_type) · control/AccountInfo.kt · README P0.20",
        "P0.20",
    ),
    SopEntry(
        "BD-07", "百度", "会员到期", "到期空白：补 membership 接口（纠 P0.21 误判）",
        "会员到期时间一直空白；此前判定'百度无到期字段'。",
        "P0.21 是误判。membership/user?method=query 返回 reminder.svip.leftseconds（剩余秒）+ currenttime（当前秒），可换算到期。",
        listOf(
            SopStep("到期字段不在 uinfo/quota，在 membership/user?method=query",
                "_BAIDU_VIP_API = 'https://pan.baidu.com/rest/2.0/membership/user?method=query&...'"),
            SopStep("读 reminder.svip.leftseconds + currenttime，按当前秒推算到期日",
                "left = svip.get('leftseconds')\ncur = j_vip.get('currenttime')\nexpire = _fmt_expire(cur + left)"),
            SopStep("纠正 README P0.21「百度无到期字段」的误判",
                expect = "真机 2026-11-26 leftseconds+currenttime → 到期 2027-06-29"),
        ),
        listOf("membership/user?method=query", "leftseconds", "currenttime"),
        "pan_shim.py:_BAIDU_VIP_API/cmd_account_info · README P0.22 纠偏 · APK 知源-百度到期补全-debug",
        "P0.22",
    ),
    SopEntry(
        "BD-08", "百度", "容量", "容量未知根因：Windows UA → Android UA",
        "用户/会员/到期都有，唯'已用/总量'显示未知。",
        "控制变量实测：仅 BDUSS 时 Windows UA → quota errno=-6；Android UA → errno=0 有空间。根因是 UA，非缺 STOKEN。",
        listOf(
            SopStep("固定仅 BDUSS，只切换 UA 做对照，锁定 UA 为变量",
                expect = "Windows UA → errno=-6；Android UA → errno=0, total=10995116277760"),
            SopStep("新增 BAIDU_ACCOUNT_UA（Android 13，标准 Android UA）",
                "BAIDU_ACCOUNT_UA = ('Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 '\n                    '(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36')"),
            SopStep("_fetch_account_json() 百度分支改用它；列目录/取链路径不变",
                "hdr = _xhr(ck, ref, ua=BAIDU_ACCOUNT_UA) if ref == BAIDU_REF else {...}"),
            SopStep("回归哨兵：quota 请求 UA 必须含 Android，防改回 Windows",
                expect = "仅 BDUSS 也能取到 1.42TB / 10.00TB"),
        ),
        listOf("BAIDU_ACCOUNT_UA = (", "ua=BAIDU_ACCOUNT_UA", "Linux; Android 13"),
        "pan_shim.py:BAIDU_ACCOUNT_UA/_fetch_account_json · README P0.23 · APK 知源-百度空间UA修复-debug",
        "P0.23",
    ),
    SopEntry(
        "BD-09", "百度", "失败自愈", "下载失败自愈：清片/重取链/鉴权指路",
        "下载或取链失败后用户在 App 里找不到自救入口，每次都来找作者。",
        "此前误判'重试复用旧直链'，实测纠正：真正根因是一试即死、陈旧分片污染、错误不指路。",
        listOf(
            SopStep("失败分类：_is_auth_err() 认 AUTH| 标记 + 403/412/登录态关键字",
                "if 'AUTH|' in r: return True\nreturn any(k in r for k in ('403','412','鉴权','登录态','Cookie'))"),
            SopStep("cmd_pan_fetch() 统一入口：鉴权失败清陈旧分片 → 重取链 → 再失败给指路文案"),
            SopStep("失败卡提供「重新取链/重新登录」自助按钮，不再每次找作者",
                expect = "test_dl_engine.py 35/35 · 四平台统一入口"),
        ),
        listOf("def _is_auth_err", "'AUTH|' in r", "def cmd_pan_fetch", "DL_SPECS"),
        "pan_shim.py:DL_SPECS/_is_auth_err/cmd_pan_fetch · MainActivity.kt 失败卡按钮 · README P0.11",
        "P0.11",
    ),
    SopEntry(
        "BD-10", "百度", "观看态", "App 内起播走 cmd_pan_link + Media3，直链带同一份鉴权头",
        "点视频播放失败，或能下载却不能在线看，播放页与下载页鉴权头不一致。",
        "观看态与下载态是两条路：下载走 cmd_pan_fetch 落地，观看走 cmd_pan_link 返回 LINK|base64(url/ua/ref/cookie)，Kotlin 用 Media3 DefaultHttpDataSource 带同一份 header 边下边播；拿下载直链硬塞播放器会丢鉴权头。",
        listOf(
            SopStep("cmd_pan_link(file_id, platform) 返回 LINK|base64(json)，json 含 url/ua/ref/cookie", expect = ""),
            SopStep("Kotlin 端用 Media3 DefaultHttpDataSource 带同一份 header 边下边播，不落盘", expect = ""),
            SopStep("url/ua/ref/cookie 空白只转 %20，不丢字段；播放器切集同目录循环在 PlayerScreen 顶部栏", expect = ""),
        ),
        listOf("def cmd_pan_link(file_id, platform", "Media3 DefaultHttpDataSource", "LINK|base64"),
        "pan_shim.py:2323-2325(cmd_pan_link) · PlayerScreen.kt:134/304 · test_dl_engine.py:160-180",
        "观看态",
    ),
)

private val QUARK_SOPS = listOf(
    SopEntry(
        "QK-01", "夸克", "扫码登录", "登录落到下载页：官方 App 扫码 CAS",
        "WebView 裸登 pan.quark.cn，扫码后落地文件页而非授权，拿不到登录态。",
        "登录 URL 是网页根路径、裸 WebViewClient 无授权完成信号；竞品走 CAS 四步（getTokenForQrcodeLogin→扫码→getServiceTicketByQrcodeToken→account/info?st= Set-Cookie __pus）。",
        listOf(
            SopStep("① getTokenForQrcodeLogin?client_id=532 拿 token（实测 200/status=2000000）",
                "https://uop.quark.cn/cas/ajax/getTokenForQrcodeLogin?client_id=532&v=1.2"),
            SopStep("② 拼 su.quark.cn/4_eMHBJ 短链二维码，夸克 App 扫"),
            SopStep("③ getServiceTicketByQrcodeToken 轮询，未扫码返 50004001 Query result is empty",
                "https://uop.quark.cn/cas/ajax/getServiceTicketByQrcodeToken?client_id=532&v=1.2&token={t}"),
            SopStep("④ account/info?st= 换登录态，Set-Cookie 下发 __pus；只认 __pus 不认 ctoken（csrf）"),
        ),
        listOf("getTokenForQrcodeLogin?client_id=532", "getServiceTicketByQrcodeToken?client_id=532",
               "su.quark.cn/4_eMHBJ", "account/info?st={t}"),
        "pan_shim.py:_CAS_TOKEN_API/_CAS_QR_BASE/cmd_cas_exchange · test_dl_engine.py CAS 用例 · 会话 L34140",
        "P0 四平台扫码",
    ),
    SopEntry(
        "QK-02", "夸克", "账号信息", "会员/到期/空间未知：必须再调 member",
        "个人中心只有昵称，会员等级、到期、空间全空。",
        "cmd_account_info 只调 account/info，仅拿到 data.nickname（实测'彧韫'）；会员/到期/空间在独立 clouddrive/member 接口。",
        listOf(
            SopStep("再调 drive-pc.quark.cn/1/clouddrive/member（UC 为 pc-api.uc.cn/1/clouddrive/member）",
                "https://drive-pc.quark.cn/1/clouddrive/member?pr=ucpro&fr=pc&fetch_subscribe=true&fetch_identity=true"),
            SopStep("member.data 字段：member_type、use_capacity、total_capacity、super_vip_exp_at(ms)、vip_exp_at(ms)"),
            SopStep("双接口合并：昵称取 account/info，会员/到期/空间取 member，缺一降级标未知"),
            SopStep("到期取 vip_exp_at 不误用历史 super_vip_exp_at；NORMAL→普通用户",
                expect = "昵称+会员+到期+空间四项齐全"),
        ),
        listOf("drive-pc.quark.cn/1/clouddrive/member", "pc-api.uc.cn/1/clouddrive/member",
               "total_capacity", "super_vip_exp_at", "vip_exp_at"),
        "pan_shim.py:_ACCOUNT_API/_MEMBER_API/cmd_account_info · test_dl_engine.py 双接口用例 · 会话 L34034",
        "P0 账号双接口",
    ),
    SopEntry(
        "QK-03", "夸克", "取链下载", "取链报 23018：换夸克 PC 客户端 UA",
        "下载取链返回 code=23018 download file size limit，900MB 文件也报，与大小无关。",
        "/1/clouddrive/file/download 强校验「夸克 PC 客户端」UA；普通浏览器 UA（含 Chrome 120/131）一律拒绝。",
        listOf(
            SopStep("定义 QUARK_PC_UA = quark-cloud-drive/2.5.20 Chrome/100.0.4896.160 Electron/18.3.5.4 Channel/395ed7d3",
                "QUARK_PC_UA = ('Mozilla/5.0 ... quark-cloud-drive/2.5.20 ...')"),
            SopStep("运行时覆盖 _pan.PAN_UA = QUARK_PC_UA，不改 pan.py 真身"),
            SopStep("来源：公开实现 DEFAULT_USER_AGENT"),
            SopStep("回归哨兵：test_dl_engine.py 断言含 quark-cloud-drive 且不含 Chrome/120",
                expect = "大文件取链通过，无 23018"),
        ),
        listOf("QUARK_PC_UA = (", "quark-cloud-drive/2.5.20", "code=23018", "_pan.PAN_UA = QUARK_PC_UA"),
        "pan_shim.py:QUARK_PC_UA · test_dl_engine.py UA 哨兵 · 取链 UA 来源注释",
        "P0 取链 UA",
    ),
    SopEntry(
        "QK-04", "夸克", "账密登录UA", "账密 tab WebView 浏览器 UA → 取链 23018",
        "账密 tab 登录后取链仍报 23018——扫码链已修，账密链没同步。",
        "CloudLoginSheet.kt 账密 tab 的 WebView.settings.userAgentString 硬编码 Chrome/120 浏览器串，与 QK-03 的 PC 客户端 UA 不一致。",
        listOf(
            SopStep("WebView UA 按平台分派：quark/uc 用 quark-cloud-drive/2.5.20 PC 客户端串",
                "settings.userAgentString = if (plat == \"quark\" || plat == \"uc\") QUARK_PC_UA else BROWSER_UA"),
            SopStep("其余平台保留原 Chrome UA"),
            SopStep("验证：verify QK-04 断言三处在位", expect = "账密登录态取链不再触发 23018"),
        ),
        listOf("settings.userAgentString = if (plat == \"quark\" || plat == \"uc\")",
               "quark-cloud-drive/2.5.20", "code=23018"),
        "CloudLoginSheet.kt:settings.userAgentString · 本轮对照公开实现发现未修项 · apply_sop.py QK-04",
        "P0.26 本轮修复",
    ),
)

private val UC_SOPS = listOf(
    SopEntry(
        "UC-01", "UC", "扫码登录", "UC 同构 CAS：client_id=529 + su.uc.cn 短链",
        "UC 扫码同样落到下载页，需与夸克同款官方 App 授权。",
        "UC 与夸克同构 CAS，cmd_cas_begin/poll/exchange 按 platform 分派，不另写一套；仅 client_id 与域名不同。",
        listOf(
            SopStep("token 端点 api.open.uc.cn/cas/ajax/getTokenForQrcodeLogin?client_id=529"),
            SopStep("二维码短链 su.uc.cn/9_iCI3h（dex 还见 4_fzMj2/1_n0ZCv）"),
            SopStep("ticket 端点 getServiceTicketByQrcodeToken?client_id=529"),
            SopStep("换登录态走 drive.uc.cn/account/info?st=，Set-Cookie 下发 __pus"),
        ),
        listOf("client_id=529", "su.uc.cn/9_iCI3h", "getServiceTicketByQrcodeToken?client_id=529",
               "drive.uc.cn/account/info?st={t}"),
        "pan_shim.py:_CAS_TOKEN_API/_CAS_QR_BASE（uc 分支）· 会话 L34052",
        "P0 四平台扫码",
    ),
    SopEntry(
        "UC-02", "UC", "账号信息", "UC 空间/到期：member.data 字段与毫秒单位",
        "UC 空间、到期显示未知。",
        "UC member 接口 pc-api.uc.cn/1/clouddrive/member 未接；其时间戳字段是毫秒，需 /1000 再格式化。",
        listOf(
            SopStep("member 接口 pc-api.uc.cn/1/clouddrive/member（pr=UCBrowser）"),
            SopStep("真实响应：member_type=NORMAL、use_capacity=195319039101(≈181.9GB)、total_capacity=3309272301568(≈3.01TB)",
                "super_vip_exp_at=1738512000000(ms)\nvip_exp_at=1775836800000(ms)"),
            SopStep("时间戳是毫秒，/1000 再格式化；到期取 vip_exp_at 不误用 super_vip_exp_at",
                expect = "空间 3.01TB、会员到期正确显示"),
        ),
        listOf("pc-api.uc.cn/1/clouddrive/member", "use_capacity", "total_capacity", "vip_exp_at"),
        "pan_shim.py:_MEMBER_API（uc 分支）· 真机 cookie 实测 · 会话 L34052/L34393",
        "P0 账号双接口",
    ),
    SopEntry(
        "UC-03", "UC", "下载 403", "UC 大文件 CDN 403：UA/取链 query 未对齐既定的硬编码常量",
        "UC 网盘里 35MB apk 下载被 CDN 403/412，满屏 206 分片失败；重绑 Cookie、清片、换 UA 都无效。",
        "v0.5.1 虽照参考实现搬了四机制行为，但漏对齐两个硬编码常量：UA 串（第三方 公开实现 的 Electron/18.3.5.4 Channel/395ed7d3）与取链 query（空 uc_param_str、无 sys/ve）。标准的 QUARK_PC_UA=Electron/18.3.5.12-a038f7b798 Channel/pckk_other_ch、query=pr=ucpro&fr=pc&sys=win32&ve=3.23.2。CDN 以 UA+query 做客户端指纹校验，不匹配即 403。自造 OAuth 开放平台端点（/open/v1/file/multi_get_download_url）返回 HTTP 404，参考实现全仓无此域名，已废弃。",
        listOf(
            SopStep("UA 对齐标准 QuarkConstants.kt:28-30：pan_shim.QUARK_PC_UA 换 Electron/18.3.5.12-a038f7b798 ... Channel/pckk_other_ch，取链与下载共用 PAN_UA 一处生效"),
            SopStep("取链 query 对齐 QuarkConstants.kt:63：两处入口（_quark_my_dlink、cmd_pan_link）补 sys=win32&ve=3.23.2、去空 uc_param_str，UC 的 pr=UCBrowser 由 replace 保留"),
            SopStep("砍 OAuth 优先：OAUTH_FIRST=False，默认只走网页 Cookie 路（/1/clouddrive/file/download），OAuth 代码保留可开做对照"),
            SopStep("真机验收：v0.5.2 点 35.3MB apk 下载 100%、满屏 HTTP 206 分片生效；B 项 skipProbe 未启用（app 取链未带出 size、probe 是 total 唯一通道且含 412/416 兜底）",
                expect = "35MB apk 下载 100%、206 分片生效、不再 403"),
        ),
        listOf("Electron/18.3.5.12-a038f7b798", "Channel/pckk_other_ch", "sys=win32&ve=3.23.2", "OAUTH_FIRST=False", "HTTP 206"),
        "pan_shim.py:51-52 QUARK_PC_UA / :591 与 :3091 取链 query · QuarkConstants.kt:28-30/63（子代理深读）· 知源-v0.5.2-按参考实现参数对齐版-debug.apk md5 29e3b5cf664a9073c89050fd44481300 · 真机 2026-11-30 20:08 反馈",
        "v0.5.2 · 真机确认 2026-11-30",
    ),
)

private val XUNLEI_SOPS = listOf(
    SopEntry(
        "XL-01", "迅雷", "扫码登录", "迅雷 OAuth Device Code Flow（非 CAS）",
        "套夸克 CAS 流程扫迅雷码无效。",
        "迅雷是 OAuth 2.0 Device Code Flow（RFC8628），非 CAS；P0.97 回退 P0.96——ZUB client 的扫码页 nginx 404 无授权 UI，device flow 只能用 XW-G4v1H72tgfJym（i.xunlei.com 200）。captcha 仍 ZUB；client_id not match 真解=网页登录 x_token 与 captcha 同源，扫码仅兜底。",
        listOf(
            SopStep("① POST xluser-ssl.xunlei.com/v1/auth/device/code，client_id=XW-G4v1H72tgfJym&scope=user pan sync offline（唯一有扫码页）",
                "data={'client_id': _XL_CLIENT_ID, 'scope': _XL_SCOPE}"),
            SopStep("② 展示 verification_uri_complete 二维码（迅雷 App 扫）"),
            SopStep("③ POST /v1/auth/token，grant_type=urn:ietf:params:oauth:grant-type:device_code 轮询拿 access_token",
                "假 code 返回 bad device code version（非 invalid_client）→ 无需 client_secret"),
            SopStep("④ 落库 x_token=access_token（非 __pus）"),
        ),
        listOf("_XL_CLIENT_ID", "XW-G4v1H72tgfJym", "xluser-ssl.xunlei.com/v1/auth/device/code",
               "grant_type", "access_token"),
        "pan_shim.py:_cas_xunlei_begin/poll/exchange · test_dl_engine.py 迅雷用例 · 会话 L34369/L34403",
        "P0 四平台扫码",
    ),
    SopEntry(
        "XL-02", "迅雷", "轮询差异", "迅雷 expires_in=120/interval=2 单独适配",
        "迅雷二维码提前过期，轮询却按 180s 空转。",
        "device/code 实测 expires_in=120s、interval=2，比夸克/UC 的 180s 短。",
        listOf(
            SopStep("_cas_xunlei_poll：authorization_pending/slow_down→WAIT；expired_token→过期请刷新；access_denied→已拒绝"),
            SopStep("begin 取 verification_uri_complete（非 verification_url），缺 device_code 明确 ERR"),
            SopStep("Kotlin 轮询间隔保持 2s（与 interval=2 一致）"),
        ),
        listOf("return 'WAIT|等待迅雷 App 扫码确认'", "authorization_pending", "expired_token",
               "access_denied", "verification_uri_complete"),
        "pan_shim.py:_cas_xunlei_poll · 会话 L34407/L34410",
        "P0 四平台扫码",
    ),
    SopEntry(
        "XL-03", "迅雷", "凭证来源", "列目录需 x_token（localStorage JWT），贴 Cookie 不够",
        "贴了 Cookie 仍拉不到迅雷目录。",
        "迅雷 drive/v1 列目录/取链走 x_token（网页 localStorage JWT），不在 cookie 里。",
        listOf(
            SopStep("_xunlei_token 三种来源：XUNLEI_TOKEN 环境变量、cookie 中 x_token/token/access_token"),
            SopStep("都没有返回空串，调用方明确 ERR「迅雷需要 x_token」不臆造"),
            SopStep("扫码成功后 _cas_xunlei_exchange 落库 x_token，之后自动带上"),
        ),
        listOf("def _xunlei_token", "XUNLEI_TOKEN", "'x_token', 'token', 'access_token'",
               "localStorage JWT", "迅雷需要 x_token"),
        "pan_shim.py:_xunlei_token/_xunlei_my_list · test_dl_engine.py 鉴权识别用例",
        "P0 凭证完整性",
    ),
    SopEntry(
        "XL-04", "迅雷", "轮询上限", "迅雷二维码 120s 过期，轮询上限不能沿用 180s",
        "扫码超过 2 分钟后二维码已过期，App 仍显示「等待扫码」空转到 3 分钟。",
        "CloudLoginSheet 轮询上限硬编码 90×2s=180s，但迅雷 device/code expires_in=120s；沿用会过期后空转 60s。",
        listOf(
            SopStep("按平台设上限：val pollMax = if (plat == \"xunlei\") 60 else 90",
                "while (tries < pollMax) { delay(2000) }"),
            SopStep("超时文案随 pollMax 动态算分钟（迅雷 2 分钟 / 其余 3 分钟）"),
            SopStep("verify XL-04 断言三处在位", expect = "迅雷 120s 到期即停，不再空转"),
        ),
        listOf("val pollMax = if (plat == \"xunlei\") 60 else 90", "while (tries < pollMax)",
               "pollMax * 2 / 60"),
        "CloudLoginSheet.kt:pollMax · 本轮对照公开实现发现未修项 · apply_sop.py XL-04",
        "P0.26 本轮修复",
    ),
    SopEntry(
        "XL-06", "迅雷", "captcha令牌", "captcha/init 动态申请 + 双 client_id 死结 + JWT 过期预检引导重绑",
        "迅雷列目录层层卡：captcha_token is empty → client_id not match → oidc token is expired，每层错误不同。",
        "X-Captcha-Token 写死空串从未真正申请；captcha/init 用 AList 账号密码体系 client_id（Xp6），登录 token 却是 device flow 的 XW——各客户端 token 机制独立，混用必 not match（官方源码+dex 双铁证）。",
        listOf(
            SopStep("captcha/init 动态申请：action=GET:/drive/v1/files、meta{client_version,package_name,user_id,timestamp,captcha_sign}，sign=逐盐 md5 前缀「1.」；失败四态（需人工验证/HTTP错/非JSON/空token）带原文不猜（P0.77 L834）", expect = ""),
            SopStep("client_id 必须与登录 token 同源：XW 配套 captcha 指纹公开渠道不存在、ZUB 指纹无 device 扫码页（404）——不盲改 client_id，缺原文发取证版（P0.78/79/94/96/97）", expect = ""),
            SopStep("device flow 无 refresh_token 不能自愈：JWT exp 本地预检快速失败不浪费 captcha 申请，401 过期原文→AUTH 明确提示「点重绑重新扫码」（P0.95 L1038）", expect = ""),
        ),
        listOf("captcha/init", "captcha_sign", "client_id not match", "_xunlei_jwt_exp", "重新扫码"),
        "archive/pre-0.1/PROGRESS-old.md L834/843/851/1017/1038（P0.77/78/79/94/95）· pan_shim.py _xunlei_list_ctoken/_xunlei_jwt_exp",
        "P0.77~79/94/95",
    ),
)

private val ACCOUNT_SOPS = listOf(
    SopEntry(
        "AC-01", "账号", "账号体系", "凭证只存本机私有目录、权限 600、绝不上报",
        "担心 cookie 明文落盘或随上报出网导致账号泄露。",
        "cookie 若写全局可读写文件或上报带出即泄密；凭证通道必须只存 app 私有目录、权限 600、上报只含哈希。",
        listOf(
            SopStep("cred_store.save() 把 cookie 写到 app 私有目录，chmod 600（stat.S_IRUSR|S_IWUSR）", expect = ""),
            SopStep("has()/list_all() 只读本机文件，凭证出网只经 pan.py 真身的请求头", expect = ""),
            SopStep("上报 MonitorReporter 只含 url 哈希+三态+匿名设备号，绝不带 cookie", expect = ""),
        ),
        listOf("def save(plat, cookie):", "os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)", "def has(plat):"),
        "cred_store.py:29/38（save/chmod 600）· README 纪律段 · MonitorReporter 只报 url 哈希+三态",
        "P0.2",
    ),
    SopEntry(
        "AC-02", "账号", "账号体系", "设备号用真实 ANDROID_ID，不用假号",
        "授权码贴进 App 全部提示 DEVICE_MISMATCH，怎么验都失败。",
        "旧版用写死假号 demo-device-001，而授权码按真 ANDROID_ID 验签，两者必然不符。",
        listOf(
            SopStep("旧版 demo-device-001 是写死假号——授权码按 ANDROID_ID 验签，假号必然 DEVICE_MISMATCH", expect = ""),
            SopStep("改为 Settings.Secure.getString(contentResolver, ANDROID_ID)，拿不到降级 'unknown'", expect = ""),
            SopStep("换机后 ANDROID_ID 变化→旧码失效，需重签（设计如此，见 AU-02）", expect = ""),
        ),
        listOf("Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID)"),
        "MainActivity.kt:139（Settings.Secure ANDROID_ID）· LicenseManager.kt:58 · 会话 L18619",
        "P0.1",
    ),
    SopEntry(
        "AC-03", "账号", "账号体系", "三态登录融合：扫码/账密/Cookie 一个面板切换",
        "登录方式分散，扫码失败没有账密/Cookie 兜底，迅雷 x_token 取不到。",
        "旧版扫码/账密/Cookie 各走各的，无统一面板；迅雷 x_token 在 localStorage 需异步取。三态统一写 CredentialStore。",
        listOf(
            SopStep("网盘卡登录按钮弹一个面板，三个 tab：扫码 / 账密 / Cookie 粘贴", expect = ""),
            SopStep("账密 tab 内嵌 WebView 官方登录页，点「提取登录态」从 CookieManager 读 cookie", expect = ""),
            SopStep("迅雷额外从 localStorage 异步取 x_token；三者统一写 CredentialStore.save", expect = ""),
        ),
        listOf("fun CloudLoginSheet(", "localStorage", "Cookie 为粘贴兜底"),
        "CloudLoginSheet.kt:64/72/184（三 tab + extractCookie）· 会话 L32934/L33010/L33115（泛型编译坑）",
        "三态融合",
    ),
    SopEntry(
        "AC-04", "账号", "账号体系", "作者口令豁免同设备注册绑定",
        "作者本机已有测试号，再注册自己账号被『该设备已绑定其他账号，不可再注册』拦住。",
        "devices/{设备hash} 已绑别的账号就返回 409；作者身份在账号体系无单独角色（新号都 GUEST），唯一能证明作者的是签发口令 SIGN_ADMIN_TOKEN。",
        listOf(
            SopStep("register 加 admin_bypass=False 参数，设备检查改 if not admin_bypass and bound...（account_store.py:207/222）", expect = ""),
            SopStep("index.py register 分支局部比对 token==SIGN_ADMIN_TOKEN 得 bypass（:111），口令错误不豁免也不报错、普通用户不填限制不变", expect = ""),
            SopStep("账号密码邀请链/每码50上限照旧，仅放行设备锁；口令泄露最多多注册几个号，login 只验账号+hash 不受影响", expect = ""),
        ),
        listOf("admin_bypass=False", "not admin_bypass and bound", "bypass = bool(ADMIN_TOKEN)"),
        "account_store.py:207/222 · index.py:109-113 · 交付/签发口令.txt:2 · APK 知源-v0.2.2-作者豁免版-debug.apk（真机三点通过）",
        "v0.2.2",
    ),
    SopEntry(
        "AC-05", "账号", "账号体系", "零成本账号系统：PBKDF2+SCF+GitHub 账本注册登录",
        "用户没有账号，换机后资料/角色全丢；作者无法掌握用户量与邀请关系。",
        "CloudBase PG 已 Isolated 不可用；改用 SCF+GitHub 私有仓 contents API 做零成本账本，密码只在客户端算 PBKDF2 hash 过网、服务端不存明文，换机凭账号密码重登拉回资料。",
        listOf(
            SopStep("注册：客户端本地 PBKDF2-HmacSHA256(salt,100000) 算 hash 过网，云端 register 只存 hash（account_store.py:207）", expect = ""),
            SopStep("登录/换机：login 只验账号+hash；本地无 salt 时先 salt() 取回再算 hash，换机重登资料不丢（AccountClient.kt:84/115）", expect = ""),
            SopStep("账本走 SCF+GitHub 私有仓 accounts/invite-codes/devices，不碰隔离 PG；新账号自动获 I-{账号} 邀请码，同设备防刷（index.py:109-120）", expect = ""),
        ),
        listOf("fun register(account: String, pwdHash: String, salt: String, invite: String, device: String,",
               "fun salt(account: String): Result = try {",
               "def register(self, account, pwd_hash_hex, salt_hex, invite, device, max_check=True, admin_bypass=False):"),
        "account_store.py:207 · index.py:109-120 · AccountClient.kt:72/84/115 · MainActivity.kt:4069 AccountCard/4193 AccountDialog · APK 知源-v0.2.0-账号系统版-debug.apk（真机通过）",
        "v0.2.0",
    ),
    SopEntry(
        "AC-06", "账号", "账号体系", "用户自助邀请+邀请数据看板+公告种子码发布",
        "只有作者能发种子码，用户无法自己拉人，也看不到自己邀请了谁。",
        "邀请码 owner 字段已存在、注册时 inviter 存 owner 账号，但用户侧无生成/查看入口；跨设备同步必须以云端 state/published.json 为源，本地 state 无法跨端。",
        listOf(
            SopStep("用户凭本地 hash 自证调 invite-seed 生成好友码（owner=本人、每码50、不进公告），my-invites 扫 invite-codes+accounts 聚合邀请数据（AccountClient.kt:147/158、account_store.py:157/170）", expect = ""),
            SopStep("权益页 AccountCard 加「我的邀请」入口 → InviteCenterDialog 列我的码/已邀人数/剩余名额（MainActivity.kt:4107/4130）", expect = ""),
            SopStep("作者中台 seed 写 state/published.json（免 token 读取），公告温馨提示后加独立种子码发布卡跨端同步（index.py:125-132、MainActivity.kt:1086）", expect = ""),
        ),
        listOf("fun inviteSeed(account: String, pwdHash: String, max: Int = 50): Result = try {",
               "fun myInvites(account: String, pwdHash: String): Result = try {",
               "fun published(): Result = try {", "state/published.json"),
        "AccountClient.kt:132/147/158 · account_store.py:140-190 · index.py:125-132 · MainActivity.kt:1086/4107/4130 · APK 知源-v0.2.1-用户自助邀请版-debug.apk（真机通过）",
        "v0.2.1",
    ),
    SopEntry(
        "AC-07", "账号", "账号门禁", "两种锁+体验档：云端 device state 为真源，时间轴只用云端 serverNow",
        "新用户被误锁或无限白嫖；改本地系统时间就能跳过体验档；封禁用户重装 App 复活。",
        "计时/封禁真源放本地可改可删；改为云端 device state（账号锁 accountBanned + 设备锁 deviceBanned 分立），体验档计时用云端 trialStart+serverNow 同一时间轴，本地时间不再参与判定。",
        listOf(
            SopStep("云端 device state 为计时/封禁真源：账号锁+设备锁两种锁分立，作者中台封/解封走 account+hash 自证（AccountClient.kt:27/246）", expect = ""),
            SopStep("体验档 24h：remain = ds.trialStart + TRIAL_MS - ds.serverNow，改本地时间无效（AccessGate.kt:39）", expect = ""),
            SopStep("到期未注册锁设备、注册解锁青铜；体验档固定 24h、同设备仅领一次，重复签发被服务端拒绝（MainActivity.kt:6772）", expect = ""),
        ),
        listOf("deviceBanned", "@app/src/main/java/com/netdisk/app/control/AccountClient.kt::accountBanned", "trialStart + TRIAL_MS - ds.serverNow", "体验档固定 24h"),
        "AccessGate.kt:6-13/36/39 · AccountClient.kt:27/246 · MainActivity.kt:6772 · PROGRESS.md:25(v0.2.0)",
        "v0.2.0",
    ),
    SopEntry(
        "AC-08", "账号", "离线三态", "云端查询失败=无法判定：不误锁、不误放、不误报最新版",
        "断网时老用户被误锁、或更新检查误报「已是最新」漏掉新版本。",
        "三态（有/无/无法判定）被折叠成两态：网络失败与「确认没有」混为一谈。真/假/未知三种结果必须分开表达。",
        listOf(
            SopStep("门禁离线宽限：ds==null → TRIAL 宽限不误锁（联网后校准），但贴码仍强制联网（AccessGate.kt:29/33）", expect = ""),
            SopStep("UpdateClient 查询失败一律 Err(\"检查更新无法判定：…\")：HTTP 非 200/缺 data/版本无效/网络异常全归无法判定，绝不折叠成「已是最新」（UpdateClient.kt:89/99-107）", expect = ""),
            SopStep("新增云端接口照此三态：确认失败路径返回「无法判定」，B-02 三态不折叠", expect = ""),
        ),
        listOf("离线宽限体验档（联网后校准）", "检查更新无法判定", "绝不折叠成", "@app/src/main/java/com/netdisk/app/control/AccessGate.kt::if (ds == null) return Decision(Verdict.TRIAL"),
        "AccessGate.kt:11/29/33 · UpdateClient.kt:20/89/99-107 · PROGRESS.md:54",
        "v0.2.0",
    ),
)

private val MEMBER_SOPS = listOf(
    SopEntry(
        "MB-01", "会员", "权益门禁", "四级角色门禁集中到 RoleGate 单一真源",
        "加一种角色要在每个页面改一遍 role==Role.X，漏一处就权限错乱。",
        "权限判断散落在各 Screen；收敛到 RoleGate 单一真源后加角色只改一处。",
        listOf(
            SopStep("所有权限判定收敛到 RoleGate（canMove/canDelete/canSeeConsole/canDeleteAny/canChangeThreads…）", expect = ""),
            SopStep("青铜：浏览/下载/预览/复制/群聊；黄金：云盘写；钻石：删文件/中台只读；星耀：签发/删任意/编辑", expect = ""),
            SopStep("新增角色只改 RoleGate 一处 + Role 枚举，不在各 Screen 散写 role==Role.X", expect = ""),
        ),
        listOf("object RoleGate", "fun canDeleteAny(role: Role)", "fun canSeeConsole(role: Role)", "fun canChangeThreads(role: Role)"),
        "RoleGate.kt:14-37（canMove/canDelete/canSeeConsole/canDeleteAny/canChangeThreads）· 会话 L28411",
        "权益四级",
    ),
    SopEntry(
        "MB-02", "会员", "签到权益", "签到只抬 Tier 配额，永不写 Role",
        "想加签到权益档位，却不敢动 Role 枚举——一动就破坏一堆判断。",
        "扩 Role 枚举会破坏所有 role==Role.X；改为新增 Tier 映射层，签到只抬 dailyQuota 永不写 Role。",
        listOf(
            SopStep("直接扩 Role 枚举会破坏大量 role==Role.X 判断——改为新增 Tier 映射层", expect = ""),
            SopStep("CheckInEngine 半分制：正常+2/补签+1；连续7天临时解锁、30天转永久、断签归零", expect = ""),
            SopStep("铁律：签到/积分只改 Tier.dailyQuota，绝不写 Role；钻石付费、星耀仅作者码", expect = ""),
        ),
        listOf("enum class Tier(val label: String, val dailyQuota: Int) {", "BRONZE(\"青铜\", 5)", "GOLD(\"黄金\"", "DIAMOND(\"钻石\""),
        "Tier.kt:13-17（BRONZE5/GOLD10/DIAMOND20/STAR∞）· CheckInEngine.kt:14 · 会话 L27602/L27644",
        "签到权益v2",
    ),
    SopEntry(
        "MB-03", "会员", "云端账本", "账本从本地切 CloudBase 云 PG",
        "签到解锁状态换设备就丢，多端不一致。",
        "本地 JSONL 账本不跨端；引入 CloudLedger 读云 PG，baseTier/unlockedTier 用 Tier.valueOf 解析防脏数据。",
        listOf(
            SopStep("签到/积分/解锁状态需要多端一致，本地 JSONL 不够——引入 CloudLedger 读云 PG", expect = ""),
            SopStep("云端字段 baseTier/unlockedTier 用 Tier.valueOf 解析，缺省 BRONZE 防脏数据", expect = ""),
            SopStep("本地 LedgerStore 保留离线兜底，云读失败降级本地，不阻塞主流程", expect = ""),
        ),
        listOf("object CloudLedger {", "Tier.valueOf(d.optString(\"tier\", \"BRONZE\"))", "baseTier"),
        "CloudLedger.kt:18/73 · 会话 L28540（LedgerStore 切 CLOUD）",
        "云端账本",
    ),
    SopEntry(
        "MB-04", "会员", "签到归零", "签到归零三根因：读失败别当0、role变化别写回、按北京时间算天",
        "签到状态莫名归零：有时把读取失败显示成 0 天，有时切角色/重启后已签变未签，有时北京零点后又算成昨天已签。",
        "三处根因叠加：①读失败 runCatching 折叠成 State() 把「无法判定」当真 0；②LaunchedEffect(role) 无条件 saveCheckIn 把 0 态写回覆盖云端；③用 UTC 天算日界，与云函数 day() 的 UTC+8 差一天。",
        listOf(
            SopStep("loadCheckIn 读失败抛 CheckInLoadFailed，禁止当 0（三态：无法判定≠真0）", expect = ""),
            SopStep("CheckInCard state 可空、读失败保留空且不写回云端；role 变化只内存同步不 save", expect = ""),
            SopStep("localEpochDay()=(now+8h)/86400 与云函数 day() 同 UTC+8 口径，两处调用点统一", expect = ""),
        ),
        listOf("class CheckInLoadFailed", "throw CheckInLoadFailed", "fun loadCheckIn(): CheckInEngine.State", "localEpochDay"),
        "LedgerStore.kt:50/52/57 · MainActivity.kt:365/630/3411/3420 · CheckInEngine.kt:52 · PROGRESS.md:13(P0.62)",
        "P0.62",
    ),
    SopEntry(
        "MB-05", "签到", "本机化", "CHECKIN_MODE=LOCAL 独立开关 + 版本串 BuildConfig 联动真版本号",
        "签到页红字「instance status must be Running…current: Isolated」签到不可用；底部版本串永远显示老串。",
        "云端 PG 一直 Isolated，fail-closed 如实报错但功能不可用；版本串在 MainActivity 硬编码从未联动 version.properties（双真源漂移）。",
        listOf(
            SopStep("独立 CHECKIN_MODE=LOCAL 开关分流四方法（loadCheckIn/saveCheckIn/appendCheckinLog/loadCheckinLogs），不动全局 MODE 避免连带 dedup/posts/license", expect = ""),
            SopStep("LOCAL 走 SP：本机流水 JSON append 留最近 200 条，load 时 asReversed 最新在前；CheckInLoadFailed 语义保留（云端模式读失败仍抛不折叠）", expect = ""),
            SopStep("build.gradle.kts 注入 BuildConfig.APP_VERSION=versionName，硬编码串改读 BuildConfig——版本串从此单真源", expect = ""),
        ),
        listOf("CHECKIN_MODE", "K_CHECKIN", "APP_VERSION", "asReversed"),
        "archive/pre-0.1/PROGRESS-old.md L1149（P0.104）· LedgerStore.kt CHECKIN_MODE 分流 · build.gradle.kts BuildConfig 注入",
        "P0.104",
    ),
)

private val DOWNLOAD_SOPS = listOf(
    SopEntry(
        "DL-01", "下载", "下载引擎", "直链绝不跨进程：Python 侧一步 fetch 到文件",
        "点下载报 403 denied by req auth: invalid url arg auth_key，PDF 载入失败。",
        "Python 取链后把签名 URL 抛给 Kotlin 重新请求，auth_key/token/ork 含未编码空格，经 Uri.parse 鉴权串被破坏。",
        listOf(
            SopStep("旧实现 Python 取 download_url 抛给 Kotlin 重新请求，auth_key/token/ork 含未编码空格经 Uri.parse 被破坏", expect = ""),
            SopStep("实测 403 denied by req auth: invalid url arg auth_key；改为 cmd_pan_fetch 在 Python 内取链后立刻 urllib 落地", expect = ""),
            SopStep("URL 只把空白转 %20、签名字节不动、带 UA+Referer；Kotlin 只拿本地路径", expect = ""),
        ),
        listOf("def cmd_pan_fetch(file_id, platform, dest_path, chunks='', expected_size='0', file_name=''):", "def _dl_url(", "url = (url or '').replace('&amp;', '&')"),
        "pan_shim.py:1102(cmd_pan_fetch)/1039(_dl_url) · README P0.8 · 会话 L19569/L19595",
        "P0.8",
    ),
    SopEntry(
        "DL-02", "下载", "下载引擎", "下载 CDN 独立鉴权：必须带 Cookie/Referer/UA",
        "预览/下载报 HTTP 412 CDN 拒绝，或 403 鉴权失败。",
        "取链 API 带 cookie 成功≠下载 CDN 带 cookie 成功，两道独立鉴权；旧下载器漏 Cookie。",
        listOf(
            SopStep("取链 API 带 cookie 成功不代表下载 CDN 带 cookie 成功——两道独立鉴权", expect = ""),
            SopStep("412/403 根因常是漏 Cookie：hdr['Cookie']=cookie 补上；公开实现真机实证全请求头直链不再 403", expect = ""),
            SopStep("dl_engine.download 统一发 Cookie+Referer+UA，三处预览共用同一 fetchLocal", expect = ""),
        ),
        listOf("hdr = {'User-Agent': ua, 'Referer': ref}", "hdr['Cookie'] = cookie", "url = (url or '').replace('&amp;', '&')"),
        "pan_shim.py:1057-1059（hdr + hdr[Cookie]）· README P0.9 · 公开实现真机实证全请求头",
        "P0.9",
    ),
    SopEntry(
        "DL-03", "下载", "下载引擎", "断点续传+进度：part 分片与 .state 原子写",
        "下载不能断点续传、没有进度条，暂停后从头下。",
        "没有分片状态文件；v2 引擎每片独立 part + side-car .state 原子写（DL|done|total/DONE/PAUSE）。",
        listOf(
            SopStep("version2 引擎每片独立 part 文件，state 每 0.3s 原子写已下/总量/状态", expect = ""),
            SopStep("续传按 fid 稳定命名，resume 时 part 大小吻合跳过已完成片，重取链用 total 校验一致性", expect = ""),
            SopStep("暂停写 PAUSE 保留所有 part；不同 chunks 用不同 part 目录防换档串味", expect = ""),
        ),
        listOf("def download(url, dest, headers", "state_write(self.state_file, 'DONE', self.total, self.total)", "def pause(state_file, on=True):"),
        "dl_engine.py:357(download)/270(state_write)/105(pause) · README P0.11/P0.12",
        "P0.11",
    ),
    SopEntry(
        "DL-04", "下载", "后台下载", "前台 Service + WakeLock 保后台/锁屏下载不中断",
        "切后台或锁屏后下载暂停，同文件每次点下载新增一条历史。",
        "下载绑 Composable scope.launch，页面销毁 cancel，Python 线程还在跑但 Kotlin 不收结果。改前台 Service+WakeLock+application 级 scope。",
        listOf(
            SopStep("旧实现下载绑 Composable scope.launch，页面销毁 cancel，Python 线程还在跑但 Kotlin 不收结果", expect = ""),
            SopStep("改为前台 Service（START_STICKY）+ PARTIAL_WAKE_LOCK，用 application 级 CoroutineScope", expect = ""),
            SopStep("同一下载按 hid 去重，不因多次点按新增重复历史", expect = ""),
        ),
        listOf("class DownloadService : Service() {", "private var wakeLock: PowerManager.WakeLock", "return START_STICKY"),
        "DownloadService.kt:35/61/86（class/wakeLock/START_STICKY）· 会话 L25218/L25334",
        "后台下载",
    ),
    SopEntry(
        "DL-05", "下载", "下载引擎", "线程档位可配置，GUEST/黄金锁上限",
        "线程档位写死，想选 64 档被拦，换档后分片合并损坏。",
        "chunks 写死不透传；改为可配置 8/16/32/64，青铜/黄金锁 32、钻石/星耀 64，换档换 part 目录防串味。",
        listOf(
            SopStep("dl_engine.download(chunks=..) 不写死，cmd_pan_fetch 第4参透传", expect = ""),
            SopStep("默认 32（青铜/黄金锁），RoleGate.threadCap：钻石/星耀 64", expect = ""),
            SopStep("换档即换 part 目录，避免旧分片边界不匹配导致合并损坏", expect = ""),
        ),
        listOf("const val DEFAULT_CHUNKS = 32", "val OPTIONS = listOf(8, 16, 32, 64)", "getInt(KEY_CHUNKS, DEFAULT_CHUNKS)"),
        "Prefs.kt:12/14/31（DEFAULT_CHUNKS/OPTIONS/getInt）· README P0.12",
        "P0.12",
    ),
    SopEntry(
        "DL-06", "下载", "列目录契约", "LIST_SPECS 能力表 fail-closed + 官方源码 web 真身，不串协议不盲猜",
        "各网盘登录成功但列目录 401 guest/404/400；8 家只有取链实现，凭证拿去打夸克域名。",
        "cmd_pan_list 硬编码三分支、其余静默 fallback 夸克协议（DL_SPECS 有、列目录层没有，架构不对称）；照公开源码猜契约连续两版失败——真源必须官方源码+真机原文双向取证。",
        listOf(
            SopStep("建 LIST_SPECS 列目录能力表对齐 DL_SPECS，未注册平台 fail-closed 明确报「未注册列目录能力」，禁止静默串夸克（PROGRESS-old L727）", expect = ""),
            SopStep("web 真身对齐官方源码：阿里 api.alipan.com/v2/*（web token 不打 open 平台）、123 yun.123pan.com/b/api/file/list/new + _123_sign_url（crc32 signPath 复刻 Go）、迅雷 x-device-id/x-client-id/x-client-version 三头（L754/765）", expect = ""),
            SopStep("凭证体系匹配是第一判据：web token 配 web 域名，混 open 平台必 AUTH；端到端失败先验「token 类型 vs 域名体系」再验契约字段", expect = ""),
        ),
        listOf("LIST_SPECS", "fail-closed", "_123_sign_url", "x-device-id", "web 真身"),
        "archive/pre-0.1/PROGRESS-old.md L727/734/748/754/765/1124（P0.64/65/67/68/69/102）· pan_shim.py LIST_SPECS/_123_sign_url/_xunlei_my_list",
        "P0.64~69/102",
    ),
    SopEntry(
        "DL-07", "下载", "刷新可感知", "失败带服务端原文 + 即时反馈：刷新「看着不动」根治",
        "点刷新前后文字逐字相同像卡死；真机失败只显示 http_400，服务端说了啥看不到，只能逐字段猜。",
        "失败分支返回写死的一句话（观感=不动）；http_get 未传 err_body，服务端原始 message 被折叠——无法判定被折叠成模糊报错（B-02 反面教材）。",
        listOf(
            SopStep("http_get 错误路径 err_body=True + return_status，错误带「HTTP <code>: <服务端原文>」（P0.66 取证版）", expect = ""),
            SopStep("空/异常结果回 DIAG|+原始响应前300字，UI 显示「【抓包】…」，真机截图即可定位不再盲猜", expect = ""),
            SopStep("loadDir 即时反馈「⟳ 正在刷新 \$p …」，点下去立刻可见（P0.70）", expect = ""),
        ),
        listOf("err_body", "DIAG|", "正在刷新", "【抓包】"),
        "archive/pre-0.1/PROGRESS-old.md L741/773（P0.66/70）· pan_shim.py _list_http_json · NetDiskAdapter.kt list DIAG 分支",
        "P0.66/70",
    ),
)

private val AUTH_SOPS = listOf(
    SopEntry(
        "AU-01", "授权", "授权码", "ECDSA P-256 离线授权码：公钥烧录+验签降级",
        "授权码随便改都能提权，换机后旧码继续有效。",
        "无签名的码可篡改；用 EC P-256 + SHA256withECDSA 离线验签，公钥烧录，失败降级 GUEST/DEVICE_MISMATCH/EXPIRED。",
        listOf(
            SopStep("作者机生成 EC P-256 密钥对，私钥 0600 绝不入库；公钥 DER→Base64 烧录进 AUTHOR_PUBLIC_KEY_B64", expect = ""),
            SopStep("码式 base64(dev|expire|role[|plan]|sig)，sig=SHA256withECDSA over dev|expire|role[|plan]", expect = ""),
            SopStep("4段旧码兼容、5段新码带套餐；失败降级 GUEST / DEVICE_MISMATCH / EXPIRED", expect = ""),
        ),
        listOf("fun checkCode(deviceId: String, raw: String): LicenseInfo {", "Signature.getInstance(\"SHA256withECDSA\")", "LicenseStatus.DEVICE_MISMATCH", "AUTHOR_PUBLIC_KEY_B64"),
        "LicenseManager.kt:25/37/52/58 · 会话 L18619/L18020 · README P0.1",
        "P0.1",
    ),
    SopEntry(
        "AU-02", "授权", "授权码", "云端 signer 受控签发：口令+审计+限频",
        "作者手工发码累，私钥放本地怕泄露，发过的码无法审计/吊销。",
        "改云端 signer：私钥只进云函数环境变量、口令鉴权、审计表、60s 限频；吊销=换环境变量 token。",
        listOf(
            SopStep("SCF 函数 signer：私钥仅环境变量 AUTHOR_PRIV_B64，口令 SIGN_ADMIN_TOKEN 鉴权，401 未授权", expect = ""),
            SopStep("审计表 license_sign_audit 记 device/role/plan/caller/ts；限频 60s 同设备≤3 次（429）", expect = ""),
            SopStep("plan 含 permanent=36500 天；吊销=换环境变量 token；私钥绝不进交付目录", expect = ""),
        ),
        listOf("fun sign(token: String, device: String, role: String, plan: String, caller: String)", "permanent"),
        "SignClient.kt:52/53 · 交付/signer_fn/index.py · 会话 L30440/L30800（本地6/6 线上5/5）",
        "云端signer",
    ),
    SopEntry(
        "AU-03", "授权", "授权码", "换机：私钥密文+恢复密码分开存，内存还原不落盘",
        "换机或重装后授权码全部失效，不知道怎么迁。",
        "码绑 ANDROID_ID，换机必变→DEVICE_MISMATCH→需重签；一键换机包把私钥密文与恢复密码分开存、内存还原不落盘。",
        listOf(
            SopStep("授权码绑设备号，换机/重装 ANDROID_ID 变化→验签 DEVICE_MISMATCH→需重签", expect = ""),
            SopStep("一键换机包：私钥 author_private.pem.enc + 恢复密码分开存（勿同放一个 zip 外传）", expect = ""),
            SopStep("restore_key.py 内存还原私钥不落盘；新机抄设备号→带口令调 signer→录 App", expect = ""),
        ),
        listOf("LicenseStatus.DEVICE_MISMATCH", "fun checkCode"),
        "LicenseManager.kt:58 · 会话 L30365/L30491/L31057（设备号复制按钮）",
        "一键换机",
    ),
    SopEntry(
        "AU-04", "授权", "内置解锁", "builtin 码独立标志：不写 license.code 不改角色，通用入口拒收",
        "内置解锁码贴到通用「授权码升级」入口会提权改等级，或写进 license 覆盖真码。",
        "builtin 与普通授权码共用落库通道后 plan 信息丢失；改为 plan=builtin 独立解锁种类，只写音乐内置解锁标志，通用入口收到直接拒收。",
        listOf(
            SopStep("plan=builtin 独立标志：仅 builtin 套餐写独立解锁标志，不写 license.code、不改 role（MusicScreen.kt:400）", expect = ""),
            SopStep("通用入口收到 VALID+builtin → 返回 INVALID+引导文案「内置解锁码请到 i Music 页右上角『内置解锁』使用」，不落角色不落盘（MainActivity.kt:211-215）", expect = ""),
            SopStep("贴 builtin 码仍强制联网验注册+未封禁，与普通贴码同规（MusicScreen.kt:369）", expect = ""),
        ),
        listOf("info.plan == \"builtin\"", "内置解锁码请到 i Music 页右上角", "仅 builtin 套餐写独立解锁标志", "强制联网验注册+未封禁"),
        "MainActivity.kt:209-215 · MusicScreen.kt:369/400 · PROGRESS.md:28/29(v0.2.1/2.2)",
        "v0.2.2",
    ),
)

private val WORKSHOP_SOPS = listOf(
    SopEntry(
        "WK-01", "工坊", "社区三池", "资源卡复制+删除：一处改三池全生效",
        "网盘/网站/官池三个池子的资源卡，复制出来的链接缺提取码、删除按钮时有时无。",
        "三池共用 PostCard 组件，p.link 已是完整串（链接+提取码同存，无独立提取码字段）；复制直接给 p.link，删除权限判定集中到 canDeleteAny，改一处三池全生效。",
        listOf(
            SopStep("p.link 即发布时填的完整串（链接+提取码同存），复制直接给 p.link，不拼独立提取码字段", expect = ""),
            SopStep("删除权限 canDeleteAny(仅作者) 或 p.deviceHash==myHash(本人)；二次确认", expect = ""),
            SopStep("PostCard 为网盘/网站/官池共用组件，改一处三池全生效", expect = ""),
        ),
        listOf("val canDelete = RoleGate.canDeleteAny", "链接和提取码已复制"),
        "MainActivity.kt(canDeleteAny/PostCard) · PROGRESS.md WK-01",
        "社区三池",
    ),
    SopEntry(
        "WK-04", "工坊", "云盘净化", "工坊一级宫格：图标按权益同构写法，不套超宽白卡",
        "工坊「云盘净化」显示成一张整行超宽白框套一个小紫图标，跟权益/宝藏的四列宫格不一致。",
        "P0.61 加工坊两级宫格时，唯一项「云盘净化」沿用了旧内联写法 fillMaxWidth 撑满整行、又缺 weight+补位 Spacer；对齐权益 IconTile 写法（weight(1f)+repeat 补位+84dp）即规整。",
        listOf(
            SopStep("宫格项改 weight(1f) 均分，不用 fillMaxWidth 撑满整行", expect = ""),
            SopStep("repeat(4 - row.size){ Spacer(Modifier.weight(1f)) } 补齐空位，保持四列", expect = ""),
            SopStep("内层图标复用公共 IconTile（彩色圆角块+大emoji+单行标签+统一高度84dp）", expect = ""),
        ),
        listOf("fun PipelineGrid", "云盘净化"),
        "MainActivity.kt:2554-2568(PipelineGrid/云盘净化) · UiTiles.kt:31-36(IconTile)",
        "工坊宫格统一",
    ),
    SopEntry(
        "WK-05", "工坊", "违禁词检测", "违禁词检测一条龙：公开 git 真源 + 本地引擎 + 三态降级",
        "公众号发文前要查违禁词，付费 API 有成本/额度风险；用户要像云盘净化一样一条龙，且支持粘贴文本与粘贴链接两种输入。",
        "词库真源=GitHub 公开仓 zhiyuan-wordcheck-rules（免 token contents API 拉取 + meta.version 比新落 SP 缓存）；本地引擎分层匹配+变体还原+平台权重；失败用 assets 底座标「未取到最新/非官方全量」，不把「没拉到」当合规；链接抓 js_content/article 正文，抓失败记「无法判定」。",
        listOf(
            SopStep("词库真源走 GitHub 公开仓 contents API（免 token）+ raw 备选，meta.version 比新才落 SP 缓存，失败用 assets 底座并标降级", expect = ""),
            SopStep("WordCheckEngine 分层匹配 L1–L4+变体还原+平台权重+上下文建议，报告绑输入 hash+平台+词库版本防串", expect = ""),
            SopStep("两种输入：粘贴文本直接扫；粘贴链接抓 js_content/article 正文再扫，抓失败记「无法判定」不伪造", expect = ""),
        ),
        listOf("fun WordCheckScreen", "object WordCheckEngine", "object LinkContentFetcher"),
        "MainActivity.kt:3152(WordCheckScreen) · WordCheckEngine.kt:15 · WordCheckClient.kt:20 · LinkContentFetcher.kt:15 · PROGRESS.md",
        "违禁词检测",
    ),
    SopEntry(
        "WK-02", "工坊", "群聊", "群聊真 IM：TIM SDK + 云端 UserSig 签票",
        "竞品聊天其实是 E4A 包假 IM（只友盟统计），没有真后端。",
        "接真 TIM SDK（imsdk-plus）+ 云端 UserSig 签票；userID 取 ANDROID_ID 的 SHA-256 前24位，SecretKey 只在 SCF 环境变量。",
        listOf(
            SopStep("竞品 E4A 包无真 IM SDK（仅友盟统计），聊天无后端——我方接 imsdk-plus + TIM", expect = ""),
            SopStep("userID 取 ANDROID_ID 的 SHA-256 前24位小写十六进制（符合 isalnum）", expect = ""),
            SopStep("SecretKey 只在 SCF 环境变量，App 拿匿名 userID 换 7 天 UserSig 登录 TIM", expect = ""),
        ),
        listOf("V2TIMManager.getInstance().initSDK", "MessageDigest.getInstance(\"SHA-256\")", "object ImHub"),
        "ImHub.kt:24/38/44 · UserSigClient.kt:18 · 会话 L26714/L27908",
        "群聊",
    ),
    SopEntry(
        "WK-03", "工坊", "工坊", "流水线改名工坊：中文文案替换不动英文标识符",
        "「流水线」名字难听，且把下载也塞进流程，跟网盘页职责重叠。",
        "中文文案「流水线」批量替换为「工坊」（不动英文标识符 PipelineScreen）；四步止于转存，预览下载移到网盘页。",
        listOf(
            SopStep("中文文案「流水线」批量 replace 为「工坊」，英文标识符 PipelineScreen 不受影响", expect = ""),
            SopStep("四步止于自动转存，预览/下载移到网盘页按文件操作", expect = ""),
            SopStep("反馈通道 FeedbackCard：QQ群号+公众号一键复制，接在首页搜索板块下", expect = ""),
        ),
        listOf("fun PipelineScreen(deviceId: String)", "fun FeedbackCard()"),
        "MainActivity.kt:2188(PipelineScreen)/2704(FeedbackCard) · 会话 L25094/L25105",
        "工坊改名",
    ),
    SopEntry(
        "WK-06", "工坊", "发布链", "COS 新对象必须补公共读 ACL，否则匿名下载 403",
        "上传 COS 显示成功，但用户/App 匿名下载 403；自己带凭证测又是通的。",
        "CAM 默认新建对象私有读，App 更新下载走匿名链被拒；「上传成功」≠「可匿名读」。",
        listOf(
            SopStep("发布第3步 put_object_acl(Bucket, Key, ACL='public-read') 补公共读（publish.sh:88）", expect = ""),
            SopStep("紧跟匿名 HEAD 复核，失败即 FAIL 中断发布，不许静默过（publish.sh:78-90）", expect = ""),
            SopStep("COS .bin 为主链、GitHub Releases 兜底；新对象每次都要补，不存在「桶级默认公共读」假设", expect = ""),
        ),
        listOf("put_object_acl", "ACL='public-read'", "补公共读 ACL + 匿名 HEAD 验证"),
        "publish.sh:78-90 · PROGRESS.md:44（COS 主链结论）",
        "v0.2.21",
    ),
    SopEntry(
        "WK-07", "工坊", "发布链", "GitHub 原生直链国内超时：清单带 ghfast 镜像备链双链尝试",
        "GitHub Release 原生直链国内下载 60s 超时，检查更新能拿到清单却下不动包。",
        "原生 releases 直链国内不稳；主链 COS 之外，APK 兜底链改经 ghfast.top 镜像前缀，下载侧双链顺序尝试。",
        listOf(
            SopStep("update.json 带 apkFallback=ghfast.top/https://github.com/… 镜像备链（release/update.json:5）", expect = ""),
            SopStep("UpdateClient 下载 urls = listOf(info.apkUrl, info.apkFallback) 顺序尝试，主链失败自动切备链用户无感（UpdateClient.kt:148）", expect = ""),
            SopStep("验收用 ghfast 链 206 Range 验证可达，不用原生直链判生死", expect = ""),
        ),
        listOf("val urls = listOf(info.apkUrl, info.apkFallback)", "apkFallback = d.optString", "ghfast.top"),
        "UpdateClient.kt:19/35/69/148 · release/update.json:5 · PROGRESS.md:28(v0.2.2)",
        "v0.2.2",
    ),
    SopEntry(
        "WK-08", "工坊", "发布链", "出包/发布两道门：pkg.sh 门1 本地出包，publish.sh 门2 才动线上",
        "手工逐条敲发版动作（上传/ACL/切清单/push），漏一步就出线上事故，且没法审计。",
        "发版序列散在会话记忆里没有正门脚本；固化为两道门：门1 本地出包、门2 发布上线，全程脚本化可 dry-run。",
        listOf(
            SopStep("门1：bash pkg.sh 零参数（内置预编译→dry-run 机检→出包→md5 复核），本地动作不动线上", expect = ""),
            SopStep("门2：bash publish.sh 零参数（COS+ACL→GH Release→切清单→push→端到端），--dry-run 只校验不上传；幂等可重跑", expect = ""),
            SopStep("禁止手工逐条敲发版动作；每轮 APK 交付必问用户是否跑门2（纪律 I-01），点头才动线上", expect = ""),
        ),
        listOf("=== [3/7] 补公共读 ACL + 匿名 HEAD 验证 ===", "put_object_acl", "@PROGRESS.md::发版门（门 2）唯一入口"),
        "pkg.sh · publish.sh:1-90 · PROGRESS.md:53/55/56",
        "v0.2.21",
    ),
    SopEntry(
        "WK-09", "工坊", "机检锚点", "改账号卡关键文案先查 account_gate 锚点，否则 dry-run ACCOUNT_GATE FAIL",
        "只是改了按钮文案，pkg.sh dry-run 突然 ACCOUNT_GATE FAIL，出包被拦。",
        "account_gate.py 用关键文案做门禁 UI 锚点锁定，改文案=断锚=机检红；改文案必须同步锚点。",
        listOf(
            SopStep("改「当前身份/当前权益/恢复作者身份」等门禁文案前，先 grep verify/account_gate.py 是否有该串锚点", expect = ""),
            SopStep("有则两处同改：App 文案 + 锚点（如 G3 的 '高级 · 恢复作者身份' account_gate.py:61）", expect = ""),
            SopStep("pkg.sh dry-run 全绿才出包，锚点红不许手工跳过机检", expect = ""),
        ),
        listOf("'Text(\"高级 · 恢复作者身份\"'"),
        "verify/account_gate.py:61 · PROGRESS.md:58",
        "v0.2.22",
    ),
    SopEntry(
        "WK-10", "工坊", "图标", "adaptive 图标主体落 66% 安全区+几何中心对中，foreground 不铺满整图",
        "App 图标发虚、盾牌偏左、出现双层方框，不同启动器显示不一致。",
        "foreground 整图铺满会被安全区裁切偏移；材料原图主体几何中心(458,512)偏左 54px，直接缩放不居中。",
        listOf(
            SopStep("主体按 66% 安全区缩放；legacy/round 同图或裁圆，background 纯色底", expect = ""),
            SopStep("以粉框几何中心(458,512)对中后再缩至背景边长 1/3（341/1024），五密度四层重做", expect = ""),
            SopStep("最终拍板回归材料原图整图（v0.1.8），消除羽化发虚；adaptive xml 只引 background/foreground 两层（res/mipmap-anydpi-v26/ic_launcher.xml）", expect = ""),
        ),
        listOf("<foreground android:drawable=\"@mipmap/ic_launcher_foreground\"/>"),
        "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml · PROGRESS.md:15/22/23/24(v0.1.6-9 四轮迭代)",
        "v0.1.8",
    ),
    SopEntry(
        "WK-11", "工坊", "取证方法", "字符串实证≠协议结构实证：真机原文+官方源码+dex 三路取证，不猜",
        "只验 dex 里字符串存在就断言「与我方一致」，假绿延续多轮；沙箱照公开源码猜契约连续两版真机失败。",
        "字符串在 dex 出现≠读取结构/参数表/签名算法一致；沙箱无真凭证时 mock 全 happy path，覆盖不到真机形态——结论必须结构级实证。",
        listOf(
            SopStep("三路取证交叉：①真机服务端原文（发「抓包取证版」让服务端自己说话，DIAG| 带原文）②官方源码（AList/官方 SDK 逐字段）③dex 反编译（androguard str(ins) 取值法）", expect = ""),
            SopStep("结构级实证标准：参数表/字段路径/签名盐逐字对齐，链路三层（UI/透传/pyc shim）全验；「字符串实证」只够立项不够下结论（P0.40 教训 L698-700）", expect = ""),
            SopStep("信息边界诚实标注：查不到的指纹/盐值标「无法判定」，不改码不发包，等真机原文再定位（P0.78 先例）", expect = ""),
        ),
        listOf("androguard", "str(ins)", "DIAG|", "无法判定", "结构级实证"),
        "archive/pre-0.1/PROGRESS-old.md L698/851/1075/1086/1114（P0.40/79/98/99/101）· 摸鱼儿 dex 取证五轮 + 123/迅雷全链路还原",
        "P0.38~40/79~101",
    ),
)

private val MISC_SOPS = listOf(
    SopEntry(
        "MO-01", "更多", "底座", "Chaquopy 运行时全局唯一初始化点",
        "所有 Python 调用抛 Cannot use GenericPlatform，cookie 保存最先失败。",
        "Chaquopy 运行时没初始化；必须在 Application.onCreate 里 Python.start(AndroidPlatform(this))，全局唯一初始化点。",
        listOf(
            SopStep("漏掉则 Python.getInstance() 落 GenericPlatform，所有 Python 调用抛 Cannot use GenericPlatform", expect = ""),
            SopStep("在 NetDiskApp.onCreate() 里 if(!Python.isStarted()) Python.start(AndroidPlatform(this))，全局唯一点", expect = ""),
            SopStep("cookie 保存只是最先暴露的点，根因在运行时没初始化——别在凭证模块打补丁", expect = ""),
        ),
        listOf("Python.start(AndroidPlatform(this))", "if (!Python.isStarted())"),
        "NetDiskApp.kt:21-23 · README P0.3",
        "P0.3",
    ),
    SopEntry(
        "MO-02", "更多", "目录加载", "根目录 fid 归一：root→0，别当空目录",
        "网盘进来显示「目录为空」，其实账号里有文件。",
        "夸克/UC 根 fid 固定是 0，不是 root；曾传 root，API 对非法 fid 返空 data.list 被 UI 误显示为空。_fid 归一 + status!=200 显式报错。",
        listOf(
            SopStep("夸克/UC 根目录 fid 固定 '0'（pan.py --pdir/--to 默认值），不是 'root'", expect = ""),
            SopStep("Kotlin 曾传 'root'，API 对非法 fid 返回空 data.list，UI 误显示『目录为空』", expect = ""),
            SopStep("_fid() 把 'root'/'/'/''/'根目录' 归一到 '0'，cmd_pan_list 补 status!=200 显式报错不吞登录失效", expect = ""),
        ),
        listOf("def _fid(dir_id):", "return '0' if v in ('', 'root', '/', '根目录', '0') else v", "def cmd_pan_list(dir_id, platform):"),
        "pan_shim.py:43-48(_fid)/903(cmd_pan_list) · README P0.4",
        "P0.4",
    ),
    SopEntry(
        "MO-03", "更多", "文件夹导航", "文件夹归一 DIR 并支持进/退子目录",
        "文件夹当普通文件点，谎报「OTHER 暂不支持预览」，进不去子目录。",
        "parseKind 漏映射 dir 全落 OTHER；Model.FileKind 加 DIR，parseKind 映射 dir/folder/directory，NetDiskScreen 加 dirStack 进/退栈。",
        listOf(
            SopStep("pan_shim 按 f.get('dir') 返 kind='dir'，但 parseKind 漏映射全落 OTHER，UI 谎报不支持预览", expect = ""),
            SopStep("Model.FileKind 加 DIR，parseKind 映射 dir/folder/directory，NetDiskScreen 加 dirStack 目录栈", expect = ""),
            SopStep("点 DIR 压栈进子目录、back() 弹栈回上级；其他类型取真直链交系统打开", expect = ""),
        ),
        listOf("FileKind.DIR -> enterDir(f)", "dirStack = dirStack + (f.id to f.name)", "dirStack = dirStack.dropLast(1)"),
        "MainActivity.kt:1507(FileKind.DIR->enterDir)/1342/1350 · README P0.5",
        "P0.5",
    ),
    SopEntry(
        "MO-04", "更多", "中台", "中台合并历史 + 权益冲突：历史全开放、中台分级",
        "把历史并进中台后，游客/黄金看不到自己的历史了。",
        "查看历史全开放但中台原仅钻石可见，直接合并会让低角色看不到历史；拆开：历史两卡全员开放、管理卡按 canSeeConsole 门禁。",
        listOf(
            SopStep("撤底部「历史」tab，预览历史+下载历史并入中台统一展开/收起卡（标题带条数默认折叠）", expect = ""),
            SopStep("冲突：查看历史全开放(canViewHistory=true)、中台原仅钻石可见——合并会让游客看不到历史，先请用户拍板", expect = ""),
            SopStep("解：历史两卡对全员开放、中台管理卡按 canSeeConsole 门禁；删旧 HistoryScreen 保留 DownloadDetail", expect = ""),
        ),
        listOf("fun ConsoleScreen(deviceId: String", "HistoryStore(ctx, \"preview\").all()", "HistoryStore(ctx, \"download\").all()"),
        "MainActivity.kt:2360(ConsoleScreen)/2379-2380(HistoryStore.all) · RoleGate.kt:17/29 · 会话 L33181",
        "中台合并",
    ),
    SopEntry(
        "MO-05", "更多", "底部导航", "悬浮水晶胶囊导航 + 矢量图标去单字",
        "底部导航有「首/盘/流」单字，白底图标跟水晶紫蓝主题不搭。",
        "全宽 NavigationBar 改悬浮水晶胶囊（离底12dp、白玻璃+描边），去单字改 NavGlyph 矢量图标+小字，选中紫蓝渐变。",
        listOf(
            SopStep("全宽 NavigationBar 改悬浮水晶胶囊（离底12dp、白玻璃+描边），去掉「首/盘/流/史/控/我」单字", expect = ""),
            SopStep("每个 tab 用 NavGlyph 画矢量图标+小字，选中态紫蓝渐变高亮", expect = ""),
            SopStep("视频参考是白底黑图标与水晶紫蓝冲突——采用胶囊白玻璃、选中紫蓝融合；六 tab 含新增宝藏", expect = ""),
        ),
        listOf("private fun NavGlyph(name: String, tint: Color)", "add(\"首页\"); add(\"云盘\"); add(\"工坊\")", "\"宝藏\" -> TreasureScreen()"),
        "MainActivity.kt:312-314(tabs)/378(NavGlyph) · 会话 L24848/L25086",
        "悬浮导航",
    ),
    SopEntry(
        "MO-06", "更多", "返回栈", "二级页返回用全局栈，左边缘右滑=后退，栈空不误退 tab",
        "从权益/工坊/宝藏二级页返回时退错页、退不出，或误把整个 tab 切走。",
        "各板块二级页各自维护开关布尔，返回键与手势没有统一栈；改为 AppNav 二级页栈 + 左边缘右滑手势，popIfPresent 优先消费、栈空才退 tab。",
        listOf(
            SopStep("NavPad 加 push/pop/popIfPresent/remove + PageNavBack(DisposableEffect 注册返回)", expect = ""),
            SopStep("AppShell BackHandler{AppNav.pop()}、底座 ◀ 改 popIfPresent()；左边缘右滑=后退（同视频左边缘右滑前进后退逻辑）", expect = ""),
            SopStep("栈空 popIfPresent 返回 false 不误退 tab；权益 rightsOpen/工坊 purifyOpen/宝藏 level>0 三处注册", expect = ""),
        ),
        listOf("fun popIfPresent(): Boolean", "fun PageNavBack(", "if (!AppNav.popIfPresent()) tabBack()"),
        "NavPad.kt:65/83 · MainActivity.kt:478/496/511 · TreasureScreen.kt:937 · PROGRESS.md:13(P0.62)",
        "P0.62/P0.66",
    ),
    SopEntry(
        "MO-07", "更多", "拖动丝滑", "拖动跟手位移+让位补间，不再瞬间跳变",
        "长按拖动图标时，被拖的图标不跟手、换位时其余图标瞬间跳，手感卡顿。",
        "旧 reorderDrag 换位后立即重排，被拖项无跟手反馈；改 graphicsLayer 跟手位移 translationX/Y + 抬升缩放1.09/阴影18/alpha0.93，其余项 Animatable.snapTo→animateTo(0,tween200) 让位补间。",
        listOf(
            SopStep("拖动项 graphicsLayer 跟手位移 translationX/Y + 抬升缩放1.09/阴影18/alpha0.93", expect = ""),
            SopStep("其余项 Animatable snapTo((prevIndex-index)*cellPx)→animateTo(0,tween200) 让位补间", expect = ""),
            SopStep("阈值 0.55 格、拖动项跟手基准回退整格；签名加 ns 默认 null 兼容 8 处接入", expect = ""),
        ),
        listOf("fun Modifier.reorderDrag(", "Animatable", ".graphicsLayer {"),
        "Reorder.kt:111-118/137/150 · MainActivity.kt:438/836/1631 · PROGRESS.md:18(P0.65)",
        "P0.65",
    ),
    SopEntry(
        "MO-08", "更多", "隐藏图标", "拖到顶部静默隐藏，重启不复活，密码箱可恢复",
        "想隐藏不用的板块图标；藏完重启又出现，或恢复后原槽位丢了。",
        "隐藏只标记可见性不删除；OrderStore.hide() 从 order 摘除 id + hidden:<ns> 存 \"id@原槽\" + bump 刷新，read 校准跳过 hidden 保证重启不复活，恢复时插回原槽。",
        listOf(
            SopStep("拖动结束 dragY<-96dp 且 |dragY|>|dragX| 即 OrderStore.hide()，不画隐藏区只 Toast", expect = ""),
            SopStep("hidden:<ns> 存 \"id@原槽\"，恢复时插回原槽；read 校准跳过 hidden", expect = ""),
            SopStep("nav 底部导航 + cloudstate 五态 tab 不隐藏（保入口/导航常驻），其余 6 处启用", expect = ""),
        ),
        listOf("fun hide(ctx: Context, ns: String, id: String)", "hidden:\$ns", "VaultState.bump()"),
        "Reorder.kt:30/45/52/65/71 · MainActivity.kt:3576 · PROGRESS.md:18(P0.65)",
        "P0.65",
    ),
    SopEntry(
        "MO-09", "更多", "密码箱", "权益密码箱：纯本地、作者也要输密码、改密/重置不碰积分",
        "隐藏项恢复入口要密码；担心密码上云泄露，或作者想跳过密码、改密扣积分。",
        "VaultStore 纯本地 SharedPreferences，不联网不上云；初始码 DmaxPro908；全员不强制改密；作者 Role.AUTHOR 免开通但仍要输密码；60积分开通/钻石自动开通走签到账本流水；改密/重置不扣积分。",
        listOf(
            SopStep("VaultStore 纯本地 SP，INITIAL_PWD=DmaxPro908，长期有效不强制改密", expect = ""),
            SopStep("作者 isExempt 免开通免扣分，但 isOpenFor 仍要求密码校验（不豁免密码）", expect = ""),
            SopStep("60积分(120半分)开通 / 钻石等级自动开通；开通扣分走 saveCheckIn + appendCheckinLog", expect = ""),
        ),
        listOf("const val INITIAL_PWD = \"DmaxPro908\"", "fun isOpenFor(", "VaultStore.isExempt(role)"),
        "VaultStore.kt:8-24/40 · MainActivity.kt:3527-3531/3588/3595 · PROGRESS.md:18",
        "密码箱",
    ),
    SopEntry(
        "MO-10", "更多", "忘记密码", "忘密=答对安全问答重置到初始码，不扣任何积分",
        "忘了自设密码进不去密码箱；担心忘密要扣积分或拿初始码会被同行滥用。",
        "忘记密码走安全问答：答对→密码回初始 DmaxPro908（不扣积分），因初始码长期有效故重置后仍可用；未设安全问题如实提示无法重置；全程无云端、无积分变动。",
        listOf(
            SopStep("未设安全问题 → 提示无法重置；答错 → 答案错误，不扣分", expect = ""),
            SopStep("答对 → VaultStore.setPwd(INITIAL_PWD)，重置成功（未扣积分），初始码可继续用", expect = ""),
            SopStep("重置后不强制改密（用户拍板），避免同行拿初始码还需再设新密码的摩擦", expect = ""),
        ),
        listOf("verifyAnswer(ctx, ansInput)", "setPwd(ctx, VaultStore.INITIAL_PWD)", "重置成功（未扣积分）"),
        "MainActivity.kt:3647-3654 · VaultStore.kt:9/15 · PROGRESS.md:18",
        "忘记密码",
    ),
    SopEntry(
        "MO-11", "更多", "诊断框架", "全功能通用诊断：崩溃栈+环形轨迹+脱敏诊断包",
        "app 出问题只能靠用户录屏，作者看不到现场；且不能把界限定死在网盘。",
        "缺全局崩溃捕获 + 探针注册表 + 统一轨迹。用 DiagProbe 接口让当前和未来所有功能都接入自检，未接入的显式标注。",
        listOf(
            SopStep("DiagProbe 接口 + DiagRegistry 注册表：每个功能一个探针，未接入模块显示「⚠ 未接入诊断」", expect = ""),
            SopStep("TraceLog 30 步环形轨迹 + DiagLog 分级脱敏 + CrashCapture 全局 UncaughtExceptionHandler 落盘", expect = ""),
            SopStep("DiagReport 聚合崩溃栈+轨迹+环境+全模块自检，脱敏后一键复制——用户发文本即可，不用录屏", expect = ""),
            SopStep("入口公开；授权码本地计次（同码同设备只算一次）；作者免码直达、发码不限次", expect = ""),
        ),
        listOf("interface DiagProbe", "object DiagRegistry", "fun DiagCenterScreen", "UncaughtExceptionHandler"),
        "DiagProbe.kt / DiagRegistry.kt:9 / DiagCenter.kt:44 / CrashCapture.kt:29 · PROGRESS.md:13",
        "全功能通用诊断框架",
    ),
    SopEntry(
        "MO-12", "更多", "稳定性", "Compose 嵌套 verticalScroll 无限高崩溃：内层滚动交回外层 + 机检闸防复发",
        "打开密码箱/诊断中心/违禁词检测页闪退：Vertically scrollable component was measured with an infinity maximum height。",
        "内层 Column.verticalScroll 嵌在 AppShell 外层 verticalScroll(pageScroll) 里，内层拿到 infinity max height 约束；SOP 靠人记、P0.71 只删两处补丁，v0.2.7 新增 WordCheckScreen 又套内层滚动致复发。",
        listOf(
            SopStep("全局 CrashCapture 拿到崩溃栈，定位 ScrollingLayoutNode.measure + 两层 Column.measure", expect = ""),
            SopStep("内层滚动统一交 AppShell 外层 pageScroll；WordCheckScreen 等二级页不再套 verticalScroll", expect = ""),
            SopStep("新建 scripts/check_scroll.py 机检闸：每处 verticalScroll/LazyColumn 按文件+顶层函数登记白名单，未登记报红 rc=1，把规矩从人记变构建机检，防所有后续新页复发", expect = ""),
        ),
        listOf("fun AppShell", "Modifier.verticalScroll(pageScroll)", "scripts/check_scroll.py", "滚动交 AppShell 外层 pageScroll"),
        "MainActivity.kt:551/3219 · scripts/check_scroll.py(ALLOW 10项) · PROGRESS.md · 崩溃栈实测",
        "嵌套滚动崩溃根治",
    ),
    SopEntry(
        "MO-13", "更多", "台账", "台账上私有仓 + 换机从仓找回（端到端加密）",
        "手机丢了，app 使用产生的台账（积分/授权/拖动/隐藏/签到流水等）找不回；本地备份救不了换机。",
        "台账散落本地、无统一导出与恢复通道；上仓又不能上传 cookie/token/链接原文。",
        listOf(
            SopStep("LedgerBackup 聚合 8 类台账 JSON；绝不传 cookie/token/链接原文/密码明文/问答明文", expect = ""),
            SopStep("LedgerCrypto PBKDF2WithHmacSHA256 + AES-256/GCM，口令只有用户知道，仓里只有密文", expect = ""),
            SopStep("GitHub 私有仓 devices/设备指纹/ledger.json.enc；token 用户手贴、本机 MODE_PRIVATE 存储", expect = ""),
            SopStep("换机列仓内全部设备→选旧设备→输口令解密→按时间戳合并（冲突让用户选覆盖/保留）", expect = ""),
        ),
        listOf("object LedgerBackup", "object LedgerCrypto", "fun DataRecoveryScreen", "PBKDF2WithHmacSHA256", "ledger.json.enc"),
        "LedgerBackup.kt:28 / LedgerCrypto.kt:17 / DataRecoveryScreen.kt:38 / MainActivity.kt:3209/3309",
        "台账上仓与换机找回",
    ),
    SopEntry(
        "MO-14", "更多", "台账", "备份台账时提示输口令却没有输入框（已设口令分支死循环）",
        "真机反馈：初次设了恢复口令，点「备份台账到仓」弹「请输入已设置的恢复口令」，但页面没有口令输入框，备份无法进行。",
        "设口令后 pass 被清空（:88），而①区在 passSet=true 时隐藏输入框（:70-76）；备份逻辑仍复用 pass 校验（原 :131-137），形成「要输却无处输」的死循环。",
        listOf(
            SopStep("备份口令输入与①区设置/更换解耦：新增独立 backupPass 状态", expect = ""),
            SopStep("passSet=true 时在③备份区显式渲染口令输入框（label 注明仅本次校验不存本机）", expect = ""),
            SopStep("备份按钮按 passSet 分流取值：已设→backupPass 校验，未设→pass 校验长度", expect = ""),
        ),
        listOf("backupPass", "输入已设置的恢复口令（仅本次校验，不存本机）", "恢复口令不正确"),
        "DataRecoveryScreen.kt:49-51/131-158 · 真机视频 16:51 反馈",
        "备份口令入口死循环",
    ),
    SopEntry(
        "MO-15", "更多", "台账", "更换口令点按钮必弹「口令不正确」（换口令复用空 pass，与 MO-14 同型）",
        "真机反馈：备份/找回都走通了，但点「更换口令」直接弹「口令不正确」，无法换口令。",
        "与 MO-14 同一模式第二次：passSet=true 时 pass 已被清空且①区输入框隐藏，「更换口令」按钮仍用 pass 校验（恒空串）→ 必然失败。",
        listOf(
            SopStep("新增独立 changeOldPass + changingPass 状态，换口令验证值绝不复用 pass", expect = ""),
            SopStep("点「更换口令」展开独立旧口令输入框，用 changeOldPass 校验，通过才清 verifier 进入重设", expect = ""),
            SopStep("LedgerBackup 新增 clearVerifier，避免内存态已清但重启后又变「已设置」", expect = ""),
        ),
        listOf("changeOldPass", "changingPass", "输入当前恢复口令以验证（仅本次校验，不存本机）", "clearVerifier", "当前口令不正确"),
        "DataRecoveryScreen.kt:43-46/76-104 · LedgerBackup.kt:53-58 · 真机视频 17:02 反馈",
        "换口令死循环",
    ),
    SopEntry(
        "MO-16", "更多", "稳定性", "首屏首次点板块卡顿：启动网络副作用从 Main 移到 IO",
        "第一次进首页立刻点公告/资源/群聊明显迟滞，再进不再卡。",
        "首页两个 LaunchedEffect(Unit) 跑在 Main 线程，内部同步调 runBlocking(IO) 的网络函数（loadPosts 列 GitHub 目录+逐文件 GET、published 拉 SCF，read 25s），主线程被挂住到网络完成；Unit 只触发一次故只卡首次。",
        listOf(
            SopStep("首屏 refresh() 改 withContext(Dispatchers.IO){ ledger.loadPosts() } 取数，回主线程只更新 posts/historyErr（MainActivity.kt:722）", expect = ""),
            SopStep("公告 published() 同改 IO 取数，回主线程 PublishedSeedState.publish（MainActivity.kt:725）", expect = ""),
            SopStep("保留 refresh() 供 6 处提交后刷新调用不变，避免改 suspend 引发连锁；板块切换/群聊/云盘/权益副作用本就 withContext(IO)，非元凶", expect = ""),
        ),
        listOf("withContext(Dispatchers.IO)", "LaunchedEffect(Unit)", "fun refresh()", "PublishedSeedState.publish"),
        "MainActivity.kt:718-737（两处 LaunchedEffect 改 IO）· GitLedger.kt:115 runBlocking · AccountClient.kt:51 runBlocking · APK 知源-v0.2.4-首屏卡顿根治版-debug.apk（真机通过）",
        "v0.2.4",
    ),
    SopEntry(
        "MO-17", "更多", "稳定性", "历史页网络超时崩溃根治：网络异常转 Failed + 调用方补 catch",
        "弱网/断网进「历史」页拉需求汇总时整个 App 闪退（SocketTimeoutException @ GitLedger.req）。",
        "GitLedger.req 原来只有读 body 包 try-catch、conn.responseCode 裸奔，GitHub 列目录 GET 遇 25s 读超时抛 SocketTimeoutException 直接穿透；LedgerStore GIT 后端 fail-closed 故意抛异常；历史页 refreshHistory 的 loadPosts 调用无 try-catch，异常冒泡主线程崩溃。",
        listOf(
            SopStep("GitLedger.req 整个请求体包 try-catch-finally，IOException 统一 throw Failed(网络失败...)，disconnect 挪 finally（GitLedger.kt:37-65）", expect = ""),
            SopStep("历史页需求汇总 loadPosts 补 try-catch，失败只显示「需求汇总读取失败」不闪退（MainActivity.kt:3174-3181）", expect = ""),
            SopStep("首页 refresh() 早有同类 catch 不重复改；保持 fail-closed 不吞成空历史，纯 App 改动云端不动", expect = ""),
        ),
        listOf("java.io.IOException", "throw Failed", "conn?.disconnect()", "需求汇总读取失败"),
        "GitLedger.kt:37-65 · MainActivity.kt:3174-3181 · LedgerStore.kt:176-179 fail-closed · APK 知源-v0.2.3-超时崩溃根治版-debug.apk（真机通过）",
        "v0.2.3",
    ),
    SopEntry(
        "MO-18", "更多", "反馈通道", "反馈卡 QQ群/公众号一键直达：scheme 优先 + 网页/复制兜底",
        "反馈卡 QQ群、公众号只能复制号码/名称，用户要手动切 App 搜索加群关注，步骤多易放弃。",
        "微信无公开「指定公众号主页」scheme，无法一步到某号；QQ 加群走 mqqapi 可达但 targetSdk 35 下 <queries> 未声明时 resolveActivity 恒 null 跳不动；故需 scheme 优先 + 网页/剪贴板兜底组合。",
        listOf(
            SopStep("QQ群 openQQGroup 优先 mqqapi://card/show_pslcard 拉加群卡片，未装 QQ 回退 qun.qq.com/join.html 网页（MainActivity.kt:3575）", expect = ""),
            SopStep("公众号 openOfficial 有文章链接先 ACTION_VIEW 跳文章（顶部可关注），失败回退 weixin:// + 复制名称粘贴搜索（MainActivity.kt:3589）", expect = ""),
            SopStep("Manifest 加 <queries> 声明 com.tencent.mobileqq/com.tencent.mm，解决 targetSdk 35 包可见性；两栏文字长按仍可复制兜底", expect = ""),
        ),
        listOf("mqqapi://card/show_pslcard", "qun.qq.com/join.html", "weixin://", "<queries>", "onLongClick"),
        "MainActivity.kt:3538-3606（FeedbackCard+openQQGroup+openOfficial）· AndroidManifest.xml <queries> · APK 知源-v0.2.6-公众号文章直达版-debug.apk（真机通过）",
        "v0.2.6",
    ),
    SopEntry(
        "MO-19", "更多", "统一入口", "宫格功能一律整页顶部铺开：open==null 只渲染宫格后 return",
        "功能页接在宫格底部，要滑到底才看到，各板块交互不一致，每轮都被反馈。",
        "详情挂在宫格 column 尾部而不是路由级整页；固化为统一入口纪律（v0.2.2 起全板块通用，不再逐个等用户反馈）。",
        listOf(
            SopStep("open==null 时只渲染宫格，渲染完 return，不画任何详情（MainActivity.kt:6372）", expect = ""),
            SopStep("open 非空 → PageNavBack + 「◀ 返回」+ 标题，详情从顶部排列（MainActivity.kt:6399）；updateLocked 隐藏文字返回", expect = ""),
            SopStep("卡内折叠（云盘监测每盘看细节/步骤卡展开/帮助折叠）属另一类交互不受此限；新增板块照此实现", expect = ""),
        ),
        listOf("if (open == null) {", "PageNavBack { open = null }", "@PROGRESS.md::统一入口纪律"),
        "MainActivity.kt:6372/6399 · PROGRESS.md:59（统一入口纪律硬约束）",
        "v0.2.2",
    ),
)

/** 天翼云盘 SOP（TY-，4 条）：出处 PROGRESS.md P0.39/41-45；platform=天翼。 */
private val TIANYI_SOPS = listOf(
    SopEntry(
        "TY-01", "天翼", "账密登录", "天翼账密走 RSA 直登，不用内嵌 WebView 抓 Cookie",
        "天翼账密 tab 用内嵌 WebView 手动登录，真机白屏且读不到 sessionKey。",
        "P0.41 自创 WebView 路线是错路；公开实现真身是账号密码框 + RSA 直登（helpers_dump b() 2597-2770）。",
        listOf(
            SopStep("udb_login.jsp 取 location.href，+pageKey=normal 拿 lt/paramId/RSA_KEY/captchaToken"),
            SopStep("纯 Python RSA-PKCS1 加密账号密码（_ty_rsa_pkcs1，{RSA} 前缀）",
                "cmd_tianyi_login(account, password) → _ty_rsa_pkcs1(text, key_b64)"),
            SopStep("POST loginSubmit.do 带 lt+Referer → result:0 + toUrl → GET toUrl 拿 Cookie"),
            SopStep("getUserBriefInfo.action 拿 sessionKey → getAccessTokenBySsKey.action（MD5 签名同 _ty_sign_qr）换 accessToken 落库"),
        ),
        listOf("cmd_tianyi_login", "_ty_rsa_pkcs1", "loginSubmit.do", "getAccessTokenBySsKey.action"),
        "pan_shim.py:cmd_tianyi_login(1795)/_ty_rsa_pkcs1(1752) · helpers_dump.txt:2597-2770 · PROGRESS.md P0.43 · APK 知源-天翼账密RSA登录版-debug",
        "P0.43",
    ),
    SopEntry(
        "TY-02", "天翼", "扫码轮询", "status 是数字 0 不是空串：登录成功却一直 WAIT",
        "官方扫码登录成功，App 一直停在「等待扫码」不跳转。",
        "str(j.get('status') or '') 把 JSON 数字 0 吞成空串（0 or ''→''），判据永不成立；P0.44 前 mock 用字符串 '0' 掩盖真身 bug。",
        listOf(
            SopStep("显式判 None 不用 or ''，数字 0 与字符串 '0' 都归一",
                "_st_raw = j.get('status')\nif _st_raw is None: ...\nst = str(_st_raw)"),
            SopStep("test_dl_engine.py 用 json.dumps 覆盖数字 0 与字符串 '0' 双形态"),
            SopStep("反向验证旧写法 old(0)='' vs 新写法 new(0)='0' 防回归",
                expect = "status 数字 0 → 归一为 '0' → 判登录成功"),
        ),
        listOf("_cas_tianyi_poll", "_st_raw", "qrcodeLoginState.do"),
        "pan_shim.py:_cas_tianyi_poll(1601)/_st_raw · test_dl_engine.py:974-985 · PROGRESS.md P0.44",
        "P0.44",
    ),
    SopEntry(
        "TY-03", "天翼", "扫码凭证", "扫码成功却「未拿到登录 Cookie」：禁跟随 302 逐跳收 Set-Cookie",
        "扫码授权成功、token 拿到，但报「未拿到登录 Cookie」。",
        "urlopen 自动跟随 302 丢掉中间跳的 Set-Cookie；天翼 callbackUnify.action 302 跳最终页时登录 Cookie 恰在中间跳。",
        listOf(
            SopStep("新增 _qr_http_cookie_chain：禁自动重定向 opener，逐跳收集合并 Set-Cookie，后续跳带已收 Cookie"),
            SopStep("poll 改用它，沙箱本地 server 实证两跳 Cookie 都收齐（旧 urlopen 必丢）"),
            SopStep("多跳 302 与单跳 200 都收齐，边界全绿"),
        ),
        listOf("_qr_http_cookie_chain", "LOGIN_TICKET", "_cas_tianyi_poll"),
        "pan_shim.py:_qr_http_cookie_chain(1027) · test_dl_engine.py 302 链判据 · PROGRESS.md P0.45",
        "P0.45",
    ),
    SopEntry(
        "TY-04", "天翼", "取链签名", "取链 accesstoken 头 + MD5 签名换 accessToken",
        "天翼拿到 sessionKey 后取链仍 401/鉴权失败。",
        "取链用 accesstoken 头，须经 getAccessTokenBySsKey.action 用 MD5 签名（AppKey/Timestamp/sessionKey）换 accessToken，签名算法与 _ty_sign_qr 一致。",
        listOf(
            SopStep("Cookie 调 getUserBriefInfo.action 拿 sessionKey/nickname"),
            SopStep("getAccessTokenBySsKey.action 带 MD5 签名 header 换 accessToken/expiresIn",
                "AppKey=600100422&Timestamp=<ms>&sessionKey=<sk> → MD5 无盐"),
            SopStep("_tianyi_my_dlink 用落库凭证取链，签名 golden 45dc915b/2e05847a 验过"),
        ),
        listOf("_tianyi_my_dlink", "getAccessTokenBySsKey.action", "accesstoken"),
        "pan_shim.py:_tianyi_my_dlink(542)/getAccessTokenBySsKey.action(1669) · PROGRESS.md P0.39/P0.41",
        "P0.39",
    ),
)

/** 光鸭云盘 SOP（GY-，2 条）：出处 PROGRESS.md P0.46/47；platform=光鸭。 */
private val GUANGYA_SOPS = listOf(
    SopEntry(
        "GY-01", "光鸭", "扫码登录", "光鸭扫码走 OAuth device flow，不是手贴 Cookie",
        "光鸭只有取链无登录通道，手贴 Cookie 走不通。",
        "光鸭是 OAuth 2.0 device flow（同迅雷），按公开实现 m/G 逐指令；此前误当手贴 Cookie。",
        listOf(
            SopStep("POST account.guangyapan.com/v1/auth/device/code（client_id=aMe-8VSlkrbQXpUR、scope=user，JSON body）",
                "取 verification_uri_complete（二维码）+ device_code；expires_in=120/interval=2"),
            SopStep("展示 verification_uri_complete 二维码，用户用光鸭 App 扫"),
            SopStep("POST /v1/auth/token grant_type=urn:ietf:params:oauth:grant-type:device_code 轮询拿 access_token"),
            SopStep("Authorization 探活 /v1/user/me 取 sub/name，落 .guangya_cookie 供取链"),
        ),
        listOf("_cas_guangya_begin", "auth/device/code", "aMe-8VSlkrbQXpUR", "urn:ietf:params:oauth:grant-type:device_code"),
        "pan_shim.py:_cas_guangya_begin(2032)/_cas_guangya_poll(2051) · PROGRESS.md P0.46 · APK 知源-光鸭扫码登录版-debug",
        "P0.46",
    ),
    SopEntry(
        "GY-02", "光鸭", "凭证完整性", "探活 401：token_type 必须拼进 Authorization",
        "扫码授权成功、token 拿到，但 /v1/user/me 探活 401。",
        "poll 只返回裸 access_token、丢了 token_type；公开实现 d/y 把 a(token_type)+空格+b(access_token) 拼成 Authorization。",
        listOf(
            SopStep("_cas_guangya_poll 取响应 token_type（缺省 Bearer）拼入 TICKET",
                "TICKET = token_type + ' ' + access_token"),
            SopStep("exchange 探活与落库、取链全用拼接串，不再用裸 access_token"),
            SopStep("逐指令复核 toString() 实证 tokenType='+a / accessToken='+b"),
        ),
        listOf("_cas_guangya_poll", "token_type", "user/me", "TICKET|%s"),
        "pan_shim.py:_cas_guangya_poll(2051)/_cas_guangya_exchange(2084) · PROGRESS.md P0.47 · APK 知源-光鸭token_type修复版-debug",
        "P0.47",
    ),
)

/** 123 云盘 SOP（P123-，2 条）：出处 PROGRESS.md P0.48-50；platform=123。 */
private val P123_SOPS = listOf(
    SopEntry(
        "P123-01", "123", "账密登录", "123 账密 sign_in + Bearer 探活，按公开实现 b/m.j",
        "123 无官方扫码，账密登录需专用 headers/UA。",
        "按公开实现 helpers_dump b/m.j：sign_in 端点必带 referer/origin/platform=open_platform/Dart UA/app-version=3。",
        listOf(
            SopStep("POST login.123pan.com/api/user/sign_in（passport/password/remember）",
                "headers: referer/origin=www.123pan.com、platform=open_platform、UA=Dart/2.19(dart:io)、app-version=3"),
            SopStep("message=success 取 data.token → Authorization: Bearer 探活"),
            SopStep("open-api.123pan.com/api/v1/user/info message=ok → 落库裸 token 供 _123_my_dlink 取链"),
        ),
        listOf("cmd_123_login", "login.123pan.com/api/user/sign_in", "open_platform", "Dart/2.19"),
        "pan_shim.py:cmd_123_login(1879) · PROGRESS.md P0.48 · APK 知源-123云盘账密登录版-debug",
        "P0.48",
    ),
    SopEntry(
        "P123-02", "123", "扫码登录", "123 App 内二维码 + 粘贴 Open Token JSON 兜底",
        "123 二维码出了但 App 无法从相册识别；浏览器扫码路拿不到 token。",
        "litepan 中转 OAuth：server_use=true 把 token 推给主程序本地服务，手机 App 无此通道；须 web 模式 + 手动粘贴 Open Token JSON。",
        listOf(
            SopStep("cmd_123_qr POST /start 禁跟随→302 拿 123 官方 auth URL+state",
                "二维码内容 yun.123pan.com/auth?...state=<uuid>"),
            SopStep("app 内 ZXing 出码 + 刷新 + 粘贴 Open Token JSON 兜底（123 账密为准）"),
            SopStep("cmd_123_open_token 三形态→token_type 非 Bearer 拒绝→user/info Bearer 探活→落库→_123_my_dlink"),
        ),
        listOf("cmd_123_qr", "cmd_123_open_token", "yun.123pan.com/auth", "_123_my_dlink"),
        "pan_shim.py:cmd_123_qr(1986)/cmd_123_open_token(1929) · PROGRESS.md P0.49/P0.50 · APK 知源-123云盘App内扫码版-debug",
        "P0.50",
    ),
)

/** 阿里云盘 SOP（ALI-，3 条）：出处 PROGRESS.md P0.51/57/58；platform=阿里。 */
private val ALI_SOPS = listOf(
    SopEntry(
        "ALI-01", "阿里", "扫码凭证", "阿里确认后登录态在 bizExt 的 pds_login_result.refreshToken",
        "阿里扫码确认后拿不到登录态，多版字段猜测失败。",
        "真身 @SerializedName 铁证：CONFIRMED 的 data 无 code/g，登录态在 bizExt（Base64 JSON）→ pds_login_result.refreshToken，不是 accessToken。",
        listOf(
            SopStep("generate.do 全参 → query.do 11 参 → qrCodeStatus==CONFIRMED 且 bizExt 非空"),
            SopStep("Base64(bizExt) → 解码取 ['pds_login_result']['refreshToken']，返回 REF|rt",
                "j.get('pds_login_result') → b.get('refreshToken')"),
            SopStep("照搬完整 dex 真身（FM/o.y/FM/d.d/FM/d.a/C0/b.p），不逐字段猜、不自造格式门槛"),
        ),
        listOf("_ali_g_to_login", "pds_login_result", "refreshToken", "bizExt", "CONFIRMED"),
        "pan_shim.py:_ali_g_to_login(1361)/_cas_ali_poll(1397) · /tmp/ali_full_src.txt @SerializedName 铁证 · PROGRESS.md P0.57 · PROGRESS-old L640-644（P0.52/53/54 演进链：11参数→code双路→bizExt 深度递归）",
        "P0.54/57",
    ),
    SopEntry(
        "ALI-02", "阿里", "token 换取", "refresh 换 token 用 JSON body，不是 form",
        "授权确认后跳出但报 http_400（授权确认但未拿到登录态）。",
        "_cas_ali_exchange REF| 分支用 data=dict 发 form，真身用 jsonObject.toString() 发 JSON；真端点实测 form→InvalidContentType、JSON→格式层过。",
        listOf(
            SopStep("payload = json.dumps({'grant_type':'refresh_token','refresh_token':rt})",
                "headers={'Content-Type':'application/json', ...}"),
            SopStep("POST v2/account/token，落库 access_token=Bearer AT; refresh_token=RT 供取链"),
            SopStep("单测锁死 JSON 字符串 body + application/json + 端点，防 form 回归"),
        ),
        listOf("_cas_ali_exchange", "application/json", "json.dumps", "v2/account/token", "grant_type"),
        "pan_shim.py:_cas_ali_exchange(1456)/json.dumps(1477) · /tmp/ali_full_src.txt:765-767 · PROGRESS.md P0.58 · APK 知源-阿里扫码refresh换JSON版-debug",
        "P0.58",
    ),
    SopEntry(
        "ALI-03", "阿里", "轮询容错", "网络抖动是 WAIT 不是 ERR，别当终止信号",
        "阿里轮询报 URLError Software caused connection abort，UI 判「授权失败」。",
        "普通网络中断被 _cas_ali_poll 折叠成 ERR，其余四平台（百度/迅雷/光鸭/天翼）同类一律 WAIT。",
        listOf(
            SopStep("网络失败/非 JSON 改 WAIT 继续轮，靠 pollMax 超时兜底"),
            SopStep("参数错 ck 空仍 ERR，三态不折叠"),
            SopStep("单测新增网络抖动→WAIT 判据，64 项全绿"),
        ),
        listOf("_cas_ali_poll", "WAIT", "pollMax"),
        "pan_shim.py:_cas_ali_poll(1397) · test_dl_engine.py 第61项 · PROGRESS.md P0.51 · APK 知源-阿里扫码轮询容错版-debug",
        "P0.51",
    ),
    SopEntry(
        "ALI-04", "阿里", "列目录契约", "契约六层链一次对齐 + token 过期自愈按原文判定：不逐层挤牙膏",
        "阿里列目录连报六层错（401 过期→InvalidRequestJSONFormat→InvalidParameter.DriveId→NotFound→items:[]）；自愈代码写好真机却不触发。",
        "每轮只修当层挤牙膏；且单测 mock 全是 200+dict，从没覆盖「HTTP 401 + JSON body」真机形态（测试盲区，全绿但失败）；空 dict 被判空发无 body 而服务端要字面 '{}'。",
        listOf(
            SopStep("过期判定按服务端原文（_ALI_EXPIRED_CODES），支持 dict / 带「HTTP 401:」前缀的原始 body 两形态——原文是唯一判据（P0.72 L787）", expect = ""),
            SopStep("自愈链：refresh_token 换新写回 cred_store + 自动重试一次；无 refresh 明确提示重绑，不臆造（P0.71 L780）", expect = ""),
            SopStep("v2/user/get 发字面字符串 '{}'（哨兵：字面'{}'=发 b'{}'，空 dict=无 body，两种语义分开）（P0.73 L794）", expect = ""),
            SopStep("drive_id=POST /v2/user/get 响应的 default_drive_id——不是 sha256(user_id)（那是设备签名种子）、不是 open 平台 /adrive/v1.0/user/getDriveInfo（web 域名不认）（P0.74/75 L801/811）", expect = ""),
            SopStep("file/list 一次对齐完整契约：body 带 fields:\"*\"+缩略图字段，header 带 X-Device-Id(=sha256(user_id))/x-request-id/Referer——items:[] 直接原因是缺 fields（P0.76 L819）", expect = ""),
        ),
        listOf("_ali_token_expired", "_ALI_EXPIRED_CODES", "default_drive_id", "fields", "X-Device-Id"),
        "archive/pre-0.1/PROGRESS-old.md L780/787/794/801/811/819（P0.71~76）· pan_shim.py _ali_drive_id_ex/_ali_list_once",
        "P0.71~76",
    ),
)

/** 云盘板块二级分类：五态（用户 2026-11-27 拍板，取代旧的按平台分 tab）。规范真源见项目根 SOP编写规范.md。 */
private val CLOUD_STATES = listOf("登录态", "取链态", "下载态", "观看态", "账号权益态")

/** 每条云盘 SOP(30 条) → 所属态；新增条目必须在此登记，否则任何 tab 都看不到。判定问句见 SOP编写规范.md §一。 */
private val CLOUD_STATE_OF = mapOf(
    // 登录态 19：拿到/保住登录凭证
    "BD-01" to "登录态", "BD-02" to "登录态", "BD-03" to "登录态",
    "QK-01" to "登录态", "QK-04" to "登录态", "UC-01" to "登录态",
    "XL-01" to "登录态", "XL-02" to "登录态", "XL-04" to "登录态",
    "TY-01" to "登录态", "TY-02" to "登录态", "TY-03" to "登录态",
    "GY-01" to "登录态", "GY-02" to "登录态",
    "P123-01" to "登录态", "P123-02" to "登录态",
    "ALI-01" to "登录态", "ALI-02" to "登录态", "ALI-03" to "登录态",
    // 取链态 4：目录到直链（BD-04 能力表 / QK-03 取链 UA / XL-03 x_token / TY-04 取链签名）
    "BD-04" to "取链态", "QK-03" to "取链态", "XL-03" to "取链态", "TY-04" to "取链态",
    // 下载态 2：直链落地（BD-09 失败自愈 / UC-03 CDN 403 UA+query 对齐标准）
    "BD-09" to "下载态", "UC-03" to "下载态",
    // 账号权益态 6：账号信息/会员/容量
    "BD-05" to "账号权益态", "BD-06" to "账号权益态", "BD-07" to "账号权益态", "BD-08" to "账号权益态",
    "QK-02" to "账号权益态", "UC-02" to "账号权益态",
    // 观看态 1：BD-10 cmd_pan_link/Media3 App 内起播
    "BD-10" to "观看态",
)

private val ALL_CLOUD_SOPS = BAIDU_SOPS + QUARK_SOPS + UC_SOPS + XUNLEI_SOPS +
    TIANYI_SOPS + GUANGYA_SOPS + P123_SOPS + ALI_SOPS

/** 按态筛云盘 SOP；五态均有条目（观看态 BD-10）。 */
private fun sopsOfState(state: String): List<SopEntry> =
    ALL_CLOUD_SOPS.filter { CLOUD_STATE_OF[it.id] == state }

/** 宝藏首页板块 → SOP 列表。云盘板块内部按五态分 tab，其余板块直接列出。 */
/** 云盘领域 SOP 编写规范：内容由 SOP编写规范.md 同步（M1 单真源），可整条复制发给新模型照写。 */
private val SPEC_SOPS = listOf(
    SopEntry(
        "SPEC-CLOUD-01", "云盘", "编写规范", "云盘领域 SOP 编写规范（发给新模型即可照写）",
        "新模型接手不知道云盘 SOP 按什么分类、十字段怎么填、新增走哪几步。",
        "分类维度与字段约定散在代码里，没有单一可复制的真源；故把 SOP编写规范.md 全文要点固化为本条。",
        listOf(
            SopStep("【一·五态定义】云盘按修复手法分五态，不按网盘平台：登录态=扫码/账密/轮询/token/凭证完整性；取链态=列目录/fid/取链参数/UA/x_token；下载态=分片续传/鉴权头/后台Service/失败自愈；观看态=cmd_pan_link/Media3/播放器/预览；账号权益态=uinfo/vip_type/membership/容量。判定问句：这条修复动作落在哪一层，就归哪一态；二义时按动作层不按标题平台名（QK-04归登录态、XL-03归取链态）。"),
            SopStep("【二·现有31条归属】登录态19：BD-01/02/03、QK-01/04、UC-01、XL-01/02/04、TY-01/02/03、GY-01/02、P123-01/02、ALI-01/02/03；取链态4：BD-04、QK-03、XL-03、TY-04；下载态1：BD-09；观看态1：BD-10；账号权益态6：BD-05/06/07/08、QK-02、UC-02。"),
            SopStep("【三·新增6步】①定态（用判定问句，无归属先问用户不塞其他）→②定id（前缀BD-/QK-/UC-/XL-/TY-/GY-/P123-/ALI-+两位序号，不复用旧号）→③写SopEntry十字段齐全→④在CLOUD_STATE_OF登记态映射（漏登记=该条任何tab都看不到，硬check）→⑤在scripts/apply_sop.py的SOP_PATCHES加同id条目（ops逐字一致、marker用现存锚点保幂等）→⑥verify绿+gradle rc=0+解包验dex+更新PROGRESS.md。"),
            SopStep("【四·十字段】id/platform/domain/title/symptom/cause/steps/checks/evidence/fixedIn。platform必填且与五态正交：五态标修哪层、platform标修哪个盘；云盘条目填具体盘名(百度/夸克/UC/迅雷/天翼/光鸭/123/阿里)，通用条目填所属板块(账号/会员/下载/授权/工坊/更多)。前缀对照：BD→百度 QK→夸克 UC→UC XL→迅雷 TY→天翼 GY→光鸭 P123→123 ALI→阿里。"),
            SopStep("【五·出处与同步纪律】evidence必须写文件+行号/PROGRESS.md P0编号/交付APK名，指不回原处的标⚠️无出处（推测）（B-18）。TreasureScreen.kt的steps/checks与apply_sop.py的SOP_PATCHES一一对应，改一处必须同步两处。首页云盘角标=四平台条数之和，新增自动涨；五态tab是云盘内部二级筛选不改总数。分类规则变更先改SOP编写规范.md，再改CLOUD_STATES与CLOUD_STATE_OF，最后同步归属表。"),
        ),
        listOf("五态判定问句", "十字段齐全含platform", "CLOUD_STATE_OF登记", "apply_sop.py同步", "evidence可溯源"),
        "SOP编写规范.md §一~§五（全文真源） · PROGRESS.md P0.59/P0.60",
        "P0.61",
    ),
    SopEntry(
        "SPEC-02", "规范", "版本纪律", "版本三联动+末位+0.01：version.properties 单真源，release_check 机检",
        "版本号散在 build.gradle/线上清单/claim 多处手工改，漏一处 release_check FAIL 或线上清单对不上。",
        "多真源必然漂移；收敛到 version.properties 单真源（M1），build.gradle.kts 读取，步进规则固定末位+0.01。",
        listOf(
            SopStep("改版本只改 version.properties（M1 单真源），versionName/versionCode 两字段", expect = ""),
            SopStep("v0.2.21 起 versionName 末位 +0.01（0.2.21→0.2.22→…→0.2.30，不回退到 0.2.3），versionCode 每次 +1", expect = ""),
            SopStep("RELEASES 表顶加行（≥7 列）+ claims/vX.json 五项承诺，python3 verify/release_check.py 绿才算版本就绪", expect = ""),
        ),
        listOf("版本号唯一真源（M1）", "@verify/release_check.py::version"),
        "version.properties:1-6 · verify/release_check.py · PROGRESS.md:52/57",
        "v0.2.21",
    ),
)

private fun sopsOfBoard(board: String, state: String): List<SopEntry> = when (board) {
    "云盘" -> sopsOfState(state)
    "账号" -> ACCOUNT_SOPS
    "会员" -> MEMBER_SOPS
    "下载" -> DOWNLOAD_SOPS
    "授权" -> AUTH_SOPS
    "工坊" -> WORKSHOP_SOPS
    "规范" -> SPEC_SOPS
    "更多" -> MISC_SOPS
    else -> emptyList()
}

private val ALL_BOARDS = listOf("云盘", "账号", "会员", "下载", "授权", "工坊", "规范", "更多")

private fun copyText(ctx: Context, text: String, label: String) {
    val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
    cm.setPrimaryClip(ClipData.newPlainText(label, text))
    Toast.makeText(ctx, "$label 已复制", Toast.LENGTH_SHORT).show()
}

/** 整条 SOP 导出为 Markdown，贴给机器/他人可直接照抄执行。 */
private fun sopToMarkdown(s: SopEntry): String = buildString {
    appendLine("## ${s.id} ${s.title}（网盘：${s.platform} · ${s.domain} · 首次修复 ${s.fixedIn}）")
    appendLine()
    appendLine("**症状**：${s.symptom}")
    appendLine("**根因**：${s.cause}")
    appendLine()
    appendLine("### 操作步骤")
    s.steps.forEachIndexed { i, st ->
        appendLine("${i + 1}. ${st.text}")
        if (st.code.isNotBlank()) appendLine("```\n${st.code}\n```")
        if (st.expect.isNotBlank()) appendLine("   - 预期：${st.expect}")
    }
    appendLine()
    appendLine("### 一键修复（幂等，可重跑）")
    appendLine("```bash")
    appendLine(s.applyCmd)
    appendLine("```")
    appendLine("### 验证")
    appendLine("```bash")
    appendLine(s.verifyCmd)
    appendLine("```")
    appendLine("期望：${s.checkCount} 项断言全部 PASS")
    appendLine()
    appendLine("**证据锚点**：${s.evidence}")
}

/** 宝藏入口：图标格（仿中台 4 列），7 板块全部可点，角标显示各板块 SOP 条数。 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TreasureScreen(role: Role) {
    var level by remember { mutableIntStateOf(0) } // 0 入口 / 1 板块教程列表 / 2 详情
    var board by remember { mutableStateOf("云盘") }
    var cloudState by remember { mutableStateOf(CLOUD_STATES.first()) }
    var current by remember { mutableStateOf<SopEntry?>(null) }
    val list = sopsOfBoard(board, cloudState)
    // P0.62 系统返回键统一消费二级栈：详情→列表→入口，栈空才回退 tab
    if (level > 0) PageNavBack { level -= 1 }

    // 全局方向盘：详情页 ▲▼ 切上/下条 SOP；其余层 ▲▼ 滚页面。
    // ◀ 逐级回退（详情→列表→入口→上一 tab）；▶ 走全局 tab 前进栈。位置数据显示第几条。
    val idx = current?.let { list.indexOf(it) } ?: -1
    NavPadEffect(NavPadHub.Actions(
        label = if (level == 2 && idx >= 0) "${idx + 1}/${list.size}" else "SOP",
        up = if (level == 2 && list.isNotEmpty()) {
            { val k = if (idx <= 0) list.lastIndex else idx - 1; current = list[k] }
        } else ({ AppNav.scrollBy(-420) }),
        down = if (level == 2 && list.isNotEmpty()) {
            { val k = if (idx < 0 || idx >= list.lastIndex) 0 else idx + 1; current = list[k] }
        } else ({ AppNav.scrollBy(420) }),
        back = when (level) {
            2 -> { { level = 1 } }
            1 -> { { level = 0 } }
            else -> { { AppNav.back?.invoke() } }
        },
        forward = { AppNav.forward?.invoke() },
    ))

    // v0.7.63 宝藏页矩阵钻石+：入口可见但锁定——低档显示升级引导，不进知识库内容
    val treasureLocked = !RightsTable.can(role, "宝藏页")
    if (treasureLocked) {
        val nl = RightsTable.minRoleOf("宝藏页")?.let { PanelActions.roleLabel(it) } ?: "钻石"
        Column(Modifier.fillMaxWidth().padding(20.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text("🔒 SOP · 知识库", style = MaterialTheme.typography.titleMedium, color = T_PRIMARY)
            Spacer(Modifier.height(10.dp))
            Text("该板块需 $nl 及以上等级开放", style = MaterialTheme.typography.bodyMedium, color = T_GRAY)
            Spacer(Modifier.height(4.dp))
            Text("到「权益」页「授权码升级」输入授权码解锁", style = MaterialTheme.typography.bodySmall, color = T_GRAY)
        }
        return
    }
    when (level) {
        0 -> TreasureHome(onOpen = { board = it; level = 1 })
        1 -> CloudTutorialList(
            board = board,
            cloudState = cloudState,
            onCloudState = { cloudState = it },
            onOpen = { current = it; level = 2 },
            onBack = { level = 0 },
        )
        2 -> current?.let { SopDetailView(it, onBack = { level = 1 }) }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TreasureHome(onOpen: (String) -> Unit) {
    val ctx = LocalContext.current
    // 宝藏板块显示顺序：order 存板块名；业务打开按 label 原样传，重排不错位
    val treasureOrder = remember(VaultState.hiddenVersion) { OrderStore.read(ctx, "treasure", ALL_BOARDS) }
    Column(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 10.dp)) {
        Text("SOP · 知识库", style = MaterialTheme.typography.headlineSmall, color = T_PRIMARY)
        Spacer(Modifier.height(4.dp))
        Text("做 app 全过程留痕：症状/根因 → 步骤 → 脚本 → 验证 → 证据，可自查、可照抄、可溯源",
            style = MaterialTheme.typography.bodySmall, color = T_GRAY)
        Spacer(Modifier.height(16.dp))

        val tiles = listOf(
            Triple("☁", "云盘", ALL_CLOUD_SOPS.size),
            Triple("👤", "账号", ACCOUNT_SOPS.size), Triple("👑", "会员", MEMBER_SOPS.size),
            Triple("⬇", "下载", DOWNLOAD_SOPS.size), Triple("🔑", "授权", AUTH_SOPS.size),
            Triple("🛠", "工坊", WORKSHOP_SOPS.size), Triple("📐", "规范", SPEC_SOPS.size),
            Triple("＋", "更多", MISC_SOPS.size),
        )
        // D：一级板块图标统一走公共 IconTile，按中台样式每块配独立色
        val treasureTint = mapOf("云盘" to Color(0xFF8E6BB5), "账号" to Color(0xFF5B7FC7),
            "会员" to Color(0xFFB8860B), "下载" to Color(0xFF4A9D8E), "授权" to Color(0xFFC2185B),
            "工坊" to T_PRIMARY, "规范" to Color(0xFF7A7F9A), "更多" to T_PRIMARY)
        val tileList = orderedBy(treasureOrder, tiles, { it.second }, OrderStore.hiddenIds(ctx, "treasure"))
        tileList.chunked(4).forEach { row ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                row.forEach { (icon, label, count) ->
                    Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                        PanelCard(Modifier.fillMaxWidth().height(84.dp)
                            .reorderDrag(label, treasureOrder, { OrderStore.write(ctx, "treasure", treasureOrder) }, columns = 4, cellDp = 84, ns = "treasure")
                            .clickable { onOpen(label) }) {
                            IconTile(icon, "$label · $count 条", treasureTint[label] ?: T_PRIMARY, heightDp = 84)
                        }
                    }
                }
                repeat(4 - row.size) { Spacer(Modifier.weight(1f)) }
            }
            Spacer(Modifier.height(12.dp))
        }
        Spacer(Modifier.height(6.dp))
        val total = tiles.sumOf { it.third }
        Text("说明：全流程 $total 条 SOP 已入库——云盘(五态分类)/账号/会员/下载/授权/工坊/规范/更多；每条含操作步骤、一键脚本与验证断言。规范板块可整条复制发给新模型。",
            style = MaterialTheme.typography.bodySmall, color = T_GRAY)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun CloudTutorialList(
    board: String,
    cloudState: String,
    onCloudState: (String) -> Unit,
    onOpen: (SopEntry) -> Unit,
    onBack: () -> Unit,
) {
    val ctx = LocalContext.current
    // 五态 tab 显示顺序：order 存态名；业务筛选 sopsOfBoard(board, cloudState) 仍按态名，重排不错位
    val stateOrder = remember(VaultState.hiddenVersion) { OrderStore.read(ctx, "cloudstate", CLOUD_STATES) }
    Column(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 10.dp)) {
        Text("◀ 方向盘回退 · ▲▼ 切换 · ▶ 前进", fontSize = 11.sp, color = T_PRIMARY_LIGHT)
        Spacer(Modifier.height(8.dp))
        Text(board, style = MaterialTheme.typography.headlineSmall, color = T_PRIMARY)
        Spacer(Modifier.height(4.dp))
        Text("修复过程 SOP · 症状/根因 → 步骤 → 脚本 → 验证 → 证据",
            style = MaterialTheme.typography.bodySmall, color = T_GRAY)
        Spacer(Modifier.height(14.dp))

        if (board == "云盘") {
            Text("按修复环节分类（登录 → 取链 → 下载 → 观看 → 账号权益）",
                fontSize = 11.sp, color = T_PRIMARY_LIGHT)
            Spacer(Modifier.height(8.dp))
            // C：五态图标按中台样式彩色化，加 ns=cloudstate 启用长按拖顶部隐藏（密码箱可恢复）
            val stateIcon = mapOf("登录态" to "🔑", "取链态" to "🔗", "下载态" to "⬇",
                "观看态" to "▶", "账号权益态" to "👤")
            val stateTint = mapOf("登录态" to Color(0xFF8E6BB5), "取链态" to Color(0xFF5B7FC7),
                "下载态" to Color(0xFF4A9D8E), "观看态" to Color(0xFFB8860B), "账号权益态" to Color(0xFFC2185B))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                stateOrder.forEach { st ->
                    val sel = st == cloudState
                    Surface(color = if (sel) (stateTint[st] ?: T_PRIMARY) else Color(0xFFEEECF7),
                        shape = RoundedCornerShape(PanelTokens.RADIUS_DP.dp),
                        modifier = Modifier.reorderDrag(st, stateOrder, { OrderStore.write(ctx, "cloudstate", stateOrder) },
                            cellDp = 80, ns = "cloudstate").clickable { onCloudState(st) }) {
                        Row(Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            Text(stateIcon[st] ?: "★", fontSize = 15.sp,
                                color = if (sel) Color.White else T_GRAY)
                            Spacer(Modifier.width(4.dp))
                            Text(st, fontSize = 13.sp, color = if (sel) Color.White else T_GRAY,
                                fontWeight = if (sel) FontWeight.Bold else FontWeight.Normal)
                        }
                    }
                }
            }
            Spacer(Modifier.height(14.dp))
        }

        val boardList = sopsOfBoard(board, cloudState)
        if (boardList.isEmpty()) {
            Text("本分类暂无 SOP（观看态待补 cmd_pan_link / Media3 相关条目）",
                fontSize = 13.sp, color = T_GRAY)
        }
        boardList.forEach { sop ->
                PanelCard(Modifier.fillMaxWidth().clickable { onOpen(sop) }) {
                    Column(Modifier.fillMaxWidth().padding(14.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Surface(color = T_PRIMARY, shape = RoundedCornerShape(8.dp)) {
                                Text(sop.id, Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                                    fontSize = 11.sp, color = Color.White)
                            }
                            Spacer(Modifier.width(6.dp))
                            Surface(color = T_OK, shape = RoundedCornerShape(8.dp)) {
                                Text(sop.platform, Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                                    fontSize = 11.sp, color = Color.White)
                            }
                            Spacer(Modifier.width(10.dp))
                            Text(sop.domain, fontSize = 12.sp, color = T_PRIMARY_LIGHT, fontWeight = FontWeight.Bold)
                            Spacer(Modifier.weight(1f))
                            Surface(color = T_WARN, shape = RoundedCornerShape(8.dp),
                                modifier = Modifier.clickable { copyText(ctx, sop.applyCmd, "修复脚本") }) {
                                Text("脚本", Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                                    fontSize = 10.sp, color = Color.White)
                            }
                            Spacer(Modifier.width(6.dp))
                            Surface(color = T_PRIMARY, shape = RoundedCornerShape(8.dp),
                                modifier = Modifier.clickable { copyText(ctx, sopToMarkdown(sop), "SOP ${sop.id}") }) {
                                Text("复制", Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                                    fontSize = 10.sp, color = Color.White)
                            }
                        }
                        Spacer(Modifier.height(8.dp))
                        Text(sop.title, style = MaterialTheme.typography.titleSmall, color = Color(0xFF1A1A2E))
                        Spacer(Modifier.height(4.dp))
                        Text(sop.symptom, style = MaterialTheme.typography.bodySmall,
                            color = T_GRAY, maxLines = 2)
                        Spacer(Modifier.height(6.dp))
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text("首次修复 ${sop.fixedIn} · ${sop.checkCount} 项验证",
                                fontSize = 10.sp, color = T_PRIMARY_LIGHT)
                        }
                    }
                }
                Spacer(Modifier.height(10.dp))
            }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun SopDetailView(sop: SopEntry, onBack: () -> Unit) {
    val ctx = LocalContext.current
    Column(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 10.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("◀ 回列表 · ▲▼ 上下篇", fontSize = 11.sp, color = T_PRIMARY_LIGHT)
            Spacer(Modifier.weight(1f))
            Text("复制整条", fontSize = 12.sp, color = T_PRIMARY,
                modifier = Modifier.clickable { copyText(ctx, sopToMarkdown(sop), "SOP ${sop.id}") })
        }
        Spacer(Modifier.height(12.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Surface(color = T_PRIMARY, shape = RoundedCornerShape(8.dp)) {
                Text(sop.id, Modifier.padding(horizontal = 8.dp, vertical = 3.dp), fontSize = 11.sp, color = Color.White)
            }
            Spacer(Modifier.width(6.dp))
            Surface(color = T_OK, shape = RoundedCornerShape(8.dp)) {
                Text(sop.platform, Modifier.padding(horizontal = 8.dp, vertical = 3.dp), fontSize = 11.sp, color = Color.White)
            }
            Spacer(Modifier.width(10.dp))
            Text("${sop.domain} · 首次修复 ${sop.fixedIn}", fontSize = 12.sp,
                color = T_PRIMARY_LIGHT, fontWeight = FontWeight.Bold)
        }
        Spacer(Modifier.height(8.dp))
        Text(sop.title, style = MaterialTheme.typography.titleLarge, color = Color(0xFF1A1A2E))
        Spacer(Modifier.height(14.dp))

        // ① 症状 / 根因
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.fillMaxWidth().padding(14.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("① 症状与根因", style = MaterialTheme.typography.titleSmall,
                        color = T_PRIMARY, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                    Surface(color = T_PRIMARY, shape = RoundedCornerShape(8.dp),
                        modifier = Modifier.clickable {
                            copyText(ctx, "症状：${sop.symptom}\n根因：${sop.cause}", "症状与根因")
                        }) {
                        Text("复制", Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                            fontSize = 10.sp, color = Color.White)
                    }
                }
                Spacer(Modifier.height(6.dp))
                Text("症状：${sop.symptom}", style = MaterialTheme.typography.bodySmall, color = Color(0xFF3A3A50))
                Spacer(Modifier.height(4.dp))
                Text("根因：${sop.cause}", style = MaterialTheme.typography.bodySmall, color = Color(0xFF3A3A50))
            }
        }
        Spacer(Modifier.height(12.dp))

        // ② 操作步骤
        Text("② 操作步骤（照着改）", style = MaterialTheme.typography.titleSmall,
            color = T_PRIMARY, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(8.dp))
        sop.steps.forEachIndexed { i, st ->
            PanelCard(Modifier.fillMaxWidth()) {
                Column(Modifier.fillMaxWidth().padding(12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Surface(color = T_PRIMARY, shape = RoundedCornerShape(50)) {
                            Text("${i + 1}", Modifier.padding(horizontal = 9.dp, vertical = 2.dp),
                                fontSize = 11.sp, color = Color.White, fontWeight = FontWeight.Bold)
                        }
                        Spacer(Modifier.width(8.dp))
                        Text(st.text, style = MaterialTheme.typography.bodySmall,
                            color = Color(0xFF1A1A2E), modifier = Modifier.weight(1f))
                    }
                    if (st.code.isNotBlank()) {
                        Spacer(Modifier.height(8.dp))
                        CodeBlock(st.code, ctx)
                    }
                    if (st.expect.isNotBlank()) {
                        Spacer(Modifier.height(6.dp))
                        Text("✓ 预期：${st.expect}", fontSize = 11.sp, color = T_OK)
                    }
                }
            }
            Spacer(Modifier.height(8.dp))
        }

        // ③ 一键修复脚本
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.fillMaxWidth().padding(14.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("③ 一键修复脚本", style = MaterialTheme.typography.titleSmall,
                        color = T_PRIMARY, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                    Surface(color = T_OK, shape = RoundedCornerShape(8.dp),
                        modifier = Modifier.clickable { copyText(ctx, sop.applyCmd, "修复脚本") }) {
                        Text("幂等 ✓", Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                            fontSize = 10.sp, color = Color.White)
                    }
                }
                Spacer(Modifier.height(8.dp))
                CodeBlock(sop.applyCmd, ctx)
                Spacer(Modifier.height(6.dp))
                Text("在项目根执行；已应用则跳过，绝不重复插入。已有 .sop.bak 备份。",
                    fontSize = 10.sp, color = T_GRAY)
            }
        }
        Spacer(Modifier.height(12.dp))

        // ④ 验证
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.fillMaxWidth().padding(14.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("④ 验证（命令 + 期望）", style = MaterialTheme.typography.titleSmall,
                        color = T_PRIMARY, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                    Surface(color = T_PRIMARY, shape = RoundedCornerShape(8.dp),
                        modifier = Modifier.clickable {
                            copyText(ctx, "验证命令：${sop.verifyCmd}\n期望：${sop.checkCount} 项断言全部 PASS\n断言：${sop.checks.joinToString(" · ")}", "验证")
                        }) {
                        Text("复制", Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                            fontSize = 10.sp, color = Color.White)
                    }
                }
                Spacer(Modifier.height(8.dp))
                CodeBlock(sop.verifyCmd, ctx)
                Spacer(Modifier.height(6.dp))
                Text("期望：${sop.checkCount} 项断言全部 PASS", fontSize = 11.sp, color = T_OK)
                Spacer(Modifier.height(4.dp))
                Text("断言：${sop.checks.joinToString(" · ")}", fontSize = 10.sp, color = T_CODE_FG)
            }
        }
        Spacer(Modifier.height(12.dp))

        // ⑤ 证据锚点
        PanelCard(Modifier.fillMaxWidth()) {
            Column(Modifier.fillMaxWidth().padding(14.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("⑤ 证据锚点", style = MaterialTheme.typography.titleSmall,
                        color = T_PRIMARY_LIGHT, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                    Surface(color = T_PRIMARY, shape = RoundedCornerShape(8.dp),
                        modifier = Modifier.clickable { copyText(ctx, sop.evidence, "证据锚点") }) {
                        Text("复制", Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                            fontSize = 10.sp, color = Color.White)
                    }
                }
                Spacer(Modifier.height(6.dp))
                Text(sop.evidence, style = MaterialTheme.typography.bodySmall, color = Color(0xFF3A3A50))
            }
        }
        Spacer(Modifier.height(10.dp))
        Text("数据文件：scripts/apply_sop.py（SOP_PATCHES 表）· 本页步骤与脚本表一一对应",
            fontSize = 10.sp, color = T_GRAY)
    }
}

@Composable
private fun CodeBlock(code: String, ctx: Context) {
    Surface(color = T_CODE_BG, shape = RoundedCornerShape(8.dp),
        modifier = Modifier.fillMaxWidth().clickable { copyText(ctx, code, "代码") }) {
        Column(Modifier.padding(10.dp)) {
            Text(code, fontFamily = FontFamily.Monospace, fontSize = 10.sp,
                color = T_CODE_FG, lineHeight = 15.sp)
            Spacer(Modifier.height(4.dp))
            Text("⧉ 点按复制", fontSize = 9.sp, color = Color(0xFF9B8AE8))
        }
    }
}
