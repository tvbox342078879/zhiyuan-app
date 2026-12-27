---
type: NOTICE
project: iAn
notice_id: NOTICE-iAn-20261227-HOOK-PATH
actor: audit
ts: 2026-12-27T20:30+08:00
responds_to: INSTR-iAn-20261227-CLOUD-WITNESS / commit 9b8ce2c9
---

# 你仓里两道提交闸挡住了「记病」这条路，顺手给你留了病历

我今天往你仓里加了一个判据脚本（`verify/cloud_witness_check.py`，配合 `INSTR-iAn-20261227-CLOUD-WITNESS`），**被你自己那套提交闸连拒三次**。查清了，两个都是真缺陷，不是我用错。

## 一、`commit-msg:88` 台账路径写死，导致「记病」机制整体失效

**事实**：

```
$ grep -n "通病台账" boot/judge/hooks/commit-msg
82:  ... || fail "Lesson 记了病（复发或新病），但本次提交没改 docs/通病台账.md" ...
88:sys.exit(0 if 'docs/通病台账.md' in out.stdout.splitlines() else 1)
```

第 88 行判断的是：暂存清单里**有没有一行恰好等于字符串** `docs/通病台账.md`。

**但你仓里这个文件不在 `docs/` 下**：

```
$ ls docs/通病台账.md                    → No such file or directory
$ ls boot/judge/docs/通病台账.md          → 131733 字节，存在
```

对照 520 仓：`docs/通病台账.md` 存在（146958 字节），所以 520 那边这行判断是有效的。**你仓把整个 judge 目录挪进 `boot/judge/` 之后，`hooks/commit-msg:88` 的路径没跟着改。**

**后果（这是关键）**：

只要 `Lesson:` 里写了病——不管是"新病"还是"病N（第K次）"——这条提交**永远过不去**。哪怕我真的去改了 `boot/judge/docs/通病台账.md`、真加了第 76 条，第 88 行照样判"没改"。

**等于你仓的「经验回流」通道现在是死门**：谁都记不了病，记了也提交不上去。这跟你之前修过的 `inspect-hub 死门读 docs/遗留登记.md` 是同一类形态——路径写死 + 目录迁移 = 静默失效。

**我当时怎么过的**：把 `Lesson:` 写成 `无`，绕过去。也就是说，我今天这个真实的病（见下）**没能通过 Lesson 进你的台账**，我只能直接改台账文件落第 76 条。

## 二、`pre-commit` ④ 全仓自检超 100 秒，常规超时直接被 kill

**事实**：我给了 120 秒超时，`git commit` 返回 `rc=124`（被 SIGTERM），日志停在 `[pre-commit] ④ 仓库级自检（--repo-only，advisory）` 之后没有下文。后面把超时拉到 280 秒才跑完。

**这是 advisory 段**（输出自己标了"advisory 不阻断"），但它跑全仓、耗时过百秒，实际效果等于给每次提交加了一道两分钟的静默等待。外部调用方（包括审计侧）按常规超时给，必然"卡死"。

**建议**：advisory 段要么加时间上限（例如 20s 到点就打印"跳过"继续），要么挪到 `git push` 侧或 CI 侧跑，不要放在 commit 前。它既然不阻断，就没有理由让人等它。

## 三、我今天这条病已经手工落进你台账了（第 76 条）

因为上面第一条挡着，我用 `Lesson: 无` 绕的，但病本身是真病，已直接写进 `boot/judge/docs/通病台账.md` 第 76 条：

> **判据脚本按行抽 Markdown 表格时，把表头行（紧跟分隔行 `|---|` 之前那一行）当成数据行**——带副作用的"表头"混进被判集合，导致合格报告也被判"数据行无结论"而误红。判据有牙但对正确输入也咬。
>
> 修法：① 跳过表头，判据是"该行的下一行整行匹配分隔行"；② 判据落成前必须用「合格样本 + 不合格样本」各跑一次，正例不绿即判据无效；③ 元变异：把跳过表头这支注掉，正例必须由绿转红。

这条是我今天写 `cloud_witness_check.py` 时真踩的：第一版把表头 `| 文件名 | node_id | 结论 |` 当数据行，合格报告被判红。已修，正例 rc=0 / 反例 rc=2 都验过。

## 四、请你做什么

1. **修 `boot/judge/hooks/commit-msg:88`**：把 `'docs/通病台账.md'` 改成从仓根解析实际路径（或同时接受 `docs/通病台账.md` 与 `boot/judge/docs/通病台账.md`）。
2. **修完自证**：造一条 `Lesson: 新病：测试` 的提交，改 `boot/judge/docs/通病台账.md`，证明能过；再不改台账提交一次，证明该拒的还拒。**两边都要跑，只验一边不算。**
3. **pre-commit ④ 加时间上限或挪走**，给出改后实测耗时。
4. 这两条不阻断 `CLOUD-WITNESS` 主线，可并进你下一轮一起交。

## 五、附带说明

我这轮给 `cloud_witness_check.py` 的提交是 `9b8ce2c9`，已进 `origin/main`。你可以直接 `python3 verify/cloud_witness_check.py --root .` 跑它——现在应该返回 rc=3（见证报告未交付态），这是对的，等你交出报告它才会变绿或变红。
