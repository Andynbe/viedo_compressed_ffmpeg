import threading
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from .probe import capture, probe, tool

try:
    from PIL import Image
except ImportError:
    Image = None

POSITIONS = ("top-left", "top-right", "bottom-left", "bottom-right", "center")


@dataclass(frozen=True)
class Watermark:
    path: Path
    position: str = "center"
    mode: str = "percent"
    width: int = 50
    opacity: float = .25
    margin: int = 16

    def __post_init__(self):
        if self.position not in POSITIONS or self.mode not in ("percent", "pixels"):
            raise ValueError("水印位置或大小模式无效")
        if not 1 <= self.width <= (100 if self.mode == "percent" else 16384):
            raise ValueError("水印宽度无效")
        if not 0 <= self.opacity <= 1 or not 0 <= self.margin <= 4096:
            raise ValueError("水印透明度或边距无效")

    def layout(self, frame, original):
        w, h = frame
        iw, ih = original
        m = 0 if self.position == "center" else min(self.margin, (min(w, h) - 2) // 2)
        requested = w * self.width / 100 if self.mode == "percent" else self.width
        scale = min(requested / iw, (w - 2*m) / iw, (h - 2*m) / ih)
        a, b = (max(2, int(side * scale + .5) // 2 * 2) for side in original)
        if self.position == "center":
            x, y = (w - a) // 2, (h - b) // 2
        else:
            x = w - a - m if self.position.endswith("right") else m
            y = h - b - m if self.position.startswith("bottom") else m
        return (a, b), (x // 2 * 2, y // 2 * 2)


class WatermarkCache:
    def __init__(self):
        self.temp = TemporaryDirectory(prefix="compress-wm-")
        self.lock = threading.Lock()
        self.files = {}
        self.sizes = {}

    def close(self):
        self.temp.cleanup()

    def prepare(self, mark, frame):
        path = Path(mark.path).resolve(strict=True)
        stat = path.stat()
        source = (path, stat.st_mtime_ns, stat.st_size)
        with self.lock:
            if source not in self.sizes:
                if Image:
                    with Image.open(path) as image:
                        self.sizes[source] = image.size
                else:
                    info = probe(path)
                    self.sizes[source] = info["width"], info["height"]
            size, xy = mark.layout(frame, self.sizes[source])
            key = source, size, mark.opacity
            if key not in self.files:
                dest = Path(self.temp.name) / f"{len(self.files)}.png"
                if Image:
                    with Image.open(path) as image:
                        rgba = image.convert("RGBA").resize(size, Image.Resampling.LANCZOS)
                        rgba.putalpha(rgba.getchannel("A").point(lambda a: round(a * mark.opacity)))
                        rgba.save(dest, compress_level=1)
                else:
                    capture([tool("ffmpeg"), "-v", "error", "-y", "-i", str(path), "-vf",
                             f"scale={size[0]}:{size[1]}:flags=lanczos,format=rgba,"
                             f"colorchannelmixer=aa={mark.opacity}", "-frames:v", "1", str(dest)])
                self.files[key] = dest
            return self.files[key], xy
