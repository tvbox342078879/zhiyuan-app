# 知源 App · 官方发布页

这是知源 App 的 GitHub Pages 发布页（固定地址）。

- `index.html`：落地页，含下载按钮（指向 GitHub Releases 固定链接）、功能介绍、更新日志。
- `logo.png`：App 图标，同时作为官网 favicon 与导航站 `icon` 字段的公网图片直链。

## 更新 App 时（两处，导航站那条记录永远不用动）

1. **换安装包**：到 [Releases](https://github.com/tvbox342078879/zhiyuan-app/releases) 删掉旧的 `zhiyuan-latest.apk` asset，上传同名新 APK。官网下载按钮用的是 `releases/latest/download/zhiyuan-latest.apk`，文件名固定，所以链接永远不用改。
2. **改 `index.html`**：「当前版本」与「最近更新」里的版本号和条目。

改完推送到 `main`，几十秒后 Pages 自动生效。

## 导航站收录信息

```json
{ "icon": "https://raw.githubusercontent.com/tvbox342078879/zhiyuan-app/main/logo.png", "name": "知源 App", "url": "https://tvbox342078879.github.io/zhiyuan-app/", "desc": "聚合网盘资源搜索、云盘测活与源头采料工具" }
```
