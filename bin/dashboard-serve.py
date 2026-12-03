#!/usr/bin/env python3
"""Serve the dashboard on http://localhost:8765.

Usage:
  dashboard-serve.py           serve in the foreground
  dashboard-serve.py --ensure  start it in the background unless it runs

Only listens on 127.0.0.1, so only this computer can reach it. Windows
reaches it through the localhost forwarding of WSL.
"""

import socket
import subprocess
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 8765
DASHBOARD = Path.home() / "dashboard"


class Handler(SimpleHTTPRequestHandler):
    # Show the markdown reports as text instead of downloading them.
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".md": "text/plain; charset=utf-8"}

    def log_message(self, *args):
        pass


def running():
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", PORT)) == 0


def main():
    if "--ensure" in sys.argv:
        if not running():
            # A new session, so the server keeps running after the caller stops.
            subprocess.Popen([sys.executable, __file__], start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return
    DASHBOARD.mkdir(exist_ok=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), partial(Handler, directory=str(DASHBOARD))).serve_forever()


if __name__ == "__main__":
    main()
