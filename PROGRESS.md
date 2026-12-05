# PROGRESS — 进度真源（新线 v0.1.0 起）

> 唯一事实源。行号/文件可引用。旧线 0.1.x～0.7.x 进度归档于 `archive/pre-0.1/PROGRESS-old.md`，**勿用**。
> 更新约定：每版交付后更新「已完」表 + 「在途/待办」owner/next/due。

## 已完（新线）

| 期 | 内容 | 验收落点 | 状态 |
|---|---|---|---|
| 0 基线固化 | 源码落 `zhiyuan-app`；编译验证 | `gradle assembleDebug` rc=0、3m53s、app-debug.apk 73.9MB；JDK20 实测可编 | ✅ 2026-12-05 |
| — 凭证自取 | 从资料库 node=3VAQ3GDTaeKsPv5LOe4l0n 取腾讯云凭证 zip，0600 恢复 | `list_buckets` rc=0，2 桶 ap-shanghai 可读 | ✅ |
| 1 git 骨架 | README/HANDOFF/PROGRESS/RELEASES/.gitignore/docs | 五件套齐；空会话读 README 顺序能接手 | ✅ 2026-12-05 |

## 在途

| 项 | owner | next | due |
|---|---|---|---|
| 推 `zhiyuan-app` 仓 + tag `base/0.1.0` | 我 | git init + commit + remote push | 本轮 |
| 第 3 期部署侧 | 我 | pkg.sh 接 ship（APK→COS→update.json→push git）+ 云函数 action=version | 待定 |
| 第 4 期 App 侧 | 我 | 权益页第12格 + UpdateClient + 下载安装闭环 | 待定 |

## 待办（B-14）

| 项 | owner | next | due |
|---|---|---|---|
| 出 v0.1.0 引导版，真机验证升级闭环 | 我 | 出包 + 用户卸载旧包装新版 | 部署/App 侧完成后 |
| 旧包 code157 → 新线 code1 降级 | 用户 | 首版必须卸载旧包手动装一次 | 装引导版时 |
| 版8/9/10 三项交互真机回归未完成 | 用户 | 用户真机验（横屏不退出/点歌不跳转/线路切换） | 用户方便时 |
| qq/kuwo/5sing 搜得到取不了（music_shim url_auto 未实现） | 我 | 排期补取链 | 后续版本 |
| 独家音源 v6+ 反篡改守不住 | 我 | 已换 fish_music v1.9.0 实测可替 | 已缓解 |

## 硬约束

- 版本三联动：version.properties + RELEASES 表顶 + claims/vX.json，`release_check.py` 绿。
- 出包正门 `bash pkg.sh`，零参数。
- 凭证零明文进仓（B-05）。
