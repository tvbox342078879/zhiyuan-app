# Phase 0 证据 — F0 双 checkout 分叉合流 + 两风险处置

> 落盘时间 2026-12-08 01:02 GMT+8 · 真源仓 zhiyuan-app · 纪律：做完/没做/无法判定三选一，禁"基本可用/大体安全"。
> 判据取值仅 PASS/BLOCK/FAIL/UNKNOWN；结论只出现在 verdict 行。

## 一 取证（命令 + 输出原样）

### 1. 502 定位与 ls-remote（Phase 0-1）
```
$ git ls-remote origin refs/heads/main                 # 首测
（空输出，超时）
LSREMOTE_RC=124
$ getent ahostsv4 github.com
43.139.79.195   STREAM ga-2cgkcd1e.tencentcloudga017.com   # DNS 劫持到腾讯云 GA 网关
$ grep -iE 'github|20\.205|43\.139' /etc/hosts
(none)                                                 # 修复前无绑定
$ git config --list --show-origin | grep -iE 'credential|proxy'
credential.helper=store
credential.https://github.com.helper=!/usr/bin/gh auth git-credential
$ env | grep -iE '^https?_proxy='
(空)                                                   # 无环境变量代理
$ sed -E 's/:[^@]+@/:***@/' /root/.git-credentials
https://x-access-token:***@github.com
https://git:***@github.com
$ curl -s --resolve github.com:443:20.205.243.166 'https://github.com/.../info/refs?service=git-upload-pack' -o /dev/null -w 'HTTP=%{http_code}'
HTTP=200
```
处置：备份 `/etc/hosts` → `/root/.codebuddy/hosts.bak.1796662291`，追加 `20.205.243.166 github.com`。
```
$ git ls-remote origin refs/heads/main                 # 修复后
6443b7a441b36e6ca66ded66d95862063b12a19a	refs/heads/main
LSREMOTE_RC=0
```

### 2. 双向对账与 merge（Phase 0-2/0-3）
```
$ git fetch --depth=50 origin main        # 协议 v0 + HTTP/1.1，后台 200s
7276673..6443b7a  main -> origin/main
FETCH_V3_RC=0
$ git rev-list --count origin/main..HEAD    # A 本地领先
2
$ git rev-list --count HEAD..origin/main    # B 本地落后
18
$ git merge-base --is-ancestor origin/main HEAD; echo rc=$?
rc=1                                       # 需 merge
$ git merge-base HEAD origin/main
7276673a2bf03e32995cb33d2411c3b679efdd92   # 共同祖先未被浅边界 a6662458 截断
$ git merge origin/main --no-edit
Merge made by the 'ort' strategy.
MERGE_RC=0
$ git diff --name-only --diff-filter=U
(空)                                        # 无冲突
$ git log --oneline -1
cda82a2 Merge remote-tracking branch 'origin/main'
```

### 3. 正反判据（Phase 0-4）
```
$ git ls-tree -r --name-only HEAD | grep -E '^(PROJECT\.md|boot/BOOT_MANIFEST\.json)'
PROJECT.md
boot/BOOT_MANIFEST.json
$ git show HEAD:version.properties
versionName=0.2.58
versionCode=51
$ git merge-base --is-ancestor origin/main HEAD; echo rc=$?
rc=0
$ git rev-list --count origin/main..HEAD ; git rev-list --count HEAD..origin/main
3
0
# 反判据：临时 worktree 看远端快照（各缺一半曾成立）
$ git worktree add --detach /tmp/zhiyuan-remote-check-500 origin/main
$ cat /tmp/zhiyuan-remote-check-500/version.properties
versionName=0.2.56
versionCode=49
$ grep -n musicFullscreen /tmp/zhiyuan-remote-check-500/app/src/main/java/com/netdisk/app/ui/MainActivity.kt
(空)
$ ls /tmp/zhiyuan-remote-check-500/app/src/main/java/com/netdisk/app/control/ShellGuard.kt
ls: cannot access '.../ShellGuard.kt': No such file or directory   # rc=2，真红
$ git worktree remove --force /tmp/zhiyuan-remote-check-500
```
verdict: PASS — 合流后双树齐全、0.2.58/51 未回退、origin/main 全在祖先；反判据坐实远端旧快照 0.2.56 且缺 ShellGuard。

