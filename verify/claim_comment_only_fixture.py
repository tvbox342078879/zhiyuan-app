#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B-02 fixture：只有注释里写着 BEHAVIOR_PASS，运行时不输出。

用途：证明纯 contains/文本断言可被一行注释冒充（假绿），而 type=behavior
真跑脚本断输出的断言会把这种实现判红。被 claim_gate --selftest 反向2 引用。
"""
# print("BEHAVIOR_PASS")   ← 注释冒充：contains 会命中，运行时不执行


def main():
    # 真实现什么都不输出——behavior 断言 expect_out="BEHAVIOR_PASS" 必然失败
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
