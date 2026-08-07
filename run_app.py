"""
Wrapper pro spuštění CODEfender s fixem pro Python 3.14
"""
import sys
import asyncio

# FIX pro Python 3.14 event loop
if sys.version_info >= (3, 10):
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Import aplikace
import app

if __name__ == "__main__":
    from chainlit.cli import run_chainlit
    run_chainlit("app.py")
