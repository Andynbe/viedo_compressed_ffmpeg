import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

sys.dont_write_bytecode = True
from server import Desktop, serve


def open_app(url):
    for product, name in (("Microsoft/Edge", "msedge.exe"), ("Google/Chrome", "chrome.exe")):
        candidates = [Path(os.environ[k]) / product / "Application" / name
                      for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA") if k in os.environ]
        if path := shutil.which(name):
            candidates.append(Path(path))
        for exe in candidates:
            if exe.is_file():
                try:
                    subprocess.Popen([str(exe), f"--app={url}", "--window-size=1340,900",
                                      "--no-first-run", "--no-default-browser-check"])
                    return
                except OSError:
                    continue
    webbrowser.open(url)


def watch(server):
    # Browsers may reuse an existing process, so monitor the page rather than the launcher PID.
    while True:
        time.sleep(5)
        if server.picking.is_set() or server.queue.busy():
            server.last_seen = time.monotonic()
        if time.monotonic() - server.last_seen > (120 if server.connected else 300):
            server.shutdown()
            return


def main():
    server = Desktop()
    print(f"轻映压缩  {server.url}", flush=True)
    threading.Thread(target=watch, args=(server,), daemon=True).start()
    open_app(server.url)
    serve(server)


if __name__ == "__main__":
    main()
