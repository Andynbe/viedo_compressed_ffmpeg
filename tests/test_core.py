import tempfile
import threading
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import config
import compress_videos
import app
from core import hardware, watermark
from core.encoder import (PROFILES, Control, Settings, audio_args, build_command, encode,
                          pipelines, run_command)
from core.paths import plan_outputs, publish
from core.probe import ROOT, dimensions, parse_probe, probe
from core.queue_manager import QueueManager
from core.watermark import Watermark, WatermarkCache

INFO = dict(name="test.mp4", path="test.mp4", width=2560, height=1440, duration=20, size=1000,
            audio="aac", audio_bps=90001, video="h264")
CAPS = dict(codecs=["libx264", "h264_nvenc", "h264_qsv", "h264_amf"],
            aq=["h264_nvenc"], filters=["overlay_cuda", "scale_cuda", "overlay"])
LOGO = ROOT / "水印" / "FANUCLOGO.png"


class ProbeTests(unittest.TestCase):
    def test_fraction_rotation_cover_and_audio(self):
        data = {"streams": [{"codec_type": "video", "disposition": {"attached_pic": 1}},
                            {"codec_type": "video", "codec_name": "h264", "width": 1920,
                             "height": 1080, "avg_frame_rate": "0/0", "r_frame_rate": "30000/1001",
                             "side_data_list": [{"rotation": -90}]},
                            {"codec_type": "audio", "codec_name": "aac", "bit_rate": "90001"}],
                "format": {"duration": "10.5", "size": "4096"}}
        result = parse_probe(data, Path("a.mp4"))
        self.assertEqual((result["width"], result["height"], result["fps"]), (1080, 1920, 29.97))
        self.assertEqual((result["audio_bps"], result["size"], result["duration"]), (90001, 4096, 10.5))

    def test_missing_video_rejected(self):
        with self.assertRaises(ValueError):
            parse_probe({"streams": []}, Path("a.mp4"))

    def test_no_upscale_even_bounds(self):
        self.assertEqual(dimensions(INFO, 1080), (1920, 1080))
        self.assertEqual(dimensions(INFO, 720), (1280, 720))
        self.assertEqual(dimensions(INFO | {"width": 641, "height": 361}, 720), (640, 360))


class LauncherTests(unittest.TestCase):
    @patch("app.webbrowser.open")
    @patch("app.subprocess.Popen")
    def test_edge_and_fallback(self, launch, default):
        url = "http://127.0.0.1:12345"
        with patch("app.shutil.which", return_value=None), patch("app.Path.is_file", return_value=True):
            app.open_app(url)
            self.assertTrue(launch.call_args.args[0][0].endswith("msedge.exe"))
            self.assertIn("--app=" + url, launch.call_args.args[0])
            launch.side_effect = lambda args: (_ for _ in ()).throw(OSError()) if "msedge" in args[0] else None
            app.open_app(url)
            self.assertTrue(launch.call_args.args[0][0].endswith("chrome.exe"))
        with patch("app.Path.is_file", return_value=False):
            app.open_app(url)
        default.assert_called_once_with(url)


class HardwareTests(unittest.TestCase):
    def test_actual_trials_and_order(self):
        actual = hardware.detect()
        self.assertIn("libx264", actual["codecs"])
        self.assertIn("overlay", actual["filters"])
        print("hardware", actual)
        self.assertEqual(hardware.candidates(CAPS, "auto", "h264"),
                         ["h264_nvenc", "h264_qsv", "h264_amf", "libx264"])

    def test_unsupported_aq_and_encoder(self):
        def trial(args):
            return "-spatial-aq" not in args and not any(x.endswith("_qsv") for x in args)
        with patch("core.hardware.trial", side_effect=trial):
            actual = hardware.detect()
        self.assertFalse(actual["aq"])
        self.assertIn("h264_nvenc", actual["codecs"])
        with self.assertRaises(ValueError):
            hardware.candidates(actual, "qsv", "h264")


class PathsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.src = self.root / "原片.mp4"
        self.src.write_bytes(b"original")

    def test_same_folder_safe_even_when_overwrite_true(self):
        (self.root / "原片_1.mp4").touch()
        result, = plan_outputs([self.src], suffix="", overwrite=True)
        self.assertEqual(result, self.root / "原片_2.mp4")
        self.assertEqual(self.src.read_bytes(), b"original")

    def test_custom_collision_and_overwrite(self):
        out = self.root / "dest"
        out.mkdir()
        srcs = [self.src, self.root / "sub" / "原片.mov"]
        old = out / "原片.mp4"
        old.write_bytes(b"old")
        self.assertEqual([p.name for p in plan_outputs(srcs, "custom", out, "")],
                         ["原片_1.mp4", "原片_2.mp4"])
        result = plan_outputs(srcs, "custom", out, "", True)
        self.assertEqual(result, [old, out / "原片_1.mp4"])
        tmp = out / "new.mp4"
        tmp.write_bytes(b"new")
        with self.assertRaises(FileExistsError):
            publish(tmp, old)
        self.assertEqual(old.read_bytes(), b"old")
        publish(tmp, old, True)
        self.assertEqual(old.read_bytes(), b"new")

    def test_project_protection_and_invalid_suffix(self):
        dest = ROOT / "压缩视频"
        source = ROOT / "原视频" / "roboguide仿真2.mp4"
        if (dest / source.name).is_file():
            self.assertNotEqual(plan_outputs([source], "custom", dest, "", True)[0], dest / source.name)
        with self.assertRaises(ValueError):
            plan_outputs([self.src], suffix="/../escape")

    def test_never_encode_onto_source(self):
        with self.assertRaises(ValueError):
            encode(INFO | {"path": str(self.src)}, self.src, Settings(overwrite=True), CAPS, None)


class WatermarkTests(unittest.TestCase):
    def setUp(self):
        self.cache = WatermarkCache()
        self.addCleanup(self.cache.close)

    def test_bake_alpha_bounds_and_reuse(self):
        mark = Watermark(LOGO, "bottom-right", "percent", 50, .35, 10)
        path, (x, y) = self.cache.prepare(mark, (640, 360))
        self.assertEqual(x, 310)
        self.assertGreater(y, 0)
        self.assertEqual(self.cache.prepare(replace(mark, position="top-left"), (640, 360))[0], path)
        self.assertEqual(probe(path)["width"], 320)
        if watermark.Image:
            with watermark.Image.open(path) as im:
                self.assertEqual(im.mode, "RGBA")
                self.assertEqual(im.getchannel("A").getextrema(), (0, 89))
        (w, h), (x, y) = replace(mark, mode="pixels", width=3000).layout((320, 180), (100, 300))
        self.assertTrue(x >= 0 and y >= 0 and x + w <= 320 and y + h <= 180)

    def test_no_pillow_real_ffmpeg_bake(self):
        with patch("core.watermark.Image", None):
            path, _ = self.cache.prepare(Watermark(LOGO), (640, 360))
            self.assertEqual(probe(path)["pix_fmt"], "rgba")


