"""音乐音源登录凭证仓库（v0.2.52 P2）：cookie 写进 app 私有目录 ~/.codebuddy/music_cookie/，
与网盘凭证库 cred_store 物理隔离（不污染网盘登录态），music_shim 各源读取注入请求头。

权限：每平台独立文件、600、仅本 app 私有目录；cookie 绝不上报、绝不出网、任何返回不回显明文（B-05）。
接口（供 Kotlin 通过 PythonBridge 字符串调用）：
  save(platform, cookie) -> ok|...（只报字节数，不回显 cookie） / ERR|...
  has(platform)          -> yes / no
  get(platform)          -> 明文 cookie 仅供 music_shim 进程内注入请求头，不经 UI 日志
  list_all()             -> platform|yes|no 逐行
  clear(platform)        -> ok|...
"""
import os
import stat

_BASE = os.path.expanduser('~/.codebuddy/music_cookie')
_PLATS = ('netease', 'qq', 'kugou', 'kuwo', 'migu')


def _path(plat):
    # 白名单平台名，拒绝路径穿越（防 ../ 注入写越界）
    p = (plat or '').strip().lower()
    if p not in _PLATS:
        p = '__invalid__'
    return os.path.join(_BASE, '.%s_cookie' % p)


def save(plat, cookie):
    cookie = (cookie or '').strip()
    if not cookie:
        return 'ERR|cookie 为空，未保存'
    if (plat or '').strip().lower() not in _PLATS:
        return 'ERR|不支持的音乐平台'
    try:
        os.makedirs(_BASE, exist_ok=True)
        fpath = _path(plat)
        with open(fpath, 'w', encoding='utf-8') as f:
            f.write(cookie)
        os.chmod(fpath, stat.S_IRUSR | stat.S_IWUSR)  # 600
        try:
            os.chmod(_BASE, stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)  # 700
        except Exception:
            pass
        return 'ok|%s 登录态已保存（%d 字节，仅本机私有目录）' % (plat, len(cookie))
    except Exception as e:
        return 'ERR|保存失败: %s' % str(e)[:80]


def has(plat):
    try:
        fpath = _path(plat)
        if not os.path.exists(fpath):
            return 'no'
        with open(fpath, encoding='utf-8') as f:
            return 'yes' if f.read().strip() else 'no'
    except Exception:
        return 'no'


def get(plat):
    """仅进程内取明文喂请求头；Kotlin 侧不回显、不记日志。未绑定返回空串。"""
    try:
        fpath = _path(plat)
        if not os.path.exists(fpath):
            return ''
        with open(fpath, encoding='utf-8') as f:
            return f.read().strip()
    except Exception:
        return ''


def list_all():
    return '\n'.join('%s|%s' % (p, has(p)) for p in _PLATS)


def clear(plat):
    try:
        fpath = _path(plat)
        if os.path.exists(fpath):
            os.remove(fpath)
        return 'ok|已清除 %s 登录态' % plat
    except Exception as e:
        return 'ERR|清除失败: %s' % str(e)[:80]


if __name__ == '__main__':
    print(list_all())
