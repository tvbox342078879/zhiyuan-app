"""TXT / DOCX 简易阅读内核：提取纯文本 → 分页 + 章节目录树，供 Kotlin 应用内阅读器。

不引任何第三方依赖（Chaquopy 只装了 pypdf）：TXT 用 codecs 多编码回退，
DOCX 用标准库 zipfile + xml.etree 读 word/document.xml。
返回协议（Kotlin 侧 DocTextViewer 解析）：
  DOC|<base64(json)>   json = {"pages":[...], "toc":[{"t":标题,"p":0基页码}], "total":字数}
  ERR|<原因>
"""
import base64
import codecs
import json
import os
import re
import zipfile
import xml.etree.ElementTree as ET

CHARS_PER_PAGE = 900          # 每页目标字数（中文），按段落边界切
_HEAD_RE = re.compile(r'^\s*(第[一二三四五六七八九十百千零〇0-9]+[章节回部篇卷]|[一二三四五六七八九十]+[、.]|[0-9]{1,2}[、.]|Chapter\s+\d+|前言|序言|后记|尾声|目录)', re.I)


def _read_txt(path):
    """多编码回退读 TXT，返回纯文本。"""
    for enc in ('utf-8-sig', 'utf-8', 'gb18030', 'gbk', 'big5'):
        try:
            with codecs.open(path, 'r', encoding=enc) as f:
                return f.read()
        except (UnicodeDecodeError, LookupError):
            continue
    with open(path, 'rb') as f:
        return f.read().decode('utf-8', 'ignore')


def _read_docx(path):
    """标准库解 DOCX 正文：逐段落取 w:t，段落间换行。"""
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with zipfile.ZipFile(path) as z:
        xml = z.read('word/document.xml')
    root = ET.fromstring(xml)
    lines = []
    for p in root.iter('{%s}p' % ns['w']):
        texts = [t.text or '' for t in p.iter('{%s}t' % ns['w'])]
        line = ''.join(texts).strip()
        if line:
            lines.append(line)
    return '\n'.join(lines)


def _paginate(text):
    """按段落边界切成每页约 CHARS_PER_PAGE 字，同时抽出章节目录（标题→0基页码）。"""
    paragraphs = [p for p in text.split('\n') if p.strip()]
    pages = []
    buf = []
    count = 0
    toc = []
    for para in paragraphs:
        is_head = bool(_HEAD_RE.match(para)) and len(para) <= 40
        # 标题另起一页，便于目录跳转直达
        if is_head and buf:
            pages.append('\n'.join(buf)); buf = []; count = 0
        if is_head:
            toc.append({'t': para.strip(), 'p': len(pages)})
        buf.append(para)
        count += len(para)
        if count >= CHARS_PER_PAGE:
            pages.append('\n'.join(buf)); buf = []; count = 0
    if buf:
        pages.append('\n'.join(buf))
    if not pages:
        pages = ['（文档无正文）']
    return pages, toc


def _is_zip(path):
    """ZIP magic 嗅探：缓存文件是无扩展名的 dl_<hash>，靠内容判断是不是 OOXML(ZIP) 包。"""
    try:
        with open(path, 'rb') as f:
            return f.read(4)[:2] == b'PK'
    except Exception:
        return False


def _looks_binary(text):
    """文本里控制字符占比过高 → 判定为二进制（乱码），不给阅读器吐 PK 头。"""
    if not text:
        return False
    sample = text[:2048]
    bad = sum(1 for ch in sample if ord(ch) < 32 and ch not in '\n\r\t')
    return bad > max(4, len(sample) * 0.05)


