# HANDOFF — 交接真源（每次交付更新）

> 更新：2026-12-05 · 新线 v0.1.0 / code 1 · 身份 `netdisk-app-dev`「知源·Android网盘助手」

## 当前状态

- **新线已建立并推远端**：以资料库 0.7.105（播放优化版10）源码树为基线，版本 0.1.0/code1 起算。旧 0.7.x 线作废、进 `archive/pre-0.1/`。远端 `tvbox342078879/zhiyuan-app` main 分支 + tag `base/0.1.0`。
- **第 0 期完成**：基线包编译实测 rc=0（3m53s，73.9MB，JDK 20 可编）。
- **第 1 期完成**：git 真源五件套（README/HANDOFF/PROGRESS/RELEASES/docs/项目地图）+ `.gitignore` + tag，空会话读 README→HANDOFF→PROGRESS 即可接手。
- **第 3 期完成**：云函数 `action=version` 部署 SCF 实测 `curl ?action=version` 返回 v0.1.0 清单 code 200；`release/update.json` 契约 + `docs/自动更新契约.md` 已推远端。
- **第 4 期（本轮）代码完成**：权益宫格第 12 格「检查更新」+ `UpdateClient`（三态诚实/主备链/md5/FileProvider 安装）+ `UpdatePanel`；`claims/v0.1.0.json` 6/6 通过，出包正门 dry-run 全过。编译验证中（日志 `build4.log`）。
- **凭证**：`~/.git-credentials` + `~/.config/gh/hosts.yml`（gh 已登录 tvbox342078879）+ `/root/tc_cred.json`（0600，腾讯云子账号 usrsig-agent，仅 list_buckets 可读）。
- **COS 写权限实测不通**：两个凭证 `put_object` 均 AccessDenied；已按用户预授权降级 git 兜底，APK 走 GitHub Releases。要切回 COS 需主账号给子账号加 `cos:PutObject` 策略。

## 术语（别混）

| 词 | 指什么 |
|---|---|
| 新线 | 2026-12-05 起，v0.1.0/code1 起算，本仓 |
| 旧线 | 0.1.x～0.7.x，归档 `archive/pre-0.1/`，勿用 |
| 基线包 | 资料库「0.7.105 播放优化版10」= 本仓 `app/` 源码 |
| 真源 | version.properties（版本）/ PROGRESS.md（进度）/ HANDOFF.md（状态）/ RELEASES.md（台账） |
| update.json | 部署侧写、App 侧读的更新契约，git 真源，云函数代理查询 |

## 习惯（用户偏好，违反会被纠正）

- 全程简体中文；结论前置、不说客套/开场白；每轮末尾收敛「做了什么/凭什么/下一步」。
- **要实测别猜**：报错/超时=无法判定，不给肯定否定结论；"编译未跑"就明说未跑。
- **别跑偏**：用户说百度就别按夸克修；用户说暂停就停。改动前先确认基线。
- 用户不耐烦反复拍板：默认值能定的就定（仓=zhiyuan-app、托管=COS失败已降级 Releases、更新=弹窗确认），只在真正分叉处问。

## 下一步（B-14 带 owner）

1. owner=我：等第 4 期编译结果（`build4.log`），绿则 commit/push；红则按 `^e:` 修后重编。
2. owner=我：第 5 期出包——`./pkg.sh`（零参数）出 v0.1.0 包 → 回填 `update.json` 的 md5/size → GitHub Release v0.1.0 传 APK → push git。
3. owner=我：真机验证——旧包卸载后装 v0.1.0 → 权益页第 12 格「检查更新」点通全流程。
4. owner=用户：旧包 code157 → 新线 code1 是降级，Android 拒装；**第一版必须卸载旧包手动装一次**，之后覆盖升级数据全留。
5. owner=我：基线未决项（见 `docs/功能清单.md`）——版8/9/10 交互真机回归、qq/kuwo/5sing 取链缺口。

## 凭证路径（零明文，B-05）

| 通道 | 路径 | 状态 |
|---|---|---|
| git/gh | `~/.git-credentials`、`~/.config/gh/hosts.yml` | 已验，gh 已登录 |
| 腾讯云 COS | `/root/tc_cred.json`（0600） | 已验：list_buckets OK，**写权限 AccessDenied** |
| 备份原件 | 资料库「知源app」文件夹 node=eQksSpJbZZ2IPkYU2EK1VK 三个凭证 zip | 本轮自取过腾讯云那份 |
