import json
import math
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
VIDEO = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".flv", ".wmv"}
IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif", ".gif"}
FROZEN = bool(getattr(sys, "frozen", False))
BUNDLE_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])).resolve()
ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parents[1]


def tool(name):
    exe = f"{name}.exe" if sys.platform == "win32" else name
    for folder in (BUNDLE_ROOT / "ffmpeg_bin", ROOT / "ffmpeg_bin", ROOT):
        candidate = folder / exe
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name) or name


def capture(args, timeout=30):
    result = subprocess.run(args, capture_output=True, stdin=subprocess.DEVNULL,
                            creationflags=NO_WINDOW, timeout=timeout)
    if result.returncode:
        raise ValueError(result.stderr.decode("utf-8", "replace").strip()[-1200:] or "工具执行失败")
    return result.stdout


def number(value):
    try:
        n = float(Fraction(str(value)))
        return n if math.isfinite(n) and n > 0 else 0
    except (ValueError, ZeroDivisionError, OverflowError):
        return 0


def parse_probe(data, path):
    streams = data.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    if not v or not v.get("width") or not v.get("height"):
        raise ValueError(f"{path.name} 没有有效视频流")
    a = next((s for s in streams if s.get("codec_type") == "audio"), {})
    fmt = data.get("format", {})
    w, h = v["width"], v["height"]
    rotation = next((s["rotation"] for s in v.get("side_data_list", []) if "rotation" in s),
                    v.get("tags", {}).get("rotate", 0))
    if int(rotation) % 180:
        w, h = h, w
    return dict(path=str(path), name=path.name, folder=str(path.parent), width=w, height=h,
                fps=round(number(v.get("avg_frame_rate")) or number(v.get("r_frame_rate")), 3),
                duration=number(fmt.get("duration")) or number(v.get("duration")),
                size=int(number(fmt.get("size"))), video=v.get("codec_name", "unknown"),
                pix_fmt=v.get("pix_fmt", ""), full_range=v.get("color_range") == "pc",
                audio=a.get("codec_name", ""), audio_bps=int(number(a.get("bit_rate"))))


def probe(path):
    path = Path(path).resolve(strict=True)
    raw = capture([tool("ffprobe"), "-v", "error", "-show_format", "-show_streams",
                   "-of", "json", str(path)])
    info = parse_probe(json.loads(raw), path)
    info["size"] = path.stat().st_size
    return info


def dimensions(info, limit):
    w, h = info["width"], info["height"]
    ratio = min(1, limit / h, round(limit * 16 / 9) / w) if limit else 1
    return tuple(max(2, int(n * ratio) // 2 * 2) for n in (w, h))


def thumbnail(path):
    return capture([tool("ffmpeg"), "-v", "error", "-i", str(path), "-map", "0:V:0",
                    "-frames:v", "1", "-vf", "scale=960:540:force_original_aspect_ratio=decrease",
                    "-q:v", "3", "-f", "image2pipe", "-c:v", "mjpeg", "-"])
