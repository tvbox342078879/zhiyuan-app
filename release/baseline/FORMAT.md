# 期望库 baseline 格式（阶段0：只定字段格式，不填数值）

> 来源：用户 2026-12-08《施工总方案 v1.1 · 一次性派单》正文压缩版（飞书②「样本库与期望库格式 v1」逐字落字稿）。
> 落字纪律：逐字落字，不自行解释；本阶段只定字段格式，不填数值。

## 一、位置

`release/baseline/v0.2.xx.json`

## 二、字段

`version` / `code` / `captured_at` / `device` / `android` / `items{}` / `tolerances{}`

- **items 示例键**：home.firstFrameMs / music.firstFrameMs / island.bounds / island.windowVisibility / workshop.nodes / diag.lightPackMs
- **tolerances 三种类型**：max | bbox(drift) | exact

## 三、格式模板（数值留空，仅示意结构）

```json
{
  "version": "",
  "code": "",
  "captured_at": "",
  "device": "",
  "android": "",
  "items": {
    "home.firstFrameMs": "",
    "music.firstFrameMs": "",
    "island.bounds": "",
    "island.windowVisibility": "",
    "workshop.nodes": "",
    "diag.lightPackMs": ""
  },
  "tolerances": {
    "<键名>": "<max|bbox(drift)|exact>"
  }
}
```

> 本模板是格式示意（`FORMAT.md` 内代码块），不是 baseline 实例文件；`release/baseline/` 下本阶段不生成带数值的 v0.2.xx.json，避免"无 baseline 不许发版"闸被空文件误触发。真实 baseline 待 M0 D4.5 采集。

## 四、规矩（逐字）

- **B-01** 只许新增键，改旧键语义 = 新键 + 旧键标 deprecated
- **B-02** 每版必须有，缺 = 判红（挡发版）
- **B-03** diff 只报三种：新增红 / 转绿 / 键消失
- **B-04** 键消失 = 判红（等于悄悄砍观测点）
- **B-05** 容差未定义的新键 = 判黄，不许默认"相等即通过"
- **B-06** 无 baseline 不许发版（与 mapping 归档同一条闸）
