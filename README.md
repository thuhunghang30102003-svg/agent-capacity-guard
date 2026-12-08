# Agent Capacity Guard

Run many AI coding agents in parallel **without freezing your machine**.

When I orchestrate a "mother" agent session that spawns many child sessions (research, video, ads, store
work running side by side), a fixed rule like *"max 5 sessions"* was either too strict or too loose.
Once RAM hit 99 % the machine locked up. This tiny script replaces the fixed number with a real
measurement: a new session may start only if RAM **and** CPU stay below a ceiling (default 90 %)
*after* adding the estimated RAM of the new sessions (~1.2 GB each, measured on Claude Code).

## Usage

```bash
python capacity_guard.py --open 3
```

```
{"ram_used_gb": 9.8, "ram_total_gb": 31.9, "ram_pct": 31, "cpu_pct": 22, "ceiling_pct": 90.0, "can_open": 15, "requested": 3, "verdict": "OK"}
OK · RAM 31% (9.8/31.9 GB) · CPU 22% · can still open 15 session(s) (ceiling 90%)
```

| Exit code | Meaning |
|---|---|
| `0` | OK — open the requested sessions |
| `1` | STOP — queue the work, re-check after a session finishes |
| `2` | Bad arguments (e.g. raised ceiling without a reason) |

Options:

- `--open N` — how many sessions you plan to open (default 1)
- `--gb-per-session GB` — RAM estimate per session (default 1.2)
- `--ceiling PCT --reason "..."` — temporarily raise the ceiling; the reason is appended to
  `capacity_overrides.log` so every override is auditable

## Wiring it into an agent workflow

Call it from your orchestrator or a pre-tool hook before spawning a sub-agent, and branch on the exit
code:

```bash
python capacity_guard.py --open 2 && start-two-agents || echo "queued: machine busy"
```

## Requirements

Python 3.8+. Works out of the box on Windows (Win32 API + PowerShell). On macOS/Linux install
`psutil` (`pip install psutil`) and it is used automatically.

## License

MIT
