import os
import re
from pathlib import Path

from .probe import ROOT


def protected(path):
    return any(path.resolve().is_relative_to((ROOT / name).resolve())
               for name in ("原视频", "压缩视频", "水印"))


def can_replace(path, overwrite):
    return overwrite and not protected(path) and not path.is_symlink() and path.is_file()


def plan_outputs(sources, mode="source", directory=None, suffix="_compressed",
                 overwrite=False, reserved=(), extension="mp4"):
    if mode not in ("source", "custom") or (mode == "custom" and not directory):
        raise ValueError("请选择输出目录")
    if not isinstance(suffix, str) or len(suffix) > 64 or re.search(r'[<>:"/\\|?*\x00-\x1f]', suffix):
        raise ValueError('后缀最多 64 个字符，不能包含 Windows 文件名保留字符')
    if not re.fullmatch(r"[A-Za-z0-9]+", extension):
        raise ValueError("输出格式无效")
    sources = [Path(p).resolve() for p in sources]
    used = set(sources) | {Path(p).resolve() for p in reserved}
    outputs = []
    for src in sources:
        folder = src.parent if mode == "source" else Path(directory).resolve()
        stem = src.stem + suffix
        i = 0
        while True:
            tail = f"_{i}" if i else ""
            path = folder / f"{stem}{tail}.{extension}"
            if path.resolve() not in used and not path.is_symlink() and (
                    not path.exists() or can_replace(path, mode == "custom" and overwrite)):
                break
            i += 1
        used.add(path.resolve())
        outputs.append(path)
    return outputs


def publish(temp, path, overwrite=False):
    """Publish a finished file atomically. A late collision must never clobber a file."""
    if can_replace(path, overwrite):
        os.replace(temp, path)
    elif os.name == "nt":
        os.rename(temp, path)  # Windows rename fails if the destination appeared meanwhile.
    else:
        os.link(temp, path)
        temp.unlink()