### 4. 风险1：shallow（--depth=50 遗留）
```
# 处置前
$ git rev-parse --is-shallow-repository
true
$ git rev-list --count HEAD
77
$ cat .git/shallow
a66624582700d9ca8d14d6ed6cdb0bf7ba7624f3
# 处置：协议 v0 + HTTP/1.1 unshallow，后台 300s
$ git -c protocol.version=0 -c http.version=HTTP/1.1 fetch --unshallow origin
From https://github.com/tvbox342078879/zhiyuan-app
 * [new tag] v0.2.56 -> v0.2.56
UNSHALLOW_RC=0
# 处置后
$ git rev-parse --is-shallow-repository
false
$ git rev-list --count HEAD
90
$ ls .git/shallow
no shallow file
$ git merge-base origin/main HEAD
6443b7a441b36e6ca66ded66d95862063b12a19a
$ git merge-base --is-ancestor origin/main HEAD; echo rc=$?      # 正向
rc=0
$ git merge-base --is-ancestor HEAD origin/main; echo rc=$?      # 反向
rc=1
```
verdict: PASS — shallow 已解（false）、计数 77→90（用户预判"74"系基线口径差，实测基线 77）、merge-base 正向 rc=0/反向 rc=1 与"本地领先 3/落后 0"一致。B-22 落后量计数现可信。

### 5. 风险2：hosts 临时绑定（安全事件处置）
```
# a) 记录：谁改/改了什么/指向哪
$ diff /root/.codebuddy/hosts.bak.1796662291 /etc/hosts
6a7,8
> 
> 20.205.243.166 github.com
说明：本会话 Phase 0-1 为修 502 由 agent 追加，原备份无 github 行；指向 20.205.243.166（GitHub 官方 IP，doh.pub DNS 另给 140.82.113.3，curl 均 HTTP 200）。
# b) 验真：证书 CN/SAN 是否匹配
$ echo | openssl s_client -connect 20.205.243.166:443 -servername github.com | openssl x509 -noout -subject -ext subjectAltName
subject=CN = github.com
X509v3 Subject Alternative Name:
    DNS:github.com, DNS:www.github.com
# 正判据：不加 -k 走通且证书校验 0
$ curl -sI --max-time 15 https://github.com -o /dev/null -w 'HTTP=%{http_code} SSLVERIFY=%{ssl_verify_result}'
HTTP=200 SSLVERIFY=0
CURL_NO_K_RC=0
# 反判据：加 -k 也通（仅作对照，不能替代正判据）
$ curl -sIk --max-time 15 https://github.com -o /dev/null -w 'HTTP=%{http_code}'
HTTP=200
CURL_K_RC=0
# c) 权限：备份与 hosts 0600
$ stat -c '%a %n' /etc/hosts /root/.codebuddy/hosts.bak.1796662291
600 /etc/hosts
600 /root/.codebuddy/hosts.bak.1796662291
```
verdict: PASS — 证书 CN/SAN=github.com 匹配、不加 -k 的 curl HTTP200 且 SSLVERIFY=0（正判据绿）、权限 0600。"加 -k 才通→红"未触发（不加 -k 已通）。注：备份保留未改回（改回即恢复劫持到 43.139.79.195，push 将再次 502），是否回填待用户拍板。

