# -*- coding: utf-8 -*-
"""纯 Python AES（ECB / CBC，128/192/256 位密钥）——零第三方依赖。

用途：139 分享接口 AES-CBC（IV 前置）、蓝奏优享时间戳 AES-ECB。
来源：FIPS-197 标准算法，独立实现，不引入任何第三方库、不引入对应源码（零 AGPL 传染）。
Chaquopy 环境只有 pypdf 一个 pip 包，无 pycryptodome，故必须纯 Python 实现。
沙箱用 FIPS-197 / NIST SP800-38A 标准向量 self_check() 验证正确性。

对外接口：
  ecb_encrypt(key: bytes, data: bytes) -> bytes   # data 须为 16 字节倍数（调用方 PKCS7）
  ecb_decrypt(key: bytes, data: bytes) -> bytes
  cbc_encrypt(key: bytes, iv: bytes, data: bytes) -> bytes
  cbc_decrypt(key: bytes, iv: bytes, data: bytes) -> bytes
  pkcs7_pad(data: bytes, bs=16) -> bytes
  pkcs7_unpad(data: bytes, bs=16) -> bytes
"""
import base64 as _b64

# ── S-box / Inv S-box（FIPS-197 Fig.7 / Fig.11）────────────────────────────
_SBOX = [
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16,
]
_INV = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV[_v] = _i

_RCON = [0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36,0x6c,0xd8,0xab,0x4d]


def _xtime(a):
    a &= 0xff
    return ((a << 1) ^ 0x1b) & 0xff if a & 0x80 else (a << 1) & 0xff


def _mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xtime(a)
        b >>= 1
    return r & 0xff


