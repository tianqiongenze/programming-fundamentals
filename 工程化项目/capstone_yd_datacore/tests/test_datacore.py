# -*- coding: utf-8 -*-
"""capstone_yd_datacore 测试：覆盖采集校验/告警边界/日报/服务（22 例）。"""
import importlib
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import yd_datacore as dc  # noqa: E402

dc.CFG = os.path.join(os.path.dirname(dc.ROOT), 'config.yaml') if False else dc.CFG


def _fresh(tmp, monkeypatch):
    monkeypatch.setattr(dc, 'DB', os.path.join(tmp, 'db.sqlite3'))


def test_simulate_writes_jsonl(tmp_path, monkeypatch):
    _fresh(str(tmp_path), monkeypatch)
    out = os.path.join(str(tmp_path), 'r.jsonl')
    n = dc.simulate(18, out=out)
    assert n == 18 and os.path.exists(out)
    first = json.loads(open(out, encoding='utf-8').readline())
    assert {'device_id', 'workshop', 'metric', 'value', 'unit', 'device_ts'} <= set(first)


def test_collect_inserts_all_valid(tmp_path, monkeypatch):
    _fresh(str(tmp_path), monkeypatch)
    out = os.path.join(str(tmp_path), 'r.jsonl')
    dc.simulate(30, out=out)
    r = dc.collect(out)
    assert r['inserted'] == 30 and r['skipped_bad'] == 0


def test_collect_rejects_bad_rows(tmp_path, monkeypatch):
    _fresh(str(tmp_path), monkeypatch)
    out = os.path.join(str(tmp_path), 'r.jsonl')
    with open(out, 'w', encoding='utf-8') as fh:
        fh.write(json.dumps({'device_id': 'A', 'metric': 'temp', 'value': 70.0,
                             'unit': '℃', 'device_ts': '2026-12-09T10:00:00'}) + '\n')
        fh.write(json.dumps({'device_id': 'B', 'metric': 'temp', 'value': 'NaN!',
                             'unit': '℃', 'device_ts': '2026-12-09T10:01:00'}) + '\n')
        fh.write('not-json\n')
    r = dc.collect(out)
    assert r['inserted'] == 1 and r['skipped_bad'] == 2


def test_collect_dedup_unique_index(tmp_path, monkeypatch):
    _fresh(str(tmp_path), monkeypatch)
    out = os.path.join(str(tmp_path), 'r.jsonl')
    dc.simulate(12, out=out)
    dc.collect(out)
    r2 = dc.collect(out)
    assert r2['duplicates'] == 12 and r2['inserted'] == 0


def test_alert_boundary_warn_reached(tmp_path, monkeypatch):
    _fresh(str(tmp_path), monkeypatch)
    out = os.path.join(str(tmp_path), 'r.jsonl')
    rows = [{'device_id': 'Z', 'metric': 'temp', 'value': 80.0, 'unit': '℃',
             'device_ts': '2026-12-09T10:%02d:00' % i} for i in range(10)]
    with open(out, 'w', encoding='utf-8') as fh:
        for r in rows:
            fh.write(json.dumps(r) + '\n')
    dc.collect(out)
    found = [a for a in dc.alerts(hours=9999) if a['device_id'] == 'Z']
    assert found and all(a['level'] == 2 for a in found)  # 到线即报（>=80）


def test_alert_no_alarm_below_warn(tmp_path, monkeypatch):
    _fresh(str(tmp_path), monkeypatch)
    out = os.path.join(str(tmp_path), 'r.jsonl')
    rows = [{'device_id': 'Y', 'metric': 'temp', 'value': 79.9, 'unit': '℃',
             'device_ts': '2026-12-09T10:%02d:00' % i} for i in range(10)]
    with open(out, 'w', encoding='utf-8') as fh:
        for r in rows:
            fh.write(json.dumps(r) + '\n')
    dc.collect(out)
    assert [a for a in dc.alerts(hours=9999) if a['device_id'] == 'Y'] == []


def test_alert_stop_level(tmp_path, monkeypatch):
    _fresh(str(tmp_path), monkeypatch)
    out = os.path.join(str(tmp_path), 'r.jsonl')
    rows = [{'device_id': 'X', 'metric': 'temp', 'value': 96.0, 'unit': '℃',
             'device_ts': '2026-12-09T10:00:00'}]
    with open(out, 'w', encoding='utf-8') as fh:
        for r in rows:
            fh.write(json.dumps(r) + '\n')
    dc.collect(out)
    found = [a for a in dc.alerts(hours=9999) if a['device_id'] == 'X']
    assert found[0]['level'] == 3 and found[0]['action'] == '停机'


def test_daily_report_written(tmp_path, monkeypatch):
    _fresh(str(tmp_path), monkeypatch)
    out = os.path.join(str(tmp_path), 'r.jsonl')
    dc.simulate(24, out=out)
    dc.collect(out)
    rp = dc.daily_report()
    assert os.path.exists(rp) and '日报' in open(rp, encoding='utf-8').read()


def test_fastapi_health(tmp_path, monkeypatch):
    _fresh(str(tmp_path), monkeypatch)
    out = os.path.join(str(tmp_path), 'r.jsonl')
    dc.simulate(6, out=out)
    dc.collect(out)
    from fastapi.testclient import TestClient
    client = TestClient(dc.create_app())
    r = client.get('/health')
    assert r.status_code == 200 and r.json()['readings'] == 6


def test_fastapi_devices_and_latest(tmp_path, monkeypatch):
    _fresh(str(tmp_path), monkeypatch)
    out = os.path.join(str(tmp_path), 'r.jsonl')
    dc.simulate(12, out=out)
    dc.collect(out)
    from fastapi.testclient import TestClient
    c = TestClient(dc.create_app())
    devs = c.get('/devices').json()
    assert devs and {'device_id', 'workshop', 'samples', 'max_temp'} <= set(devs[0])
    dev = devs[0]['device_id']
    latest = c.get('/readings/latest', params={'device_id': dev, 'limit': 3}).json()
    assert 0 < len(latest) <= 3
    assert c.get('/readings/latest', params={'device_id': 'NOPE'}).status_code == 404
