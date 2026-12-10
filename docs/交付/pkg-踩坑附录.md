# pkg.sh 踩坑附录（事后排错手册）

> **本文件是事后排错手册，不是开工判据。开工判据在 `protocol/bin/preflight-all.sh`（六 CHK 三态）——开工先跑 `bash pkg.sh --preflight`，红则停，不许往下。**
>
> 降级来源：INSTR-iAn-20261210-028 T5。原 7 条挂在 `pkg.sh` 顶部正文，位置错了——把规则做成事后 FAQ，导致「撞了才知道」。原文整体搬到这里，正文只留一行 `--preflight` 指引。

---

## 7 条真实踩坑（按现象查：现象 → 原因 → 处理）

① **「RELEASES 占位行格式不符」/ ship.sh 前置校验 FAIL**
原因：RELEASES.md 新版本的 APK 列 md5 处写成了「⏳待出包」；
处理：占位行必须写「⏳待构建」（ship.sh:64 硬校验），且整行 ≥7 列（md5 列留空、机检列放「⏳待构建」）。

② **「占位行列数不足」/ pkg.sh 取 cols[-3] 越界**
原因：RELEASES.md 版本行只有 6 列；
处理：补齐 7 列（版本/code/日期/做了什么/APK名/md5/机检），格式对齐表头与上一版行。

③ **「ERR|缺 claim 文件 claims/vX.json」**
原因：version.properties 步进后没建对应 claim；
处理：复制上一版 claim 改版本号与承诺断言，`python3 verify/claim_gate.py claims/vX.json` 过了再出包。

④ **claim_gate FAIL：取到旧线 claim**
原因：不带参数跑 claim_gate 会默认取最新（可能命中旧线 v0.7.x）；
处理：正门是指定文件参数 `claim_gate.py claims/v0.2.x.json`。

⑤ **编译错「unresolved reference / e: 」在预编译段就退**
原因：SopEntry/Kotlin 字符串里写了未转义的 `$变量`（字符串模板）或 `<` `>` 未转义；
处理：按报错行修——纯文本里的 `$` 写 `\$`；改完直接重跑 pkg.sh。

⑥ **dry-run ACCOUNT_GATE FAIL**
原因：改了受门禁保护的文案（「当前身份：」「恢复作者身份」等锚点）；
处理：先查 verify/account_gate.py 锚点表（WK-09 纪律），文案对齐锚点或改锚点并跑 account_gate 全绿。

⑦ **SHIP_OK 后 md5 与 RELEASES 不一致**
原因：手抄 md5 抄错行；
处理：以 pkg.sh 日志 SHIP_OK 行为准回填，再 md5sum 实测 APK 复核一遍（两处一致才算完，B-13）。

---

## 为什么降级

这 7 条内容都对，但它们是「撞了才知道」的事后手册。真正的开工约束已由 v1.25 `preflight-all.sh` 六 CHK 前置（NAME/ZIP/TRIPLE/ARTIFACT/RULES/PATH），开工先跑即可在编译/出包/提交前就拦住，不必等撞坑。正文保留 FAQ 只会让规则看起来像建议而非判据。
