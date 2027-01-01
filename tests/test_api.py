import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

import server
from core.probe import capture, probe


class DesktopAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix="desktop-api-")
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.video = cls.root / "原视频" / "测试 A.mp4"
        cls.image = cls.root / "水印" / "印章.png"
        cls.video.parent.mkdir()
        cls.image.parent.mkdir()
        capture(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=640x360:r=24",
                 "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "3", "-c:v",
                 "libx264", "-preset", "veryfast", "-c:a", "aac", "-b:a", "64k", str(cls.video)])
        capture(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=white:s=120x60",
                 "-frames:v", "1", str(cls.image)])
        cls.app = server.Desktop(0, cls.root)
        cls.thread = threading.Thread(target=server.serve, args=(cls.app,), daemon=True)
        cls.thread.start()
        cls.token = cls.app.token
        print("API instance", cls.app.url)

    @classmethod
    def tearDownClass(cls):
        cls.app.shutdown()
        cls.thread.join(20)
        assert not cls.thread.is_alive()

    def request(self, path, data=None, raw=False, token=None):
        req = Request(self.app.url + path, headers={"X-App-Token": token or self.token,
                      "Content-Type": "application/json", "Origin": self.app.url},
                      data=None if data is None else json.dumps(data).encode())
        with urlopen(req, timeout=35) as resp:
            self.assertEqual(resp.status, 200)
            body = resp.read()
            if raw:
                print(path, resp.status, resp.headers.get_content_type(), len(body))
                return body
            return json.loads(body)

    def test_brand_logo(self):
        with self.assertRaises(HTTPError) as missing:
            self.request("/brand-logo.png")
        self.assertEqual(missing.exception.code, 404)
        logo = self.root / "水印" / "fanuc徽章+LOGO.png"
        self.addCleanup(logo.unlink)
        original = self.image.read_bytes()
        logo.write_bytes(original)
        with urlopen(self.app.url + "/brand-logo.png", timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers.get_content_type(), "image/png")
            self.assertEqual(response.read(), original)
        self.assertEqual(logo.read_bytes(), original)

    def test_end_to_end(self):
        for path, marker in [("/", b"<!doctype html>"), ("/index.html", b"/app.js"),
                             ("/styles.css", b"--accent"), ("/app.js", b"EventSource"),
                             ("/icon.svg", b"<svg"), ("/scenery.svg", b"<svg"),
                             ("/favicon.ico", b"\x00\x00\x01\x00")]:
            self.assertIn(marker, self.request(path, raw=True))
        self.assertEqual(self.request("/api/health")["token"], self.token)
        self.app.hardware.result(timeout=60)
        caps = self.request("/api/capabilities")
        self.assertTrue(caps["ready"])
        self.assertIn("libx264", caps["codecs"])
        logo, = self.request("/api/watermarks")["paths"]
        videos = self.request("/api/default", {})
        info, = self.request("/api/probe", videos)["videos"]
        self.assertEqual((info["width"], info["height"], info["video"], info["audio"]),
                         (640, 360, "h264", "aac"))
        from urllib.parse import quote
        self.assertTrue(self.request("/api/frame?path="+quote(info["path"]), raw=True).startswith(b"\xff\xd8"))
        self.assertTrue(self.request("/api/image?path="+quote(logo), raw=True).startswith(b"\x89PNG"))
        settings = videos | dict(mode="custom", suffix="_成品", workers=2,
                 mark=dict(path=logo, position="bottom-right", mode="percent", width=25, opacity=.5, margin=10))
        expected = self.request("/api/preview", settings)["outputs"]
        batch = self.request("/api/tasks", settings)
        self.assertEqual(expected, batch["outputs"])
        deadline = time.monotonic() + 60
        seen = []
        while time.monotonic() < deadline:
            task = next(t for t in self.request("/api/tasks")["tasks"] if t["id"] in batch["ids"])
            if not seen or seen[-1] != task["state"]:
                seen.append(task["state"])
            if task["state"] not in ("queued", "running"):
                break
            time.sleep(.05)
        self.assertEqual(task["state"], "completed", task["error"])
        self.assertEqual(task["progress"], 100)
        dest = self.root / "压缩视频" / "测试 A_成品.mp4"
        self.assertEqual(Path(task["output"]), dest)
        self.assertEqual(task["output_size"], dest.stat().st_size)
        self.assertEqual(probe(dest)["video"], "h264")
        # Inspect pixels near the end: a half-transparent white logo on black must persist.
        gray = capture(["ffmpeg", "-v", "error", "-ss", "2", "-i", str(dest), "-frames:v", "1",
                        "-pix_fmt", "gray", "-f", "rawvideo", "-"])
        self.assertLess(gray[30*640+30], 10)
        self.assertTrue(100 < gray[320*640+560] < 155, gray[320*640+560])
        with urlopen(self.app.url+"/api/events", timeout=5) as events:
            self.assertEqual(events.status, 200)
            first = events.readline()
            self.assertTrue(first.startswith(b"data: "))
            self.assertEqual(json.loads(first[6:])["tasks"][-1]["state"], "completed")
        print("200 health capabilities watermarks default probe preview tasks events",
              " -> ".join(seen), task["encoder"], task["pipeline"], "progress=100",
              "logo grayscale", gray[320*640+560], "outside", gray[30*640+30])

    def test_access_limits(self):
        with self.assertRaises(HTTPError) as context:
            self.request("/api/default", {}, token="invalid")
        self.assertEqual(context.exception.code, 403)
        with self.assertRaises(HTTPError) as context:
            self.request("/api/probe", {"paths": [str(self.root / "unselected.mp4")]})
        self.assertEqual(context.exception.code, 400)
        with self.assertRaises(HTTPError) as context:
            self.request("/../config.py")
        self.assertEqual(context.exception.code, 404)

    def test_dialog_api_with_mocked_picker(self):
        with patch("server.choose", return_value=[str(self.video.parent)]):
            paths = self.request("/api/dialog", {"kind":"folder"})["paths"]
            self.assertEqual(paths, [str(self.video)])
        with patch("server.choose", return_value=[str(self.root)]):
            self.request("/api/dialog", {"kind":"output"})
            resp = self.request("/api/preview", {"paths":paths, "mode":"custom","directory":str(self.root)})
            self.assertEqual(Path(resp["outputs"][0]).parent, self.root)

    def test_parallel_real_cpu_and_cli(self):
        import compress_videos
        import shutil
        second = self.video.with_name("另一段.mp4")
        shutil.copyfile(self.video, second)
        sources = self.request("/api/default", {})
        self.assertEqual(len(sources["paths"]), 2)
        outputs = self.request("/api/tasks", sources | {"mode":"source", "workers":2, "engine":"cpu"})
        q = self.app.queue
        with q.changed:
            self.assertTrue(q.changed.wait_for(lambda: not q.busy(), timeout=45))
        rows = [t for t in q.snapshot()["tasks"] if t["id"] in outputs["ids"]]
        self.assertEqual([t["state"] for t in rows], ["completed"] * 2)
        for t in rows:
            self.assertEqual(Path(t["output"]).parent, self.video.parent)
            self.assertEqual(t["encoder"], "libx264")
            self.assertTrue(t["speed"] > 0)
        print("parallel CPU", [(t["state"], t["progress"], t["output_size"]) for t in rows])
        target = self.root / "cli.mp4"
        with patch("compress_videos.capabilities", return_value=self.app.hardware.result()):
            result = compress_videos.compress_video(self.video, target, "hd")
        self.assertTrue(result)
        self.assertEqual(probe(target)["audio"], "aac")
