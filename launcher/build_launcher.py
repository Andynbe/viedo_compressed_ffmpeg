"""Generate flat FANUC VI app.ico from exact vector coordinates and build 轻映压缩.exe."""
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ICO_PATH = ROOT / "ui" / "app.ico"
CS_PATH = Path(__file__).resolve().parent / "Launcher.cs"
EXE_PATH = ROOT / "轻映压缩.exe"

YELLOW = (255, 215, 2, 255)   # #FFD702
BLACK = (17, 17, 17, 255)     # #111111
WHITE = (255, 255, 255, 255)  # #FFFFFF
RED = (195, 44, 48, 255)      # #C32C30


def render_icon(size: int) -> Image.Image:
    """Render ui/icon.svg geometry at 4x supersampling then downsample cleanly."""
    scale = max(4, 1024 // max(size, 1))
    canvas_size = 64 * scale
    img = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    def rect(x, y, w, h, color, radius=0):
        box = (x * scale, y * scale, (x + w) * scale - 1, (y + h) * scale - 1)
        if radius:
            draw.rounded_rectangle(box, radius=radius * scale, fill=color)
        else:
            draw.rectangle(box, fill=color)

    # Outer flat corporate yellow plate (rx=4)
    rect(0, 0, 64, 64, YELLOW, radius=4)
    # Inner industrial black film frame
    rect(6, 12, 52, 40, BLACK)
    # Play triangle
    draw.polygon(
        [(26 * scale, 22 * scale), (26 * scale, 42 * scale), (42 * scale, 32 * scale)],
        fill=WHITE,
    )
    # Film sprocket holes on left and right
    for y in (16, 25, 34, 43):
        rect(10, y, 6, 5, WHITE)
        rect(48, y, 6, 5, WHITE)
    # Top and bottom FANUC red precision bars
    rect(21, 4, 22, 4, RED)
    rect(21, 56, 22, 4, RED)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def build_ico() -> Path:
    sizes = [256, 128, 64, 48, 32, 24, 16]
    frames = [render_icon(s) for s in sizes]
    frames[0].save(
        ICO_PATH,
        format="ICO",
        append_images=frames[1:],
        sizes=[(s, s) for s in sizes],
    )
    return ICO_PATH


def find_csc() -> Path:
    candidates = [
        Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"),
        Path(r"C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"),
    ]
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError("未找到 Windows .NET csc.exe 编译器")


def build_exe() -> Path:
    csc = find_csc()
    cmd = [
        str(csc),
        "/nologo",
        "/utf8output",
        "/optimize+",
        "/target:winexe",
        f"/win32icon:{ICO_PATH}",
        "/reference:System.Windows.Forms.dll",
        f"/out:{EXE_PATH}",
        str(CS_PATH),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(res.stdout + "\n" + res.stderr)
    return EXE_PATH


def main() -> int:
    ico = build_ico()
    exe = build_exe()
    print(f"ICO: {ico} ({ico.stat().st_size} bytes)")
    print(f"EXE: {exe} ({exe.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
