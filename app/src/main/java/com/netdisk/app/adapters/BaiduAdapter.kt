package com.netdisk.app.adapters

/**
 * 百度网盘：列自己网盘走 /api/list（BDUSS/STOKEN），取链走 filemetas dlink。
 * 本机无真机 cookie 未联调；取不到 dlink 时 pan_shim 明确 ERR，不伪造直链。
 * 重命名已接入真身（xpan/file?method=filemanager&op=rename，见 pan_shim._baidu_rename）；
 * 删除/移动等未接入项由能力表判 web 降级，不伪造成功。
 */
class BaiduAdapter : NetDiskAdapter("baidu", "百度网盘")
