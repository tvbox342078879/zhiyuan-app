# -*- coding: utf-8 -*-
"""与 ledger 云函数同款 TC3 签名调 tcb ExecutePGSql（密钥只在环境变量）。"""
import os, json, time, hashlib, hmac, urllib.request
from datetime import datetime, timezone

SID = os.environ.get("LEDGER_SID", "")
SKEY = os.environ.get("LEDGER_SKEY", "")
ENV = os.environ.get("LEDGER_ENV_ID", "odd-junglefowl-d5gy72abpfc22682f")
ENDPOINT = "tcb.tencentcloudapi.com"


def _sha(m):
    return hashlib.sha256(m if isinstance(m, bytes) else m.encode()).digest()


def _hmac(k, m):
    return hmac.new(k, m if isinstance(m, bytes) else m.encode(), hashlib.sha256).digest()


def sql(statement):
    now = datetime.now(timezone.utc)
    date = now.strftime("%Y-%m-%d")
    ts = int(now.timestamp())
    payload = json.dumps({"EnvId": ENV, "Sql": statement}, ensure_ascii=False, separators=(",", ":"))
    canonical = ("POST\n/\n\ncontent-type:application/json; charset=utf-8\nhost:%s\n\n"
                 "content-type;host\n%s" % (ENDPOINT, hashlib.sha256(payload.encode()).hexdigest()))
    scope = "%s/tcb/tc3_request" % date
    sts = "TC3-HMAC-SHA256\n%d\n%s\n%s" % (ts, scope, hashlib.sha256(canonical.encode()).hexdigest())
    kd = _hmac(("TC3" + SKEY).encode(), date)
    ks = _hmac(kd, "tcb")
    kr = _hmac(ks, "tc3_request")
    sig = hmac.new(kr, sts.encode(), hashlib.sha256).hexdigest()
    auth = ("TC3-HMAC-SHA256 Credential=%s/%s, SignedHeaders=content-type;host, Signature=%s"
            % (SID, scope, sig))
    req = urllib.request.Request("https://" + ENDPOINT, data=payload.encode(), method="POST",
        headers={"Authorization": auth, "Content-Type": "application/json; charset=utf-8",
                 "Host": ENDPOINT, "X-TC-Action": "ExecutePGSql", "X-TC-Version": "2018-06-08",
                 "X-TC-Timestamp": str(ts), "X-TC-Region": "ap-shanghai"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())


def q(s):
    return "'" + str(s).replace("\\", "\\\\").replace("'", "\\'") + "'"
