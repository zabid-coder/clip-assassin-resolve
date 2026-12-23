"""Source launcher: allocate an available port and open the browser when ready."""
import json
import socket
import threading
import time
import urllib.request
import webbrowser
import uvicorn
from config import config


def _find_free_port(preferred: int, host: str = "127.0.0.1") -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((host, preferred))
            return preferred
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def main():
    host = config.API_HOST
    port = _find_free_port(config.API_PORT, host)
    url = f"http://{host}:{port}"

    def open_when_ready():
        for _ in range(100):
            try:
                with urllib.request.urlopen(url + "/api/health", timeout=1) as response:
                    if json.load(response).get("success"):
                        webbrowser.open(url)
                        return
            except (OSError, ValueError):
                time.sleep(0.2)

    print(f"Starting Clip Assassin v{config.APP_VERSION} at {url}")
    threading.Thread(target=open_when_ready, daemon=True).start()
    uvicorn.run("server:app", host=host, port=port)


if __name__ == "__main__":
    main()
