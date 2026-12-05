"""
Measures the full end-to-end run of the pipeline and the PEAK memory of every container.

Run it from anywhere:   python3 src/measure_full_run.py

For each of REPEATS clean-start runs it does:
    docker compose down -v      (delete containers and the database volume)
    docker compose up -d        (start everything)
and waits until the processor container has finished. While this happens, `docker stats`
is streamed (about one reading per second) and the highest memory value of each container is kept.

Outputs (in results/)
---------------------
  full_run.csv      time until the loader finished and until the processor finished, per run
  peak_memory.csv   peak memory (MiB) of postgres, loader and processor

Afterwards PostgreSQL is left running with the data loaded, so you can start
src/benchmark.py right away.
"""

import re
import subprocess
import threading
import time
from pathlib import Path

import pandas as pd


REPEATS = 3
TIMEOUT_SECONDS = 900
POLL_SECONDS = 0.5

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)

POSTGRES = "youtube_postgres"
LOADER = "youtube_loader"
PROCESSOR = "youtube_processor"
WATCHED = {POSTGRES, LOADER, PROCESSOR}

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
MEM_RE = re.compile(r"([\d.]+)\s*([A-Za-z]+)")
UNIT_TO_MIB = {
    "B": 1 / 2**20,
    "KB": 1e3 / 2**20,
    "KIB": 1 / 1024,
    "MB": 1e6 / 2**20,
    "MIB": 1.0,
    "GB": 1e9 / 2**20,
    "GIB": 1024.0,
}


def mem_to_mib(value):
    """'135.4MiB / 7.653GiB' -> 135.4 (only the usage part is read)."""
    match = MEM_RE.search(value.split("/")[0])
    if not match:
        return None
    factor = UNIT_TO_MIB.get(match.group(2).upper())
    if factor is None:
        return None
    return float(match.group(1)) * factor


class MemorySampler:
    """Streams `docker stats` in the background and keeps the maximum memory per container."""

    def __init__(self):
        self.peaks = {}
        self.process = None
        self.thread = None

    def start(self):
        self.peaks = {}
        self.process = subprocess.Popen(
            ["docker", "stats", "--format", "{{.Name}}|{{.MemUsage}}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        for raw in self.process.stdout:
            line = ANSI_RE.sub("", raw).strip()
            if "|" not in line:
                continue
            name, memory = line.split("|", 1)
            name = name.strip()
            value = mem_to_mib(memory)
            if name in WATCHED and value is not None:
                self.peaks[name] = max(self.peaks.get(name, 0.0), value)

    def stop(self):
        self.process.terminate()
        self.process.wait()
        self.thread.join(timeout=5)
        return dict(self.peaks)


def compose(*args, **kwargs):
    return subprocess.run(
        ["docker", "compose", *args],
        cwd=ROOT,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **kwargs,
    )


def container_state(name):
    """Returns (status, exit_code), or (None, None) if the container does not exist yet."""
    result = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.Status}} {{.State.ExitCode}}", name],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return None, None
    status, code = result.stdout.split()
    return status, int(code)


def one_run(index):
    compose("down", "-v")

    sampler = MemorySampler()
    sampler.start()

    start = time.perf_counter()
    up = subprocess.Popen(
        ["docker", "compose", "up", "-d"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    loader_done = None
    processor_done = None

    try:
        while processor_done is None:
            elapsed = time.perf_counter() - start
            if elapsed > TIMEOUT_SECONDS:
                raise SystemExit("Timeout: the pipeline did not finish.")

            if loader_done is None:
                status, code = container_state(LOADER)
                if status == "exited":
                    if code != 0:
                        raise SystemExit(f"Loader failed with exit code {code}. See: docker compose logs loader")
                    loader_done = elapsed

            status, code = container_state(PROCESSOR)
            if status == "exited":
                if code != 0:
                    raise SystemExit(f"Processor failed with exit code {code}. See: docker compose logs processor")
                processor_done = elapsed
                if loader_done is None:
                    loader_done = elapsed
            else:
                time.sleep(POLL_SECONDS)
    finally:
        peaks = sampler.stop()

    up.wait()

    print(
        f"  run {index}/{REPEATS}: loader done at {loader_done:.1f} s | "
        f"processor done at {processor_done:.1f} s | "
        + ", ".join(f"{name.replace('youtube_', '')} peak {value:.0f} MiB" for name, value in sorted(peaks.items()))
    )

    return {
        "run": index,
        "loader_done_seconds": round(loader_done, 2),
        "processor_done_seconds": round(processor_done, 2),
        "processing_seconds": round(processor_done - loader_done, 2),
    }, peaks


def main():
    print("=" * 60)
    print("CIDS - full pipeline run and peak memory")
    print("=" * 60)

    print("Building images once (not timed)...")
    compose("build")

    runs = []
    peak_rows = []

    for index in range(1, REPEATS + 1):
        run, peaks = one_run(index)
        runs.append(run)
        for name in sorted(WATCHED):
            peak_rows.append({"container": name, "run": index, "peak_mib": peaks.get(name)})

    runs_df = pd.DataFrame(runs)
    average = runs_df.drop(columns="run").mean().round(2)
    average_row = {"run": "average", **average.to_dict()}
    runs_df = pd.concat([runs_df, pd.DataFrame([average_row])], ignore_index=True)
    runs_df.to_csv(RESULTS_DIR / "full_run.csv", index=False)

    peaks_df = pd.DataFrame(peak_rows)
    memory = (
        peaks_df.groupby("container")["peak_mib"]
        .agg(peak_mib_max="max", peak_mib_average="mean")
        .round(1)
        .reset_index()
    )
    memory.to_csv(RESULTS_DIR / "peak_memory.csv", index=False)

    print("\nFull run (seconds from 'docker compose up'):")
    print(runs_df.to_string(index=False))
    print("\nPeak memory (MiB):")
    print(memory.to_string(index=False))
    print("\nNote: 'loader_done_seconds' includes PostgreSQL start-up and the healthcheck.")


if __name__ == "__main__":
    main()