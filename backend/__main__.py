"""python -m backend [--port 8000] [--no-browser]"""

import argparse
import threading
import webbrowser

import uvicorn


def main():
    ap = argparse.ArgumentParser(description="Start Resumo (FastAPI backend + web frontend).")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--reload", action="store_true", help="restart on code changes (development)")
    a = ap.parse_args()
    url = f"http://{a.host}:{a.port}"
    if not a.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    print(f"Resumo running on {url}  (Ctrl+C to stop)")
    uvicorn.run("backend.main:app", host=a.host, port=a.port, reload=a.reload)


if __name__ == "__main__":
    main()
