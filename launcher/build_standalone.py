"""Build a true single-file Windows executable (dist/轻映压缩.exe) using PyInstaller."""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ICO = ROOT / "ui" / "app.ico"
FFMPEG_EXCLUDES = {"ffplay.exe"}


def find_ffmpeg_dir() -> Path:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise FileNotFoundError("未在 PATH 中找到 ffmpeg.exe，无法内置打包 FFmpeg")
    folder = Path(exe).resolve().parent
    if not (folder / "ffprobe.exe").is_file():
        raise FileNotFoundError(f"在 {folder} 中未找到 ffprobe.exe")
    return folder


def build(lite: bool = False, name: str = "轻映压缩") -> Path:
    if not ICO.is_file():
        subprocess.run([sys.executable, "-B", str(ROOT / "launcher" / "build_launcher.py")], check=True)

    work_dir = ROOT / "build" / "standalone"
    dist_dir = ROOT / "dist"
    spec_dir = work_dir

    cmd = [
        sys.executable, "-B", "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name", name,
        "--icon", str(ICO),
        "--distpath", str(dist_dir),
        "--workpath", str(work_dir),
        "--specpath", str(spec_dir),
        "--add-data", f"{ROOT / 'ui'};ui",
        "--hidden-import", "tkinter",
        "--hidden-import", "tkinter.filedialog",
        "--hidden-import", "PIL.Image",
        "--exclude-module", "matplotlib",
        "--exclude-module", "numpy",
        "--exclude-module", "pandas",
        "--exclude-module", "scipy",
        "--exclude-module", "pytest",
        "--exclude-module", "unittest",
    ]

    brand_logo = ROOT / "水印" / "fanuc徽章+LOGO.png"
    with tempfile.TemporaryDirectory(prefix="pyinstaller-assets-") as stage_dir:
        if brand_logo.is_file():
            staged_logo = Path(stage_dir) / "brand-logo.png"
            shutil.copy2(brand_logo, staged_logo)
            cmd += ["--add-data", f"{staged_logo};assets"]

        if not lite:
            ffdir = find_ffmpeg_dir()
            for item in sorted(ffdir.iterdir()):
                if not item.is_file() or item.name.lower() in FFMPEG_EXCLUDES:
                    continue
                if item.suffix.lower() in (".exe", ".dll"):
                    cmd += ["--add-binary", f"{item};ffmpeg_bin"]

        cmd.append(str(ROOT / "app.py"))
        subprocess.run(cmd, cwd=str(ROOT), check=True)
    out = dist_dir / f"{name}.exe"
    if not out.is_file():
        raise RuntimeError(f"未找到输出文件: {out}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Build standalone single-file exe")
    parser.add_argument("--lite", action="store_true", help="Exclude FFmpeg binaries (requires system FFmpeg)")
    parser.add_argument("--name", default="轻映压缩", help="Output exe base name")
    args = parser.parse_args()
    out = build(lite=args.lite, name=args.name)
    size_mb = out.stat().st_size / (1024 * 1024)
    print(f"BUILT: {out} ({size_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
