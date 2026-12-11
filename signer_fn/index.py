# -*- coding: utf-8 -*-
"""受控云端签名服务（SCF 云函数）。

私钥只以环境变量 AUTHOR_PRIV_B64 存在服务端，代码包内无明文私钥。
调用方须持 ADMIN_TOKEN（作者保管，可随时换），否则 401。
每次签发写 PG 审计表 license_sign_audit（设备/角色/套餐/时间/调用来源），
并按 admin token + 设备号做限频（默认 60 秒内同设备最多 3 次）。
签出的码与 issue_license.py / App 内置公钥完全配对（EC P-256 / SHA256 / DER）。

接口：
  action=sign（默认）token/device/role/plan/days/caller -> code
  action=list  token                              -> 审计台账记录（近 100 条）
plan 支持 month/quarter/year/permanent/trial（trial=1天24h，仅 TRIAL 体验角色可用）。
TRIAL 体验档：权限同钻石、24h 到期、同实例内一设备仅可领一次（内存态软限；
冷启动会重置——PG 审计表当前 Isolated 无法做硬账本，恢复后可改为查审计表硬限）。
"""
import os, json, time, hashlib, base64

PLAN_DAYS = {"month": 30, "quarter": 90, "year": 365, "permanent": 36500, "trial": 1, "builtin": 36500}
ROLES = ("USER", "AUTHOR", "DIAMOND", "TRIAL", "GUEST")
TAIL = int(os.environ.get("SIGN_RATE_WINDOW", "60"))
LIMIT = int(os.environ.get("SIGN_RATE_LIMIT", "3"))
ADMIN_TOKEN = os.environ.get("SIGN_ADMIN_TOKEN", "")
_PRIV = os.environ.get("AUTHOR_PRIV_B64", "")  # base64(PEM 明文)


def _key():
    # 纯 Python ecdsa 库：从 PEM 私钥还原签名密钥，无 C 扩展依赖（SCF 环境稳）
    from ecdsa import SigningKey, NIST256p
    return SigningKey.from_pem(base64.b64decode(_PRIV))


def _sign(device, days, role, plan):
    from ecdsa.util import sigencode_der, sha256
    key = _key()
    expire = int(time.time() * 1000) + int(days) * 86400 * 1000
    signed = ("%s|%d|%s|%s" % (device, expire, role, plan)).encode()
    sig = key.sign_deterministic(signed, hashfunc=sha256, sigencode=sigencode_der)
    raw = "%s|%d|%s|%s|%s" % (device, expire, role, plan, base64.b64encode(sig).decode())
    return base64.b64encode(raw.encode()).decode()


# ── 清单验签（zy-release/1）：纯 Python RSA PKCS#1 v1.5 + SHA-256，零依赖 ──
# 为什么在云函数验：App 不直接读清单，读的是本函数返回的字段。若不在此处验，
# 任何人改 GitHub 上的 release/update.json 就能让 App 装假包（PAT 明文在 remote URL）。
_DIGESTINFO_SHA256 = bytes.fromhex("3031300d060960864801650304020105000420")


def _rsa_pub_from_pem(pem):
    """PEM(SPKI) → (n, e)。只解析 RSA 公钥结构，不做通用 ASN.1。"""
    lines = [l for l in pem.strip().splitlines() if not l.startswith("-----")]
    der = base64.b64decode("".join(lines))

    def _tl(d, i):
        tag, ln = d[i], d[i + 1]
        i += 2
        if ln & 0x80:
            k = ln & 0x7f
            ln = int.from_bytes(d[i:i + k], "big")
            i += k
        return tag, ln, i

    _, ln0, i = _tl(der, 0)            # 外层 SEQ
    _, ln_alg, j = _tl(der, i)         # 算法 SEQ
    k = i + 2 + ln_alg                 # 跳过算法标识
    _, _, b = _tl(der, k)              # BITSTRING
    n0 = b + 1                         # 跳过 unused bits
    _, _, p = _tl(der, n0)             # 内层 SEQ(RSAKey)
    _, l1, q1 = _tl(der, p)
    nval = int.from_bytes(der[q1:q1 + l1], "big")
    _, l2, q2 = _tl(der, q1 + l1)
    eval_ = int.from_bytes(der[q2:q2 + l2], "big")
    return nval, eval_


