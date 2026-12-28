---
name: stats
description: Show live macOS CPU, RAM, SSD gauges and active Orca tasks for /stats or requests to check Mac resource usage.
---

# Mac Stats

1. Run `python3 <this skill directory>/stats.py`, resolving the directory from this SKILL.md location. Use `--text` for a text-only request. Requires macOS and Python 3.9+; no third-party Python packages.
2. If stdout contains `VISUAL_FILE=<filename>`, put the following directive on its own line, outside a code block:
   `::orca-visual{file="<filename>" title="Mac 리소스 상태"}`
3. Give a brief Korean readout with the verdict (여유 / 주의 / 빠듯), current CPU, RAM and SSD percentages, used/total memory and disk, swap and available disk space. Include running task count and titles if the Orca query succeeded. Distinguish an unavailable query from zero tasks. When a bottleneck appears, suggest one concrete next step without stopping processes or changing the system.

The script creates a snapshot dashboard only when ORCA_CHAT_SCRATCH_DIR is available; otherwise use its text summary. Docker, fwt and Orca are optional, discovered on PATH (ORCA_CLI_COMMAND may specify the Orca executable). Optional tools may be unavailable or return no data; their absence does not prevent resource reporting. Task counts have no assumed concurrency cap.

Output contains local task titles, container names and process names. Keep runtime output and generated HTML local; use synthetic data for public examples, commits or PRs. Report measurement failures instead of inventing values. Completion means the current snapshot and task query availability are shown, with an inline dashboard when generated.
