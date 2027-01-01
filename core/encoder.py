import os
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

from .hardware import candidates
from .paths import publish
from .probe import NO_WINDOW, dimensions, number, probe, tool
from .watermark import Watermark


@dataclass(frozen=True)
class Profile:
    fmt: str
    quality: int
    nv_preset: str
    cpu_preset: str
    audio_kbps: int = 128
    gpu: int = 0
    audio_codec: str = "aac"
    nv_quality: int | None = None
    spatial_aq: bool = True


PROFILES = {
    "fast": Profile("h264", 26, "p4", "veryfast", nv_quality=27, spatial_aq=False),
    "balanced": Profile("h264", 23, "p5", "medium"),
    "compact": Profile("hevc", 29, "p5", "fast", nv_quality=33),
    "archive": Profile("h264", 18, "p5", "slow", 192),
}


@dataclass(frozen=True)
class Settings:
    profile: Profile = PROFILES["fast"]
    engine: str = "auto"
    limit: int = 0
    mark: Watermark | None = None
    overwrite: bool = False


class Cancelled(Exception):
    pass


class Control:
    """Serialize cancellation with process attach and final publication."""
    def __init__(self):
        self.lock = threading.Lock()
        self.cancelled = False
        self.finished = False
        self.proc = None

    def cancel(self):
        with self.lock:
            if self.finished:
                return False
            self.cancelled = True
            if self.proc is not None and self.proc.poll() is None:
                self.proc.kill()
            return True

    def check(self):
        if self.cancelled:
            raise Cancelled()


def audio_args(info, profile):
    if not info["audio"]:
        return ["-an"]
    if (info["audio"] == profile.audio_codec == "aac"
            and 0 < info["audio_bps"] <= profile.audio_kbps * 1000):
        return ["-c:a", "copy"]
    return ["-c:a", profile.audio_codec, "-b:a", f"{profile.audio_kbps}k"]


