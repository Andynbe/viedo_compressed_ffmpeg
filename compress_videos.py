"""Original config-driven entry point, backed by the desktop encoder."""
import sys
sys.dont_write_bytecode = True

from functools import lru_cache
from pathlib import Path

import config
from core.encoder import PROFILES, Profile, Settings, encode
from core.hardware import detect
from core.paths import plan_outputs
from core.probe import ROOT, VIDEO, probe
from core.watermark import Watermark, WatermarkCache

capabilities = lru_cache(maxsize=1)(detect)


def legacy_settings(preset):
    if preset in config.presets:
        item = config.presets[preset]
        video, audio = item["video"], item["audio"]
        codec = video["cuda_codec"] if config.enable_cuda else video["codec"]
        fmt = "hevc" if "265" in codec or "hevc" in codec else "h264"
        speed = video.get("cuda_preset", "p5")
        if speed == "p7" and video.get("rc") == "constqp":
            speed = "p5"
        rate = str(audio["bitrate"]).lower()
        kbps = int(rate[:-1]) if rate.endswith("k") else int(rate) // 1000
        profile = Profile(fmt, int(video["crf"]), speed, video["preset"], kbps,
                          video.get("gpu", 0), audio["codec"])
    else:
        profile = PROFILES[preset]
    mark = None
    wm = config.watermark
    if wm["enable"]:
        path = ROOT / wm["image"]
        if path.is_file():
            width = int(wm["size"].split(":")[0])
            mark = Watermark(path, wm["position"], "pixels", width, wm["opacity"], wm["margin"])
        else:
            print(f"警告: 水印文件 {path} 不存在，将跳过添加水印")
    return Settings(profile, "auto" if config.enable_cuda else "cpu", mark=mark)


def compress_video(input_path, output_path, preset, *, cache=None):
    own_cache = cache is None
    cache = cache or WatermarkCache()
    try:
        info = probe(input_path)
        result = encode(info, output_path, legacy_settings(preset), capabilities(), cache)
        print(f"成功压缩: {input_path} -> {output_path} ({result['encoder']}, {result['pipeline']})")
        return result
    except Exception as exc:
        print(f"压缩失败: {input_path} - {exc}")
        return None
    finally:
        if own_cache:
            cache.close()


def main():
    inputs = sorted(p for p in (ROOT / "原视频").iterdir() if p.is_file() and p.suffix.lower() in VIDEO)
    preset = config.default_preset
    extension = config.presets.get(preset, {}).get("format", "mp4")
    outputs = plan_outputs(inputs, "custom", ROOT / config.output_dir, "", extension=extension)
    cache = WatermarkCache()
    try:
        for src, dest in zip(inputs, outputs):
            compress_video(src, dest, preset, cache=cache)
    finally:
        cache.close()


if __name__ == "__main__":
    main()
