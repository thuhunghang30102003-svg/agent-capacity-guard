# -*- coding: utf-8 -*-
"""Agent Capacity Guard — check machine headroom before launching parallel AI agent sessions.

Running many AI coding agents (Claude Code, Codex, etc.) side by side can freeze a machine:
each session eats ~1.2 GB of RAM. Instead of a fixed "max N sessions" rule, this guard
measures real RAM + CPU and only allows new sessions while usage — including the
estimated RAM of the new sessions — stays under a ceiling (default 90 %).

Usage:
    python capacity_guard.py [--open N] [--ceiling PCT --reason "..."] [--gb-per-session GB]

Exit code 0 = OK to open N sessions · 1 = STOP (prints how many can still be opened, maybe 0)
          · 2 = bad arguments.
Designed to be called by an orchestrator script / hook before it spawns a sub-agent.
"""
import argparse
import datetime
import json
import os
import subprocess
import sys

CEILING = 90.0        # max % of RAM / CPU
GB_PER_SESSION = 1.2  # measured: ~14.6 GB for ~12 Claude Code sessions


def ram_gb():
    """Return (total_gb, used_gb). Uses psutil if installed, else the Windows API."""
    try:
        import psutil
        vm = psutil.virtual_memory()
        return vm.total / 1024 ** 3, (vm.total - vm.available) / 1024 ** 3
    except ImportError:
        pass
    import ctypes

    class MEMSTAT(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    m = MEMSTAT()
    m.dwLength = ctypes.sizeof(MEMSTAT)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    total = m.ullTotalPhys / 1024 ** 3
    return total, total - m.ullAvailPhys / 1024 ** 3


def cpu_pct():
    """Average CPU load %. psutil if installed, else PowerShell (Windows)."""
    try:
        import psutil
        return float(psutil.cpu_percent(interval=1.0))
    except ImportError:
        pass
    cmd = ["powershell", "-NoProfile", "-Command",
           "(Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average"]
    try:
        return float(subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout.strip())
    except Exception:
        return 0.0


def log_override(ceiling, n, reason):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "capacity_overrides.log")
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M} · ceiling {ceiling:.0f}% · open {n} · {reason}\n")


def main():
    ap = argparse.ArgumentParser(description="Check RAM/CPU headroom before opening agent sessions.")
    ap.add_argument("--open", type=int, default=1, help="number of sessions you want to open (default 1)")
    ap.add_argument("--ceiling", type=float, default=CEILING, help="max %% RAM/CPU for this check")
    ap.add_argument("--reason", default="", help="REQUIRED when --ceiling is above the default; gets logged")
    ap.add_argument("--gb-per-session", type=float, default=GB_PER_SESSION, help="estimated RAM per session")
    a = ap.parse_args()

    if a.ceiling > CEILING:
        if not a.reason.strip():
            print(f"STOP: --ceiling above {CEILING:.0f} needs --reason \"<who approved and why>\"")
            sys.exit(2)
        log_override(a.ceiling, a.open, a.reason.strip())

    total, used = ram_gb()
    ram = 100 * used / total
    cpu = cpu_pct()
    can_open = max(0, int((a.ceiling / 100 * total - used) / a.gb_per_session)) if cpu < a.ceiling else 0
    ok = can_open >= a.open

    print(json.dumps({"ram_used_gb": round(used, 1), "ram_total_gb": round(total, 1), "ram_pct": round(ram),
                      "cpu_pct": round(cpu), "ceiling_pct": a.ceiling, "can_open": can_open,
                      "requested": a.open, "verdict": "OK" if ok else "STOP"}))
    print(("OK" if ok else "STOP") +
          f" · RAM {ram:.0f}% ({used:.1f}/{total:.1f} GB) · CPU {cpu:.0f}% · "
          f"can still open {can_open} session(s) (ceiling {a.ceiling:.0f}%)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
