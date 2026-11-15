"""Memory benchmark for the CLIP text encoder load paths.

Run from the backend/ directory:

    # Test whatever your .env currently has:
    uv run python scripts/check_mem.py

    # Force the OPTIMISED path (text tower from R2, ~800 MB steady):
    TEXT_TOWER_R2_KEY=models/vit_h14_text_tower.pt uv run python scripts/check_mem.py

    # Force the FULL-MODEL fallback path (~2.5 GB steady):
    TEXT_TOWER_R2_KEY= uv run python scripts/check_mem.py
"""
import gc
import os
import sys
import threading
import time

# ── load .env so the R2/model config is available ─────────────────────────────
def _parse_env_val(v: str) -> str:
    v = v.strip()
    if v.startswith('"'):
        end = v.find('"', 1)
        return v[1:end] if end != -1 else v[1:]
    if v.startswith("'"):
        end = v.find("'", 1)
        return v[1:end] if end != -1 else v[1:]
    return v.split(" #")[0].strip()

_env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
if os.path.exists(_env_path):
    with open(_env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            os.environ.setdefault(key.strip(), _parse_env_val(val))  # don't override shell env overrides

import psutil

proc = psutil.Process()


def rss_mb() -> float:
    return proc.memory_info().rss / 1_048_576


class PeakTracker(threading.Thread):
    """Polls RSS every 100 ms in the background to catch the real peak."""

    def __init__(self):
        super().__init__(daemon=True)
        self.peak = rss_mb()
        self._halt = threading.Event()

    def run(self):
        while not self._halt.is_set():
            self.peak = max(self.peak, rss_mb())
            self._halt.wait(0.1)

    def stop(self):
        self._halt.set()
        self.join()


def fmt(mb: float) -> str:
    if mb >= 1024:
        return f"{mb / 1024:.2f} GB"
    return f"{mb:.0f} MB"


def main():
    r2_key = os.environ.get("TEXT_TOWER_R2_KEY", "")
    cache_path = os.environ.get("TEXT_TOWER_CACHE", "/tmp/vit_h14_text_tower.pt")

    print("=" * 60)
    print("  CLIP text encoder — memory benchmark")
    print("=" * 60)
    print(f"  Mode          : {'R2 text-tower' if r2_key else 'full model (fallback)'}")
    if r2_key:
        print(f"  R2 key        : {r2_key}")
        cached = os.path.exists(cache_path)
        print(f"  Local cache   : {'HIT' if cached else 'MISS'} ({cache_path})")
        if cached:
            size = os.path.getsize(cache_path) / 1_048_576
            print(f"  Cache size    : {fmt(size)}")
    print()

    baseline = rss_mb()
    print(f"  Baseline RSS  : {fmt(baseline)}")
    print()
    print("  Loading… (this may take a few minutes on first run)")
    print()

    tracker = PeakTracker()
    tracker.start()
    t0 = time.monotonic()

    from app.services import text_encoder
    text_encoder.load()

    elapsed = time.monotonic() - t0
    tracker.stop()

    gc.collect()
    # Force glibc to return freed heap pages to the OS so RSS reflects real
    # steady-state usage, not Python's internal memory pool retention.
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass
    time.sleep(0.5)
    steady = rss_mb()

    print()
    print("=" * 60)
    print("  Results")
    print("=" * 60)
    print(f"  Load time     : {elapsed:.1f}s")
    print(f"  Baseline RSS  : {fmt(baseline)}")
    print(f"  Peak RSS      : {fmt(tracker.peak)}")
    print(f"  Steady-state  : {fmt(steady)}")
    print(f"  Delta (net)   : +{fmt(steady - baseline)}")
    print()

    # Expected ranges (measured on Linux, ViT-H/14 fp16 text-tower checkpoint)
    # Peak is dominated by open_clip's internal fp32 full-model init (~4.4 GB).
    # Steady state reflects the fp16 text tower + Python/torch runtime (~1.5 GB).
    if r2_key:
        peak_ok = tracker.peak < 5000
        steady_ok = steady < 1800
        print(f"  Peak   < 5.0 GB  : {'PASS' if peak_ok else 'FAIL'}")
        print(f"  Steady < 1.8 GB  : {'PASS' if steady_ok else 'FAIL'}")
        if not peak_ok or not steady_ok:
            print()
            print("  Check that the text tower checkpoint in R2 is float16.")
            print("  Re-run: uv run python scripts/export_text_tower.py --upload")
    else:
        print("  (Full-model baseline — no pass/fail thresholds)")
        print()
        print("  To test the optimised path, run:")
        print("  TEXT_TOWER_R2_KEY=models/vit_h14_text_tower.pt uv run python scripts/check_mem.py")

    print("=" * 60)


if __name__ == "__main__":
    main()