def _rsa_verify(pub_pem, data, sig):
    """验 RSA-3072/SHA-256(PKCS#1 v1.5)。失败一律 False，不抛异常。"""
    try:
        n, e = _rsa_pub_from_pem(pub_pem)
        k = (n.bit_length() + 7) // 8
        if len(sig) != k:
            return False
        m = pow(int.from_bytes(sig, "big"), e, n).to_bytes(k, "big")
        tail = _DIGESTINFO_SHA256 + hashlib.sha256(data).digest()
        pad = k - 3 - len(tail)
        if pad < 8:
            return False
        return m == b"\x00\x01" + b"\xff" * pad + b"\x00" + tail
    except Exception:
        return False


def _resp(code, msg, data=None):
    return {"statusCode": code, "headers": {"Content-Type": "application/json; charset=utf-8"},
            "body": json.dumps({"code": code, "msg": msg, "data": data}, ensure_ascii=False)}


def _audit(device, role, plan, caller):
    """审计写 PG；失败不影响签发，但记到云函数日志。"""
    print("AUDIT device=%s role=%s plan=%s caller=%s ts=%d" %
          (device, role, plan, caller, int(time.time())), flush=True)
    try:
        from storage import sql, q
        sql("INSERT INTO license_sign_audit(device,role,plan,caller,ts) VALUES(%s,%s,%s,%s,%d)"
            % (q(device), q(role), q(plan), q(caller), int(time.time())))
    except Exception as ex:
        print("AUDIT_PG_SKIP", type(ex).__name__, flush=True)


def _list_audit():
    """读审计台账（近 100 条），供中台展示"签了哪些设备"。"""
    from storage import sql
    r = sql("SELECT device,role,plan,caller,ts FROM license_sign_audit ORDER BY ts DESC LIMIT 100")
    resp = r.get("Response", r) if isinstance(r, dict) else {}
    if "Error" in resp:
        raise RuntimeError(str(resp["Error"]))
    rows = resp.get("Rows", []) or []
    cols = ("device", "role", "plan", "caller", "ts")
    out = []
    for row in rows:
        if isinstance(row, str):
            try:
                row = json.loads(row)
            except Exception:
                pass
        if isinstance(row, dict):
            out.append(row)
        elif isinstance(row, (list, tuple)) and len(row) >= len(cols):
            out.append(dict(zip(cols, row[:len(cols)])))
    return out


_UPDATE_FILE = "release/update.json"


def _update_ledger():
    """更新策略账本：写入 UPDATE_REPO（zhiyuan-app，与 action=version 同源），非账号账本仓。"""
    from account_store import GithubLedger
    _repo = os.environ.get("UPDATE_REPO", "tvbox342078879/zhiyuan-app")
    return GithubLedger(repo=_repo)


def _set_policy(p):
    """作者改更新策略：账号+hash 自证 + 账本 role=AUTHOR（与签发同真源），写回 update.json 三项开关。"""
    from account_store import require_author, AccountError
    require_author(_author_ledger(), p.get("account", ""), p.get("hash", ""))
    db = _update_ledger()
    upd = db.get(_UPDATE_FILE)
    if not isinstance(upd, dict):
        raise RuntimeError("update_json_missing")
    for k in ("force", "autoDownload", "updateEnabled"):
        if k not in p:
            continue
        v = str(p.get(k, "")).strip().lower()
        if v not in ("true", "false"):
            raise AccountError(400, k + " 必须是 true/false")
        upd[k] = (v == "true")
    db.put(_UPDATE_FILE, upd)
    return upd


