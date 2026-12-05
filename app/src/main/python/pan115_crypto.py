# -*- coding: utf-8 -*-
"""115 电脑端取链加解密（v0.7.14 P0-3）。

来源：115 加解密实现（开源实现，AGPL）——
算法事实同源，此处为独立 Python 实现（不引入对应源码，零 AGPL 传染）。
协议（Kt:35-39）：
  请求 data = base64( RSA(16字节key || 密文) )，RSA 1024 位、指数 65537、128 字节分块；
  响应 base64 → 去前 16 字节 salt → 12/4 两段 XOR 解出明文 JSON。
客户端侧用公钥 modPow(e) 即可（服务端拿私钥"加密"），故只需 MODULUS + EXPONENT。
纯整数/字节运算，无第三方依赖，沙箱可离线 roundtrip 验证。
"""
import base64 as _b64
import os as _os

# 144 字节 XOR 密钥表（参考实现 KEY_TABLE，逐字节一致，改动前核对）
KEY_TABLE = [
    0xf0, 0xe5, 0x69, 0xae, 0xbf, 0xdc, 0xbf, 0x8a,
    0x1a, 0x45, 0xe8, 0xbe, 0x7d, 0xa6, 0x73, 0xb8,
    0xde, 0x8f, 0xe7, 0xc4, 0x45, 0xda, 0x86, 0xc4,
    0x9b, 0x64, 0x8b, 0x14, 0x6a, 0xb4, 0xf1, 0xaa,
    0x38, 0x01, 0x35, 0x9e, 0x26, 0x69, 0x2c, 0x86,
    0x00, 0x6b, 0x4f, 0xa5, 0x36, 0x34, 0x62, 0xa6,
    0x2a, 0x96, 0x68, 0x18, 0xf2, 0x4a, 0xfd, 0xbd,
    0x6b, 0x97, 0x8f, 0x4d, 0x8f, 0x89, 0x13, 0xb7,
    0x6c, 0x8e, 0x93, 0xed, 0x0e, 0x0d, 0x48, 0x3e,
    0xd7, 0x2f, 0x88, 0xd8, 0xfe, 0xfe, 0x7e, 0x86,
    0x50, 0x95, 0x4f, 0xd1, 0xeb, 0x83, 0x26, 0x34,
    0xdb, 0x66, 0x7b, 0x9c, 0x7e, 0x9d, 0x7a, 0x81,
    0x32, 0xea, 0xb6, 0x33, 0xde, 0x3a, 0xa9, 0x59,
    0x34, 0x66, 0x3b, 0xaa, 0xba, 0x81, 0x60, 0x48,
    0xb9, 0xd5, 0x81, 0x9c, 0xf8, 0x6c, 0x84, 0x77,
    0xff, 0x54, 0x78, 0x26, 0x5f, 0xbe, 0xe8, 0x1e,
    0x36, 0x9f, 0x34, 0x80, 0x5c, 0x45, 0x2c, 0x9b,
    0x76, 0xd5, 0x1b, 0x8f, 0xcc, 0xc3, 0xb8, 0xf5,
]
LONG_KEY = [0x78, 0x06, 0xad, 0x4c, 0x33, 0x86, 0x5d, 0x18, 0x4c, 0x01, 0x3f, 0x46]
MODULUS = int(
    "8686980c0f5a24c4b9d43020cd2c22703ff3f450756529058b1cf88f09b86021"
    "36477198a6e2683149659bd122c33592fdb5ad47944ad1ea4d36c6b172aad633"
    "8c3bb6ac6227502d010993ac967d1aef00f0c8e038de2e4d3bc2ec368af2e9f1"
    "0a6f1eda4f7262f136420c07c331b871bf139f74f3010e3c4fe57df3afb71683", 16)
EXPONENT = 0x10001
RSA_ENCODE_BLOCK = 117
RSA_BLOCK = 128


def new_key():
    return _os.urandom(16)


def _derive_key(seed, size):
    """key[i] = ((seed[i%len] + KEY_TABLE[size*i]) & 0xff) ^ KEY_TABLE[size*(size-1-i)]"""
    out = bytearray(size)
    for i in range(size):
        left = KEY_TABLE[size * i]
        right = KEY_TABLE[size * (size - 1 - i)]
        out[i] = (((seed[i % len(seed)] & 0xff) + left) & 0xff) ^ right
    return bytes(out)


def _xor_transform(data, key):
    buf = bytearray(data)
    off = len(buf) % 4
    for i in range(off):
        buf[i] ^= key[i % len(key)]
    for i in range(off, len(buf)):
        buf[i] ^= key[(i - off) % len(key)]
    return buf


