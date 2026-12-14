# -*- coding: utf-8 -*-
"""学生实训代码骨架 — w11_telemetry_upload（工业遥测采集与批量上云）。

使用方式：
  1. 按 `# TODO` 提示实现载荷封装、批量切分、退避重试与断点缓存落盘；
  2. 对照 `src/telemetry_upload/core.py` 完成联调；
  3. 运行 `python -m pytest -q` 验证 32 项遥测与断网续传用例。
"""


def payload(row, ts=None):
    """将单条设备读数封装为标准工业云平台 JSON 载荷字典。

    参数：
        row (dict): 含 'code', 'temp', 'press' 的设备采样记录
        ts (str | None): ISO 8601 采集时间戳，为空时取当前时间
    返回：
        dict: 含 device_id / metrics / ts 的标准上报载荷
    """
    # TODO-1: 组装标准遥测 JSON 载荷结构
    raise NotImplementedError("请实现 payload() 遥测载荷封装")


def batches(items, size):
    """按固定批次大小 size 切分遥测列表，减少高频小包网络开销。

    参数：
        items (list): 待上云遥测记录列表
        size (int): 单批最大条数（>= 1）
    返回：
        list[list]: 切分后的批次二维列表
    """
    # TODO-2: 校验 size >= 1，按步长 size 切片返回批次列表
    raise NotImplementedError("请实现 batches() 批量切分逻辑")


def send_with_retry(transport, batch, max_retry=2, backoff=0.0):
    """带指数/线性退避重试的批量上云发送器。

    参数：
        transport (callable): 发送函数，成功返回 True，失败返回 False 或抛异常
        batch (list): 当前批次数据
        max_retry (int): 最大重试次数
        backoff (float): 重试间隔基数（秒）
    返回：
        tuple[bool, int]: (是否发送成功, 实际尝试次数)
    """
    # TODO-3: 循环尝试调用 transport(batch)，捕获网络异常并按 backoff 退避重试
    raise NotImplementedError("请实现 send_with_retry() 断网重试机制")


def flush_pending(path, pending):
    """将发送失败的遥测批次原子落盘至 pending.json，供下次启动断点续传。

    参数：
        path (str): 缓存文件路径（如 output/pending.json）
        pending (list[dict]): 待补传记录列表
    """
    # TODO-4: 使用 UTF-8 编码将 pending 列表写入 JSON 文件
    raise NotImplementedError("请实现 flush_pending() 断点续传落盘")
