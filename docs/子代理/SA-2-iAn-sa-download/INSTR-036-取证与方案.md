# INSTR-iAn-20261210-036 · SA-2 交付
owner: iAn-sa-download
> 仅取证 + 方案，未改任何 .py/.kt 业务代码、版本文件、RELEASES；所有事实带 file:行号，指不回源码处标「⚠️ 无出处（推测）」。取证源为真源 `app/src/main/python/`，`app/build/python/sources/debug/` 为构建产物不取证。

## 分项 1 · 取证：两条路径策略相反

### 1.1 命中清单（精确 file:行号 + 原文，脱敏：无真实 sign 值）

| # | 落点 | 原文 | 所属函数/语义 |
|---|---|---|---|
| A | `pan_shim.py:4584` | `url = (url or '').replace('&amp;', '&')   # 百度签名串 &amp; 还原，否则 CDN 403` | `cmd_pan_link`（定义 `pan_shim.py:4559`）流式取链 |
| B | `pan_shim.py:4702` | `url = (url or '').replace('&amp;', '&')` | `_dl_url`（定义 `pan_shim.py:4684`）下载入口 |
| C | `dl_engine.py:114-116` | `def _clean_url(url):` / `"""只把会让 urllib 抛 InvalidURL 的空白转 %20，鉴权参数一个字节不改。"""` / `return ''.join('%20' if c in ' \t\r\n' else c for c in (url or ''))` | 下载引擎 URL 清洗，**不还原** `&amp;` |
| D | `dl_engine.py:133` | `'31362': '直链签名错误：检查 &amp; 是否还原为 &',` | `_BAIDU_403_HINT`（`dl_engine.py:130-134`）排错文案 |
| E | `pan_shim.py:4787` | `'31362': '直链签名异常（检查 &amp; 是否还原为 &）'}` | `_BAIDU_CDN_ERRNOS`（`pan_shim.py:4785-4787`）排错文案 |
| F | `dl_engine.py:661` | `u = _clean_url(url)` | `download`（定义 `dl_engine.py:650`）主入口，实际下发 URL 只过 C、不过 A/B |

### 1.2 门控条件与分片约束

- `pan_shim.py:4583` `if spec.get('unescape_amp'):` 与 `pan_shim.py:4701` 同：A/B 两处还原**受 meta 开关控制**。
- `pan_shim.py:1220` `'unescape_amp': True, 'max_seg': 4 * 1024 * 1024},` 属 `baidu` 条目（起始 `pan_shim.py:1218`）；`pan_shim.py:1213-1214` 的 quark/uc 条目无此开关。全仓 `unescape_amp` 仅 `pan_shim.py:1208/1220/4583/4701` 四处命中。
- `pan_shim.py:1208` 注释：`meta 集中声明下载头/分片约束：ua/referer/unescape_amp/max_seg/alt_ua`。
- `dl_engine.py:128` 注释：`31360=直链过期；31362=签名错误。均与登录态无关，改 Cookie 无效。`

### 1.3 范围外第三个命中（B-15 同类排查）

`pan_shim.py:2754` `loc = m.group(1).replace('&amp;', '&')`，注释见 `pan_shim.py:2746`：`GET udb_login.jsp → 正则 location.href='...' → &amp;还原`。该处属**登录重定向解析**，非下载直链，不纳入 INSTR-036「三处统一」范围；但反向验证统计会命中，须单独区分（见分项 4）。

### 1.4 矛盾定性

- 事实：文案 D/E 要求 `&amp;` 还原（`dl_engine.py:133`、`pan_shim.py:4787`），而实际下发 URL 的 `dl_engine.py:661` 只经 C（`dl_engine.py:114-116`），不含还原动作。
- 结论：**文案先行、修复未落地**，两条路径策略相反（A/B 还原、C 不还原）。
- ⚠️ 无出处（推测）：真机 0.2.63「赫拉克利特：朴素辩证法（下）.mp3」errno=31362 的具体触发链（该 URL 是否带 `&amp;`、由 Kotlin 直连还是经 `_dl_url`）本仓源码未取证到日志落点，仅有任务背景描述，需分项 3 真机取证坐实。

## 分项 2 · 方案：抽公共函数统一三处

### 2.1 公共函数（落点 `dl_engine.py`，紧邻 `_clean_url`（`dl_engine.py:114-116`）之后）

```python
def _dl_url_fix(url):
    """直链 &amp;→& 统一还原（唯一落点）；不做 html.unescape 全量反转义。"""
    return (url or '').replace('&amp;', '&')
```

理由：`pan_shim.py:4571/4691` 等多处已 `import dl_engine`，`pan_shim.py:4585/4234/4626` 已直接调 `dl_engine._clean_url`，低层模块放公共函数不新增依赖。**只做 `&amp;→&`**：全量 `html.unescape` 会连 `&lt;/&quot;` 一起改，存在改动签名原文的风险（⚠️ 无出处（推测）：未见签名含这些实体的源码证据，属保守边界）。

### 2.2 三处接线（不改语义、保留门控）

1. `dl_engine.py:661`：`u = _clean_url(_dl_url_fix(url))`（入口统一；`_clean_url` 仍只转空白，见 `dl_engine.py:115`）。
2. `pan_shim.py:4584`：`url = dl_engine._dl_url_fix(url)`（保留 `pan_shim.py:4583` 的 `unescape_amp` 门控与行尾注释）。
3. `pan_shim.py:4702`：`url = dl_engine._dl_url_fix(url)`（保留 `pan_shim.py:4701` 门控）。

还原幂等（`&` 不会被再次匹配），A/B 与 1 重复调用无副作用。风险点：非百度平台若直链含字面 `&amp;` 参数名会被改（⚠️ 无出处（推测），源码无证据；如需平台门控由调用方按 `unescape_amp` 约束，`pan_shim.py:1220` 为现成开关）。