### 6. 风险3：boot/judge/install.sh 不得在 iAn 仓使用（跨仓污染）
```
$ bash boot/judge/install.sh --dry-run 2>&1 | grep -E '通用层/rules/core-8.md|通用层/rules/施工纪律.md'
  [dry-run] .../通用层/rules/core-8.md  ->  /root/.codebuddy/rules/core-8.md
  [dry-run] .../通用层/rules/施工纪律.md  ->  /root/.codebuddy/rules/施工纪律.md
DRY_RC=0
$ ls -ld /workspace/zhiyuan-app/boot/judge/.git
ls: cannot access '.../boot/judge/.git': No such file or directory (rc=2)
$ grep -n 'ROOT/.git/hooks' boot/judge/install.sh | head -1
377: $ROOT/.git/hooks   ← ROOT=脚本所在目录 boot/judge/，非仓根
$ grep -n 'B-20\|B-21' boot/judge/通用层/rules/core-8.md | head -3   # 520 侧编号
（520 的 B-20/B-21 若覆盖进 iAn 会话，与 iAn 草案 B-20 不推即欠账 / B-21 改动必可回退编号打架）
```
verdict: BLOCK — install.sh 按自身目录算 `.git/hooks`（指向不存在的 boot/judge/.git/hooks，rc=2），且默认 user-skill 会写两项目共用的 `/root/.codebuddy/rules/core-8.md`（DRY_RC=0 证实覆盖路径存在），一跑即把 520 的编号覆盖进 iAn 会话造成 B-20/B-21 打架。本仓禁用 install.sh（未跑）；钩子改为直接装 v2.1 包内模板 `/tmp/push-v2/hooks/{commit-msg,pre-push}` 到 `.git/hooks/`（实装 2 个，见推闸台账）。

## 二 规则补丁（R1/R2/R3）

phase0 阶段未落规则真源——按用户拍板，规则走 Phase 1（S1 草案 → S2 试跑 → S3 确认后提交）。本段仅登记占位与落点。

| 规则 | 目标文件 | 落点 | 状态 |
|---|---|---|---|
| R1 B-03 改双向对账 | `~/.codebuddy/rules/core-8.md` | 第 29 行现条文 | 草案见 phase1-规则草案.md，UNKNOWN |
| R2 新增 B-22 不推即欠账 | 同上 | B-19（第 45 行）后，B-17 墓碑占 17 号位禁回填 | 草案见 phase1-规则草案.md，UNKNOWN |
| R3 i安仓补 B-21 改动必可回退 | 同上 + 机检脚本 | B-19 后 | 草案见 phase1-规则草案.md，UNKNOWN |

```
$ grep -n 'B-03 先验开工' /root/.codebuddy/rules/core-8.md
29:3. **B-03 先验开工**：动手前先确认真实环境（`pwd -P` + `git log --oneline -1`，有则 `cat VERSION`）与当前主线；跨模型/跨会话/跨设备无例外，不凭记忆假定目录与状态。｜验证 V-MANUAL-03
$ grep -nE 'B-(17|19|20|21|22)' /root/.codebuddy/rules/core-8.md
12: ...条目已扩到 B-19...
43: 17. **B-17 代号与常用词即确认**...
45: 19. **B-19 经验前置闸**...
```
verdict: UNKNOWN — 规则真源本阶段未动（按拍板走 Phase 1），落点已定位、条文草案另档。

## 三 安全 A-1..A-4

phase0 未进入 Phase 2 施工。仅登记现状锚点（行号引自用户任务书，未实查源码，故标注为未核实）。

| 项 | 改法 | 文件:行 | verdict |
|---|---|---|---|
| A-1 明文收口 | base-config cleartextTrafficPermitted=false，仅音乐源域开 domain-config | AndroidManifest.xml:58 / network_security_config.xml（未实查） | UNKNOWN 未开工 |
| A-2 签名（走 A，一次卸载换永久稳定） | release key + signingConfig + 端侧签名一致性判定；release notes 明写"需卸载重装、数据不保" | app/build.gradle.kts（已有部分私有 key 改造，P1 遗留） | UNKNOWN 未真机安装实测 |
| A-3 keystore 保管 | 离线备份 2 份 + 口令分离 + 指纹三处写入 + signing_gate 缺 key 即 BLOCK | ~/.codebuddy/security/irelease-key / verify/signing_gate.py | UNKNOWN 未新机重建实测 |
| A-4 更新链完整性 | MD5→SHA-256 + 清单签名/证书指纹/双通道三选一 | UpdateClient.kt:232（未实查） | UNKNOWN 未开工 |

verdict: UNKNOWN — Phase 2 未开工；A-2/A-3 无真机安装/新机重建实测，判不了。

## 四 安全 B/C 与质量 D

均为 Phase 3+ 范围，phase0 未施工，逐项登记现状（来源：本会话前期 JS 插件取证，未在本阶段复跑）。

