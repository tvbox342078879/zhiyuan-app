# LANES 差集台账（P9 判据配套 · 唯一登记处）

> 判据：`verify/lanes_registry_check.py` 扫 `music_shim.py` 的 `platform == "…"` 字面量与
> `LANES` key 双向比对；差集里每个 key 必须在本文件有 `- key：原因` 条目，否则红。
> 列出差集不是补漏，而是**有意例外登记**（M7）：key 与分支不一一对应处，逐条写明为何。

## 基准快照（2026-12-09）

- 字面量集合 S（url_auto 分支）：kuwo / migu / kugou / qianqian / missevan / 5sing / netease / gray
- LANES key 集合 K：kuwo / migu / kugou / qianqian / missevan / qq / 5sing / netease
- K − S = `{qq}`　　S − K = `{gray}`

## K − S：在 LANES 但无 url_auto 分支

- qq：QQ 仅搜不取（vkey 需登录），`url_auto()` 无 `platform == "qq"` 分支；LANES 保留该 key 以覆盖 8 线注册与遥测上报，`url` 用 `_qq_url` 占位（callable、诚实返 ERR），GOLD 校准走真值集 tx.php 快照链。

## S − K：有 url_auto 分支但未入 LANES

- gray：灰度占位源（flac.music.hi.cn），无对应真实平台线路；`url_auto()` 保留分支供历史 TSV 兼容，但不作为测活线路注册，故不入 LANES（工单 P9 明确 gray 待定）。

## 变更纪律

- 新增线路：LANES 加 key + 本表按 S/K 差集同步登记 + GOLD 同步扩（每线 2 首×2 档，P19 不许 8 线不变却扩线路）。
- 本文件只登记差集原因，不复制 LANES 条文（M2 引用不复制）。
