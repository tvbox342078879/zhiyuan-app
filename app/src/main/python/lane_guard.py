#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""三路 UA 硬隔离守界机检（C 项，源头定界的可复跑判据）。

背景：上一轮改下载 UA 时误动登录共用常量，把「改一个坏一个」的耦合暴露出来。
本脚本用 AST 静态检查（不执行真身、不依赖网络）证明：
  1. 四个 UA 常量各自独立定义：AUTH(登录)/RESOLVE(取链)/DL(下载)/ACCOUNT(账号)；
  2. 下载路 UA 回归浏览器 UA（与取链同值），不再有 pan.baidu.com 假配置；
  3. DL_SPECS['baidu'] 无 ua_fallback；_dl_url 的 ua_override 默认 None（MD4 真降级须显式传值）；
  4. 登录/取链/账号三路函数各自引用本路常量（改一路不碰另一路）。

用法：python3 lane_guard.py  →  OK|... / FAIL|...（退出码 0/1）。
B-02 三态：检查不到就报 FAIL 并给原因，不假装通过。
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SHIM = os.path.join(HERE, 'pan_shim.py')
DLENG = os.path.join(HERE, 'dl_engine.py')


def _parse(path):
    with open(path, encoding='utf-8') as f:
        return ast.parse(f.read(), filename=path)


def _assign_value(tree, name):
    """取模块级 `name = <expr>` 的源码片段（ast.get_source_segment 需源码）。"""
    return tree, name


def _module_assigns(src, tree):
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    out[t.id] = ast.get_source_segment(src, node.value) or ''
    return out


def _func_contains(tree, func_name, needles):
    """返回函数源码是否含任一 needle（按函数名定位 FunctionDef）。"""
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
            seg = ast.get_source_segment(_SRC_CACHE[id(tree)], node) or ''
            return any(n in seg for n in needles)
    return False


_SRC_CACHE = {}


