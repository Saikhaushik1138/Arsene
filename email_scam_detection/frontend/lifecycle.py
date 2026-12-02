import os
import secrets
import signal
import socket
import subprocess
import sys
from time import monotonic, sleep
from backend.config import ROOT
from frontend.api_client import Client


class Backend:
    def __init__(self):
        token = secrets.token_urlsafe(32)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen()
            self.client = Client(sock.getsockname()[1], token)
            env = {**os.environ, "LOCAL_EMAIL_TOKEN": token, "LOCAL_EMAIL_FD": str(sock.fileno())}
            self.process = subprocess.Popen(
                [sys.executable, str(ROOT / "start_backend.py")],
                env=env,
                pass_fds=(sock.fileno(),),
                stdin=subprocess.PIPE,
                cwd=ROOT,
                start_new_session=True,
            )
        deadline = monotonic() + 20
        while self.process.poll() is None and monotonic() < deadline:
            try:
                if self.client.request("GET", "/health", timeout=0.5)["ready"]:
                    return
            except ValueError:
                sleep(0.08)
        self.close()
        raise RuntimeError("The local backend could not start.")

    def close(self):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(self.process.pid, signal.SIGTERM)
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, signal.SIGKILL)
                self.process.wait()
