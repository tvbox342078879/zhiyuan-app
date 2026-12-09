#!/usr/bin/env python3
"""iAn 构建提速：环境持久化 + 单 ABI 开关 + 原地 wheel（幂等，默认只出 diff 不改文件）。

用法:
  python3 build_fast_setup.py --repo /tmp/zy              # 只看：体检 + 要改什么（不改文件）
  python3 build_fast_setup.py --repo /tmp/zy --apply      # 真改（先备份 .bak）
  python3 build_fast_setup.py --repo /tmp/zy --apply --with-wheel   # 连 pypdf 本地 wheel 一起接

体检四项（任何一项红，构建都会"慢 + 白等"）:
  E1 local.properties 存在且 irelease.key.dir / irelease.cert.fp 齐全（被 .gitignore 忽略，容器一重建就丢）
  E2 CHAQ_PYTHON 指向的 python3.11 真存在（build.gradle.kts 硬编码 /root/.pyenv/…，缺了配置期就炸）
  E3 签名密钥 jks 存在（irelease.key.dir/irelease.jks）
  E4 GRADLE_USER_HOME 是否在持久卷（在 /tmp 等于每次首次构建）

改了哪两处（都在 app/build.gradle.kts，只碰构建配置，不碰业务代码）:
  A1 ndk.abiFilters → 支持 -PsingleAbi 只打 arm64-v8a（Chaquopy 少装一轮 Python）
  A2 chaquopy.pip → 接 app/pywheels 本地 wheel（--with-wheel 才改，断网也能编）
"""
import argparse, os, re, shutil, sys

NDK_OLD = '''        ndk {
            abiFilters += listOf("arm64-v8a", "armeabi-v7a")
        }'''
NDK_NEW = '''        // 出包提速：-PsingleAbi 只打 arm64-v8a（Chaquopy 少装一轮 Python，省一半 Python 段耗时）
        // release 不带该参数时仍双架构，兼容不改
        ndk {
            abiFilters += if (project.hasProperty("singleAbi")) listOf("arm64-v8a")
                         else listOf("arm64-v8a", "armeabi-v7a")
        }'''

PIP_OLD = '''        pip { install("pypdf==3.17.4") }'''
PIP_NEW = '''        pip {
            install("pypdf==3.17.4")
            // 本地 wheel 优先：app/pywheels/ 放 pypdf-3.17.4-py2.py3-none-any.whl
            // 默认 --no-index（断网可编、快速失败）；加 -PpipOnline 才回退联网
            options(*if (project.hasProperty("pipOnline"))
                arrayOf("--find-links", "pywheels")
                else arrayOf("--no-index", "--find-links", "pywheels"))
        }'''


def read(path):
    try:
        return open(path, encoding='utf-8').read()
    except Exception:
        return None


def check_env(repo):
    rows = []
    lp = os.path.join(repo, 'local.properties')
    props = {}
    if os.path.isfile(lp):
        for line in open(lp, encoding='utf-8'):
            if '=' in line and not line.strip().startswith('#'):
                k, v = line.split('=', 1)
                props[k.strip()] = v.strip()
    need = ['irelease.key.dir', 'irelease.cert.fp']
    miss = [k for k in need if not props.get(k)]
    if not os.path.isfile(lp):
        rows.append(('E1', 'BLOCK', 'local.properties 不存在——gradle 配置期会直接 error() 退出（先跑 verify/cert_fp.py 生成）'))
    elif miss:
        rows.append(('E1', 'BLOCK', 'local.properties 缺 %s——配置期直接报错，白等' % '/'.join(miss)))
    else:
        rows.append(('E1', 'PASS', 'local.properties 两项齐'))

    kd = props.get('irelease.key.dir')
    jks = os.path.join(kd, 'irelease.jks') if kd else None
    if not jks:
        rows.append(('E3', 'UNKNOWN', 'irelease.key.dir 未配，无法核 jks'))
    elif not os.path.isfile(os.path.abspath(os.path.join(repo, jks))):
        rows.append(('E3', 'BLOCK', '签名密钥不存在: %s——debug 构建也要它（C53 壳验签），丢了就编不出包' % jks))
    else:
        rows.append(('E3', 'PASS', '签名密钥存在'))

    py = os.environ.get('CHAQ_PYTHON') or '/root/.pyenv/versions/3.11.1/bin/python3.11'
    if not os.path.isfile(py):
        rows.append(('E2', 'BLOCK', 'CHAQ_PYTHON 不存在: %s——Chaquopy 配置期就失败或转去下载 buildPython' % py))
    else:
        rows.append(('E2', 'PASS', 'CHAQ_PYTHON=%s' % py))

    guh = os.environ.get('GRADLE_USER_HOME') or os.path.expanduser('~/.gradle')
    volatile = guh.startswith('/tmp') or '/tmp/' in guh
    if volatile:
        rows.append(('E4', 'BLOCK', 'GRADLE_USER_HOME=%s 在易失位置——容器重建即首次构建，缓存等于没开' % guh))
    else:
        rows.append(('E4', 'PASS', 'GRADLE_USER_HOME=%s' % guh))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='.')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--with-wheel', action='store_true')
    a = ap.parse_args()

    repo = os.path.abspath(a.repo)
    print('== 环境体检（E1–E4）==')
    bad = 0
    for s, st, d in check_env(repo):
        print('%-3s %-7s %s' % (s, st, d))
        bad += (st == 'BLOCK')

    bg = os.path.join(repo, 'app/build.gradle.kts')
    txt = read(bg)
    if txt is None:
        print('\n找不到 %s' % bg)
        sys.exit(1)

    print('\n== 构建配置（A1–A2）==')
    changed = False
    if NDK_OLD in txt:
        print('A1 待改  abiFilters 单 ABI 开关（-PsingleAbi）')
        if a.apply:
            txt = txt.replace(NDK_OLD, NDK_NEW)
            changed = True
    else:
        print('A1 已是目标形态或结构不符，跳过（当前匹配不到原文）')

    if a.with_wheel:
        if PIP_OLD in txt:
            print('A2 待改  pip 接 app/pywheels 本地 wheel')
            if a.apply:
                txt = txt.replace(PIP_OLD, PIP_NEW)
                changed = True
                whl = os.path.join(repo, 'app/pywheels')
                if not os.path.isdir(whl):
                    if a.apply:
                        os.makedirs(whl, exist_ok=True)
                    print('  已建 %s ——需放入 pypdf-3.17.4-py2.py3-none-any.whl' % whl)
        else:
            print('A2 已是目标形态或结构不符，跳过')
    else:
        print('A2 未请求（加 --with-wheel 才接本地 wheel）')

    if a.apply and changed:
        shutil.copy2(bg, bg + '.bak')
        open(bg, 'w', encoding='utf-8').write(txt)
        print('\n已改并备份: %s (原文件 .bak)' % bg)
    elif a.apply:
        print('\n无需改动')
    else:
        print('\n（只体检，未改文件；加 --apply 才写入）')

    print('\n== 建议的构建调用方式 ==')
    print('  export GRADLE_USER_HOME=/workspace/.gradle          # 持久卷，别放 /tmp')
    print('  ./gradlew :app:compileDebugKotlin --console=plain   # 只验编译，不碰 Chaquopy/dex/签名')
    print('  ./gradlew :app:assembleDebug -PsingleAbi --console=plain  # 真出包时单架构')
    sys.exit(0 if bad == 0 else 1)


if __name__ == '__main__':
    main()
