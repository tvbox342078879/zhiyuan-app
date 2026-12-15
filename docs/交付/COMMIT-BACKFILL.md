---
responds_to: INSTR-iAn-20261211-081
---

# 历史回执 commit 补账（INSTR-iAn-20261211-081）

> 响应 INSTR-iAn-20261211-081：审计侧逐单 `git cat-file -e` 发现 16 单回执里的 commit 查不到。本表给三态结论，FIXED 行的 commit 均经 `git cat-file -e <sha>^{commit}` 验证 rc=0。
> **根因**：16 单 DLV frontmatter 第 6 行 `commit:` 字段系统性错位一位——统一指向「派单 INSTR / 上一单 DLV / merge」而非本单回执提交；且这些错位 sha 在 zhiyuan-app 仓全部 rc=128（不在该仓）。真实回执提交用 `git log --all --diff-filter=A -- inbox/iAn/DLV-iAn-<号>.md` 定位，在 **delivery-hub** 仓（回执落点仓）全部 rc=0。
> **边界**：未重写历史 DLV 单（令禁）；未凑数填不相干 commit；正文中被正确引用的业务仓/zhiyuan-app 历史 commit 与 APK 文件哈希未冒充为回执 commit。

## 表（16 单）

| 单号 | 三态 | commit | 仓 | 依据 |
|---|---|---|---|---|
| DLV-iAn-20261210-056 | FIXED | `b943cd4` | delivery-hub | frontmatter:6 `fd82a8b` 实为 v1.54c sync-ptr 备份移出仓（zy rc=128）；本单「只测不改·v1.54 五刀测评」由 diff-filter=A 定位 b943cd4，cat-file rc=0 |
| DLV-iAn-20261210-057 | FIXED | `d1fa54d` | delivery-hub | frontmatter `ceb0977` 是 RPT-049 报告 commit（zy rc=128）；本单「049 重交」定位 d1fa54d，rc=0 |
| DLV-iAn-20261210-058 | FIXED | `d672546` | delivery-hub | frontmatter `23b3ec9` 是 RPT-058 报告 commit（zy rc=128）；本单「交叉检测+丙项补跑」定位 d672546，rc=0。`77ba983a…` 是文件 sha256 非 commit |
| DLV-iAn-20261210-059 | FIXED | `ed76497` | delivery-hub | frontmatter `378bb98` 是 RPT-059 报告 commit（zy rc=128）；本单「v1.55 两漏洞复测」定位 ed76497，rc=0 |
| DLV-iAn-20261210-063 | FIXED | `e560b65` | delivery-hub | frontmatter `8a27500` 实为派单 INSTR commit（zy rc=128）；本单「身份真源归位复测」定位 e560b65，rc=0 |
| DLV-iAn-20261210-064 | FIXED | `72c8550` | delivery-hub | frontmatter `7a4ffdb` 实为派单 INSTR commit（zy rc=128）；本单「ENV_ID 只补空位复验」定位 72c8550，rc=0 |
| DLV-iAn-20261210-065 | FIXED | `118c46a` | delivery-hub | frontmatter `72c8550` 实为 DLV-064 commit（错位一位，zy rc=128）；本单「拉看板一条命令固化复测」定位 118c46a，rc=0 |
| DLV-iAn-20261211-066 | FIXED | `2fee26b` | delivery-hub | frontmatter `60a630d` 实为派单 INSTR commit（zy rc=128）；本单「身份错位 probe 取证」定位 2fee26b，rc=0 |
| DLV-iAn-20261211-067 | FIXED | `4949589` | delivery-hub | frontmatter `2fee26b` 实为 DLV-066 commit（zy rc=128）；本单「身份串位时间线取证」定位 4949589，rc=0 |
| DLV-iAn-20261211-068 | FIXED | `81d6ff0` | delivery-hub | frontmatter `4949589` 实为 DLV-067 commit（zy rc=128）；本单「规则/闸/钩子失效排查」定位 81d6ff0，rc=0 |
| DLV-iAn-20261211-069 | FIXED | `52f9086` | delivery-hub | frontmatter `81d6ff0` 实为 DLV-068 commit（zy rc=128）；回执号由 067 顺延为 069，本单「回归主线·收尾盘点」定位 52f9086，rc=0 |
| DLV-iAn-20261211-070 | FIXED | `da3f5c7` | delivery-hub | frontmatter `81d6ff0` 实为 DLV-068 commit（zy rc=128）；本单「重取包装钩(token 阻塞)」定位 da3f5c7，rc=0 |
| DLV-iAn-20261211-071 | FIXED | `872f271` | delivery-hub | frontmatter `81d6ff0` 实为 DLV-068 commit（zy rc=128）；回执号顺延 071，本单「产物清存量」定位 872f271，rc=0 |
| DLV-iAn-20261211-072 | FIXED | `47e6826` | delivery-hub | frontmatter `50e5e09` 实为 merge commit（zy rc=128）；本单「凭证装盘取包装钩四条齐」定位 47e6826，rc=0 |
| DLV-iAn-20261211-073 | FIXED | `3afa44f` | delivery-hub | frontmatter `d18f76f` 实为 merge commit（zy rc=128）；本单「真机验收第1批·A-1/A-4 定性」定位 3afa44f，rc=0 |
| DLV-iAn-20261211-074 | FIXED | `52cf379` | delivery-hub | frontmatter `e4df3a7` 实为 merge commit（zy rc=128）；本单「iMusic 批0+批1 七条施工」定位 52cf379，rc=0。业务改动真实落 zhiyuan-app `03e5db2`/`12216e2`（zy rc=0），回执落点仍为 hub |

