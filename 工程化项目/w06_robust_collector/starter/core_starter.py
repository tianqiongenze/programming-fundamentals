# -*- coding: utf-8 -*-
"""学生实训代码骨架 — w06_robust_collector（抗脏数据工业采集器）。

使用方式：
  1. 按 `# TODO` 提示完成单行解析、物理范围校验与坏行隔离封装；
  2. 对照 `src/robust_collector/core.py` 接入 `pipeline.py`；
  3. 运行 `python -m pytest -q` 验证异常捕获与隔离区守恒。
"""


class ParseError(ValueError):
    """工业原始行解析异常。"""


def parse_row(line):
    """将 '温度,压力' 格式文本行解析为 (temp, press) 浮点数元组。

    异常契约：
      - 缺少逗号或字段不足 2 列：抛出 IndexError
      - 非数值字符串：抛出 ValueError
    """
    # TODO-1: 按逗号拆分并去除首尾空白，校验字段数并转换为 float
    raise NotImplementedError("请实现 parse_row() 原始采集行解析")


def validate(temp, press):
    """校验温度（0~200℃）与压力（0~5.0MPa）是否处于物理合理范围。

    返回：
        tuple[bool, str]: (是否合格, 不合格原因说明；合格时为空字符串 '')
    """
    # TODO-2: 检查 temp 是否在 [0.0, 200.0] 且 press 是否在 [0.0, 5.0]
    raise NotImplementedError("请实现 validate() 物理范围校验逻辑")


def quarantine_line(idx, raw, reason):
    """构造标准坏行隔离记录字典，供写入 output/bad_records.csv。

    返回：
        dict: {'line': idx, 'raw': raw, 'reason': reason}
    """
    # TODO-3: 返回标准隔离区三字段字典
    raise NotImplementedError("请实现 quarantine_line() 隔离区记录封装")