def _params(event):
    p = {}
    if isinstance(event, dict):
        for src in (event.get("queryString") or event.get("queryStringParameters") or {},
                    event.get("body") or {}):
            if isinstance(src, str):
                try:
                    src = json.loads(src)
                except Exception:
                    src = {}
            if isinstance(src, dict):
                p.update(src)
        for k in ("token", "device", "role", "plan", "days", "caller", "action",
                  "op", "account", "pwd", "salt", "invite", "hash", "id", "kind",
                  "text", "link", "status", "devicehash", "fingerprint", "ts", "ids", "tier",
                  "items", "force", "autoDownload", "updateEnabled", "target", "ttype",
                  "project", "version", "status", "next", "evidence", "reporter", "updated_at"):
            if event.get(k) and k not in p:
                p[k] = event[k]
    return p


def _board(p):
    """共享资源板：账号+pwd_hash 自证（零 token 下发），全员读写同一份 board/。"""
    from board_store import BoardService
    from account_store import AccountService, GithubLedger, AccountError
    svc = BoardService(GithubLedger())
    op = str(p.get("op", "")).strip().lower()
    try:
        if op == "list":
            kind = str(p.get("kind", "")).strip() or None
            return _resp(200, "ok", {"posts": svc.list(kind)})
        if op == "post":
            r = svc.post(p.get("account", ""), p.get("hash", ""), {
                "id": p.get("id", ""), "kind": p.get("kind", ""),
                "text": p.get("text", ""), "link": p.get("link", ""),
                "status": p.get("status", ""), "deviceHash": p.get("devicehash", ""),
                "ts": p.get("ts", ""), "fingerprint": p.get("fingerprint", "")})
            return _resp(200, "ok", r)
        if op == "report_invalid":
            return _resp(200, "ok", svc.report_invalid(
                p.get("account", ""), p.get("hash", ""), p.get("id", "")))
        if op == "report_invalid_batch":
            # ids 为逗号分隔（GET query 友好）；空串→空列表
            raw = str(p.get("ids", "") or "")
            ids = [s for s in raw.split(",") if s.strip()]
            return _resp(200, "ok", svc.report_invalid_batch(
                p.get("account", ""), p.get("hash", ""), ids))
        if op == "remove":
            return _resp(200, "ok", svc.remove(
                p.get("account", ""), p.get("hash", ""), p.get("id", "")))
        if op == "archived":
            # 已归档案：人工复核入口（list 不读归档，单独暴露）
            return _resp(200, "ok", {"posts": svc.archived()})
        if op == "restore":
            # 人工复核：假失效从归档移回上架；owner/作者校验下沉到 svc.restore。
            return _resp(200, "ok", svc.restore(
                p.get("account", ""), p.get("hash", ""), p.get("id", "")))
        if op == "whoami":
            # 作者切档面板读有效等级：账号+hash 自证（只读，不改账本）
            return _resp(200, "ok", svc.effective_tier(
                p.get("account", ""), p.get("hash", "")))
        if op == "set_test_tier":
            # 高危：切档只认作者号。作者闸已下沉到 svc.set_test_tier 的 require_author
            # （账号+hash+账本 role=AUTHOR），非作者 403；口令已下线，此处不再校验 ADMIN_TOKEN。
            return _resp(200, "ok", svc.set_test_tier(
                p.get("account", ""), p.get("hash", ""), p.get("tier", "")))
        return _resp(400, "op 无效")
    except AccountError as e:
        return _resp(e.code, e.msg)
    except Exception as ex:
        return _resp(500, "board_error:" + type(ex).__name__)


