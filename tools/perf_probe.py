"""
Measure what keyboard lighting writes cost on this laptop.

Run from the repo root with NYXCORE closed (python main.py --quit):
    .venv\\Scripts\\python.exe tools\\perf_probe.py

For a range of write rates it streams changing colours to the keyboard for a
few seconds each and records:
  - how long one shared-memory write takes (mutex wait + copy),
  - how many writes were dropped because the helper held the mutex,
  - CPU time used by this process and by LightStudioHelper (the process that
    pushes colours to the keyboard), as a stand-in for battery cost,
  - how often the helper takes the mutex while we are idle (its polling rate).
It also reports whether the laptop is on AC or battery. Results are printed
and saved to perf_probe_result.json next to this repo's main.py.
"""

import ctypes
import json
import math
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psutil  # noqa: E402

from nyxcore.hardware.handover import OlsHandoverManager  # noqa: E402
from nyxcore.hardware.power import read_power_status  # noqa: E402
from nyxcore.hardware.shared_memory import SharedMemoryLighting, MUTEX_NAME, SYNCHRONIZE  # noqa: E402

kernel32 = ctypes.windll.kernel32
RATES = [10, 20, 30, 45, 60, 90]
SECONDS = 6.0


def helper_procs():
    out = []
    for p in psutil.process_iter(["pid", "name"]):
        name = (p.info.get("name") or "").lower()
        if "lightstudiohelper" in name or "lightstudio-background" in name:
            out.append(p)
    return out


def cpu_seconds(procs):
    total = 0.0
    for p in procs:
        try:
            t = p.cpu_times()
            total += t.user + t.system
        except Exception:
            pass
    return total


def hue_rgb(h):
    import colorsys
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, 1.0, 1.0)
    return (int(r * 255), int(g * 255), int(b * 255))


def run_rate(shm, rate, helpers, me):
    interval = 1.0 / rate
    lat = []
    dropped = 0
    h0, m0 = cpu_seconds(helpers), cpu_seconds([me])
    start = time.perf_counter()
    nxt = start
    n = 0
    while True:
        now = time.perf_counter()
        if now - start >= SECONDS:
            break
        t = now - start
        colors = [hue_rgb(t * 0.5 + i * 0.25) for i in range(4)]
        shm._last_written_colors = None  # force a real write every time
        w0 = time.perf_counter()
        ok = shm.write_colors(colors)
        lat.append((time.perf_counter() - w0) * 1000.0)
        if not ok:
            dropped += 1
        n += 1
        nxt += interval
        delay = nxt - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
        else:
            nxt = time.perf_counter()
    wall = time.perf_counter() - start
    h1, m1 = cpu_seconds(helpers), cpu_seconds([me])
    lat.sort()
    return {
        "target_hz": rate,
        "achieved_hz": round(n / wall, 1),
        "write_ms_median": round(statistics.median(lat), 3),
        "write_ms_p95": round(lat[int(len(lat) * 0.95) - 1], 3),
        "write_ms_max": round(lat[-1], 3),
        "dropped_writes": dropped,
        "helper_cpu_pct": round((h1 - h0) / wall * 100.0, 2),
        "omenflux_cpu_pct": round((m1 - m0) / wall * 100.0, 2),
    }


def helper_poll_rate(seconds=3.0):
    """Sample the shared mutex every ~0.5 ms and count how often someone else holds it."""
    h = kernel32.OpenMutexW(SYNCHRONIZE, False, MUTEX_NAME)
    if not h:
        return {"mutex": "not found"}
    busy_episodes = 0
    samples = 0
    was_busy = False
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        res = kernel32.WaitForSingleObject(h, 0)
        busy = res != 0
        if res == 0:
            kernel32.ReleaseMutex(h)
        if busy and not was_busy:
            busy_episodes += 1
        was_busy = busy
        samples += 1
        time.sleep(0.0005)
    kernel32.CloseHandle(h)
    return {"helper_mutex_takes_per_s": round(busy_episodes / seconds, 1), "samples": samples}


def main():
    result = {"python": sys.version.split()[0], "power": read_power_status()._asdict()}
    helpers = helper_procs()
    result["helper_processes"] = [p.info.get("name") for p in helpers]
    me = psutil.Process()

    handover = OlsHandoverManager()
    result["took_control"] = handover.take_control()
    time.sleep(0.5)
    shm = SharedMemoryLighting()
    original = shm.read_current_colors()

    try:
        h0 = cpu_seconds(helpers)
        time.sleep(3.0)
        result["idle_helper_cpu_pct"] = round((cpu_seconds(helpers) - h0) / 3.0 * 100.0, 2)
        result["idle_poll"] = helper_poll_rate()
        result["rates"] = []
        for rate in RATES:
            r = run_rate(shm, rate, helpers, me)
            print(json.dumps(r))
            result["rates"].append(r)
            time.sleep(1.0)
    finally:
        if original:
            shm._last_written_colors = None
            shm.write_colors(original)
        try:
            handover.handover_to_ols()
        except Exception:
            pass

    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "perf_probe_result.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
