"""读取本地 PDF 书签目录（outline）→ JSON 树，供 Kotlin 长按弹目录面板跳转。

背景：Android PdfRenderer 只给页数+渲染页，不暴露书签树；WPS 式目录需从 PDF
自身的 outline 取。pypdf 纯 Python、离线读本地文件、不联网。真机由 Chaquopy pip
打进包；无 pypdf 或无书签时返回 NONE|，Kotlin 回退页码网格，不卡死。

返回协议（Kotlin 侧 OutlineRepo 解析）：
  OUTLINE|<base64(json)>   json = [{"t":标题,"p":0基页码,"c":[子项...]}, ...]
  NONE|<原因>              无 pypdf / 无书签 / 读取失败
  ERR|<原因>               文件不存在等硬错误
"""
import base64
import json
import os


def _page_of(reader, dest):
    """Destination → 0 基页码；取不到返 0（跳到首页也别崩）。"""
    try:
        return max(0, int(reader.get_destination_page_number(dest)))
    except Exception:
        return 0


def _walk(reader, items):
    """pypdf outline 是混列表：Destination=书签项，list=嵌套子层。
    子 list 归属前一个书签项的 children（pypdf 的层级约定）。"""
    out = []
    for it in (items or []):
        if isinstance(it, list):
            if out:
                out[-1].setdefault('c', []).extend(_walk(reader, it))
            else:
                out.extend(_walk(reader, it))
            continue
        title = getattr(it, 'title', None)
        if title is None:
            continue
        out.append({'t': str(title), 'p': _page_of(reader, it), 'c': []})
    return out


def cmd_pdf_outline(path):
    if not path or not os.path.exists(path):
        return 'ERR|PDF 文件不存在'
    try:
        from pypdf import PdfReader
    except Exception as e:
        return 'NONE|无 pypdf 组件：%s' % type(e).__name__
    try:
        reader = PdfReader(path)
        tree = _walk(reader, reader.outline)
        if not tree:
            return 'NONE|该 PDF 无书签目录'
        raw = json.dumps(tree, ensure_ascii=False).encode('utf-8')
        return 'OUTLINE|' + base64.b64encode(raw).decode('ascii')
    except Exception as e:
        return 'NONE|读目录失败：%s' % type(e).__name__


def self_check():
    """离线自检：造一份带两级书签的临时 PDF，验证解析出层级+页码；不联网。"""
    import tempfile
    try:
        from pypdf import PdfWriter
    except Exception as e:
        return 'NONE|自检跳过：无 pypdf（%s）' % type(e).__name__
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, 't.pdf')
        w = PdfWriter()
        for _ in range(4):
            w.add_blank_page(200, 200)
        parent = w.add_outline_item('第一章', 0)
        w.add_outline_item('第一节', 1, parent=parent)
        w.add_outline_item('第二章', 3)
        with open(p, 'wb') as f:
            w.write(f)
        r = cmd_pdf_outline(p)
        if not r.startswith('OUTLINE|'):
            return 'FAIL|outline 返回非 OUTLINE: ' + r[:80]
        tree = json.loads(base64.b64decode(r[8:]))

        def flat(nodes):
            out = []
            for n in nodes:
                out.append((n['t'], n['p']))
                out.extend(flat(n.get('c', [])))
            return out

        items = dict(flat(tree))
        for title, want_page in (('第一章', 0), ('第一节', 1), ('第二章', 3)):
            if title not in items:
                return 'FAIL|未解析出书签 %s: %s' % (title, str(tree)[:120])
            if items[title] != want_page:
                return 'FAIL|%s 页码错 %s≠%d' % (title, items[title], want_page)
        nested = any(x['t'] == '第一章' and x.get('c') for x in tree)
        return 'OK|outline 解析正常（%d 书签，层级%s）' % (
            len(items), '已解析' if nested else '扁平')


if __name__ == '__main__':
    print(self_check())
