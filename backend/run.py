"""Windows 友好启动入口：uvicorn 后端。

在 Windows 上切换为 selector 事件循环，规避 proactor 在客户端异常断开时
刷屏的 `ConnectionResetError [WinError 10054] / _call_connection_lost` 噪音
（asyncio 已知问题，服务本身无害，但影响演示观感）。
"""
import asyncio
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

if sys.platform == "win32":
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except Exception:  # Python 3.14+ 已移除 selector 策略，则维持默认
        pass

import uvicorn  # noqa: E402
from app.config import get_settings  # noqa: E402

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=get_settings().port)
