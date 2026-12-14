# -*- coding: utf-8 -*-
"""学生实训代码骨架 — w02_alarm_engine（设备多级告警判定引擎）。

使用方式：
  1. 阅读各函数 docstring 与 `# TODO` 提示，逐项补全实现；
  2. 将实现迁移或对照 `src/alarm_engine/core.py`；
  3. 在项目根目录运行 `python -m pytest -q` 验证全部 42 项用例通过。
"""


def temp_level(temp, warn, danger):
    """根据温度与外置阈值判定单维度告警等级（到线即报 >=）。

    参数：
        temp (float): 设备实测温度（℃）
        warn (float): 预警阈值（℃），默认 80.0
        danger (float): 危险阈值（℃），默认 95.0
    返回：
        str: 'danger' / 'warn' / 'normal'
    """
    # TODO-1: 实现温度分级逻辑（>= danger 返回 'danger'，>= warn 返回 'warn'，其余 'normal'）
    raise NotImplementedError("请实现 temp_level() 温度多级判定逻辑")


def press_level(press, warn, danger):
    """根据压力与外置阈值判定单维度告警等级（到线即报 >=）。

    参数：
        press (float): 设备实测压力（MPa）
        warn (float): 预警阈值（MPa）
        danger (float): 危险阈值（MPa）
    返回：
        str: 'danger' / 'warn' / 'normal'
    """
    # TODO-2: 实现压力分级逻辑
    raise NotImplementedError("请实现 press_level() 压力多级判定逻辑")


def judge(temp, press, temp_w, temp_d, press_w, press_d):
    """温度/压力双参数组合条件判定：双超限自动升级为 'emergency'。

    业务口径：
      - 温度与压力同时达到危险线（>= danger）→ 返回 'emergency'
      - 任一参数达到危险线 → 返回 'danger'
      - 任一参数达到预警线 → 返回 'warn'
      - 否则返回 'normal'
    """
    # TODO-3: 调用 temp_level() 与 press_level() 完成双参数组合与升级判定
    raise NotImplementedError("请实现 judge() 双参数组合告警逻辑")


def dedup(events, window):
    """同设备同级别在 window 秒静默窗口内只触发一次，抑制告警风暴。

    参数：
        events (list[dict]): 含 'device', 'level', 'ts' 的事件列表
        window (float): 去重静默窗口时长（秒）
    返回：
        tuple[list[dict], list[dict]]: (实际触发列表 fired, 被抑制列表 suppressed)
    """
    # TODO-4: 维护 (device, level) -> last_ts 字典，按时间差 <= window 过滤重复告警
    raise NotImplementedError("请实现 dedup() 告警去重抑制逻辑")