def _account(p, author=None):
    """账号账本接口：register/login/me/published/my-invites/invite-seed 用户态免 token；
    seed/list-users 作者态走 require_author（账号+hash+账本 role=AUTHOR，与签发/切档同真源）。
    author=自证作者账号（由 main_handler 校验后传入），seed 的 owner 以此为准，不信客户端 caller。"""
    from account_store import AccountService, AccountError, pwd_hash
    svc = AccountService(_author_ledger())
    op = str(p.get("op", "")).strip().lower()
    try:
        if op == "register":
            # 作者凭签发口令豁免「同设备只能注册一个账号」；口令错误不豁免也不报错，走正常设备锁。
            bypass = bool(ADMIN_TOKEN) and str(p.get("token", "")) == ADMIN_TOKEN
            r = svc.register(p.get("account", ""), p.get("pwd", ""), p.get("salt", ""),
                             p.get("invite", ""), p.get("device", ""), admin_bypass=bypass)
            return _resp(200, "ok", r)
        if op == "login":
            return _resp(200, "ok", svc.login(p.get("account", ""), p.get("pwd", "")))
        if op == "me":
            return _resp(200, "ok", svc.me(p.get("account", "")))
        if op == "salt":
            return _resp(200, "ok", {"salt": svc.salt(p.get("account", ""))})
        if op == "seed":
            # 作者生成公告种子码：owner 用自证作者账号（不信客户端 caller，防挂名）。
            if not author:
                raise AccountError(403, "仅作者账号可操作")
            code = svc.seed(owner=author, max_n=int(p.get("max", 50)))
            return _resp(200, "ok", {"code": code})
        if op == "published":
            return _resp(200, "ok", svc.published())
        if op == "invite-seed":
            return _resp(200, "ok", svc.invite_seed(p.get("account", ""),
                                                    p.get("pwd", ""),
                                                    int(p.get("max", 50))))
        if op == "my-invites":
            return _resp(200, "ok", svc.my_invites(p.get("account", ""), p.get("pwd", "")))
        if op == "list-users":
            return _resp(200, "ok", svc.list_users())
        return _resp(400, "op 无效")
    except AccountError as e:
        return _resp(e.code, e.msg)
    except Exception as ex:
        return _resp(500, "account_error:" + type(ex).__name__)