class EncoderTests(unittest.TestCase):
    def test_nvenc_quality_and_gpu(self):
        cmd = build_command(INFO, "out.mp4", Settings(limit=720), "h264_nvenc", "cuda", aq=True)
        for f in ("-hwaccel_output_format", "scale_cuda=1280:720", "p4", "vbr",
                  "-cq", "-b:v", "+faststart", "copy", "pipe:1"):
            self.assertIn(f, cmd)
        self.assertEqual(cmd[cmd.index("-b:v")+1], "0")
        self.assertEqual(cmd[cmd.index("-cq")+1], "27")
        self.assertNotIn("-spatial-aq", cmd)
        balanced = build_command(INFO, "out.mp4", Settings(PROFILES["balanced"]), "h264_nvenc", "cuda", aq=True)
        self.assertIn("-spatial-aq", balanced)
        self.assertNotIn("-crf", cmd)

    def test_qsv_amf_and_cpu(self):
        for enc, flag in [("h264_qsv", "-global_quality"), ("h264_amf", "-qp_i"),
                          ("libx264", "-crf"), ("libx265", "-crf")]:
            cmd = build_command(INFO, "out.mp4", Settings(), enc, "software")
            self.assertIn(flag, cmd)
            self.assertNotIn("-cq", cmd)
            self.assertNotIn("-hwaccel", cmd)

    def test_audio_copy_requires_known_low_bitrate_aac(self):
        profile = PROFILES["fast"]
        self.assertEqual(audio_args(INFO, profile), ["-c:a", "copy"])
        self.assertEqual(audio_args(INFO | {"audio": ""}, profile), ["-an"])
        for change in ({"audio": "opus"}, {"audio_bps": 0}, {"audio_bps": 128001}):
            self.assertIn("128k", audio_args(INFO | change, profile))

    def test_overlay_and_fallback_order(self):
        settings = Settings(mark=Watermark(LOGO))
        choices = list(pipelines(INFO, settings, CAPS, True))
        self.assertEqual([p for _, p in choices[:3]], ["gpu-overlay", "hybrid", "software"])
        for enc, pipe in choices[:2]:
            cmd = build_command(INFO, "out.mp4", settings, enc, pipe, (LOGO, (10, 12)))
            graph = cmd[cmd.index("-filter_complex")+1]
            self.assertNotIn("colorchannelmixer", graph)
            self.assertNotIn("scale=", graph)
            self.assertEqual("overlay_cuda" in graph, pipe == "gpu-overlay")
            self.assertIn("x=10:y=12", graph)

    def test_forced_filter_failure_retries_with_mark(self):
        with tempfile.TemporaryDirectory() as tmp:
            seen = []
            def fake(cmd, *_):
                seen.append(cmd)
                if len(seen) == 1:
                    return "overlay_cuda failed"
                Path(cmd[-1]).write_bytes(b"complete")
                return ""
            dest = Path(tmp) / "out.mp4"
            cache = WatermarkCache()
            self.addCleanup(cache.close)
            with patch("core.encoder.run_command", side_effect=fake), patch("core.encoder.probe", return_value=INFO):
                result = encode(INFO, dest, Settings(mark=Watermark(LOGO)), CAPS, cache)
            self.assertEqual(result["pipeline"], "hybrid")
            self.assertIn("overlay=x=", " ".join(seen[-1]))
            self.assertEqual(dest.read_bytes(), b"complete")

    def test_cli_config(self):
        settings = compress_videos.legacy_settings("hd")
        self.assertEqual(settings.profile.quality, config.presets["hd"]["video"]["crf"])
        self.assertEqual(bool(settings.mark), bool(config.watermark["enable"]))
        self.assertEqual(compress_videos.legacy_settings("sd").profile.fmt, "hevc")
        with patch.object(config, "enable_cuda", 0):
            self.assertEqual(compress_videos.legacy_settings("hd").engine, "cpu")


class QueueTests(unittest.TestCase):
    def test_queued_running_cancel_and_failure(self):
        q = QueueManager()
        self.addCleanup(q.close)
        started = threading.Event()
        def fake(info, dest, opts, caps, cache, control, update):
            started.set()
            update(progress=25, speed=4)
            for _ in range(200):
                control.check()
                time.sleep(.01)
        with patch("core.queue_manager.encode", side_effect=fake):
            ids = q.submit([INFO]*2, ["a", "b"], Settings(), CAPS, 1)
            self.assertTrue(started.wait(3))
            self.assertEqual([t["state"] for t in q.snapshot()["tasks"]], ["running", "queued"])
            q.cancel(ids[1])
            q.cancel(ids[0])
            with q.changed:
                self.assertTrue(q.changed.wait_for(lambda: not q.busy(), timeout=3))
            self.assertEqual([t["state"] for t in q.snapshot()["tasks"]], ["cancelled"]*2)
        with patch("core.queue_manager.encode", side_effect=RuntimeError("模拟失败")):
            q.submit([INFO], ["c"], Settings(), CAPS)
            with q.changed:
                self.assertTrue(q.changed.wait_for(lambda: not q.busy(), timeout=3))
        self.assertEqual(q.snapshot()["tasks"][-1]["state"], "failed")

    def test_cancel_real_process(self):
        control = Control()
        from core.encoder import Cancelled
        with self.assertRaises(Cancelled):
            run_command(["ffmpeg", "-v", "error", "-re", "-f", "lavfi", "-i", "color=s=320x240",
                         "-progress", "pipe:1", "-t", "10", "-f", "null", "-"],
                        10, control, lambda **kw: control.cancel())
        self.assertIsNone(control.proc)
