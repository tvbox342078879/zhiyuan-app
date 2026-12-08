# 样本库格式（阶段0：字段不许缺，内容可空）

> 来源：用户 2026-12-08《施工总方案 v1.1 · 一次性派单》正文压缩版（飞书②「样本库与期望库格式 v1」逐字落字稿）。
> 落字纪律：逐字落字，不自行解释；内容可空，字段不许缺、不许加减。

## 一、位置

`docs/诊断/samples/D-201/{bad,not_bad}.json` … D-206 同理。

## 二、单条字段（固定七项，不许加减）

`code` / `kind(bad|not_bad)` / `verdict(dead|alive)` / `features(只放原始数值)` / `note` / `source(field|built)` / `date`

## 三、规矩（逐字）

- **S-01** 每条码至少 bad + not_bad 各一，缺一判红
- **S-02** not_bad 被判成死 = 误判，比漏判更该拦
- **S-03** features 只许原始数值，不许放 detail/deathCause
- **S-04** source=field 必须能指到一次真实发生（日期+机型），不许编
- **S-05** 样本随码表走版，删样本 = 判据失效

## 四、本阶段空样本说明

12 个样本文件（D-201..D-206 × bad/not_bad）七字段齐备、枚举字段取合法值，数值/备注/日期留空：
`features={}`、`note=""`、`date=""`；`source=built`（S-04 禁止无真实发生时填 field，故不编造 field）；
`verdict` 按 kind 字面取值（bad→dead、not_bad→alive），仅为占位，非判据结论。真实现场样本待 M0 采集填入。
