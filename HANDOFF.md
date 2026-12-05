# HANDOFF — 交接真源（每次交付更新）

> 更新：2026-12-05 · 新线 v0.1.0 / code 1 · 身份 `netdisk-app-dev`「知源·Android网盘助手」

## 当前状态

- **新线已建立并推远端**：以资料库 0.7.105（播放优化版10）源码树为基线，版本 0.1.0/code1 起算。旧 0.7.x 线作废、进 `archive/pre-0.1/`。远端 `tvbox342078879/zhiyuan-app` main 分支，tag `base/0.1.0`、Release `v0.1.0`。
- **五期已全部完工**：
  - 第 0 期：基线包编译 rc=0（3m53s，73.9MB，JDK 20 可编）。
  - 第 1 期：git 真源五件套（README/HANDOFF/PROGRESS/RELEASES/docs/项目地图）+ `.gitignore` + tag。
  - 第 3 期：云函数 `action=version` 部署 SCF，`curl ?action=version` 返回 v0.1.0 清单 code 200；`release/update.json` + `docs/自动更新契约.md`。
  - 第 4 期：权益宫格第 12 格「检查更新」+ `UpdateClient`（三态诚实/主备链/md5/FileProvider 安装）+ `UpdatePanel`；编译 rc=0（1m16s，新增代码无警告）；claim 6/6。
  - 第 5 期：`./pkg.sh` 出包 SHIP_OK，APK md5 `583497eae91a370dc96cb8529b2b782d`、size 73983588；GitHub Release v0.1.0 asset 直链 200；回填 update.json 后云函数端到端返回新 md5。
- **凭证**：`~/.git-credentials` + `~/.config/gh/hosts.yml`（gh 已登录 tvbox342078879）+ `/root/tc_cred.json`（0600，腾讯云子账号 usrsig-agent，仅 list_buckets 可读）。
- **COS 写权限实测不通**：两个凭证 `put_object` 均 AccessDenied；已降级 git 兜底，APK 走 GitHub Releases。要切回 COS 需主账号给子账号加 `cos:PutObject` 策略，之后把 update.json 的 `apkUrl` 改 COS、`apkFallback` 保留 Releases。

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
- 用户不耐烦反复拍板：默认值能定的就定，只在真正分叉处问。

## 下一步（B-14 带 owner）

1. owner=用户：卸载旧包 code157，手动装 `/workspace/交付/知源-v0.1.0-基线版-debug.apk`（跨 code 降级，Android 拒覆盖，这是最后一次手动）。
2. owner=用户：装后在权益页第 12 格点「检查更新」，确认走通「查版本→说明→下载→md5→安装」。
3. owner=我：真机验证反馈有问题时按 `^e:`/errno 定位修，发 v0.1.1（版本三联动 + RELEASES 一行 + HANDOFF 更新 + commit/tag + Release 传 APK + 回填 update.json）。
4. owner=我：冷启动静默查更新（本期先做手动入口）——首页轻提示 + 宫格红点，不弹窗打扰。
5. owner=我：基线未决项（见 `docs/功能清单.md`）——版8/9/10 交互真机回归、qq/kuwo/5sing 取链缺口。

## 凭证路径（零明文，B-05）

| 通道 | 路径 | 状态 |
|---|---|---|
| git/gh | `~/.git-credentials`、`~/.config/gh/hosts.yml` | 已验，gh 已登录 |
| 腾讯云 COS | `/root/tc_cred.json`（0600） | 已验：list_buckets OK，**写权限 AccessDenied** |
| 备份原件 | 资料库「知源app」文件夹 node=eQksSpJbZZ2IPkYU2EK1VK 三个凭证 zip | 本轮自取过腾讯云那份 |