def read_doc(path, name=''):
    """主入口：DOC|<base64(json)> 或 ERR|<原因>。
    name 是网盘原始文件名（可能带 .docx），缓存文件本身是无扩展名 dl_<hash>，
    必须靠 name 判格式；name 缺失时用 ZIP magic 嗅探兜底。"""
    if not path or not os.path.exists(path):
        return 'ERR|文档文件不存在'
    # 格式判定基准：优先原始文件名，回退缓存路径
    lower = (name or path).lower()
    try:
        if lower.endswith('.docx'):
            text = _read_docx(path)
        elif lower.endswith(('.txt', '.md', '.log')):
            text = _read_txt(path)
        elif lower.endswith('.doc'):
            return 'ERR|旧版 .doc 不支持应用内阅读，请下载后用 WPS 等应用打开'
        elif lower.endswith(('.xlsx', '.xls', '.pptx', '.ppt')):
            return 'ERR|表格/幻灯片不支持应用内阅读，请下载后用 WPS 等应用打开'
        elif _is_zip(path):
            # 无扩展名缓存且是 ZIP 包：当作 docx 解；解不出明确报错，绝不吐 PK 乱码
            try:
                text = _read_docx(path)
            except Exception:
                return 'ERR|疑似 Office 文档但无法提取正文，请下载后用 WPS 等应用打开'
        else:
            text = _read_txt(path)
            if _looks_binary(text):
                return 'ERR|二进制文件不支持阅读，请下载后用对应应用打开'
    except Exception as e:
        return 'ERR|解析失败：%s' % type(e).__name__
    pages, toc = _paginate(text)
    obj = {'pages': pages, 'toc': toc, 'total': len(text)}
    raw = json.dumps(obj, ensure_ascii=False).encode('utf-8')
    return 'DOC|' + base64.b64encode(raw).decode('ascii')


def self_check():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        t = os.path.join(td, 'a.txt')
        with codecs.open(t, 'w', encoding='utf-8') as f:
            f.write('第一章 起因\n正文内容一二三\n第二章 经过\n更多正文\n')
        r = read_doc(t)
        if not r.startswith('DOC|'):
            return 'FAIL|txt 返回非 DOC: ' + r[:60]
        d = json.loads(base64.b64decode(r[4:]))
        if not any(x['t'].startswith('第一章') for x in d['toc']):
            return 'FAIL|未识别章节标题: ' + str(d['toc'])
        # DOCX 自检：造一个最小 docx
        dx = os.path.join(td, 'b.docx')
        with zipfile.ZipFile(dx, 'w') as z:
            z.writestr('word/document.xml',
                '<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:body><w:p><w:r><w:t>第一章 测试</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>正文段落</w:t></w:r></w:p></w:body></w:document>')
        r2 = read_doc(dx)
        if not r2.startswith('DOC|'):
            return 'FAIL|docx 返回非 DOC: ' + r2[:60]
        d2 = json.loads(base64.b64decode(r2[4:]))
        if '正文段落' not in '\n'.join(d2['pages']):
            return 'FAIL|docx 正文缺失: ' + str(d2['pages'])
        # 回归本次 bug：无扩展名缓存文件（dl_<hash>）+ 原始文件名 → 仍须按 docx 解，不吐 PK 乱码
        import shutil
        cache = os.path.join(td, 'dl_' + 'a' * 32)
        shutil.copyfile(dx, cache)
        r3 = read_doc(cache, '某书.docx')
        if not r3.startswith('DOC|'):
            return 'FAIL|无扩展名缓存+文件名返回非 DOC: ' + r3[:60]
        d3 = json.loads(base64.b64decode(r3[4:]))
        if '正文段落' not in '\n'.join(d3['pages']):
            return 'FAIL|无扩展名缓存 docx 正文缺失: ' + str(d3['pages'])
        # 无扩展名 ZIP 但 name 缺失：靠 ZIP magic 兜底也应解出 docx
        r4 = read_doc(cache)
        if not r4.startswith('DOC|'):
            return 'FAIL|ZIP magic 兜底失败: ' + r4[:60]
        return 'OK|txt+docx+无扩展名缓存解析正常（%d 页/%d 目录）' % (len(d['pages']), len(d['toc']))


if __name__ == '__main__':
    print(self_check())
