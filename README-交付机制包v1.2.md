# iAn 交付机制包 v1.2 — 放在这里先读这一页

一次交付、四件事：**出包别白等、落仓别找门、发版别断档、资料库别白传。**

## 包里有什么，往哪放

| 文件 | 落到仓内 | 干什么 | 已验证 |
|---|---|---|---|
| `ship_one.sh` | 仓根 | 唯一前台入口：plan/code/pkg/publish/lib/all | `bash -n` 过；真仓 `plan` 跑通，shim 自动选中仓内副本 |
| `ship_order_gate.py` | `verify/` | 交付顺序闸 S0–S6，缺一处即 BLOCK | 对 v0.2.58 实跑：只剩 S3（无 Release）一项硬缺口 |
| `claim_bootstrap.py` | 仓根 | 从上一版派生本版 claim，取代手抄 | 实跑 v0.2.59：claim_gate 立即判 FAIL，红得正确 |
| `pack_zip.py` | 仓根 | 把 apk 封成 zip（资料库只收 zip），含 DELIVERY.json | 编译过；四件内容可机检 |
| `lib_upload_check.py` | 仓根 | 按正文判上传回执，不信 `UPLOAD_RC` | 四态实跑全对（rc=0 假绿→UNKNOWN、error→REJECT、真回执→PASS、错夹子→REJECT） |
| `build_fast_setup.py` | 仓根 | 构建体检 E1–E4 + 单 ABI 开关 | 实跑：local.properties / CHAQ_PYTHON 两项直接 BLOCK |
| `出包交付顺序-机制v1.md` | `protocol/` 或 `docs/交付/` | 机制真源（S0–S6 + 资料库通道） | — |
| `落仓慢的根因-单入口方案.md` | `docs/交付/` | 四个正门重叠的证据与收敛建议 | — |
| `iAn-提速包v1.md` | `docs/交付/` | 三层慢因与砍法 | — |

## 按这个顺序用（别跳）

```bash
# 0 先体检，别急着构建
python3 build_fast_setup.py --repo .

# 1 只改 Kotlin → 只验编译（不进 Chaquopy/dex/签名）
export GRADLE_USER_HOME=/workspace/.gradle
./gradlew :app:compileDebugKotlin --console=plain

# 2 落仓：一条命令，自报家门
./ship_one.sh plan
./ship_one.sh code "wip: <一句话>"

# 3 出包（单架构）+ 交付顺序闸
./ship_one.sh pkg

# 4 发布（claim 自动派生）+ 顺序闸
./ship_one.sh publish

# 5 资料库：封 zip → 上传 → 按正文核回执 → 写回执
./ship_one.sh lib
cat resp.txt | python3 lib_upload_check.py --stdin \
  --payload /workspace/交付/lib_upload_payload.json --repo . --write-receipt

# 6 全绿判据
GH_TOKEN=<token> python3 verify/ship_order_gate.py --ver <ver> --code <code> --repo .
# rc=0 才算这一版闭环
```

## 三条不许

1. **不许把 `UPLOAD_RC=0` 当上传成功**——iAn 自己实测过它是假绿，按正文判。
2. **不许传裸 apk**——资料库历史同款拒收，一律 zip。
3. **不许台账先行**——`RELEASES.md` 写在 Release 和资料库回执之后。

## 已知未做（别当已完成）

- v0.2.57 / v0.2.58 / v0.2.59 的 Release 仍缺，S3 仍红；
- `pkg.sh` / `ship.sh` 双"唯一入口"未收敛，只给了建议，没替代；
- `push.sh:19` 仍指宿主路径，`ship_one.sh` 已绕开，但 `push.sh` 本身没改；
- 真机三项回归（三态切换 / 榜单出列表 / 末行不被底栏遮）仍未做。
