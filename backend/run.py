"""تشغيل التطبيق وفتحه كنافذة مستقلة."""
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

PORT = 8420
URL = f"http://localhost:{PORT}"


def browser():
    dirs = [os.environ.get(k) for k in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData")]
    for tail in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
        for d in filter(None, dirs):
            if (Path(d) / tail).exists():
                return str(Path(d) / tail)
    return shutil.which("google-chrome") or shutil.which("chromium")


def open_window():
    for _ in range(60):
        try:
            urllib.request.urlopen(URL + "/api/state", timeout=1)
            break
        except OSError:
            time.sleep(0.5)
    exe = browser()
    subprocess.Popen([exe, f"--app={URL}"]) if exe else webbrowser.open(URL)


def main():
    with socket.socket() as s:
        running = s.connect_ex(("127.0.0.1", PORT)) == 0
    if running:  # التطبيق مفتوح مسبقًا
        return open_window()
    import uvicorn
    if "--no-window" not in sys.argv:
        threading.Thread(target=open_window, daemon=True).start()
    uvicorn.run("backend.main:app", host="127.0.0.1", port=PORT, access_log=False, log_level="warning")


if __name__ == "__main__":
    main()
