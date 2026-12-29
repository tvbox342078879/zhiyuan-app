# KNOWN_ISSUES · zhiyuan-app（施工方坑台账）

> D-41.2 六字段：编号 / 现象 / 根因 / 出处 / 防复发判据 / 状态。
> 只增不删；作废留痕（写「作废」+ 原出处，不许静默删）。没有「防复发判据」的条目只是故事，不算登记。
> 落点：`INSTR-iAn-20261216-087` §3①（blob `78c744033849744096177a0ca49e2068fb69e9b7`）。

---

## KI-001 镜像落后 80 提交误判为「改名丢失」

- **编号**：KI-001
- **现象**：把 zhiyuan 相对 netdisk 的源码差异误判为「改名丢功能」，险些按缺失补写。
- **根因**：拿不同时间点的两份快照直接比文件数，未对齐基线提交；实为版本时间差（0.7.111 黑名单2.0），非改名丢失。
- **出处**：`HANDOFF.md:15` 改名审计结论（b57315f 基线 0.7.105，80/87 同名 kt 逐字节一致，101kt/23356 行 > 87kt/20943 行，netdisk 独有 0 个）。
- **防复发判据**：跨工程比差异先对齐基线 commit 与版本号，再比同名文件逐字节 sha；`verify/release_check.py` 三值联动 + 差异结论必须落到具体 commit 与行数，不许以文件数差直接定性。
- **状态**：FIXED（结论已落 HANDOFF.md:15，本条登记防复发口径）

## KI-002 只读旧快照未 fetch 导致「找不到单」

- **编号**：KI-002
- **现象**：在 hub 本地旧分支里搜不到新派单，误判「无新令 / 令未投」。
- **根因**：只读检出快照，未 fetch 最新令分支；`origin/inbox/iAn` 停在 `dd9fdb1`，OVD 令实际在 `remotes/hubcheck/main = 6baa454`。
- **出处**：`INSTR-iAn-20261216-087` §3① 点名；本轮实证 `git -C /workspace/delivery-hub fetch origin inbox/iAn` 报 SSH 22 被劫持关闭，改 `git fetch mirror inbox/iAn` + `remotes/hubcheck/main` 才见 `NOTICE-iAn-20261224-OVD.md`。
- **防复发判据**：开工先验 `git fetch` 并比对 hub 令 blob sha（v1.60 自证）；搜不到单先报「无法判定（未 fetch 到最新）」，禁止据旧快照下「没有」结论（B-02 三态诚实）。
- **状态**：OPEN（hub 通道 SSH 22 本轮仍不通，走 mirror/HTTPS 临时取证；机制修复待审计侧）

## KI-003 COS 上传后未补公共读导致 403

- **编号**：KI-003
- **现象**：`put_object_from_local_file` 上传的新对象匿名 GET 返回 403，主链下载失败。
- **根因**：新对象默认私有，无 `AllUsers:READ` 授权。
- **出处**：`HANDOFF.md:20`（v0.1.5 实测；补 ACL 后复验 206）。
- **防复发判据**：`publish.sh` 上传后必须 `put_object_acl(..., GrantRead='uri="http://cam.qcloud.com/groups/global/AllUsers"')` 并匿名 GET 验 206；`apkFallback` 保留 GitHub Releases。
- **状态**：FIXED（publish.sh 已补公共读并复验 206）

## KI-004 身份注入层 last_repo 静默回退选中他仓

- **编号**：KI-004
- **现象**：本会话被注入 `520pro-main`，施工方连续 4 轮按 520pro 身份在 520pro 仓误动作（换指针页/装钩子/推送 `a6ef4d4`），靠用户人工拦下才停。
- **根因**：`next_anchor.py` 三级回退中 `payload.cwd=/workspace` 非 git 仓，静默回退 `last_repo=/workspace/520pro`；`env_anchor_line()`（`:154`）不带来源标记，仅软提醒；CI-014 `attempts=0` 即 RESOLVED。
- **出处**：`docs/交付/RPT-iAn-20261220-IDENTITY-MISALIGN.md:47-50,63-70`；`ENV_ID.json`（`env_id=zhiyuan-app-main`）。
- **防复发判据**：开工首条贴 `pwd -P` + git 顶目录 + HEAD + `ENV_ID.json` 三锚；`env_id` 必须含 `zhiyuan-app`，否则判身份错位停手；CI-014 修法 A/B 待审计侧从机制层落地（属环境层，施工方未越权改）。
- **状态**：OPEN（已交 RPT 申请重开 CI-014，卡在审计侧/环境层）

