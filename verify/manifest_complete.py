#!/usr/bin/env python3
# 治理件清单完整性自检（INSTR-iAn-20261213-115 D3）。
# 唯一真源：verify/manifest_governance.json —— 脚本零硬编码文件表，全部从 MANIFEST 读（令: fallback 不手写）。
# 逐条 git cat-file -e <sha>:<path>；全过 rc=0，缺任一 rc=2 并列出缺件名；读不到清单/commit rc=3(UNKNOWN)。
# 反向自证：--manifest 指向被删一件的临时清单 → 必须 rc=2 并报出缺件名。
import argparse
import json
import pathlib
import subprocess
import sys


def git(repo, *args):
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def load_files(manifest):
    """从 MANIFEST 读文件表（唯一真源）。schema 校验 + files 必须是非空字符串数组。"""
    try:
        data = json.loads(pathlib.Path(manifest).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, "清单文件不存在：%s" % manifest
    except json.JSONDecodeError as e:
        return None, "清单 JSON 解析失败：%s" % e
    if data.get("schema") != "governance-manifest/v1":
        return None, "schema 非 governance-manifest/v1：%s" % data.get("schema")
    files = data.get("files")
    if not isinstance(files, list) or not files or not all(isinstance(x, str) and x for x in files):
        return None, "files 必须是非空字符串数组"
    return files, None


def check(repo, sha, files):
    missing = []
    for p in files:
        rc, _, _ = git(repo, "cat-file", "-e", "%s:%s" % (sha, p))
        if rc != 0:
            missing.append(p)
    return missing


def main():
    ap = argparse.ArgumentParser(description="治理件清单完整性自检（D3）")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--sha", default="HEAD", help="基准 commit（默认 HEAD）")
    ap.add_argument("--manifest", default=None, help="清单路径（默认 <repo>/verify/manifest_governance.json）")
    ap.add_argument("--selftest", action="store_true", help="正反自证：真清单全过 + 删一件的临时清单必红")
    a = ap.parse_args()

    repo = pathlib.Path(a.repo).resolve()
    manifest = pathlib.Path(a.manifest) if a.manifest else repo / "verify" / "manifest_governance.json"

    # 基准 commit 可取性（三态诚实：取不到不冒充缺件）
    crc, sha_out, cerr = git(repo, "rev-parse", "%s^{commit}" % a.sha)
    if crc != 0:
        print("UNKNOWN 基准 commit 不可解析：%s（%s）" % (a.sha, cerr[:60]))
        return 3
    sha = sha_out

    files, err = load_files(manifest)
    if err:
        print("UNKNOWN %s" % err)
        return 3

    if a.selftest:
        import tempfile
        missing = check(repo, sha, files)
        if missing:
            print("SELFTEST FAIL 真清单有缺件：%s" % missing)
            return 1
        # 反向：删掉首件造临时清单（唯一真源之外临时文件，不写仓）
        bad = {"schema": "governance-manifest/v1", "files": files[1:] + ["__NO_SUCH_GOV_FILE__.xyz"]}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(bad, f, ensure_ascii=False)
            badpath = f.name
        bad_files, bad_err = load_files(badpath)
        bad_missing = check(repo, sha, bad_files)
        pathlib.Path(badpath).unlink(missing_ok=True)
        if bad_err or "__NO_SUCH_GOV_FILE__.xyz" not in bad_missing:
            print("SELFTEST FAIL 反向未翻红：bad_err=%s missing=%s" % (bad_err, bad_missing))
            return 1
        print("SELFTEST PASS 正向 %d 件全过 / 反向缺件 %s 翻红 rc=2" % (len(files), bad_missing))
        return 0

    missing = check(repo, sha, files)
    print("MANIFEST %s ｜基准 %s ｜共 %d 件" % (manifest.name, sha[:12], len(files)))
    if missing:
        print("FAIL 缺件 %d 项：" % len(missing))
        for p in missing:
            print("  - %s" % p)
        return 2
    print("PASS 治理件齐全 %d/%d（git cat-file -e 全过）" % (len(files), len(files)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
