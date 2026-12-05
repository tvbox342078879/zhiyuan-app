"""网盘凭证仓库：把 cookie 写进 app 私有目录下的 ~/.codebuddy/，
与 pan.py 真身 _load_pan_cookie 读同一路径，真身可直接读到，零改动。

权限：文件 600，只存本 app 私有目录；cookie 绝不上报、绝不出网。
接口（供 Kotlin 通过 PythonBridge 字符串调用）：
  save(platform, cookie) -> ok|... / ERR|...
  has(platform)          -> yes / no
  list_all()             -> platform|yes|no 逐行
  clear(platform)        -> ok|...
"""
import os
import stat

_BASE = os.path.expanduser('~/.codebuddy')
_FILES = {
    'quark': '.quark_cookie',
    'uc': '.uc_cookie',
    'xunlei': '.xunlei_cookie',
    'baidu': '.baidu_cookie',
    # P0.36 预留凭证槽位：取链已接入，登录通道未接通（文件不存在即未绑定，零影响）。
    '123': '.123_cookie',
    '115': '.115_cookie',
    '139': '.139_cookie',
    'guangya': '.guangya_cookie',
    'lanzou': '.lanzou_cookie',
    'ilanzou': '.ilanzou_cookie',
    # P0.39 天翼/阿里：dex 取证可函数级还原，凭证需 accessToken+Cookie（阿里首登依赖第三方中转）。
    'tianyi': '.tianyi_cookie',
    'ali': '.ali_cookie',
}
_PLATS = ('quark', 'baidu', 'xunlei', 'uc',
          '123', '115', '139', 'guangya', 'lanzou', 'ilanzou', 'tianyi', 'ali')


def _path(plat):
    name = _FILES.get(plat or '', '.%s_cookie' % plat)
    return os.path.join(_BASE, name)


def save(plat, cookie):
    cookie = (cookie or '').strip()
    if not cookie:
        return 'ERR|cookie 为空，未保存'
    try:
        os.makedirs(_BASE, exist_ok=True)
        p = _path(plat)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(cookie)
        os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)  # 600
        return 'ok|%s 登录态已保存（%d 字节，仅本机私有目录）' % (plat, len(cookie))
    except Exception as e:
        return 'ERR|保存失败: %s' % e


def has(plat):
    try:
        p = _path(plat)
        if not os.path.exists(p):
            return 'no'
        with open(p, encoding='utf-8') as f:
            return 'yes' if f.read().strip() else 'no'
    except Exception:
        return 'no'


def list_all():
    return '\n'.join('%s|%s' % (p, has(p)) for p in _PLATS)


def clear(plat):
    try:
        p = _path(plat)
        if os.path.exists(p):
            os.remove(p)
        return 'ok|已清除 %s 登录态' % plat
    except Exception as e:
        return 'ERR|清除失败: %s' % e


if __name__ == '__main__':
    print(list_all())
