#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
能力表三端同源 fixture（v0.4.0）：验证 capabilities.json 的判定语义 + shim 查表函数行为。
Python 侧复刻 Kotlin CapabilityGate.mode 的判定，确保两端对同一张表得出同一结论。

覆盖：
  T1 能力表结构合法（三态齐全、五平台、十二动作）
  T2 shim set_capabilities 注入 + _cap_mode 查表（native/web 正确）
  T3 baidu 分享/新建 native（新建 v0.7.52 接 web 契约真身，T6 校验 shim 不空转）
  T4 xunlei 写 web、未知平台 fail-closed web
  T5 _write_guard 三态语义（native 放行 / web 返回 WEB| 非 ERR| 硬禁）
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if "--selftest" in sys.argv:
    sys.path.insert(0, os.path.join(ROOT, "verify"))
    from _selftest_lib import dual
    def _bad(d):
        p = d + "/app/src/main/assets/rules/harvest/capabilities.json"
        s = open(p, encoding="utf-8").read()
        s = s.replace('"native",\n  "web",\n  "guide"', '"native",\n  "web",\n  "GUIDE"', 1)
        open(p, "w", encoding="utf-8").write(s)
    sys.exit(dual(__file__, [
        ("app/src/main/assets/rules/harvest/capabilities.json", "app/src/main/assets/rules/harvest/capabilities.json"),
        ("app/src/main/python/pan_shim.py", "app/src/main/python/pan_shim.py"),
    ], _bad, expect_good=0))

CAP = os.path.join(ROOT, "app", "src", "main", "assets", "rules", "harvest", "capabilities.json")
SHIM = os.path.join(ROOT, "app", "src", "main", "python", "pan_shim.py")

fails = []
total = 0
def ck(cond, label):
    global total
    total += 1
    print(("  OK  " if cond else "  FAIL") + " " + label)
    if not cond:
        fails.append(label)

# T1 结构
data = json.load(open(CAP, encoding="utf-8"))
ck(data.get("modes") == ["native", "web", "guide"], "T1 modes 三态齐全")
ck(len(data.get("platforms", {})) >= 4, "T1 平台 >=4（quark/uc/baidu/xunlei）")
ck(len(data.get("actions", [])) == 15, "T1 动作 15 项（v0.4.3 +压缩/解压；v0.7.95 +转存）")
plats = data["platforms"]

# T2/T3/T4 复刻 Kotlin mode 判定
def mode(platform, act):
    row = plats.get(platform) or plats.get("__default__") or {}
    return row.get(act, "web")

ck(mode("quark", "重命名") == "native", "T2 quark 重命名 native")
ck(mode("quark", "上传") == "native", "T2 quark 上传 native")
ck(mode("uc", "新建文件夹") == "native", "T2 uc 新建 native")
ck(mode("baidu", "创建分享") == "native", "T3 baidu 分享 native（v0.1.6 已取证契约）")
ck(mode("baidu", "新建文件夹") == "native", "T3 baidu 新建 native（v0.7.52 web 契约真身）")
ck(mode("baidu", "上传") == "web", "T3 baidu 上传 web 降级")
ck(mode("xunlei", "删除") == "web", "T4 xunlei 删除 web 降级")
ck(mode("ali_未登记", "上传") == "web", "T4 未知平台 fail-closed web")

# T5 直接在 shim 命名空间跑查表函数（不触发 pan.py 真身初始化）
ns = {}
src = open(SHIM, encoding="utf-8").read()
# 抽取 set_capabilities / _cap_mode / _write_guard 三个纯函数定义段
start = src.index("def set_capabilities")
end = src.index("def _ck_of", start)
seg = src[start:end]
seg = "import json\n_CAPABILITIES = None\n" + seg
exec(compile(seg, "shim_caps", "exec"), ns)
r = ns["set_capabilities"](json.dumps(data, ensure_ascii=False))
ck(r.startswith("ok"), "T5 set_capabilities 注入成功")
ck(ns["_cap_mode"]("quark", "上传") == "native", "T5 shim quark 上传 native")
ck(ns["_cap_mode"]("baidu", "新建文件夹") == "native", "T5 shim baidu 新建 native")
ck(ns["_cap_mode"]("未知", "删除") == "web", "T5 shim 未知平台 fail-closed web")
plat, err = ns["_write_guard"]("quark", "上传")
ck(plat == "quark" and err is None, "T5 _write_guard native 放行")
plat, err = ns["_write_guard"]("baidu", "新建文件夹")
ck(plat == "baidu" and err is None, "T5 _write_guard baidu 新建 native 放行")
plat, err = ns["_write_guard"]("xunlei", "新建文件夹")
ck(plat is None and err.startswith("WEB|"), "T5 _write_guard web 返回 WEB| 降级（非硬禁 ERR|）")