def video_args(name, profile, aq):
    q = str(profile.quality)
    args = ["-c:v", name]
    if name.endswith("_nvenc"):
        if profile.nv_quality is not None:
            q = str(profile.nv_quality)
        args += ["-gpu", str(profile.gpu), "-preset", profile.nv_preset,
                 "-rc", "vbr", "-cq", q, "-b:v", "0"]
        if aq and profile.spatial_aq:
            args += ["-spatial-aq", "1"]
    elif name.endswith("_qsv"):
        args += ["-preset", "veryfast" if profile.nv_preset == "p4" else "medium",
                 "-global_quality", q]
    elif name.endswith("_amf"):
        args += ["-quality", "speed" if profile.nv_preset == "p4" else "balanced",
                 "-rc", "cqp", "-qp_i", q, "-qp_p", q]
    else:
        threads = min(12, max(2, (os.cpu_count() or 4) // 2))
        args += ["-preset", profile.cpu_preset, "-crf", q, "-threads", str(threads)]
        if name == "libx265":
            args += ["-x265-params", f"pools={threads}:log-level=error"]
    if profile.fmt == "hevc":
        args += ["-tag:v", "hvc1"]
    return args


def pipelines(info, settings, caps, has_mark):
    resize = dimensions(info, settings.limit) != (info["width"], info["height"])
    for name in candidates(caps, settings.engine, settings.profile.fmt):
        if name.endswith("_nvenc"):
            filters = caps["filters"]
            if has_mark and "overlay_cuda" in filters:
                # NVDEC emits NV12, but overlay_cuda with alpha requires planar YUV.
                # Avoid an expensive scale_cuda pixel-format conversion at native size.
                yield name, "gpu-overlay"
            elif not has_mark and (not resize or "scale_cuda" in filters):
                yield name, "cuda"
            if has_mark or resize:
                yield name, "hybrid"
        yield name, "software"


def build_command(info, dest, settings, name, pipeline, baked=None, aq=False):
    profile = settings.profile
    gpu = pipeline == "cuda"
    w, h = dimensions(info, settings.limit)
    resize = (w, h) != (info["width"], info["height"])
    cmd = [tool("ffmpeg"), "-hide_banner", "-nostdin", "-loglevel", "error", "-nostats",
           "-progress", "pipe:1", "-stats_period", "0.25", "-y"]
    if pipeline in ("cuda", "gpu-overlay", "hybrid"):
        cmd += ["-hwaccel", "cuda", "-hwaccel_device", str(profile.gpu)]
    if gpu:
        cmd += ["-hwaccel_output_format", "cuda"]
    cmd += ["-i", info["path"]]
    if gpu:
        vf = f"scale_cuda={w}:{h}" if resize else ""
    else:
        vf = (f"scale={w}:{h}:flags=bicubic," if resize else "") + "format=yuv420p"
    if baked:
        logo, (x, y) = baked
        cmd += ["-i", str(logo)]
        upload = f",hwupload_cuda=device={profile.gpu}" if pipeline == "gpu-overlay" else ""
        # Use one static transparent frame. Framesync repeats it for the whole video.
        overlay = "overlay_cuda" if upload else "overlay"
        graph = (f"[0:V:0]{vf}{upload}[main];[1:v]format=yuva420p{upload}[wm];"
                 f"[main][wm]{overlay}=x={x}:y={y}:repeatlast=1[v]")
        cmd += ["-filter_complex", graph, "-map", "[v]"]
    else:
        cmd += ["-map", "0:V:0"]
        if vf:
            cmd += ["-vf", vf]
    cmd += ["-map", "0:a:0?"] + video_args(name, profile, aq) + audio_args(info, profile)
    if gpu and info.get("full_range"):
        cmd += ["-color_range", "pc"]
    if Path(dest).suffix.lower() in (".mp4", ".m4v", ".mov"):
        cmd += ["-movflags", "+faststart"]
    return cmd + [str(dest)]


def run_command(cmd, duration, control, update):
    with tempfile.TemporaryFile() as errors:
        with control.lock:
            control.check()
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errors,
                                    stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
                                    errors="replace", creationflags=NO_WINDOW)
            control.proc = proc
        fields = {}
        try:
            for line in proc.stdout:
                key, _, value = line.strip().partition("=")
                fields[key] = value
                if key != "progress":
                    continue
                seconds = number(fields.get("out_time_us")) / 1_000_000
                speed = number(fields.get("speed", "").rstrip("x"))
                update(progress=min(99.9, seconds / duration * 100) if duration else 0,
                       speed=speed, eta=max(0, duration - seconds) / speed if speed and duration else None,
                       output_size=int(number(fields.get("total_size"))))
                fields.clear()
        finally:
            proc.stdout.close()
            if proc.poll() is None and control.cancelled:
                proc.kill()
            proc.wait()
            with control.lock:
                control.proc = None
        control.check()
        if proc.returncode:
            errors.seek(max(0, errors.tell() - 1800))
            return errors.read().decode("utf-8", "replace").strip() or f"FFmpeg 退出码 {proc.returncode}"
    return ""


def encode(info, output, settings, caps, cache, control=None, update=lambda **kw: None):
    control = control or Control()
    control.check()
    output = Path(output).absolute()
    source = Path(info["path"])
    if output.resolve() == source.resolve() or (output.exists() and output.samefile(source)):
        raise ValueError("禁止覆盖源视频")
    output.parent.mkdir(parents=True, exist_ok=True)
    mark = settings.mark
    baked = cache.prepare(mark, dimensions(info, settings.limit)) if mark and mark.opacity > 0 else None
    failures = []
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".encoding-") as work:
        temp = Path(work) / ("result" + output.suffix)
        for name, pipe in pipelines(info, settings, caps, bool(baked)):
            control.check()
            cmd = build_command(info, temp, settings, name, pipe, baked, name in caps["aq"])
            audio = cmd[cmd.index("-c:a") + 1] if "-c:a" in cmd else "none"
            update(encoder=name, pipeline=pipe, audio_mode=audio, progress=0, speed=0,
                   eta=None, output_size=0, retries=list(failures))
            error = run_command(cmd, info["duration"], control, update)
            if not error:
                try:
                    result = probe(temp)
                    if not result["duration"] or (info["audio"] and not result["audio"]):
                        error = "输出流不完整"
                except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
                    error = str(exc)
            if error:
                failures.append(f"{name}/{pipe} {error}")
                continue
            with control.lock:
                control.check()
                publish(temp, output, settings.overwrite)
                control.finished = True
            size = result["size"]
            saved = (1 - size / info["size"]) * 100 if info["size"] else 0
            update(progress=100, eta=0, output_size=size, saved=round(saved, 2))
            return result | {"path": str(output), "folder": str(output.parent), "name": output.name,
                             "encoder": name, "pipeline": pipe, "audio_mode": audio,
                             "retries": failures}
    raise RuntimeError("\n".join(failures))
