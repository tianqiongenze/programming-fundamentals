#!/usr/bin/env python
"""一键流水线：模拟→采集→告警→日报（--serve 启动 FastAPI）。"""
import sys
import yd_datacore as dc

if __name__ == '__main__':
    if '--serve' in sys.argv:
        import uvicorn
        uvicorn.run('yd_datacore:create_app', host='127.0.0.1', port=8600, factory=True)
    else:
        dc.main()
