"""Child process entry point. The parent owns readiness and shutdown."""

import os
import socket
import sys
import threading
import uvicorn
from backend.server import create_app


def main():
    sock = socket.socket(fileno=int(os.environ.pop("LOCAL_EMAIL_FD")))
    if sock.getsockname()[0] != "127.0.0.1":
        raise ValueError("Expected a loopback socket")
    server = uvicorn.Server(
        uvicorn.Config(
            create_app(os.environ.pop("LOCAL_EMAIL_TOKEN")),
            access_log=False,
            log_config=None,
            log_level="critical",
        )
    )

    def watch_parent():
        sys.stdin.buffer.read(1)
        server.should_exit = True

    threading.Thread(target=watch_parent, daemon=True).start()
    server.run(sockets=[sock])


if __name__ == "__main__":
    main()
