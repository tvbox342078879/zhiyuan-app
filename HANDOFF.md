# HANDOFF — 交接真源（每次交付更新）

> 更新：2026-12-05 · 新线 v0.1.0 / code 1 · 身份 `netdisk-app-dev`「知源·Android网盘助手」

## 当前状态

- **新线已建立**：以资料库 0.7.105（播放优化版10）源码树为基线，版本从 0.1.0/code1 重起。旧 0.7.x 线作废、进 `archive/pre-0.1/`。
- **第 0 期完成**：基线包编译实测通过（`gradle assembleDebug`，rc=0，3m53s，73.9MB，JDK 20 可编），证明该源码树可出包。
- **凭证已恢复**：`~/.git-credentials` + `~/.config/gh/hosts.yml`（gh 已登录 tvbox342078879）+ `/root/tc_cred.json`（0600，腾讯云子账号 usrsig-agent，已实测 list_buckets=2 桶 ap-shanghai 可读）。
- **云仓库**：`tvbox342078879/zhiyuan-app`（空壳，仅 README/index.html/logo）待推新线；`tvbox342078879/520pro` 是规则母仓，**不是** app 发布仓。

## 术语（别混）

| 词 | 指什么 |
|---|---|
| 新线 | 2026-12-05 起，v0.1.0/code1 起算，本仓 |
| 旧线 | 0.1.x～0.7.x，归档 `archive/pre-0.1/`，勿用 |
| 基线包 | 资料库「0.7.105 播放优化版10」= 本仓 `app/` 源码 |
| 真源 | version.properties（版本）/ PROGRESS.md（进度）/ HANDOFF.md（状态）/ RELEASES.md（台账） |

## 习惯（用户偏好，违反会被纠正）

- 全程简体中文；结论前置、不说客套/开场白；每轮末尾收敛「做了什么/凭什么/下一步」。
- **要实测别猜**：报错/超时=无法判定，不给肯定否定结论；"编译未跑"就明说未跑。
- **别跑偏**：用户说百度就别按夸克修；用户说暂停就停。改动前先确认基线。
- 用户不耐烦反复拍板：默认值能定的就定（仓=zhiyuan-app、托管=COS主+gh兜底、更新=弹窗确认），只在真正分叉处问。

## 下一步（B-14 带 owner）

1. owner=我：第 1 期 git 骨架（本轮已建 README/HANDOFF/PROGRESS/RELEASES/.gitignore）→ 推 `zhiyuan-app` 仓 + tag `base/0.1.0`。
2. owner=我：第 3 期部署侧——`pkg.sh` 接 ship（APK 传 COS → 写 `release/update.json` → push git）；云函数加 `action=version` 代理查询。
3. owner=我：第 4 期 App 侧——权益页宫格第 12 格「检查更新」+ UpdateClient + 版本比对 + 弹窗 + 下载 + md5 校验 + FileProvider 安装。
4. owner=我：第 5 期出 v0.1.0 引导版，真机从旧包装新版验证闭环。
5. owner=用户：旧包 code157 → 新线 code1 是降级，Android 拒装；**第一版必须卸载旧包手动装一次**，之后覆盖升级数据全留。
6. owner=我：基线未决项（见 docs/功能清单.md）——版8/9/10 交互真机回归、qq/kuwo/5sing 取链缺口。

## 凭证路径（零明文，B-05）

| 通道 | 路径 | 状态 |
|---|---|---|
| git/gh | `~/.git-credentials`、`~/.config/gh/hosts.yml` | 已验，gh 已登录 |
| 腾讯云 COS | `/root/tc_cred.json`（0600） | 已验，list_buckets OK |
| 备份原件 | 资料库「知源app」文件夹 node=eQksSpJbZZ2IPkYU2EK1VK 三个凭证 zip | 本轮自取过腾讯云那份 |
