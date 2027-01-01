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


def smoke_test(report_path=None):
    import json
    from urllib.request import urlopen
    from core.probe import BUNDLE_ROOT, FROZEN, ROOT, tool

    server = Desktop()
    thread = threading.Thread(target=serve, args=(server,), daemon=True)
    thread.start()
    try:
        health = json.loads(urlopen(server.url + "/api/health", timeout=10).read())
        html = urlopen(server.url + "/", timeout=10).read()
        ico = urlopen(server.url + "/favicon.ico", timeout=10).read()
        caps = server.hardware.result(timeout=60)
        result = {
            "ok": bool(health.get("ok")) and b"<!doctype html>" in html and ico.startswith(b"\x00\x00\x01\x00"),
            "frozen": FROZEN,
            "root": str(ROOT),
            "bundle_root": str(BUNDLE_ROOT),
            "ffmpeg": tool("ffmpeg"),
            "ffprobe": tool("ffprobe"),
            "codecs": caps.get("codecs", []),
            "filters": caps.get("filters", []),
        }
        payload = json.dumps(result, ensure_ascii=False, indent=2)
        if report_path:
            Path(report_path).write_text(payload, encoding="utf-8")
        elif sys.stdout:
            print(payload, flush=True)
        return 0 if result["ok"] else 1
    finally:
        server.shutdown()
        thread.join(15)


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--smoke-test":
        report = sys.argv[2] if len(sys.argv) >= 3 else None
        sys.exit(smoke_test(report))
    server = Desktop()
    if sys.stdout:
        print(f"轻映压缩  {server.url}", flush=True)
    threading.Thread(target=watch, args=(server,), daemon=True).start()
    open_app(server.url)
    serve(server)


if __name__ == "__main__":
    main()
