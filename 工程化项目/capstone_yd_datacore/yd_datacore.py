#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""yd_datacore —— 雅迪基地设备数据底座（上册终章·可工业化迁移）。

架构分层（对照 TOGAF C/D 与 GB/T 8567 文档链）：
  感知/采集  sim_plc.py    虚拟 PLC 点位模拟器（JSONL 逐条落盘，替代真实 Modbus 网关）
  边缘/入库  collector.py  批量校验+入库（SQLite，WAL）
  业务/规则  alerts.py     多级告警引擎（阈值外置 config.yaml，与教材项目二同口径）
  应用/报表  report.py     日报生成（KPI + 环比，与教材项目五/十同口径）
  服务/接口  app.py        FastAPI 只读服务（/health /devices /readings/latest /alerts）
  集成入口   run.py        一键流水线：模拟→采集→告警→日报
口径纪律：时间戳=采集时刻；温度单位 ℃；档位口径=阈值外置、逐条可追溯。
"""
import json
import os
import sqlite3
import time
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(ROOT, 'config.yaml')
DB = os.path.join(ROOT, 'data', 'datacore.sqlite3')


def load_cfg():
    import yaml
    with open(CFG, encoding='utf-8') as fh:
        return yaml.safe_load(fh)


# ---------------------------------------------------------------- 感知/采集
def simulate(count=120, devices=None, out=None):
    """虚拟 PLC：按 config 点位生成 JSONL 读数（timestamp=device_ts 采集时刻）。"""
    cfg = load_cfg()
    devices = devices or cfg['devices']
    out = out or os.path.join(ROOT, 'data', 'readings.jsonl')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    base = time.time()
    n = 0
    with open(out, 'w', encoding='utf-8') as fh:
        for i in range(count):
            dev = devices[i % len(devices)]
            ts = datetime.fromtimestamp(base - (count - i) * cfg['interval_sec'])
            jitter = (i * 7) % 5 - 2
            temp = round(dev['base_temp'] + jitter + (2.5 if i % 17 == 0 else 0), 1)
            fh.write(json.dumps({
                'device_id': dev['id'], 'workshop': dev['workshop'],
                'metric': 'temp', 'value': temp, 'unit': '℃',
                'device_ts': ts.strftime('%Y-%m-%dT%H:%M:%S'),
            }, ensure_ascii=False) + '\n')
            n += 1
    return n


# ---------------------------------------------------------------- 边缘/入库
def _db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    conn = sqlite3.connect(DB)
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('''CREATE TABLE IF NOT EXISTS readings(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id TEXT NOT NULL, workshop TEXT, metric TEXT, value REAL,
        unit TEXT, device_ts TEXT NOT NULL)''')
    conn.execute('''CREATE UNIQUE INDEX IF NOT EXISTS ux_dev_ts
        ON readings(device_id, device_ts, metric)''')
    return conn


def collect(jsonl=None):
    """批量校验入库：值必须可解析为 float、时间戳合法；坏行跳过并计数（质量门禁）。"""
    jsonl = jsonl or os.path.join(ROOT, 'data', 'readings.jsonl')
    conn = _db()
    ok = bad = dup = 0
    rows = []
    with open(jsonl, encoding='utf-8') as fh:
        for ln in fh:
            try:
                r = json.loads(ln)
                float(r['value'])
                datetime.strptime(r['device_ts'], '%Y-%m-%dT%H:%M:%S')
                rows.append((r['device_id'], r.get('workshop', ''), r['metric'],
                             float(r['value']), r['unit'], r['device_ts']))
            except Exception:
                bad += 1
    cur = conn.executemany(
        'INSERT OR IGNORE INTO readings(device_id,workshop,metric,value,unit,device_ts)'
        ' VALUES(?,?,?,?,?,?)', rows)
    conn.commit()
    dup = len(rows) - cur.rowcount
    ok = cur.rowcount
    conn.close()
    return {'inserted': ok, 'skipped_bad': bad, 'duplicates': dup}


# ---------------------------------------------------------------- 业务/告警
def alerts(hours=24):
    cfg = load_cfg()
    th = cfg['thresholds']
    conn = _db()
    since = (datetime.now() - timedelta(hours=hours)).strftime('%Y-%m-%dT%H:%M:%S')
    rows = conn.execute(
        "SELECT device_id, value, device_ts FROM readings "
        "WHERE metric='temp' AND device_ts>=? ORDER BY device_ts", (since,)).fetchall()
    out = []
    for dev, val, ts in rows:
        if val >= th['stop']:
            level, act = 3, '停机'
        elif val >= th['warn']:
            level, act = 2, '预警'
        else:
            level, act = 1, '正常'
        if level >= 2:
            out.append({'device_id': dev, 'level': level, 'action': act,
                        'value': val, 'device_ts': ts,
                        'rule': '>= %s' % (th['stop'] if level == 3 else th['warn'])})
    conn.close()
    return out


# ---------------------------------------------------------------- 应用/日报
def daily_report():
    cfg = load_cfg()
    conn = _db()
    total = conn.execute("SELECT COUNT(*), AVG(value) FROM readings WHERE metric='temp'").fetchone()
    alerts_now = alerts()
    per_dev = conn.execute(
        "SELECT device_id, COUNT(*), MAX(value) FROM readings WHERE metric='temp' "
        "GROUP BY device_id ORDER BY device_id").fetchall()
    lines = ['=== 雅迪基地设备数据底座 · 日报 ===',
             '数据行：%d ｜ 均值温度：%.1f ℃' % (total[0], total[1] or 0.0),
             '告警（≥预警线）：%d 条' % len(alerts_now)]
    for dev, n, mx in per_dev:
        lines.append('- %s：样本 %d，峰值 %.1f ℃' % (dev, n, mx))
    lines.append('口径：温度 ℃；时间戳=采集时刻；阈值外置 config.yaml（stop=%s/warn=%s）'
                 % (cfg['thresholds']['stop'], cfg['thresholds']['warn']))
    conn.close()
    out = os.path.join(ROOT, 'data', 'daily_report.txt')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')
    return out


# ---------------------------------------------------------------- 服务/接口
def create_app():
    """FastAPI 只读服务（边缘网关风格）。"""
    from fastapi import FastAPI, HTTPException
    app = FastAPI(title='YD-DataCore 设备数据底座', version='1.0.0')
    conn_holder = {}

    @app.get('/health')
    def health():
        conn = _db()
        n = conn.execute('SELECT COUNT(*) FROM readings').fetchone()[0]
        conn.close()
        return {'status': 'ok', 'readings': n, 'service': 'yd_datacore', 'ver': '1.0.0'}

    @app.get('/devices')
    def devices():
        conn = _db()
        rows = conn.execute(
            "SELECT device_id, workshop, COUNT(*), MAX(value) FROM readings "
            "WHERE metric='temp' GROUP BY device_id, workshop ORDER BY device_id").fetchall()
        conn.close()
        return [{'device_id': d, 'workshop': w, 'samples': n, 'max_temp': mx}
                for d, w, n, mx in rows]

    @app.get('/readings/latest')
    def latest(device_id: str, limit: int = 20):
        conn = _db()
        rows = conn.execute(
            "SELECT value, unit, device_ts FROM readings WHERE device_id=? "
            "ORDER BY device_ts DESC, id DESC LIMIT ?", (device_id, limit)).fetchall()
        conn.close()
        if not rows:
            raise HTTPException(404, 'device not found: %s' % device_id)
        return [{'value': v, 'unit': u, 'device_ts': t} for v, u, t in rows]

    @app.get('/alerts')
    def alert_list():
        return alerts()

    return app


# ---------------------------------------------------------------- 集成入口
def main():
    print('[1/4] 模拟采集 …', simulate(), '条')
    print('[2/4] 校验入库 …', collect())
    found = alerts()
    print('[3/4] 告警引擎 …', len(found), '条 ≥ 预警线')
    print('[4/4] 日报生成 …', daily_report())


if __name__ == '__main__':
    main()
