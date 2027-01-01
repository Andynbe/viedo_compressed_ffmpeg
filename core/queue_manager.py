import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from .encoder import Cancelled, Control, encode
from .watermark import WatermarkCache

ACTIVE = {"queued", "running", "cancelling"}


class QueueManager:
    def __init__(self):
        self.changed = threading.Condition()
        self.revision = 0
        self.tasks = {}
        self.controls = {}
        self.pool = None
        self.cache = WatermarkCache()
        self.closed = False

    def snapshot(self):
        with self.changed:
            return {"revision": self.revision, "tasks": [t.copy() for t in self.tasks.values()]}

    def busy(self):
        with self.changed:
            return any(t["state"] in ACTIVE for t in self.tasks.values())

    def _update(self, key, **values):
        with self.changed:
            self.tasks[key].update(values)
            self.revision += 1
            self.changed.notify_all()

    def submit(self, infos, outputs, settings, caps, workers=2):
        if workers not in (1, 2, 3) or not infos or len(infos) != len(outputs):
            raise ValueError("请选择视频，并将并发数设为 1 至 3")
        with self.changed:
            if self.closed or self.busy():
                raise ValueError("请等待当前批次结束")
            if self.pool:
                self.pool.shutdown(wait=False)
            self.pool = ThreadPoolExecutor(max_workers=workers)
            ids = []
            for info, output in zip(infos, outputs):
                key = uuid.uuid4().hex
                ids.append(key)
                self.controls[key] = Control()
                self.tasks[key] = {}
                self._update(key, id=key, name=info["name"], source=info["path"], output=str(output),
                             state="queued", progress=0, speed=0, eta=None, size=info["size"],
                             output_size=0, saved=None, error="", retries=[])
                self.pool.submit(self._work, key, info, output, settings, caps)
            return ids

    def _work(self, key, info, output, settings, caps):
        start = time.monotonic()
        control = self.controls[key]
        with self.changed:
            if control.cancelled:
                return
            self._update(key, state="running")
        error = ""
        try:
            encode(info, output, settings, caps, self.cache, control,
                   lambda **values: self._update(key, **values))
            state = "completed"
        except Cancelled:
            state = "cancelled"
        except Exception as exc:
            state = "cancelled" if control.cancelled else "failed"
            error = str(exc) if state == "failed" else ""
        self._update(key, state=state, error=error, elapsed=round(time.monotonic() - start, 2))

    def cancel(self, key):
        with self.changed:
            if key not in self.tasks:
                raise ValueError("找不到该任务")
            state = self.tasks[key]["state"]
            if state in ACTIVE and self.controls[key].cancel():
                self._update(key, state="cancelled" if state == "queued" else "cancelling")

    def close(self):
        with self.changed:
            self.closed = True
            for key in self.tasks:
                self.cancel(key)
            self.changed.notify_all()
        if self.pool:
            self.pool.shutdown(wait=True, cancel_futures=True)
        self.cache.close()
