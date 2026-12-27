"""Memory (PSS), CPU and time of one engine on one page. Runs alone in its own process space."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from tests.browser_testing import _over_http

engine, page, tabs, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), Path(sys.argv[4])
HERE = Path(__file__).parent

page = _over_http(page)
TICK = os.sysconf("SC_CLK_TCK")
me = os.getpid()


def procs():
    """Every process here except this script and the sandbox init (pid 1)."""
    for d in Path("/proc").iterdir():
        if d.name.isdigit() and int(d.name) not in (1, me):
            yield d


def measure():
    pss = cpu = n = 0
    names = {}
    for d in procs():
        try:
            line = next(
                x for x in (d / "smaps_rollup").read_text().splitlines() if x.startswith("Pss:")
            )
            stat = (d / "stat").read_text().rsplit(")", 1)[1].split()
            name = (d / "comm").read_text().strip()
        except (OSError, StopIteration):
            continue
        kb = int(line.split()[1])
        pss += kb
        cpu += int(stat[11]) + int(stat[12])
        n += 1
        names[name] = round(names.get(name, 0) + kb / 1024)
    return {
        "mb": round(pss / 1024),
        "cpu_s": round(cpu / TICK, 2),
        "processes": n,
        "by_name": names,
    }


env = {**os.environ, "ENGINE": engine, "PAGE": page, "TABS": str(tabs), "OUT": str(out)}
t = time.monotonic()
p = subprocess.Popen(
    ["node", str(HERE / "measure.cjs")],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    text=True,
    env=env,
)
answer = p.stdout.readline()
wall = round(time.monotonic() - t, 2)
time.sleep(1.5)
print(
    json.dumps(
        {"engine": engine, "tabs": tabs, "page": answer.strip(), "ready_s": wall, **measure()}
    )
)
p.stdin.close()
p.kill()
