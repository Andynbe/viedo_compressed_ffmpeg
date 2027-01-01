"""Loopback-only desktop API. File access is limited to the project and native selections."""
import argparse
import json
import mimetypes
import secrets
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from core.encoder import PROFILES, Settings
from core.hardware import candidates, detect
from core.paths import plan_outputs
from core.probe import BUNDLE_ROOT, FROZEN, IMAGE, ROOT, VIDEO, probe, thumbnail
from core.queue_manager import QueueManager
from core.watermark import Watermark

UI = BUNDLE_ROOT / "ui"
STATIC = {"/": "index.html", "/index.html": "index.html", "/styles.css": "styles.css",
          "/app.js": "app.js", "/scenery.svg": "scenery.svg", "/icon.svg": "icon.svg",
          "/favicon.ico": "app.ico", "/app.ico": "app.ico"}


def choose(kind):
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    root.update()
    try:
        if kind == "videos":
            return list(filedialog.askopenfilenames(parent=root, title="添加视频文件",
                        filetypes=[("视频文件", " ".join("*" + ext for ext in sorted(VIDEO)))]))
        if kind == "image":
            path = filedialog.askopenfilename(parent=root, title="选择本地图片",
                        filetypes=[("水印图片", "*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff")])
        else:
            path = filedialog.askdirectory(parent=root, title="选择输出目录" if kind == "output"
                                            else "添加视频文件夹", mustexist=True)
        return [path] if path else []
    finally:
        root.destroy()


def files(folder, extensions):
    if not folder.is_dir():
        return []
    return sorted((p.resolve() for p in folder.iterdir()
                   if p.is_file() and not p.is_symlink() and p.suffix.lower() in extensions),
                  key=lambda p: p.name.casefold())