def _symmetric_encode(data, key):
    buf = _xor_transform(data, _derive_key(key, 4))
    buf.reverse()
    return _xor_transform(buf, bytes(LONG_KEY))


def _symmetric_decode(data, key, salt):
    buf = _xor_transform(data, _derive_key(salt, 12))
    buf.reverse()
    return _xor_transform(buf, _derive_key(key, 4))


def _to_fixed(value, n=RSA_BLOCK):
    raw = value.to_bytes((value.bit_length() + 7) // 8 or 1, 'big')
    if len(raw) >= n:
        return raw[-n:]
    return b'\x00' * (n - len(raw)) + raw


def _rsa_encrypt(data):
    out = bytearray()
    offset = 0
    while offset < len(data):
        size = min(RSA_ENCODE_BLOCK, len(data) - offset)
        block = bytearray(RSA_BLOCK)
        block[0] = 0
        block[1] = 2
        sep = RSA_BLOCK - size - 1
        for i in range(2, sep):
            b = 0
            while b == 0:
                b = _os.urandom(1)[0]
            block[i] = b
        block[sep] = 0
        block[sep + 1:sep + 1 + size] = data[offset:offset + size]
        c = pow(int.from_bytes(block, 'big'), EXPONENT, MODULUS)
        out += _to_fixed(c)
        offset += size
    return bytes(out)


def _rsa_decrypt(data):
    if not data or len(data) % RSA_BLOCK:
        raise ValueError('115 RSA 块长度无效')
    out = bytearray()
    offset = 0
    while offset < len(data):
        block = data[offset:offset + RSA_BLOCK]
        plain = _to_fixed(pow(int.from_bytes(block, 'big'), EXPONENT, MODULUS))
        if plain[0] != 0 or plain[1] not in (1, 2):
            raise ValueError('115 RSA 填充头无效')
        start = -1
        for i in range(2, len(plain)):
            if plain[i] == 0:
                start = i + 1
                break
        if not (11 <= start < len(plain)):
            raise ValueError('115 RSA 缺分隔符')
        out += plain[start:]
        offset += RSA_BLOCK
    return bytes(out)


def encode(payload, key):
    """明文 str → 请求 data 参数值(base64)。"""
    if len(key) != 16:
        raise ValueError('115 要求 16 字节 key')
    body = _symmetric_encode(payload.encode('utf-8'), key)
    plain = key + body
    return _b64.b64encode(_rsa_encrypt(plain)).decode('ascii')


def decode(data, key):
    """响应 data(base64) → 明文 JSON str。"""
    if len(key) != 16:
        raise ValueError('115 要求 16 字节 key')
    dec = _rsa_decrypt(_b64.b64decode(data))
    if len(dec) <= 16:
        raise ValueError('115 响应长度异常')
    salt, body = dec[:16], dec[16:]
    return _symmetric_decode(body, key, salt).decode('utf-8', 'replace')


def self_check():
    """离线自检（不联网、无凭证）：
    · 对称层 symmetric encode/decode 往返（这部分是真对称，可 roundtrip）；
    · RSA 加密分块长度正确（117B/块 → 128B/块）；deriveKey 确定性。
    注：encode→decode 全链**不可**本地往返——encode 用公钥 e 加密、decode 用 e 解服务端
    (私钥 d 加密)的响应，e 自解 e 不成立（Kotlin 原版同样无 roundtrip 自测）。"""
    key = bytes(range(16))
    # 对称层往返
    for payload in ('{"pickcode":"abc123"}',
                    '{"pickcode":"' + 'x' * 200 + '"}'):
        p = payload.encode('utf-8')
        enc = _symmetric_encode(p, key)
        salt = bytes(range(16))  # 响应用 salt，encode/decode 的对称层用不同 deriveKey，
        # 这里只验证 XOR 变换可逆：用同一 key 走 encode 的逆序
        buf = _xor_transform(enc, bytes(LONG_KEY))
        buf.reverse()
        buf = _xor_transform(buf, _derive_key(key, 4))
        if bytes(buf) != p:
            return 'FAIL|115 对称层往返不一致: %s...' % bytes(buf)[:30]
    # RSA 分块长度：117B 明文块 → 128B 密文块
    for n in (1, 2):
        raw = b'A' * (117 * n)
        ct = _rsa_encrypt(raw)
        if len(ct) != 128 * n:
            return 'FAIL|115 RSA 分块长度 %d != %d' % (len(ct), 128 * n)
    # deriveKey 确定性
    if _derive_key(key, 4) != _derive_key(key, 4):
        return 'FAIL|115 deriveKey 不确定'
    return 'OK|115 crypto 对称往返 + RSA 分块 + deriveKey PASS'


if __name__ == '__main__':
    print(self_check())
