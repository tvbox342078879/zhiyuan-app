# PROGRESS — 进度真源（新线 v0.1.0 起）

> 唯一事实源。行号/文件可引用。旧线 0.1.x～0.7.x 进度归档于 `archive/pre-0.1/PROGRESS-old.md`，**勿用**。
> 更新约定：每版交付后更新「已完」表 + 「在途/待办」owner/next/due。

## 已完（新线）

| 期 | 内容 | 验收落点 | 状态 |
|---|---|---|---|
| 0 基线固化 | 源码落 `zhiyuan-app`；编译验证 | `gradle assembleDebug` rc=0、3m53s、app-debug.apk 73.9MB；JDK20 实测可编 | ✅ 2026-12-05 |
| — 凭证自取 | 从资料库 node=3VAQ3GDTaeKsPv5LOe4l0n 取腾讯云凭证 zip，0600 恢复 | `list_buckets` rc=0，2 桶 ap-shanghai 可读（写权限 AccessDenied，已降级） | ✅ |
| 1 git 骨架 | README/HANDOFF/PROGRESS/RELEASES/.gitignore/docs/项目地图 | 五件套齐；推远端 main + tag `base/0.1.0` | ✅ 2026-12-05 |
| 3 部署侧 | 云函数 `action=version` + `release/update.json` + 自动更新契约文档 | `curl ?action=version` code 200 返回 v0.1.0；`gh api` 读回 742B；commit f91fcb7 | ✅ 2026-12-05 |
| 4 App 侧代码 | 宫格第12格 + UpdateClient + UpdatePanel + FileProvider cache-path | `claims/v0.1.0.json` 6/6 PASS；`ship.sh --dry-run` 全过（claim 6/6、机检 36/36、222/222）；编译验证中 | 🔄 2026-12-05 |

## 在途

| 项 | owner | next | due |
|---|---|---|---|
| 第 4 期编译验证 | 我 | 读 `build4.log` rc，绿则 commit/push，红按 `^e:` 修 | 编译完成通知 |
| 第 5 期出包 | 我 | `./pkg.sh` → 回填 update.json md5/size → Release v0.1.0 传 APK → push | 第 4 期编译绿后 |
| 真机验证升级闭环 | 我+用户 | 卸载旧包 → 装 v0.1.0 → 第12格点更新走通 | 出包后 |

## 待办（B-14）

| 项 | owner | next | due |
|---|---|---|---|
| 旧包 code157 → 新线 code1 降级 | 用户 | 首版必须卸载旧包手动装一次 | 装引导版时 |
| COS 写权限不通，APK 暂走 Releases（国内偏慢） | 我 | 待主账号给 usrsig-agent 加 `cos:PutObject` 后切回 COS 主链 | 用户开通策略后 |
| 冷启动静默查更新（本期先做手动入口） | 我 | 首页轻提示 + 宫格红点，不弹窗打扰 | 第 5 期后 |
| 版8/9/10 三项交互真机回归未完成 | 用户 | 用户真机验（横屏不退出/点歌不跳转/线路切换） | 用户方便时 |
| qq/kuwo/5sing 搜得到取不了（music_shim url_auto 未实现） | 我 | 排期补取链 | 后续版本 |

## 硬约束

- 版本三联动：version.properties + RELEASES 表顶 + claims/vX.json，`release_check.py` 绿。
- 出包正门 `bash pkg.sh`，零参数（内置预编译→dry-run→出包→复核）。
- 凭证零明文进仓（B-05）；三态诚实，查询失败不误报"无新版"（B-02）。