class Desktop(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port=0, root=ROOT):
        super().__init__(("127.0.0.1", port), Handler)
        self.root = Path(root).resolve()
        self.url = f"http://127.0.0.1:{self.server_port}"
        self.token = secrets.token_urlsafe(32)
        self.queue = QueueManager()
        self.media = set()
        self.images = set()
        self.default_output = (self.root / "压缩视频").resolve()
        self.folders = {self.default_output}
        self.dialog = ThreadPoolExecutor(max_workers=1)
        self.pool = ThreadPoolExecutor(max_workers=4)
        self.hardware = self.pool.submit(detect)
        self.last_seen = time.monotonic()
        self.connected = False
        self.picking = threading.Event()

    def server_close(self):
        self.queue.close()
        self.pool.shutdown(wait=True)
        self.dialog.shutdown(wait=False)
        super().server_close()

    def register(self, kind, paths):
        paths = [Path(p).resolve(strict=True) for p in paths]
        if kind == "folder" and paths:
            paths = files(paths[0], VIDEO)
        if kind == "output":
            self.folders.update(paths)
        elif kind == "image":
            paths = [p for p in paths if p.suffix.lower() in IMAGE]
            self.images.update(paths)
        else:
            paths = [p for p in paths if p.suffix.lower() in VIDEO]
            self.media.update(paths)
        return {"paths": list(map(str, paths))}

    def paths(self, data):
        paths = list(dict.fromkeys(Path(p).resolve() for p in data["paths"]))
        if not paths or any(p not in self.media for p in paths):
            raise ValueError("请先在应用内选择视频")
        return paths

    def probe_many(self, paths):
        def inspect(path):
            try:
                return probe(path)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                return {"path": str(path), "error": str(exc)}
        return list(self.pool.map(inspect, paths))

    def post(self, route, data):
        if route == "/api/heartbeat":
            self.last_seen = time.monotonic()
            self.connected = True
            return {"ok": True}
        if route == "/api/default":
            return self.register("videos", files(self.root / "原视频", VIDEO))
        if route == "/api/dialog":
            kind = data["kind"]
            if kind not in ("folder", "videos", "image", "output"):
                raise ValueError("不支持的选择类型")
            self.picking.set()
            try:
                return self.register(kind, self.dialog.submit(choose, kind).result())
            finally:
                self.picking.clear()
        if route == "/api/cancel":
            self.queue.cancel(data["id"])
            return {"ok": True}
        if route == "/api/reveal":
            task = next((t for t in self.queue.snapshot()["tasks"] if t["id"] == data["id"]
                         and t["state"] == "completed"), None)
            if not task or not Path(task["output"]).is_file():
                raise ValueError("找不到已完成的文件")
            subprocess.Popen(["explorer.exe", "/select,", task["output"]])
            return {"ok": True}
        if route == "/api/probe":
            return {"videos": self.probe_many(self.paths(data))}
        if route not in ("/api/preview", "/api/tasks"):
            raise ValueError("无效的请求")
        paths = self.paths(data)
        mode = data.get("mode", "source")
        folder = Path(data.get("directory") or self.default_output).resolve()
        if mode == "custom" and folder not in self.folders:
            raise ValueError("请通过目录选择器设置输出位置")
        overwrite = mode == "custom" and data.get("overwrite") is True
        outputs = plan_outputs(paths, mode, folder, data.get("suffix", "_compressed"),
                               overwrite, reserved=self.media.copy())
        if route == "/api/preview":
            return {"outputs": list(map(str, outputs)), "replacing": sum(p.exists() for p in outputs)}
        mark = None
        if data.get("mark"):
            item = data["mark"]
            image = Path(item["path"]).resolve()
            if image not in self.images:
                raise ValueError("请先选择水印图片")
            mark = Watermark(image, item["position"], item["mode"], int(item["width"]),
                             float(item["opacity"]), int(item["margin"]))
        limit = int(data.get("limit", 0))
        if limit not in (0, 720, 1080):
            raise ValueError("无效的分辨率上限")
        settings = Settings(PROFILES[data.get("preset", "fast")], data.get("engine", "auto"),
                            limit, mark, overwrite)
        caps = self.hardware.result()
        candidates(caps, settings.engine, settings.profile.fmt)
        infos = self.probe_many(paths)
        for info in infos:
            if "error" in info:
                raise ValueError(info["error"])
        ids = self.queue.submit(infos, outputs, settings, caps, int(data.get("workers", 2)))
        return {"ids": ids, "outputs": list(map(str, outputs))}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_data(self, content, mime, status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(content)

    def reply(self, data, status=200):
        self.send_data(json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8", status)

    def allowed(self):
        return (self.headers.get("Host") == self.server.url[7:]
                and self.headers.get("Origin", self.server.url) == self.server.url
                and self.headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin"))

    def events(self):
        q = self.server.queue
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        revision = -1
        while not q.closed:
            with q.changed:
                q.changed.wait_for(lambda: q.closed or revision != q.revision, timeout=10)
                data = q.snapshot()
            if revision == data["revision"]:
                self.wfile.write(b": keepalive\n\n")
            else:
                revision = data["revision"]
                self.wfile.write(f"data: {json.dumps(data)}\n\n".encode())
            self.wfile.flush()

    def do_GET(self):
        s = self.server
        if not self.allowed():
            return self.reply({"error": "仅允许本机应用访问"}, 403)
        url = urlsplit(self.path)
        route = url.path
        try:
            if route in STATIC:
                path = UI / STATIC[route]
                if path.suffix == ".ico":
                    self.send_data(path.read_bytes(), "image/x-icon")
                else:
                    mime = {".html": "text/html", ".css": "text/css", ".js": "text/javascript",
                            ".svg": "image/svg+xml"}[path.suffix]
                    self.send_data(path.read_bytes(), mime + "; charset=utf-8")
            elif route == "/brand-logo.png":
                path = s.root / "水印" / "fanuc徽章+LOGO.png"
                if (not path.is_file() or path.is_symlink()) and FROZEN:
                    path = BUNDLE_ROOT / "assets" / "brand-logo.png"
                if not path.is_file() or path.is_symlink():
                    return self.reply({"error": "不存在的资源"}, 404)
                self.send_data(path.read_bytes(), "image/png")
            elif route == "/api/health":
                self.reply(dict(ok=True, token=s.token, directory=str(s.default_output)))
            elif route == "/api/capabilities":
                self.reply(s.hardware.result() | {"ready": True} if s.hardware.done() else {"ready": False})
            elif route == "/api/watermarks":
                self.reply(s.register("image", files(s.root / "水印", IMAGE)))
            elif route in ("/api/image", "/api/frame"):
                path = Path(parse_qs(url.query)["path"][0]).resolve()
                if route == "/api/image" and path in s.images:
                    self.send_data(path.read_bytes(), mimetypes.guess_type(path.name)[0] or "image/png")
                elif route == "/api/frame" and path in s.media:
                    self.send_data(thumbnail(path), "image/jpeg")
                else:
                    self.reply({"error": "未选择此文件"}, 403)
            elif route == "/api/tasks":
                self.reply(s.queue.snapshot())
            elif route == "/api/events":
                self.events()
            else:
                self.reply({"error": "不存在的资源"}, 404)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception as exc:
            self.reply({"error": str(exc)}, 400)

    def do_POST(self):
        try:
            if not self.allowed() or self.headers.get("X-App-Token") != self.server.token:
                return self.reply({"error": "请求已过期，请刷新窗口"}, 403)
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4_000_000:
                raise ValueError("请求大小无效")
            body = json.loads(self.rfile.read(length))
            self.reply(self.server.post(self.path, body))
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception as exc:
            self.reply({"error": str(exc)}, 400)


def serve(server):
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    instance = Desktop(args.port)
    print(instance.url, flush=True)
    serve(instance)