## 三态计数

- FIXED：**16**
- SUPERSEDED：**0**（无单被令文/历史单明确取代；070 装钩虽由 072 补做，但 070 阻塞取证回执仍在 hub 在册）
- NOT_IN_REPO：**0**（16 单回执文件均真实在册、各有 rc=0 commit）

## 判据复算（审计侧口径）

```
① 表内 16 单齐、无空行 —— 本表 16 行 ✓
② FIXED 每行 cat-file -e <sha>^{commit} rc=0 —— 16/16 在 delivery-hub rc=0 ✓
③ SUPERSEDED 取代单号存在 —— 0 单，N/A ✓
④ NOT_IN_REPO 原因非空且非"忘了" —— 0 单，N/A ✓
```

验证命令（delivery-hub）：
```
for sha in b943cd4 d1fa54d d672546 ed76497 e560b65 72c8550 118c46a 2fee26b \
           4949589 81d6ff0 52f9086 da3f5c7 872f271 47e6826 3afa44f 52cf379; do
  git cat-file -e "$sha^{commit}" && echo "$sha OK"
done
# 实测 16/16 OK
```

## 六域账（B1-5，随本单附交）

**状态 UNKNOWN（整项，不逐域填占位）**。六域定义令文未随仓下发：INSTR-080 只给判据「六域齐、无空值」，未给六个域名分别是什么；全仓 grep「六域 / I-3 / I-5 / 域账」0 命中；知识库检索无结果（ima / tencent_docs / meeting / drive exchange_failed）；MASTER-V2:247 同样只给判据不给定义。

按 S-07「素材为准、歧义只列疑点不脑补」与令「每域一条可机检或显式 UNKNOWN」：不编造六个域名来凑「六域齐」（编名凑数比留 UNKNOWN 更假）。待审计侧补发六域域名清单后逐域补写。

同步已核的相邻口径：0.2.59–62 四行台账 `RELEASES.md:11-14` 均已补非空（含 code/日期/说明/APK/md5），符合「核不到记 UNKNOWN、两边都不许空」；佐证 `DLV-iAn-20261210-028.md:56` / `DLV-iAn-20261210-029.md:64`。
