# 知源 App · 官方发布页

这是知源 App 的 GitHub Pages 发布页（固定地址）。

- `index.html`：落地页，含下载按钮（指向百度网盘）、功能介绍、更新日志。
- `logo.png`：App 图标，同时作为官网 favicon 与导航站 `icon` 字段的公网图片直链。

## 更新 App 时

只改 `index.html` 里这两处，导航站那条记录永远不用动：

1. 下载按钮 `href` 里的百度网盘链接；
2. 「最近更新」里的版本号与条目。

改完推送到 `main`，几十秒后 Pages 自动生效。

## 导航站收录信息

```json
{ "icon": "https://raw.githubusercontent.com/tvbox342078879/zhiyuan-app/main/logo.png", "name": "知源 App", "url": "https://tvbox342078879.github.io/zhiyuan-app/", "desc": "聚合网盘资源搜索、云盘测活与源头采料工具" }
```