### 2.3 `test_dl_engine.py` 补用例（接在现有 `_clean_url` 用例 `test_dl_engine.py:27-30` 之后）

现有风格见 `test_dl_engine.py:28-30`（`assert` + `ok(name)`）：

```python
# 1b) 直链 &amp; 统一还原：请求URL必须是 &，空白仍转 %20（INSTR-036）
_fx = 'https://x/a?sign=1&amp;t=2&name=a b'
assert dl_engine._dl_url_fix(_fx) == 'https://x/a?sign=1&t=2&name=a b'
assert dl_engine._clean_url(dl_engine._dl_url_fix(_fx)) == \
       'https://x/a?sign=1&t=2&name=a%20b'   # 与 download 入口 dl_engine.py:661 等价
# 接线哨兵：函数写了不算，必须接在 download 入口（防假绿）
assert '_clean_url(_dl_url_fix(url))' in open(dl_engine.__file__).read()
ok('直链 &amp; 统一还原：请求URL为& + 空白仍%20 + 入口已接线（INSTR-036）')
```

说明：用组合断言替代真调 `dl_engine.download` 真身（`dl_engine.py:650-661` 会建分片目录并发网络请求，离线自检不适用）；`sign=1` 为占位符，不引入真实签名。断言口径对应「请求 URL 是 `&` 且 `%20` 仍生效」。

## 分项 3 · 若还原后仍 31362：二段取证路径

> 以下为**取证/处置方案**，尚未真机验证；所有打印均脱敏，不回显 sign/token 值。

**第一段（确认还原生效与时间差）**
1. 在 `dl_engine.py:661` 入口处打印三个量：`len(url)`（直链长度）、`'&amp;' in url`（布尔）、取链时间戳与下载发起时间戳之差（秒）。只打数字/布尔，不打 URL 原文（对齐 `dl_engine.py:138-140`「不回显 URL/签名串」口径）。
2. 判据：`'&amp;' in url` 为 False → 还原已生效，31362 不是 `&amp;` 残留，转第二段；为 True → 还原未覆盖该入口，回查 `pan_shim.py:1220` 门控与 `dl_engine.py:661` 接线。

**第二段（分片与时效）**
1. 核 4MB 分片是否生效：`pan_shim.py:1220` 的 `max_seg=4*1024*1024` 是否下发；`dl_engine.py` 分片对齐算法等价复算见 `test_dl_engine.py:92-112`（每片起点 4MB 整数倍）。若分片超限，`dl_engine.py:128` 明示诱因之一为「单片超 5MB 硬限」，先限片。
2. 若时间差超阈值（直链签名有时效，`dl_engine.py:128` `31360=直链过期`、`:133` `31362=签名错误`），改为**下载前即时取链**：在 `dl_engine.download`（`dl_engine.py:650`）之前重新走 `DL_SPECS`（`pan_shim.py:1210`）resolver 取新链，不复用缓存直链；阈值具体数值需真机多组时间差样本确定（⚠️ 无出处（推测）：本仓未取证到签名时效阈值常量）。

## 分项 4 · 反向验证（含口径差异，避免假阴性）

**口径差异（必须先声明）**：任务给定模式 `replace('&amp;','&')`（无空格）与源码实际写法 `replace('&amp;', '&')`（`pan_shim.py:4584/4702/2754`，逗号后有空格）不一致；照抄无空格模式基线即 `grep -c` = 0，是**假阴性**，不可用。须用带空格模式。

| 阶段 | 命令（真源目录） | 实测/期望 |
|---|---|---|
| 基线（已实测） | `grep -cn "replace('&amp;', '&')" app/src/main/python/pan_shim.py app/src/main/python/dl_engine.py` | `pan_shim.py:3`（4584/4702/2754）、`dl_engine.py:0` |
| 无空格模式基线（已实测） | `grep -cn "replace('&amp;','&')" ...` | 两文件均 0 → 假阴性，禁用此口径 |
| 终态·下载直链口径（方案落地后） | 限定 `pan_shim.py:4580-4705` + `dl_engine.py` 全文件 | 仅 `dl_engine.py` 公共函数 **1 处**；`pan_shim.py:4584/4702` 已改为 `_dl_url_fix` 调用、不再含 replace |
| 终态·全文件口径（方案落地后） | `grep -cn "replace('&amp;', '&')" app/src/main/python/*.py` | 应为 **2 处**：公共函数 1 + `pan_shim.py:2754` 登录解析 1（分项 1.3，不在统一范围） |

结论：`grep -c` 须只剩公共函数一处——**仅在「下载直链口径」成立**；全文件口径因 `pan_shim.py:2754` 语义不同保留 1 处，满足 B-15「孤例留记录、不静默吞掉」。

## 交付摘要

- 三处路径取证命中数：任务指定落点 **4 个**（A `pan_shim.py:4584`、B `:4702`、C `dl_engine.py:114-116`、D `:133`），补充 E `pan_shim.py:4787`、F `dl_engine.py:661`；`replace` 字面命中 `pan_shim.py` **3 处**（含范围外 `:2754`）、`dl_engine.py` **0 处**。
- 方案要点：① `dl_engine.py` 新增唯一公共函数 `_dl_url_fix()`，只做 `&amp;→&`；② 三处接线（`:661`/`:4584`/`:4702`），pan_shim 保留 `unescape_amp` 门控；③ `test_dl_engine.py:27-30` 后补组合断言 + 接线哨兵，并给出还原后仍 31362 的二段脱敏取证路径。
- 未改任何业务代码；反向验证口径差异已在分项 4 显式登记。
