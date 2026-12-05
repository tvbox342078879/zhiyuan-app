"""转存轮询：done/failed/pending 三态 + deviceId/deviceSign（transfer-poll 现成思路）。
返回 status|progress|message
"""
import json
import time


def poll(task_id):
    # 骨架：真实实现接 pan.py 的转存任务查询
    return "pending|0.0|等待接入真实转存任务"
