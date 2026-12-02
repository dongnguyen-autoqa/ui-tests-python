"""Runs the demo app in a background thread for the test session, on a free local port."""
import threading
import time

import uvicorn

from demo_app.main import create_app


class DemoServer:
    def __init__(self):
        self.app = create_app()
        self.port = None
        self.base_url = None
        # Port 0: the operating system picks a free port when uvicorn binds; read it once started.
        config = uvicorn.Config(self.app, host="127.0.0.1", port=0, log_level="warning")
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._server.run, daemon=True)

    @property
    def store(self):
        return self.app.state.store

    def start(self, timeout=10):
        self._thread.start()
        deadline = time.monotonic() + timeout
        while not self._server.started:
            if not self._thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("Demo app did not start")
            time.sleep(0.05)
        self.port = self._server.servers[0].sockets[0].getsockname()[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        return self

    def stop(self):
        self._server.should_exit = True
        self._thread.join(timeout=10)
