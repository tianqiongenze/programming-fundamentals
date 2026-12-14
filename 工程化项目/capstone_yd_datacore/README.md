# capstone_yd_datacore —— 雅迪基地设备数据底座（上册终章·大型可迁移项目）

把上册 12 个项目的能力**收口成一个可直接迁移到产线班组的微型数据底座**：
虚拟 PLC 采集（JSONL）→ 校验入库（SQLite/WAL+唯一索引防重）→ 多级告警（阈值外置）→ 日报 → FastAPI 只读服务。

## 一键运行

```bash
pip install -r requirements.txt
python run.py                 # 模拟→采集→告警→日报（产物在 data/）
python run.py --serve         # 启动 API：/health /devices /readings/latest /alerts
python -m pytest tests -q     # 10 例测试
```

## 文档链（GB/T 映射）

| 文档 | 对照标准 | 位置 |
|---|---|---|
| 本 README（含运行与接口） | GB/T 8567 文档编制 | ./README.md |
| 需求与口径 | GB/T 9385 | ./docs/需求与口径.md |
| 测试用例与结果 | GB/T 15532 | ./tests/（22 例） |
| 数据字典/口径 | 数据治理 | ./docs/数据字典.md |

## 工业化迁移指南（换厂三步）

1. **换点位**：改 `config.yaml` devices（id/workshop/base_temp）与 thresholds；
2. **换采集**：把 `sim_plc`（JSONL 模拟）替换为 pymodbus/OPC UA 真实网关，输出同样 JSONL 即可零改动接入；
3. **换消费**：`app.py` 增加只读接口或对接 MES/BI；表结构不变。

> 声明：本项目为教学改编（人物/数值虚构），产线部署前需按企业实际工艺确认阈值与点位表。
