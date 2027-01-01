from concurrent.futures import ThreadPoolExecutor
from subprocess import TimeoutExpired

from .probe import capture, tool

ENGINES = {
    "nvenc": {"h264": "h264_nvenc", "hevc": "hevc_nvenc"},
    "qsv": {"h264": "h264_qsv", "hevc": "hevc_qsv"},
    "amf": {"h264": "h264_amf", "hevc": "hevc_amf"},
    "cpu": {"h264": "libx264", "hevc": "libx265"},
}
SOURCE = ["-f", "lavfi", "-i", "color=s=320x240:r=25"]
LOGO = ["-f", "lavfi", "-i", "color=red@0.5:s=64x32,format=yuva420p"]


def trial(args):
    try:
        capture([tool("ffmpeg"), "-v", "error", *SOURCE, *args, "-frames:v", "3",
                 "-an", "-f", "null", "-"], timeout=15)
        return True
    except (ValueError, OSError, TimeoutExpired):
        return False


def detect():
    def check(name):
        args = ["-c:v", name]
        if name.endswith("_nvenc"):
            args += ["-preset", "p4", "-rc", "vbr", "-cq", "23", "-b:v", "0"]
            if trial(args + ["-spatial-aq", "1"]):
                return name, True, True
        elif name.endswith("_qsv"):
            args += ["-global_quality", "23"]
        elif name.endswith("_amf"):
            args += ["-rc", "cqp", "-qp_i", "23", "-qp_p", "23"]
        else:
            args += ["-threads", "2", "-preset", "veryfast"]
        return name, trial(args), False

    names = [codec for pair in ENGINES.values() for codec in pair.values()]
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(check, names))
        codecs = [name for name, ok, _ in results if ok]
        filters = {"overlay": pool.submit(trial, LOGO + ["-filter_complex", "[0:v][1:v]overlay"])}
        nv = next((name for name in codecs if name.endswith("_nvenc")), None)
        if nv:
            gpu = "format=nv12,hwupload_cuda,scale_cuda=256:144"
            filters["scale_cuda"] = pool.submit(trial, ["-vf", gpu, "-c:v", nv])
            filters["overlay_cuda"] = pool.submit(trial, LOGO + ["-filter_complex",
                "[0:v]format=yuv420p,hwupload_cuda[m];[1:v]hwupload_cuda[w];"
                "[m][w]overlay_cuda=10:10", "-c:v", nv])
        return dict(codecs=codecs, aq=[name for name, _, aq in results if aq],
                    filters=[key for key, job in filters.items() if job.result()],
                    engines={key: [fmt for fmt, name in pair.items() if name in codecs]
                             for key, pair in ENGINES.items()})


def candidates(caps, engine, fmt):
    if engine != "auto" and engine not in ENGINES:
        raise ValueError("未知的编码引擎")
    order = ENGINES if engine == "auto" else [engine]
    choices = [ENGINES[key][fmt] for key in order if ENGINES[key][fmt] in caps["codecs"]]
    if not choices:
        raise ValueError(f"没有可用的 {fmt.upper()} 编码器，请检查 FFmpeg 或切换引擎")
    return choices