def _expand_key(key):
    nk = len(key) // 4
    nr = nk + 6
    w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        t = list(w[i - 1])
        if i % nk == 0:
            t = t[1:] + t[:1]
            t = [_SBOX[x] for x in t]
            t[0] ^= _RCON[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            t = [_SBOX[x] for x in t]
        w.append([w[i - nk][j] ^ t[j] for j in range(4)])
    rks = []
    for r in range(nr + 1):
        rks.append([w[4 * r + c] for c in range(4)])
    return rks, nr


def _add_round_key(s, rk):
    for c in range(4):
        for r in range(4):
            s[r][c] ^= rk[c][r]


def _sub_bytes(s, box):
    for r in range(4):
        for c in range(4):
            s[r][c] = box[s[r][c]]


def _shift_rows(s):
    for r in range(1, 4):
        s[r] = s[r][r:] + s[r][:r]


def _inv_shift_rows(s):
    for r in range(1, 4):
        s[r] = s[r][-r:] + s[r][:-r]


def _mix_columns(s):
    for c in range(4):
        a = [s[r][c] for r in range(4)]
        s[0][c] = _mul(a[0],2) ^ _mul(a[1],3) ^ a[2] ^ a[3]
        s[1][c] = a[0] ^ _mul(a[1],2) ^ _mul(a[2],3) ^ a[3]
        s[2][c] = a[0] ^ a[1] ^ _mul(a[2],2) ^ _mul(a[3],3)
        s[3][c] = _mul(a[0],3) ^ a[1] ^ a[2] ^ _mul(a[3],2)


def _inv_mix_columns(s):
    for c in range(4):
        a = [s[r][c] for r in range(4)]
        s[0][c] = _mul(a[0],14) ^ _mul(a[1],11) ^ _mul(a[2],13) ^ _mul(a[3],9)
        s[1][c] = _mul(a[0],9) ^ _mul(a[1],14) ^ _mul(a[2],11) ^ _mul(a[3],13)
        s[2][c] = _mul(a[0],13) ^ _mul(a[1],9) ^ _mul(a[2],14) ^ _mul(a[3],11)
        s[3][c] = _mul(a[0],11) ^ _mul(a[1],13) ^ _mul(a[2],9) ^ _mul(a[3],14)


def _block_encrypt(block, rks, nr):
    s = [[block[r + 4 * c] for c in range(4)] for r in range(4)]
    _add_round_key(s, rks[0])
    for rnd in range(1, nr):
        _sub_bytes(s, _SBOX)
        _shift_rows(s)
        _mix_columns(s)
        _add_round_key(s, rks[rnd])
    _sub_bytes(s, _SBOX)
    _shift_rows(s)
    _add_round_key(s, rks[nr])
    return bytes(s[r][c] for c in range(4) for r in range(4))


def _block_decrypt(block, rks, nr):
    s = [[block[r + 4 * c] for c in range(4)] for r in range(4)]
    _add_round_key(s, rks[nr])
    for rnd in range(nr - 1, 0, -1):
        _inv_shift_rows(s)
        _sub_bytes(s, _INV)
        _add_round_key(s, rks[rnd])
        _inv_mix_columns(s)
    _inv_shift_rows(s)
    _sub_bytes(s, _INV)
    _add_round_key(s, rks[0])
    return bytes(s[r][c] for c in range(4) for r in range(4))


def _check_key(key):
    if len(key) not in (16, 24, 32):
        raise ValueError('AES key 须为 16/24/32 字节，当前 %d' % len(key))
    return key


def pkcs7_pad(data, bs=16):
    n = bs - (len(data) % bs)
    return data + bytes([n]) * n


def pkcs7_unpad(data, bs=16):
    if not data or len(data) % bs:
        raise ValueError('bad padded length')
    n = data[-1]
    if n < 1 or n > bs or data[-n:] != bytes([n]) * n:
        raise ValueError('bad PKCS7 padding')
    return data[:-n]


def ecb_encrypt(key, data):
    key = _check_key(key)
    if len(data) % 16:
        raise ValueError('ECB data 须 16 字节倍数')
    rks, nr = _expand_key(key)
    return b''.join(_block_encrypt(data[i:i+16], rks, nr) for i in range(0, len(data), 16))


def ecb_decrypt(key, data):
    key = _check_key(key)
    if len(data) % 16:
        raise ValueError('ECB data 须 16 字节倍数')
    rks, nr = _expand_key(key)
    return b''.join(_block_decrypt(data[i:i+16], rks, nr) for i in range(0, len(data), 16))


def cbc_encrypt(key, iv, data):
    key = _check_key(key)
    if len(iv) != 16 or len(data) % 16:
        raise ValueError('CBC iv=16 / data 16倍数')
    rks, nr = _expand_key(key)
    out = bytearray()
    prev = iv
    for i in range(0, len(data), 16):
        blk = bytes(a ^ b for a, b in zip(data[i:i+16], prev))
        prev = _block_encrypt(blk, rks, nr)
        out += prev
    return bytes(out)


def cbc_decrypt(key, iv, data):
    key = _check_key(key)
    if len(iv) != 16 or len(data) % 16:
        raise ValueError('CBC iv=16 / data 16倍数')
    rks, nr = _expand_key(key)
    out = bytearray()
    prev = iv
    for i in range(0, len(data), 16):
        blk = data[i:i+16]
        dec = _block_decrypt(blk, rks, nr)
        out += bytes(a ^ b for a, b in zip(dec, prev))
        prev = blk
    return bytes(out)


def b64e(data):
    return _b64.b64encode(data).decode()


def b64d(s):
    return _b64.b64decode(s)


def self_check():
    # FIPS-197 Appendix B：AES-128 单块明文 00112233445566778899aabbccddeeff
    # 密钥 000102...0f → 密文 69c4e0d86a7b0430d8cdb78070b4c55a
    key = bytes(range(16))
    pt = bytes.fromhex('00112233445566778899aabbccddeeff')
    ct = ecb_encrypt(key, pt)
    if ct.hex() != '69c4e0d86a7b0430d8cdb78070b4c55a':
        return 'FAIL|AES-128 向量不符: ' + ct.hex()
    if ecb_decrypt(key, ct) != pt:
        return 'FAIL|AES-128 解密往返不符'
    # AES-192 / AES-256 标准向量
    k192 = bytes(range(24))
    if ecb_encrypt(k192, pt).hex() != 'dda97ca4864cdfe06eaf70a0ec0d7191':
        return 'FAIL|AES-192 向量不符'
    k256 = bytes(range(32))
    if ecb_encrypt(k256, pt).hex() != '8ea2b7ca516745bfeafc49904b496089':
        return 'FAIL|AES-256 向量不符'
    # NIST SP800-38A CBC 向量（AES-128）
    ckey = bytes.fromhex('2b7e151628aed2a6abf7158809cf4f3c')
    civ = bytes.fromhex('000102030405060708090a0b0c0d0e0f')
    cpt = bytes.fromhex('6bc1bee22e409f96e93d7e117393172a')
    cbc_ct = cbc_encrypt(ckey, civ, cpt)
    if cbc_ct.hex() != '7649abac8119b246cee98e9b12e9197d':
        return 'FAIL|AES-CBC 向量不符: ' + cbc_ct.hex()
    if cbc_decrypt(ckey, civ, cbc_ct) != cpt:
        return 'FAIL|AES-CBC 解密往返不符'
    # PKCS7 往返
    p = pkcs7_pad(b'hello')
    if pkcs7_unpad(p) != b'hello':
        return 'FAIL|PKCS7 往返不符'
    return 'OK|AES-128/192/256 + ECB/CBC + PKCS7 标准向量 PASS（纯 Python 零依赖）'


if __name__ == '__main__':
    print(self_check())
