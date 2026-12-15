"""
Check that keyboard lighting stays smooth while a game loads the CPU.

Run from the repo root with NYXCORE closed (python main.py --quit), on the laptop:
    .venv\\Scripts\\python.exe tools\\game_load_test.py

It takes the keyboard from OMEN Light Studio (and gives it back at the end), then
runs a moving effect (Color Wave) at 60 fps for a few seconds in four phases:
    idle / plain   - no load, NYXCORE's realtime boosts off (how it was before)
    load / plain   - every core busy at normal priority, like a game, boosts off
    load / boosted - same load, with the boosts on (priority, MMCSS, no power
                     throttling, high-resolution timer, helper lifted)
    idle / boosted - no load, boosts on
For each phase it reports the frame rate NYXCORE reached, late frames, the worst
delay, and the CPU used by LightStudioHelper (the process that writes the colours
to the keyboard). Watch the keyboard too: it should keep flowing in the boosted
load phase. Results are printed and saved to game_load_test_result.json.

While NYXCORE itself runs, /api/perf (token-protected, like the rest of the API)
reports stats.fps_actual, late_frames and which realtime boosts Windows accepted.
"""

import json
import multiprocessing as mp
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

SECONDS = 8.0


def _burn(stop):
    x = 0
    while not stop.is_set():
        x = (x * 31 + 7) % 1000003


def run_phase(boosted: bool) -> dict:
    """Child process: run the engine on the real keyboard and report its pacing."""
    import psutil
    from nyxcore.hardware import realtime
    if not boosted:
        realtime.IS_WINDOWS = False  # every boost becomes a no-op; plain time.sleep pacing
    from nyxcore.effects.engine import AnimationEngine, EffectType
    from nyxcore.hardware.shared_memory import SharedMemoryLighting

    helpers = [p for p in psutil.process_iter(["name"])
               if (p.info.get("name") or "").lower().startswith("lightstudiohelper")]
    if boosted:
        realtime.helper_booster.ensure()

    def cpu(procs):
        total = 0.0
        for p in procs:
            try:
                t = p.cpu_times()
                total += t.user + t.system
            except Exception:
                pass
        return total

    shm = SharedMemoryLighting()
    e = AnimationEngine(shm)
    e.effect = EffectType.COLOR_WAVE
    h0 = cpu(helpers)
    t0 = time.perf_counter()
    e.start()
    time.sleep(SECONDS)
    e.stop()
    wall = time.perf_counter() - t0
    h1 = cpu(helpers)
    realtime.helper_booster.restore()
    shm.close()
    st = e.stats
    return {
        "frames_per_s": round(st["frames"] / wall, 1),
        "fps_actual": round(st["fps_actual"], 1),
        "late_frames": st["late_frames"],
        "worst_delay_ms": round(st["lag_ms_max"], 1),
        "dropped_writes": st["dropped"],
        "helper_cpu_pct": round((h1 - h0) / wall * 100.0, 1),
        "realtime": dict(realtime.status) if boosted else {},
    }


def main():
    from nyxcore.hardware.handover import OlsHandoverManager
    handover = OlsHandoverManager()
    result = {"took_control": handover.take_control(), "cores": os.cpu_count(), "phases": {}}
    stop = mp.Event()
    burners = []
    try:
        for name, load, boosted in [("idle / plain", False, False), ("load / plain", True, False),
                                    ("load / boosted", True, True), ("idle / boosted", False, True)]:
            if load and not burners:
                burners = [mp.Process(target=_burn, args=(stop,), daemon=True) for _ in range(os.cpu_count() or 4)]
                for p in burners:
                    p.start()
                time.sleep(1.0)
            if not load and burners:
                stop.set()
                for p in burners:
                    p.join(timeout=3)
                burners = []
                stop = mp.Event()
            print(f"{name:16s} ...", end=" ", flush=True)
            out = subprocess.run([sys.executable, os.path.abspath(__file__), "--phase",
                                  "boosted" if boosted else "plain"],
                                 capture_output=True, text=True, cwd=ROOT, timeout=SECONDS + 30)
            try:
                r = json.loads(out.stdout.strip().splitlines()[-1])
            except Exception:
                r = {"error": (out.stderr or out.stdout)[-800:]}
            result["phases"][name] = r
            print(r if "error" in r else
                  f"{r['frames_per_s']} fps, {r['late_frames']} late, worst {r['worst_delay_ms']} ms, "
                  f"helper {r['helper_cpu_pct']}% CPU")
    finally:
        stop.set()
        for p in burners:
            p.join(timeout=3)
        handover.handover_to_ols()
    path = os.path.join(ROOT, "game_load_test_result.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print("Saved", path)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--phase":
        print(json.dumps(run_phase(sys.argv[2] == "boosted")))
    else:
        main()