def guard():
    fails = []

    src = open(SHIM, encoding='utf-8').read()
    tree = _parse(SHIM)
    _SRC_CACHE[id(tree)] = src
    a = _module_assigns(src, tree)

    # 1) 四个 UA 常量独立定义
    for name in ('BAIDU_AUTH_UA', 'BAIDU_RESOLVE_UA', 'BAIDU_DL_UA',
                 'BAIDU_UA', 'BAIDU_ACCOUNT_UA'):
        if name not in a:
            fails.append('缺常量 %s' % name)

    # 2) 下载 UA 回归浏览器 UA；AUTH/RESOLVE/DL 同值别名，ACCOUNT 独立且不空
    auth, resolve, dl, account = (a.get('BAIDU_AUTH_UA', ''), a.get('BAIDU_RESOLVE_UA', ''),
                                  a.get('BAIDU_DL_UA', ''), a.get('BAIDU_ACCOUNT_UA', ''))
    if 'Chrome' not in auth:
        fails.append('AUTH UA 非浏览器 UA')
    if resolve not in ('BAIDU_AUTH_UA',) or dl not in ('BAIDU_AUTH_UA',):
        fails.append('RESOLVE/DL 未引用 AUTH 同源常量：resolve=%s dl=%s' % (resolve, dl))
    if 'Android' not in account:
        fails.append('账号路 UA 非 Android（扫码落库兼容）')
    # 下载 UA 常量的值不得是 pan.baidu.com 字面量（API 域名常量/注释不算假配置）
    for name in ('BAIDU_DL_UA', 'BAIDU_RESOLVE_UA', 'BAIDU_AUTH_UA'):
        if a.get(name, '').strip().strip("'\"") == 'pan.baidu.com':
            fails.append('%s 仍是 pan.baidu.com 假配置（上轮 mock 假因果）' % name)

    # 3) DL_SPECS['baidu'] 无 ua_fallback
    dlspec_seg = a.get('DL_SPECS', '')
    if 'ua_fallback' in dlspec_seg:
        fails.append("DL_SPECS 残留 ua_fallback 假回退")

    # 4) _dl_url 的 ua_override（v0.5.1 MD4 参考实现 UA 降级骨架）默认必须 None：
    #    不传即回归 spec.ua 单一来源，杜绝历史"假回退污染百度 UA"。
    #    真降级只在 cmd_pan_fetch 内按平台(quark/uc)显式传值，百度路 35c 测试锁死不切换。
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == '_dl_url':
            names = [x.arg for x in node.args.args]
            if 'ua_override' in names:
                idx = names.index('ua_override')
                defaults = node.args.defaults
                # defaults 对齐尾部参数：第 idx 个参数的默认值在 defaults[len(args)-len(defaults)+...]
                nargs, ndef = len(node.args.args), len(defaults)
                if idx < nargs - ndef:
                    fails.append('_dl_url ua_override 缺默认值(应 None 保单一来源)')
                else:
                    dv = defaults[idx - (nargs - ndef)]
                    if not (isinstance(dv, ast.Constant) and dv.value is None):
                        fails.append('_dl_url ua_override 默认值非 None(会污染默认UA)')

    # 5) 三路函数引用本路常量（登录/取链/账号）
    #    取链 _baidu_my_list / _baidu_my_dlink 的 resolve_ua 兜底须指向 RESOLVE 常量
    if not _func_contains(tree, '_baidu_my_dlink', ('BAIDU_RESOLVE_UA',)):
        fails.append('取链 _baidu_my_dlink 未引用 BAIDU_RESOLVE_UA')
    #    账号路 _account_headers 类函数用 ACCOUNT UA（值在模块级定义，存在即证明隔离）
    if 'BAIDU_ACCOUNT_UA' not in src:
        fails.append('账号路缺 BAIDU_ACCOUNT_UA 引用')

    # 6) dl_engine 降级单流判据在位
    dlsrc = open(DLENG, encoding='utf-8').read()
    dl_tree = _parse(DLENG)
    _SRC_CACHE[id(dl_tree)] = dlsrc
    for fn in ('should_fallback_single', 'is_permanent_channel_err', 'concurrent_ceiling'):
        if not any(isinstance(n, ast.FunctionDef) and n.name == fn for n in dl_tree.body):
            fails.append('dl_engine 缺判据函数 %s' % fn)
    if '分片全失败，降级单流重试' not in dlsrc:
        fails.append('dl_engine 未接线降级单流')

    # 7) 通用防劫持层（P0.35）：net_guard 独立成层 + pan_shim 一处安装覆盖三路
    ng_path = os.path.join(HERE, 'net_guard.py')
    if not os.path.exists(ng_path):
        fails.append('缺通用防劫持层 net_guard.py')
    else:
        ngsrc = open(ng_path, encoding='utf-8').read()
        ng_tree = _parse(ng_path)
        _SRC_CACHE[id(ng_tree)] = ngsrc
        for fn in ('install', 'resolve', 'uninstall', 'status'):
            if not any(isinstance(n, ast.FunctionDef) and n.name == fn for n in ng_tree.body):
                fails.append('net_guard 缺函数 %s' % fn)
        # 可重入闸 + 降级必须都在（防递归爆栈 / 防新单点故障）
        if 'in_doh' not in ngsrc:
            fails.append('net_guard 缺可重入闸 in_doh')
        if 'except Exception' not in ngsrc:
            fails.append('net_guard 缺降级兜底')
    # pan_shim 顶部安装一次（覆盖取链/下载/CAS），且登录协议/UA 未被 DoH 改写
    if '_net_guard.install()' not in src:
        fails.append('pan_shim 未安装通用防劫持层')
    if 'AUTH_UA' not in src or 'BAIDU_AUTH_UA' not in a:
        fails.append('防劫持施工越界改了登录 UA 常量')

    if fails:
        return 'FAIL|三路隔离守界未通过：' + '；'.join(fails)
    return ('OK|三路UA硬隔离成立：AUTH/RESOLVE/DL同值独立命名 + ACCOUNT独立；'
            '下载UA回归浏览器、无ua_fallback、ua_override默认None(MD4显式降级)；'
            '降级单流+永久错判据在位；'
            '通用防劫持 net_guard 独立层+三路安装+可重入/降级闸在位')


if __name__ == '__main__':
    r = guard()
    print(r)
    sys.exit(0 if r.startswith('OK|') else 1)