## KI-005 投影闸 fetch 范围缺 origin/main 致 DLV 出仓失败

- **编号**：KI-005
- **现象**：`landing_gate.py` 判 DLV 落点取不到 `origin/main`，交付闸红。
- **根因**：`verify/landing_gate_prepush.sh` 的 fetch refspec 未含 `+refs/heads/main:refs/remotes/origin/main`。
- **出处**：`INSTR-iAn-20261213-120`；`verify/landing_gate_prepush.sh:24-27`；`docs/交付/DLV-iAn-20261224-120.md`。
- **防复发判据**：`landing_gate_prepush.sh` 保留 `+refs/heads/main:refs/remotes/origin/main`；hook⑥ 追加 `--dlv "$DLV_NAME" --dlv-file "$DLV_STAGED" --against origin/main`（`boot/judge/hooks/commit-msg:175`）。
- **状态**：FIXED（已实施推入 origin/main，反证 DLV-iAn-20261224-120）

## KI-006 core-8 两版并存

- **编号**：KI-006
- **现象**：仓内 core-8 主本与副本并存，正文 sha 不一致，口径分裂。
- **根因**：副本未随主本派生更新，缺三份一致机检。
- **出处**：`INSTR-iAn-20261213-121`；`docs/交付/DLV-iAn-20261224-121.md`；`verify/core8_sync_check.py` 实测三处正文 sha 均 `6fa97e73f06a1c1e`。
- **防复发判据**：`verify/core8_sync_check.py` PASS，主本 `boot/rules/core-8.md`、`docs/core-8.md`、`boot/judge/通用层/rules/core-8.md` 三份正文 sha 一致，声明 B-20。
- **状态**：FIXED（已实施推入 origin/main，反证 DLV-iAn-20261224-121）

## KI-007 judge.py 判据目录缺失导致恒红

- **编号**：KI-007
- **现象**：`python3 verify/judge.py --repo .` 返回 `PASS 0 / FAIL 1 (判据文件缺失)` rc=1。
- **根因**：`verify/judge.py:251` 扫 `verify/criteria/*.json`，本仓该目录未入仓（`git ls-files | grep criteria` 只有 `docs/判定/criteria_map_check.py`、`docs/诊断/CRITERIA-FORMAT.md`、`docs/诊断/D-criteria-map.json`）。
- **出处**：`verify/judge.py:251`；`docs/诊断/CRITERIA-FORMAT.md`（约定 `verify/criteria/*.json` 七字段）；本轮 087 A4 复跑原文。
- **防复发判据**：补 `verify/criteria/*.json` 判据集后重跑 `judge.py --repo .` 至 rc=0；本单禁改判据（087 §2/§5），仅如实登记，不许伪造 rc=0。
- **状态**：FIXED（2026-12-27 判据集 `verify/criteria/*.json` 12 份随审计侧入仓，重跑 `python3 verify/judge.py --repo .` → 绿 12 / 红 0，rc=0）

## KI-008 090 实物在审计侧容器 zy4，施工容器欠投致误判 BLOCK

