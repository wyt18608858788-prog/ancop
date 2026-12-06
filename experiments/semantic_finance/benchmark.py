"""Same-host timing for the synthetic reconciled monthly surplus."""

import json
import platform
import subprocess
import sys
from statistics import median
from time import perf_counter_ns
from unittest.mock import patch

from ancl import demo, runtime
from ancl.core import run, solve_goal

from .controls import monthly_ancop, monthly_python
from .data import DEFAULT, DIMENSIONS, fixture
from .host import finance_resolver

COLD_SAMPLES = 15
WARM_SAMPLES = 300
SCOPE = dict(zip(DIMENSIONS, DEFAULT))


def measured_phases(feeds):
    elapsed = {"catalog_load": 0, "catalog_load_count": 0, "runtime_check": 0}

    def measure(key, fn, *args, **kwargs):
        start = perf_counter_ns()
        result = fn(*args, **kwargs)
        elapsed[key] = elapsed.get(key, 0) + perf_counter_ns() - start
        return result

    def load_catalog(name):
        elapsed["catalog_load_count"] += 1
        return measure("catalog_load", original_catalog, name)

    original_catalog = demo.catalog
    original_check = runtime.check_plan
    with patch.object(demo, "catalog", load_catalog), patch.object(
        runtime, "check_plan", lambda *args, **kwargs: measure("runtime_check", original_check, *args, **kwargs)
    ):
        start = perf_counter_ns()
        resolver = measure("host_total", finance_resolver, feeds)
        program = measure("goal", resolver.goal, "CheckedSurplus", scope=SCOPE)
        planning = measure("plan_and_compile_check", solve_goal, program, resolver.host, resolver.grants)
        result = measure("runtime_total", run, planning.plan, resolver.host, resolver.grants)
        elapsed["first_phased_total"] = perf_counter_ns() - start
    assert planning.status == "SAT" and str(result.result.payload) == "300.00"
    assert result.whole_verification == "VERIFIED"
    elapsed["runtime_after_check"] = elapsed.pop("runtime_total") - elapsed["runtime_check"]
    return elapsed


def medians(samples):
    return {key: median(row[key] for row in samples) for key in samples[0]}


def warm_calls(feeds):
    samples = {"python": [], "ancop": []}
    arms = (("python", monthly_python), ("ancop", monthly_ancop))
    for index in range(5 + WARM_SAMPLES):
        for name, call in arms if index % 2 == 0 else reversed(arms):
            start = perf_counter_ns()
            result = call(SCOPE, feeds)
            elapsed = perf_counter_ns() - start
            assert str(result[0]) == "300.00" and result[1] == "VERIFIED"
            if index >= 5:
                samples[name].append(elapsed)
    return {name: median(times) for name, times in samples.items()}


def main():
    feeds = fixture()
    if sys.argv[1:] == ["--cold-sample"]:
        print(json.dumps(measured_phases(feeds)))
        return
    child = [sys.executable, "-B", "-m", __spec__.name, "--cold-sample"]
    cold = [json.loads(subprocess.check_output(child)) for _ in range(COLD_SAMPLES)]
    warm = warm_calls(feeds)
    phases = medians([measured_phases(feeds) for _ in range(WARM_SAMPLES)])
    print(json.dumps({"python": platform.python_version(), "platform": platform.platform(),
                      "cold_samples": COLD_SAMPLES, "warm_samples": WARM_SAMPLES,
                      "cold_phases": medians(cold), "warm_phases": phases, "warm_end_to_end": warm}, indent=2))


if __name__ == "__main__":
    main()
