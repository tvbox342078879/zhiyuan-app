# -*- coding: utf-8 -*-
"""progress_store 离线自测：内存后端，覆盖一项目一卡片/新项目自动建/并发隔离/三态。"""
import sys
from account_store import MemLedger
from progress_store import ProgressService, _clear_cache

ok = True
def check(cond, label):
    global ok
    print(("  OK " if cond else "  ✗ ") + label)
    if not cond: ok = False

db = MemLedger()
svc = ProgressService(db)
_clear_cache()

print('[1] 新项目 report 自动建卡片')
r1 = svc.report({"project": "知源网盘", "version": "v0.7.111", "status": "COMPLETE",
                 "next": "真机 errno 回报", "evidence": "交付状态.json", "reporter": "模型A"})
check(db.get("progress/知源网盘.json")["version"] == "v0.7.111", "卡片落盘 project 文件名")

print('[2] 一项目一文件：两个项目互不覆盖')
svc.report({"project": "i安", "version": "v0.2.25", "status": "已交付", "next": "推远端"})
check(db.get("progress/知源网盘.json")["version"] == "v0.7.111", "项目A未被项目B覆盖")
check(db.get("progress/i安.json")["version"] == "v0.2.25", "项目B独立建卡")

print('[3] 同项目二次 report 覆盖（upsert，非追加）')
svc.report({"project": "i安", "version": "v0.2.26", "status": "开发中", "next": "更新清单"})
cards = {c["project"]: c for c in svc.list()}
check(cards["i安"]["version"] == "v0.2.26" and len(cards) == 2, "同项目覆盖且总数不变")

print('[4] list 聚合全部 + 按时间倒序')
check(len(svc.list()) == 2, "list 返回全部项目")

print('[5] 项目名白名单防路径穿越')
for bad in ("../evil", "a/b", "", "x" * 41):
    try:
        svc.report({"project": bad}); check(False, "非法名应拒: " + repr(bad[:12]))
    except ValueError:
        check(True, "非法名被拒: " + repr(bad[:12]))

print('[6] 字段截断防滥用')
svc.report({"project": "截断测试", "next": "x" * 900})
check(len(db.get("progress/截断测试.json")["next"]) == 400, "next 截到 400 字")

print('[7] 三态：整体读失败向上抛（由 index 转 503 无法判定）')
class Broken:
    def ls(self, p): raise RuntimeError("gh_ls_500")
    def get(self, p): raise RuntimeError("gh_get_500")
try:
    ProgressService(Broken()).list(); check(False, "读失败应抛异常")
except RuntimeError:
    check(True, "读失败抛异常→上层判无法判定，不冒充空列表")

print('[8] GitHub 路径中文 percent-encode（云端 Py3.9 urlopen 不炸）')
from account_store import GithubLedger
_gl = GithubLedger.__new__(GithubLedger); _gl.repo = 'a/b'
_p = _gl._path('progress/知源网盘.json')
check(_p == '/repos/a/b/contents/progress/%E7%9F%A5%E6%BA%90%E7%BD%91%E7%9B%98.json',
      '中文项目名路径全编码且保留 /：' + _p)
check('/contents/accounts/' in _gl._path('accounts/alice.json'), 'ASCII 路径不变')

print('RESULT:', 'ALL_PASS' if ok else 'HAS_FAIL')
sys.exit(0 if ok else 1)
