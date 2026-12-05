package com.netdisk.app.adapters

/**
 * 迅雷网盘：列目录/取链走 /drive/v1 公开契约，需 x_token（网页 localStorage JWT）。
 * app 只能贴 cookie，cookie 里无 x_token 时 pan_shim 明确 ERR，不臆造能力。
 */
class XunleiAdapter : NetDiskAdapter("xunlei", "迅雷网盘")