# T6 百度新建真身契约锚点：入口分流 + web 契约全字段，防"表开 native、shim 没真身"
_src_mkdir = src[src.index("def cmd_pan_mkdir"):]
_src_mkdir = _src_mkdir[:_src_mkdir.index("\ndef ")] if "\ndef " in _src_mkdir else _src_mkdir
ck("if plat == 'baidu':" in _src_mkdir and "_baidu_mkdir(" in _src_mkdir, "T6 shim 入口接百度新建分流")
_bd = src[src.index("def _baidu_mkdir"):]
_bd = _bd[:_bd.index("\ndef ")] if "\ndef " in _bd else _bd
# v0.7.53：真机 errno=2 根因=用错 opera=mkdir；正解 /api/create?a=commit + 完整 path
for _frag in ('/api/create?a=commit', 'channel=chunlei', 'web=1', 'app_id=250528',
              'bdstoken=', 'clienttype=0', "'isdir': '1'", "'block_list'", "base + '/' + name"):
    ck(_frag in _bd, "T6 百度新建契约 " + _frag)

# T7 动态契约：注入表后真调 cmd_pan_mkdir，验证分流/URL/body/errno/根目录归一，防 shim 空转
_nsd = {'json': json, '_ready': lambda: True,
        '_write_guard': lambda p, a: (p, None), '_ck_of': lambda p, a: 'CK',
        '_fid': lambda x: x, '_load_ck': lambda p: 'BDUSS=REAL',
        '_baidu_bdstoken': lambda ck: 'BT123', '_baidu_errno_hint': lambda e: 'errno提示',
        '_baidu_root_fix': lambda d: '/' if (d or '').strip() in ('', '0', 'root', '/') else d.strip()}
_rec = {}
class _FakePan:
    @staticmethod
    def _baidu_req(url, ck, data=None, timeout=20):
        _rec['url'] = url; _rec['data'] = data; return {'errno': 0}
    @staticmethod
    def _pan_req(path, data, platform=None, cookie=None):
        return True, {'status': 200, 'data': {'fid': 'F1'}}
_nsd['_pan'] = _FakePan
_seg2 = src[src.index("def _baidu_mkdir"):src.index("def cmd_pan_share(")]
exec(compile(_seg2, "shim_mkdir", "exec"), _nsd)
_res = _nsd['cmd_pan_mkdir']('/轻听', '新目录', 'baidu')
ck(_res == 'ok|新目录', "T7 百度新建入口分流到真身并返回 ok")
ck(_rec['url'].startswith('https://pan.baidu.com/api/create?a=commit'), "T7 百度新建 URL 契约（/api/create）")
ck('channel=chunlei&web=1&app_id=250528&bdstoken=BT123&clienttype=0' in _rec['url'], "T7 百度新建参数契约")
# 关键：path 必须是含新名的完整路径（v0.7.52 传父目录导致 errno=2）
ck(_rec['data']['path'] == '/轻听/新目录', "T7 百度新建 path=完整路径（防 errno=2 回归）")
ck(str(_rec['data']['isdir']) == '1', "T7 百度新建 isdir=1")
ck(str(_rec['data']['block_list']) == '[]', "T7 百度新建 block_list=[]")
# 根目录归一：'0' → '/新名' 不出双斜杠
_nsd['cmd_pan_mkdir']('0', '根新目录', 'baidu')
ck(_rec['data']['path'] == '/根新目录', "T7 百度新建根目录归一（无双斜杠）")
_FakePan._baidu_req = staticmethod(lambda *a, **k: {'errno': 2})
_ers = _nsd['cmd_pan_mkdir']('/轻听', 'x', 'baidu')
ck(_ers.startswith('ERR|百度新建文件夹被拒: errno=2'), "T7 百度新建 errno=2 不吞码（真机那次）")

if fails:
    print(f"capability_check：FAIL {len(fails)} 项")
    sys.exit(1)
print(f"capability_check：PASS {total}/{total} 三端同源语义一致")
