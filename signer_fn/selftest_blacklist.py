# -*- coding: utf-8 -*-
"""blacklist_store 离线自验：注入假 GithubLedger，不联网。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blacklist_store as B
from account_store import AccountError


class FakeDB:
    """内存假仓：路径→内容。"""
    def __init__(self):
        self.store = {"accounts/alice.json": {"hash": "h1"}, "accounts/bob.json": {"hash": "h2"}}

    def get(self, path):
        return self.store.get(path)

    def put(self, path, obj):
        self.store[path] = obj


N = [0]


def run(name, fn):
    try:
        fn()
        print("PASS %s" % name)
        return 1
    except AssertionError as e:
        print("FAIL %s: %s" % (name, e))
        return 0


def expect(cond, msg=""):
    assert cond, msg


def main():
    db = FakeDB()
    svc = B.BlacklistService(db)
    ok = 0
    total = 0

    # 1 级别计算：marks>=3 且 trust>=0.8 → auto
    total += 1; ok += run("level_auto", lambda: expect(B._level(4, 1) == "auto"))
    # 2 marks<3 → 样本不足不自动拦，保守降 doubt（只标黄）
    total += 1; ok += run("level_need_marks", lambda: expect(B._level(2, 0) == "doubt"))
    # 3 trust<0.5 → 空
    total += 1; ok += run("level_low", lambda: expect(B._level(3, 7) == ""))
    # 4 put 新键 marks=1
    def _put_new():
        r = svc.put("alice", "h1", [{"n": "免费领取资料.PDF", "sz": 372000, "plat": "quark"}])
        expect(r["put"] == 1, "put=%s" % r)
        x = B._find(B._load(db), "免费领取资料.pdf", 372000, "quark")
        expect(x and x["marks"] == 1, "marks=%s" % (x or {}).get("marks"))
    total += 1; ok += run("put_new", _put_new)
    # 5 put 同键归一化聚合 marks+1（大小写/空白差异同键）
    def _put_merge():
        svc.put("bob", "h2", [{"n": "免费领取资料.pdf ", "sz": 372000, "plat": "Quark"}])
        x = B._find(B._load(db), "免费领取资料.pdf", 372000, "quark")
        expect(x["marks"] == 2, "marks=%s" % x["marks"])
    total += 1; ok += run("put_merge", _put_merge)
    # 6 put 未登录 401/404
    def _put_auth():
        try:
            svc.put("ghost", "x", [{"n": "a"}])
            expect(False, "should raise")
        except AccountError as e:
            expect(e.code in (401, 404), "code=%s" % e.code)
    total += 1; ok += run("put_auth", _put_auth)
    # 7 get 免登录：marks=2 不达 auto，以 doubt 级返回（端侧只标黄不拦）
    def _get_gate():
        r = svc.get()
        hit = [x for x in r["items"] if x["n"] == "免费领取资料.pdf"]
        expect(hit and hit[0]["level"] == "doubt", "%s" % hit)
    total += 1; ok += run("get_gate", _get_gate)
    # 8 升到 auto：再 put 2 次后 get 返回且 level=auto
    def _get_auto():
        svc.put("alice", "h1", [{"n": "免费领取资料.pdf", "sz": 372000, "plat": "quark"}])
        svc.put("bob", "h2", [{"n": "免费领取资料.pdf", "sz": 372000, "plat": "quark"}])
        r = svc.get()
        hit = [x for x in r["items"] if x["n"] == "免费领取资料.pdf"]
        expect(hit and hit[0]["level"] == "auto" and hit[0]["marks"] == 4, "%s" % hit)
    total += 1; ok += run("get_auto", _get_auto)
    # 9 report 降级：marks=4 后纠错 2 次 trust=4/6≈0.67（跌破 0.8）→ doubt
    def _report_doubt():
        r = svc.report("alice", "h1", "免费领取资料.pdf", 372000, "quark")
        expect(r["trust"] == 0.8, "trust=%s" % r["trust"])   # 4/5 未跌破 0.8，仍 auto
        r = svc.report("bob", "h2", "免费领取资料.pdf", 372000, "quark")
        expect(r["trust"] == 0.67, "trust=%s" % r["trust"])  # 4/6 跌破 0.8
        hit = [x for x in svc.get()["items"] if x["n"] == "免费领取资料.pdf"]
        expect(hit and hit[0]["level"] == "doubt", "%s" % hit)
    total += 1; ok += run("report_doubt", _report_doubt)
    # 10 误杀自愈：继续纠错 trust<0.3 → 除名
    def _prune_out():
        for i in range(4):
            svc.report("alice" if i % 2 == 0 else "bob", "h1" if i % 2 == 0 else "h2",
                       "免费领取资料.pdf", 372000, "quark")
        ns = [x["n"] for x in svc.get()["items"]]
        expect("免费领取资料.pdf" not in ns, "应除名: %s" % ns)
    total += 1; ok += run("prune_out", _prune_out)
    # 11 put batch 上限 20
    def _batch_cap():
        fps = [{"n": "x%d" % i, "sz": i, "plat": "uc"} for i in range(30)]
        r = svc.put("alice", "h1", fps)
        expect(r["put"] == 20, "put=%s" % r["put"])
    total += 1; ok += run("batch_cap", _batch_cap)
    # 12 report 无条目 404
    def _report_404():
        try:
            svc.report("alice", "h1", "不存在", 1, "uc")
            expect(False, "should raise")
        except AccountError as e:
            expect(e.code == 404, "code=%s" % e.code)
    total += 1; ok += run("report_404", _report_404)

    print("%d/%d" % (ok, total))
    sys.exit(0 if ok == total else 1)


if __name__ == "__main__":
    main()