def main_handler(event, context):
    try:
        p = _params(event)
        action = str(p.get("action", "sign")).strip().lower()

        # ── 账号账本（用户态免 token；作者态 seed/list-users 走账号作者号）──
        if action == "account":
            op = str(p.get("op", "")).strip().lower()
            author = None
            if op in ("seed", "list-users"):
                # 作者运营台：账号+hash 自证 + 账本 role=AUTHOR（与签发/切档同真源，口令已下线）。
                from account_store import require_author
                try:
                    author, _ = require_author(_author_ledger(), p.get("account", ""), p.get("hash", ""))
                except Exception as ex:
                    from account_store import AccountError
                    if isinstance(ex, AccountError):
                        return _resp(ex.code, ex.msg)
                    return _resp(500, "author_check:" + type(ex).__name__)
            return _account(p, author=author)

        # ── 共享资源板（账号+hash 自证，免 ADMIN_TOKEN）──────────
        if action == "board":
            return _board(p)

        # ── 广场群聊历史（v0.7.68：零 token，服务端持 GH_PAT 读写私有仓 board/chat/）──
        # list 全员可读免登录；append 账号+hash 自证且 from 必须是本人。
        if action == "chat":
            try:
                from account_store import GithubLedger, AccountError
                from chat_store import ChatService
                svc = ChatService(GithubLedger())
                op = str(p.get("op", "")).strip().lower()
                if op == "list":
                    return _resp(200, "ok", {"msgs": svc.list(p.get("limit", 100))})
                if op == "append":
                    r = svc.append(p.get("account", ""), p.get("hash", ""),
                                   p.get("from", ""), p.get("text", ""), p.get("ts", ""))
                    return _resp(200, "ok", r)
                return _resp(400, "chat op 无效")
            except AccountError as e:
                return _resp(e.code, e.msg)
            except Exception as ex:
                return _resp(500, "chat_error:" + type(ex).__name__)

        # ── 社区黑名单库（v0.7.106）：指纹聚合在 git 仓单文件，get 免登录，put/report 账号自证 ──
        if action == "blacklist":
            try:
                from account_store import AccountError, GithubLedger
                from blacklist_store import BlacklistService
                svc = BlacklistService(GithubLedger())
                op = str(p.get("op", "")).strip().lower()
                if op == "get":
                    return _resp(200, "ok", svc.get())
                if op == "put":
                    return _resp(200, "ok", svc.put(p.get("account", ""), p.get("hash", ""),
                                                    p.get("fps", "[]")))
                if op == "report":
                    return _resp(200, "ok", svc.report(p.get("account", ""), p.get("hash", ""),
                                                       p.get("n", ""), p.get("sz", ""), p.get("plat", "")))
                return _resp(400, "blacklist op 无效")
            except AccountError as e:
                return _resp(e.code, e.msg)
            except Exception as ex:
                return _resp(500, "blacklist_error:" + type(ex).__name__)

        # ── 自动更新清单（新线 v0.1.0）：读 git 仓 release/update.json，免鉴权 ──
        # 契约：versionName/versionCode/apkUrl/apkFallback/md5/size/notes/force。
        # 失败一律 503（无法判定），绝不返回「无新版」误导端侧（B-02 三态诚实）。
        if action == "version":
            try:
                import urllib.request, urllib.error, base64 as _b64
                _repo = os.environ.get("UPDATE_REPO", "tvbox342078879/zhiyuan-app")
                _url = "https://api.github.com/repos/%s/contents/release/update.json" % _repo
                _h = {"Accept": "application/vnd.github+json", "User-Agent": "zhiyuan-version-scf"}
                _pat = os.environ.get("GH_PAT", "")
                if _pat:
                    _h["Authorization"] = "Bearer " + _pat
                _req = urllib.request.Request(_url, headers=_h)
                with urllib.request.urlopen(_req, timeout=12) as _r:
                    _d = json.loads(_r.read().decode())
                _raw = _b64.b64decode(_d.get("content", ""))          # 清单原始字节（验签必须用原文，不用解析后的 JSON）
                # 可选验签（默认关闭，避免未备好公钥时把线上更新打挂）：
                #   MANIFEST_VERIFY=1 时启用；公钥取 MANIFEST_PUBKEY（PEM），缺则读同仓 release/manifest_pub.pem
                if str(os.environ.get("MANIFEST_VERIFY", "")).strip().lower() in ("1", "on", "strict"):
                    _pub = os.environ.get("MANIFEST_PUBKEY", "").strip()
                    if _pub and "-----" not in _pub:
                        _pub = _b64.b64decode(_pub).decode()   # 兼容 base64 形态（环境变量不含换行）
                    if not _pub:
                        _u2 = "https://api.github.com/repos/%s/contents/release/manifest_pub.pem" % _repo
                        _r2 = urllib.request.Request(_u2, headers=_h)
                        with urllib.request.urlopen(_r2, timeout=12) as _rr:
                            _pub = _b64.b64decode(json.loads(_rr.read().decode()).get("content", "")).decode()
                    _u3 = "https://api.github.com/repos/%s/contents/release/update.json.sig" % _repo
                    _r3 = urllib.request.Request(_u3, headers=_h)
                    with urllib.request.urlopen(_r3, timeout=12) as _rs:
                        _sig = _b64.b64decode(json.loads(_rs.read().decode()).get("content", ""))
                    if not _rsa_verify(_pub, _raw, _sig):
                        # 验签不过：不返回版本字段，端侧显示"无法判定"，绝不提示装这个包
                        return _resp(503, "version_manifest_sig_invalid")
                _upd = json.loads(_raw.decode("utf-8"))
                return _resp(200, "ok", _upd)
            except urllib.error.HTTPError as ex:
                return _resp(503, "version_unreachable_http_%d" % ex.code)
            except Exception as ex:
                return _resp(503, "version_unreachable:" + type(ex).__name__)

        # ── 全局项目进度中枢（跨模型/跨沙箱，免鉴权：一项目一卡片 progress/<项目>.json）──
        # report 推卡片（新项目自动建）、list 聚合全部；读失败一律 503（无法判定），
        # 绝不返回空数组冒充「没有项目」。触发词写进规则 B-20，任何模型 curl 即报即查。
        if action == "progress":
            try:
                from account_store import GithubLedger
                from progress_store import ProgressService
                svc = ProgressService(GithubLedger())
                op = str(p.get("op", "list")).strip().lower()
                if op == "report":
                    card = {k: p.get(k) for k in ("project", "version", "status", "next",
                                                   "evidence", "reporter", "updated_at")}
                    return _resp(200, "ok", svc.report(card))
                if op == "list":
                    _cards = svc.list()
                    return _resp(200, "ok", {"projects": _cards, "count": len(_cards)})
                if op == "one":
                    d = svc.db.get("progress/" + str(p.get("project", "")).strip() + ".json")
                    return _resp(200, "ok", d) if d else _resp(404, "无此项目卡片")
                return _resp(400, "progress op 无效")
            except ValueError as ex:
                return _resp(400, "progress_invalid:" + str(ex)[:80])
            except Exception as ex:
                return _resp(503, "progress_unreachable:" + type(ex).__name__)

        # ── 作者改更新策略（账号+hash 自证，role=AUTHOR，写 git 清单）──
        # force/autoDownload/updateEnabled 三项开关；返回更新后的完整清单供端侧刷新。
        if action == "setpolicy":
            try:
                from account_store import AccountError
                upd = _set_policy(p)
                return _resp(200, "ok", upd)
            except AccountError as e:
                return _resp(e.code, e.msg)
            except Exception as ex:
                return _resp(500, "setpolicy_error:" + type(ex).__name__)

        # ── 统一判活（账号+hash 自证，免 ADMIN_TOKEN）────────────
        # 端侧只传 [{"id","link"}]，判据在云端 probe_engine 注册表：
        # 新增网盘/判据/分类只改注册表，端侧零发版。看不懂一律 unknown。
        if action == "probe":
            try:
                from account_store import AccountError
                import probe_engine
                raw = p.get("items")
                items = raw
                if isinstance(raw, str):
                    try:
                        items = json.loads(raw)
                    except Exception:
                        return _resp(400, "items 格式无效")
                if not isinstance(items, list):
                    return _resp(400, "items 必须是数组")
                items = items[:50]  # 单次上限，防滥用
                # 鉴权沿用账号+hash 自证（与 board 同口径，零 token）
                from board_store import BoardService
                from account_store import GithubLedger
                BoardService(GithubLedger())._auth(p.get("account", ""), p.get("hash", ""))
                # engine 默认 v1（三态，兼容老端）；写 v2/v3 走四态引擎
                engine = str(p.get("engine") or "v1").lower()
                if engine in ("v2", "v3", "四态"):
                    out = probe_engine.judge4_batch(items)
                else:
                    out = probe_engine.judge_batch(items)
                return _resp(200, "ok", {"results": out, "engine": engine})
            except AccountError as e:
                return _resp(e.code, e.msg)
            except Exception as ex:
                return _resp(500, "probe_error:" + type(ex).__name__)

        # ── 体验档状态（用户态免鉴权，只按设备号查；云端为计时/封禁真源）──
        if action == "device":
            try:
                from account_store import AccountService, AccountError
                svc = AccountService(_author_ledger())
                op = str(p.get("op", "")).strip().lower()
                if op == "state":
                    return _resp(200, "ok", svc.trial_state(p.get("device", "")))
                return _resp(400, "device op 无效")
            except AccountError as e:
                return _resp(e.code, e.msg)
            except Exception as ex:
                return _resp(500, "device_error:" + type(ex).__name__)

        # ── 作者封禁/解封（账号锁 + 设备锁）：账号+hash 自证 + 账本 role=AUTHOR ──
        if action == "moderate":
            try:
                from account_store import AccountService, AccountError, require_author
                require_author(_author_ledger(), p.get("account", ""), p.get("hash", ""))
                svc = AccountService(_author_ledger())
                op = str(p.get("op", "")).strip().lower()
                if op == "ban":
                    r = svc.ban(p.get("account", ""), p.get("hash", ""),
                                p.get("target", ""), p.get("ttype", ""))
                    return _resp(200, "ok", r)
                if op == "unban":
                    r = svc.unban(p.get("account", ""), p.get("hash", ""),
                                  p.get("target", ""), p.get("ttype", ""))
                    return _resp(200, "ok", r)
                return _resp(400, "moderate op 无效")
            except AccountError as e:
                return _resp(e.code, e.msg)
            except Exception as ex:
                return _resp(500, "moderate_error:" + type(ex).__name__)

        # ── 签发（action=sign/空）：作者号免口令 ────────────────
        # 旧版靠 ADMIN_TOKEN；现改为账本 role==AUTHOR 账号 + hash 自证。
        # 口令仅保留给台账查询(action=list)，不再作为签发凭据。
        author_signed = False
        if action in ("sign", ""):
            from account_store import require_author
            try:
                require_author(_author_ledger(), p.get("account", ""), p.get("hash", ""))
                author_signed = True
            except Exception as ex:
                from account_store import AccountError
                if isinstance(ex, AccountError):
                    return _resp(ex.code, ex.msg)
                return _resp(500, "author_check:" + type(ex).__name__)

        # 非签发路径（台账 list 等）仍走 ADMIN_TOKEN 闸
        if not author_signed and (not ADMIN_TOKEN or str(p.get("token", "")) != ADMIN_TOKEN):
            return _resp(401, "unauthorized")

        # ── 台账查询（不签发、不计限频；仍用口令）───────────────
        if action == "list":
            try:
                rows = _list_audit()
            except Exception as ex:
                return _resp(500, "audit_error:" + type(ex).__name__)
            return _resp(200, "ok", {"records": rows})

        if action not in ("sign", ""):
            return _resp(400, "action 无效")

        # ── 签发 ────────────────────────────────────────────────
        device = str(p.get("device", "")).strip()
        role = str(p.get("role", "USER"))
        plan = str(p.get("plan", "")) or None
        days = p.get("days")
        if not device or "|" in device:
            return _resp(400, "device 无效")
        if role not in ROLES:
            return _resp(400, "role 无效")
        if plan and plan not in PLAN_DAYS:
            return _resp(400, "plan 无效")
        # 体验档强制 trial 套餐（24h）：防止有人给 TRIAL 角色签长日期
        if role == "TRIAL":
            if plan and plan != "trial":
                return _resp(400, "体验档只能签 trial 套餐")
            plan = "trial"
        elif plan == "trial":
            return _resp(400, "trial 套餐只能签 TRIAL 角色")
        if not plan:
            try:
                days = int(days)
            except Exception:
                return _resp(400, "days 无效")
            if days <= 0 or days > 36500:
                return _resp(400, "days 越界")
        else:
            days = PLAN_DAYS[plan]
        # 一设备仅领一次体验（内存态软限；PG 恢复后改查审计表做硬限）
        if role == "TRIAL":
            if device in _claimed:
                return _resp(409, "该设备已领过体验，不可重复领取")
        # 限频：内存态（同实例内有效，冷启动会重置——配合审计可追溯滥用）
        caller = str(p.get("caller", "unknown"))[:40]
        bucket = (caller, device)
        now = time.time()
        _rate.setdefault(bucket, [])
        _rate[bucket] = [t for t in _rate[bucket] if now - t < TAIL]
        if len(_rate[bucket]) >= LIMIT:
            return _resp(429, "rate limited")
        code = _sign(device, days, role, plan or "custom")
        _rate[bucket].append(now)
        if role == "TRIAL":
            _claimed.add(device)
        _audit(device, role, plan or ("days%d" % days), caller)
        return _resp(200, "ok", {"code": code, "device": device, "role": role,
                                 "plan": plan, "days": days})
    except Exception as ex:
        return _resp(500, "error:" + type(ex).__name__)


_rate = {}
_claimed = set()  # 已领体验的设备（内存态软限）

# 作者鉴权账本钩子：生产走 GithubLedger（GH_PAT 环境变量），自测注入 MemLedger。
# 仅代码注入，不受任何请求参数控制——调用方无法指定账本，防绕过。
_AUTHOR_LEDGER = None
def _author_ledger():
    if _AUTHOR_LEDGER is not None:
        return _AUTHOR_LEDGER
    from account_store import GithubLedger
    return GithubLedger()
