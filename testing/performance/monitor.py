"""CPU and memory of the web server and of PostgreSQL while a test runs."""

import json
import re
import subprocess
import threading
import time

import psutil


class Monitor:
    """100% CPU means one full core, for both processes."""

    def __init__(self, pid):
        root = psutil.Process(pid)
        # On Windows a virtual environment's python.exe starts the real one as a child.
        self.processes = [root, *root.children(recursive=True)]
        self.samples = {"web_cpu": [], "web_mb": [], "db_cpu": [], "db_mb": [], "machine_cpu": []}
        self.stopping = threading.Event()

    def __enter__(self):
        self.docker = _docker_stats()
        self.threads = [threading.Thread(target=self._watch_web, daemon=True)]
        if self.docker:
            self.threads.append(threading.Thread(target=self._watch_database, daemon=True))
        for thread in self.threads:
            thread.start()
        return self

    def __exit__(self, *error):
        self.stopping.set()
        if self.docker:
            self.docker.terminate()
        for thread in self.threads:
            thread.join(5)

    def _watch_web(self):
        for process in self.processes:
            process.cpu_percent()
        psutil.cpu_percent()
        while not self.stopping.wait(1):
            self.samples["web_cpu"].append(sum(p.cpu_percent() for p in self.processes))
            self.samples["web_mb"].append(
                sum(p.memory_info().rss for p in self.processes) / 2**20
            )
            self.samples["machine_cpu"].append(psutil.cpu_percent())

    def _watch_database(self):
        for line in self.docker.stdout:
            found = re.search(r"\{.*\}", line)
            if not found or self.stopping.is_set():
                continue
            stats = json.loads(found[0])
            cpu = stats["CPUPerc"].rstrip("%")
            memory = re.match(r"([\d.]+)(KiB|MiB|GiB)", stats["MemUsage"])
            if memory:
                scale = {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024}[memory[2]]
                self.samples["db_cpu"].append(float(cpu))
                self.samples["db_mb"].append(float(memory[1]) * scale)

    def summary(self):
        """Average CPU and highest memory; None where nothing could be measured."""
        average = lambda values: round(sum(values) / len(values), 1) if values else None  # noqa: E731
        return {
            "web_cpu": average(self.samples["web_cpu"]),
            "web_mb": round(max(self.samples["web_mb"], default=0), 1) or None,
            "db_cpu": average(self.samples["db_cpu"]),
            "db_mb": round(max(self.samples["db_mb"], default=0), 1) or None,
            "machine_cpu": average(self.samples["machine_cpu"]),
        }


def _docker_stats():
    """Stream of the database container's usage, or None when Docker does not run it."""
    try:
        name = subprocess.run(
            ["docker", "compose", "ps", "-q", "postgres"], capture_output=True, text=True, timeout=20
        ).stdout.strip()
        if not name:
            return None
        process = subprocess.Popen(
            ["docker", "stats", "--format", "{{json .}}", name],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace",
        )  # fmt: skip
        time.sleep(1)
        return process
    except (OSError, subprocess.TimeoutExpired):
        return None
