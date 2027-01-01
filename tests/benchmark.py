"""Run real, sequential 20-second comparisons. All generated files are ephemeral."""
import argparse
import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.encoder import PROFILES, Settings, encode
from core.hardware import detect
from core.paths import plan_outputs
from core.probe import ROOT, capture, probe
from core.watermark import Watermark, WatermarkCache

SOURCE = ROOT / "原视频" / "roboguide仿真2.mp4"
LOGO = ROOT / "水印" / "FANUCLOGO.png"


def legacy(src, dest):
    args = ["ffmpeg", "-v", "warning", "-nostdin", "-i", str(src), "-i", str(LOGO),
            "-filter_complex", "[1:v]scale=1500:-1,format=rgba,colorchannelmixer=aa=0.1[wm];"
            "[0:v][wm]overlay=(main_w-overlay_w)/2:(main_h-overlay_h)/2:format=auto,format=yuv420p",
            "-c:v", "h264_nvenc", "-preset", "p7", "-rc", "constqp", "-gpu", "0",
            "-crf", "23", "-c:a", "aac", "-b:a", "128k", "-y", str(dest)]
    run = subprocess.run(args, capture_output=True, timeout=180)
    log = run.stderr.decode("utf-8", "replace")
    if run.returncode:
        raise RuntimeError(log[-1500:])
    for line in log.splitlines():
        if "crf" in line:
            print("legacy warning:", line)
    return dict(encoder="h264_nvenc", pipeline="legacy", audio_mode="aac", retries=[])


def audio_hash(path):
    return capture(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0",
                    "-c:a", "copy", "-f", "hash", "-"]).strip()


def similarity(clip, dest, baked):
    args = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(clip)]
    graph = "[0:v]format=yuv420p,"
    if baked:
        logo, (x, y) = baked
        args += ["-i", str(logo)]
        graph = (f"[0:v]format=yuv420p[m];[1:v]format=yuva420p[w];"
                 f"[m][w]overlay={x}:{y},")
    graph += (f"setpts=PTS-STARTPTS[ref];[{2 if baked else 1}:v]format=yuv420p,"
              "setpts=PTS-STARTPTS[test];[test][ref]ssim=shortest=1")
    result = subprocess.run(args + ["-i", str(dest), "-filter_complex", graph, "-an", "-f", "null", "-"],
                            check=True, capture_output=True, timeout=90)
    return re.search(rb"SSIM .*All:([0-9.]+)", result.stderr).group(1).decode()


def measure(work, runs):
    clip = work / "切片.mp4"
    capture(["ffmpeg", "-v", "error", "-i", str(SOURCE), "-t", "20", "-map", "0:V:0",
             "-map", "0:a:0", "-c", "copy", str(clip)])
    info = probe(clip)
    digest = audio_hash(clip)
    print("source", json.dumps(info, ensure_ascii=False))
    caps = detect()
    print("capabilities", json.dumps(caps))
    mark = Watermark(LOGO, "center", "pixels", 1500, .1, 10)
    cache = WatermarkCache()
    reference = WatermarkCache()
    errors = []
    try:
        for label, profile, watermark, mode in [
                ("legacy", None, True, "custom"),
                ("fast-pure", "fast", False, "source"),
                ("fast-mark", "fast", True, "source"),
                ("balanced-mark", "balanced", True, "custom"),
                ("compact-mark", "compact", True, "custom")]:
            dest, = plan_outputs([clip], mode, work / "output", "_compressed")
            expected = work if mode == "source" else work / "output"
            assert dest.parent == expected and not dest.exists()
            dest.parent.mkdir(exist_ok=True)
            try:
                timings = []
                for i in range(runs):
                    # Every repetition gets a fresh target in the same scratch directory.
                    target = dest if not i else dest.with_name(f"run-{i}-{dest.name}")
                    start = time.perf_counter()
                    if profile:
                        result = encode(info, target, Settings(PROFILES[profile], mark=mark if watermark else None),
                                        caps, cache)
                    else:
                        result = legacy(clip, target)
                    timings.append(time.perf_counter() - start)
                seconds = statistics.median(timings)
                out = probe(dest)
                assert abs(out["duration"] - info["duration"]) < .25 and out["audio"] == "aac"
                assert out["video"] == ("hevc" if profile == "compact" else "h264")
                assert (out["width"], out["height"]) == (info["width"], info["height"])
                capture(["ffmpeg", "-xerror", "-v", "error", "-i", str(dest), "-map", "0:v",
                         "-map", "0:a", "-f", "null", "-"], timeout=120)
                same = audio_hash(dest) == digest
                if profile:
                    assert same and result["audio_mode"] == "copy"
                ref = reference.prepare(mark, (info["width"], info["height"])) if watermark else None
                score = similarity(clip, dest, ref)
                print(f"{label}: {seconds:.3f}s {info['duration']/seconds:.2f}x {out['size']} bytes "
                      f"saved={100*(1-out['size']/info['size']):.2f}% {out['video']}+{out['audio']} "
                      f"{out['duration']:.3f}s {result['encoder']}/{result['pipeline']} "
                      f"audio={result['audio_mode']} identical={same} decode=OK "
                      f"{mode}={dest.relative_to(work)} retries={result['retries']} SSIM={score} "
                      f"runs={[round(t, 3) for t in timings]}", flush=True)
            except Exception as exc:
                errors.append(label)
                print(label, "FAILED", repr(exc), flush=True)
        print("cached PNGs:", len(cache.files))
        if errors:
            raise RuntimeError("failed: " + str(errors))
    finally:
        cache.close()
        reference.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, choices=range(1, 11), default=1)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="video-benchmark-") as tmp:
        measure(Path(tmp), args.runs)
    print("temporary files removed:", not Path(tmp).exists())