```
B-1 插件沙箱收敛清单（桥方法，引自前期取证，未复跑）：
  str2md5 | OkHttp | aesEncrypt | rsaEncrypt     # 先砍 rsaEncrypt
  白名单域：(无 — 未列举)
verdict: UNKNOWN 未开工
B-2 组件许可表：
  libturbodl_*.so | 版本 UNKNOWN | 许可 UNKNOWN | 来源"参考实现 APK 原样抽取"(TurboDlNative.kt:17 自述) | 可再分发 UNKNOWN | 替换计划无
verdict: UNKNOWN 缺上游许可证明
B-3 出包体积：
  出包前 75811153 bytes (v0.2.58) | 出包后 (无 — 未开 minify)
verdict: UNKNOWN 缺出包后数字
D-1 pre-commit 三闸 + 耗时：本仓无 hooks（外部复核记录）| UNKNOWN
D-2 CI 首次运行：无 CI 配置 | UNKNOWN
D-3 第一批 10 条 claim 改造名单：未做 | UNKNOWN
D-5 ENV_ID 新旧：旧 P0.39/local | 新(无 — 未生成) | UNKNOWN
```

## 五 回滚与落点

```
每票 rollback.ref | sha | restore 命令 | drill verdict
票1 现场固化 | wip/pre-merge-202612080053 | 9efb8bab7e3583cad42c4d52bab5e3ce7ac802bf | git reset --hard 9efb8ba | UNKNOWN(未实跑演练)
票2 合流 | cda82a2 (本地分支 main) | cda82a2 | git reset --hard 9efb8ba | UNKNOWN(未实跑演练)
$ git show-ref --tags | grep wip
9efb8bab7e3583cad42c4d52bab5e3ce7ac802bf refs/tags/wip/pre-merge-202612080053
$ git show --stat --oneline cda82a2 | tail -1
686 files changed, 193330 insertions(+), 11 deletions(-)
$ git diff --stat
(空 — 工作树净)
关键 commit：
  9efb8ba 现场固化（含 v0.2.58 + 安全主线 P0/P1 + 方案1文档首次入库）
  cda82a2 合流 origin/main（PROJECT.md + boot/ + 520 集成）
阶段文档入库笔：本文件 phase0-证据.md 随 commit 带 phase0 号提交。
```

## 六 UNKNOWN 与待拍板

**UNKNOWN 项（项名 | 为什么判不了 | 需要什么条件）**
- A-2 真机覆盖安装 | 未出 release 包、无真机 | release 出包 + 真机安装实测
- A-3 新机重建签名 | 无第二台机器/异地介质 | 异地介质 + 口令分离 + 新机重建实测
- A-4 清单篡改拒绝 | 未开工 | 实现后跑"改 sha256 一位→端侧拒绝"
- B-1 插件沙箱 | 未开工 | 白名单域 + 预算实现 + 正反判据
- B-2 组件许可 | 缺上游许可文件 | so 来源许可证明
- B-3 出包体积 | 未开 minify/未出包 | minify 改造 + 出包 + 冒烟
- D-1/D-2/D-3/D-5 | Phase 4/5 任务书未给全；本仓无 hooks/CI | 补发完整 Phase 4/5 + 运行环境
- R1/R2/R3 规则真源 | 按拍板走 Phase 1 S1/S2/S3 | 用户确认后提交
- rollback drill | 未实跑 reset 演练 | 实跑一次 reset --hard 并回读

**待拍板（≤3 条，选项A/选项B + 代价）**
1. hosts 备份是否回填：`选项A` 保持绑定（当前，push 通；代价=hosts 非原状但指向官方 IP 已验真）｜`选项B` 改回原状（代价=push 再次 502，需每次临时绑定）。
2. Phase 1 R1/R2/R3 条文确认：见 phase1-规则草案.md 的 S1 条文 + S2 试跑输出｜`选项A` 确认后 S3 落真源（代价=注入所有会话，需机检全绿）｜`选项B` 继续改条文（代价=延后 Phase 2）。
3. 签名走 A 的 release notes 措辞：`选项A` 明写"需卸载重装、数据不保"（用户已倾向）｜`选项B` 仅静默换签（代价=用户误判为故障）。
