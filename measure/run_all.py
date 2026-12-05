#!/usr/bin/env python3
"""Run every measurement and write the results into the README.

    python3 measure/run_all.py

Needs Docker and Python 3.10+ (standard library only). It performs
  1. three full runs on an empty database (this DELETES the project's database volume),
  2. the scaling benchmark inside a container,
while `docker stats` records the peak memory of every container.
"""

import csv
import os
import platform
import re
import subprocess
import threading
import time
from pathlib import Path

from stats import average, memory_to_mib, render, replace_section

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
PROJECT = "youtube-trending"
REPEATS = 3
TIMEOUT_SECONDS = 900
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def compose(*args: str, quiet: bool = True) -> str:
    command = ["docker", "compose", "-p", PROJECT, *args]
    result = subprocess.run(command, cwd=ROOT, capture_output=quiet, text=True)
    if result.returncode != 0:
        raise SystemExit(f"{' '.join(command)} failed:\n{result.stderr or ''}")
    return (result.stdout or "").strip()


def docker(*args: str) -> str:
    return subprocess.run(["docker", *args], capture_output=True, text=True).stdout.strip()


class MemorySampler:
    """Streams `docker stats` in the background and keeps the maximum per service."""

    NAME = re.compile(rf"^{PROJECT}-(postgres|loader|processor|benchmark)\b")

    def __enter__(self):
        self.peaks: dict[str, float] = {}
        self.process = subprocess.Popen(
            ["docker", "stats", "--format", "{{.Name}}|{{.MemUsage}}"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
        )
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()
        return self

    def _read(self):
        for line in self.process.stdout:
            name, _, memory = ANSI.sub("", line).strip().partition("|")
            match, mib = self.NAME.match(name), memory_to_mib(memory)
            if match and mib is not None:
                service = match.group(1)
                self.peaks[service] = max(self.peaks.get(service, 0.0), mib)

    def __exit__(self, *_):
        self.process.terminate()
        self.process.wait()
        self.thread.join(timeout=5)


def wait_for(service: str, start: float) -> float:
    """Seconds from `start` until the service's container exited successfully."""
    while time.perf_counter() - start < TIMEOUT_SECONDS:
        container = compose("ps", "-a", "-q", service)
        if container:
            status, code = docker(
                "inspect", "-f", "{{.State.Status}} {{.State.ExitCode}}", container
            ).split()
            if status == "exited":
                if code != "0":
                    raise SystemExit(f"{service} failed. See: docker compose logs {service}")
                return time.perf_counter() - start
        time.sleep(0.3)
    raise SystemExit(f"Timeout while waiting for {service}")


def read_metrics(name: str) -> dict[str, float]:
    with (RESULTS / f"{name}_metrics.csv").open(encoding="utf-8") as handle:
        return {row["metric"]: float(row["value"]) for row in csv.DictReader(handle)}


def full_run() -> tuple[dict, dict]:
    """One run on an empty database: (step timings, peak memory per container)."""
    compose("down", "-v")
    with MemorySampler() as sampler:
        start = time.perf_counter()
        compose("up", "-d")
        total = wait_for("processor", start)

    load, process = read_metrics("load"), read_metrics("process")
    timings = {
        "total (database start-up included)": total,
        "loader: download and verify": load["download_and_verify"],
        "loader: COPY": load["copy_to_staging"],
        "loader: transform": load["transform"],
        "loader: keys and indexes": load["constraints_indexes"],
        "processor: six queries": sum(v for k, v in process.items() if k != "peak_rss_mib"),
    }
    peaks = dict(sampler.peaks)
    peaks["loader (RSS)"] = load["peak_rss_mib"]
    peaks["processor (RSS)"] = process["peak_rss_mib"]
    return timings, peaks


def environment() -> dict[str, str]:
    cpu, ram = platform.processor() or platform.machine(), "unknown"
    if platform.system() == "Darwin":
        cpu = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                             capture_output=True, text=True).stdout.strip()
        bytes_ = subprocess.run(["sysctl", "-n", "hw.memsize"],
                                capture_output=True, text=True).stdout.strip()
        ram = f"{int(bytes_) / 2**30:.0f} GiB"
    elif platform.system() == "Linux":
        info = Path("/proc/cpuinfo").read_text()
        model = re.search(r"model name\s*:\s*(.+)", info)
        cpu = model.group(1) if model else cpu
        total = re.search(r"MemTotal:\s*(\d+)", Path("/proc/meminfo").read_text())
        ram = f"{int(total.group(1)) / 2**20:.0f} GiB"
    docker_memory = docker("info", "--format", "{{.MemTotal}}")
    return {
        "CPU": cpu,
        "CPU cores": str(os.cpu_count()),
        "RAM": ram,
        "memory available to Docker": f"{int(docker_memory) / 2**30:.1f} GiB",
        "OS": f"{platform.system()} {platform.release()}",
        "Docker": docker("version", "--format", "{{.Server.Version}}"),
    }


def write_csv(name: str, rows: list[dict]) -> None:
    with (RESULTS / name).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    print("Building images (not timed)...")
    compose("--profile", "bench", "build", quiet=False)
    if not docker("image", "inspect", "-f", "{{.Id}}", "postgres:16"):
        compose("pull", "postgres", quiet=False)

    runs, peaks = [], {}
    for number in range(1, REPEATS + 1):
        print(f"Full run {number}/{REPEATS}...")
        timings, run_peaks = full_run()
        runs.append({key: round(value, 3) for key, value in timings.items()})
        for container, mib in run_peaks.items():
            peaks[container] = max(peaks.get(container, 0.0), mib)

    print("Scaling benchmark...")
    with MemorySampler() as sampler:
        compose("--profile", "bench", "run", "--rm", "benchmark", quiet=False)
    peaks["postgres (during benchmark)"] = sampler.peaks.get("postgres", 0.0)

    memory = [
        {
            "container": name,
            "peak_mib": round(mib, 1),
            "method": "process peak RSS" if "RSS" in name else "docker stats, 1 sample/s",
        }
        for name, mib in sorted(peaks.items())
        # A short-lived container can finish between two docker stats samples;
        # for loader and processor the self-reported peak RSS is the reliable value.
        if mib > 0
    ]
    machine = environment()
    write_csv("full_run.csv", runs)
    write_csv("peak_memory.csv", memory)
    write_csv("environment.csv", [machine])

    with (RESULTS / "benchmark_runs.csv").open(encoding="utf-8") as handle:
        bench = average(list(csv.DictReader(handle)))

    readme = ROOT / "README.md"
    section = render(bench, runs, memory, machine)
    readme.write_text(replace_section(readme.read_text("utf-8"), section), "utf-8")
    print("Done: results/*.csv and the Measurements section of README.md are updated.")


if __name__ == "__main__":
    main()