- **编号**：KI-008
- **现象**：`DLV-iAn-20261224-090` 判 BLOCK（三文件/`.keys_env`/stash 全盘不存在），一度按令 §6.2「zy4 stash@{0}」以为本容器应有。
- **根因**：`zy4` 是审计侧机器，其实物从未投到施工容器；审计侧 2026-12-25 承认欠投（`NOTICE-iAn-20261225-090-FILES`），该 BLOCK 成立、不记逾期。
- **出处**：`docs/入单/NOTICE-iAn-20261225-090-FILES.md`；`docs/入单/INSTR-iAn-20261217-090-files/README.md`；`docs/交付/DLV-iAn-20261224-090.md`。
- **防复发判据**：开工先验投递目录 `docs/入单/INSTR-*-files/` 与 blob sha256，核不上即停手报欠投；实物在他人容器时不得凭 S-07 编造，按 B-02 判 BLOCK 给反证。
- **状态**：FIXED（审计侧已投三件实物并核 sha256 一致，本批归仓；Q5 口令仍待安全通道，见 KI-009）

## KI-009 签发口令 ISSUE_TOKEN 不进仓，Q5 全链无法由施工侧自证

- **编号**：KI-009
- **现象**：090 Q5 需真实口令签票→整行执行→取包/换钥匙/接入并验一次性；施工侧 `.keys_env` 不存在，无 `ISSUE_TOKEN`。
- **根因**：口令按令 §6.1 只进云端 SCF 环境变量与审计侧本机 `.keys_env`（600），值不入仓、不入 md、不回显；施工侧无安全通道取得。
- **出处**：`docs/入单/INSTR-iAn-20261217-090.md` §6.1；`docs/入单/NOTICE-iAn-20261225-090-FILES.md` §2。
- **防复发判据**：Q5 分两段报——无口令部分（接口存在性、`issue_ui` 403 `ISSUE_TOKEN_REQUIRED`）实测贴原文；需口令部分写 UNKNOWN 并注明"待审计侧安全通道交付口令"，禁拿假 token 刷通过（NOTICE §2/§4）。
- **状态**：OPEN（待审计侧安全通道交付口令；未伪造）

## KI-010 新投放判据 t3b0/t3b schema 与 judge.py 引擎不兼容

- **编号**：KI-010
- **现象**：`python3 verify/judge.py --repo .` 读取 12-29 新入仓 `verify/criteria/t3b0.json`、`t3b.json` 时抛 `KeyError: 'file'` 并中断（此前 12 判据绿 12/红 0）。
- **根因**：两份新判据 `assert` 用 `files/command/all_of/expect` 新结构，`verify/judge.py:176-189` 的 `eval_assert` 只认 `file`/`any_of`/`ast` 旧结构。
- **出处**：`verify/criteria/t3b0.json`；`verify/criteria/t3b.json`；`verify/judge.py:176-189`；`docs/交付/DLV-iAn-20261229-T3B0.md` 【四】。
- **防复发判据**：新 criteria 入仓前跑 `judge.py --repo .` 应 rc=0；或由审侧统一 schema 后再投放。本单禁改判据/未擅改 judge.py，如实报审。
- **状态**：OPEN（待审计侧裁定改 schema 还是扩引擎）

## KI-011 T3-B0 令漏列 judge_sync.sh 写 boot/ 的复活路径

- **编号**：KI-011
- **现象**：删 `boot/` 后，若有人再跑 `scripts/judge_sync.sh`，其 `DST="$ROOT/boot/judge"` 与 `boot/rules` 会重建 `boot/`，破坏 BOOT-1（`git ls-files boot/`=0）与 boot 不可复活 fixture。
- **根因**：T3-B0 令 §一 只列 `boot_snapshot.sh` / `test_install_parity.py` 为删 boot 会断的脚本；实查 `judge_sync.sh` 才是写 boot 的活脚本。
- **出处**：原 `scripts/judge_sync.sh:22,131`；`verify/tests/test_boot_retired.py`；`docs/交付/DLV-iAn-20261229-T3B0.md` 【四】。
- **防复发判据**：`python3 verify/tests/test_boot_retired.py` 断言 `boot/` 不存在、`judge_sync.sh` 含 `RETIRED-T3B0` 首行 `exit 0`；已随 T3-B0 同链退役。
- **状态**：FIXED（commit `54b0fa7` 置 stub + fixture 反锁）

---

## 作废留痕

（无）
