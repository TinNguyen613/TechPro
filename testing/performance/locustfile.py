"""Simulated visitors. Started by runner.py, which prepares the plan and the server."""

import json
import os
import random
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from locust import FastHttpUser, between, events

from testing.config import LOCAL_HOSTS

PLAN = json.loads(Path(os.environ["PCZONE_QA_PLAN"]).read_text(encoding="utf-8"))


@events.init.add_listener
def only_this_machine(environment, **kwargs):
    if urlsplit(environment.host or "").hostname not in LOCAL_HOSTS:
        raise SystemExit("Chỉ được thử tải trên máy này.")


def _open(function):
    def visit(self):
        case = random.choice(function["cases"])
        url = f"{case['path']}?{urlencode(case['params'])}"
        with self.client.get(url, name=function["name"], catch_response=True) as response:
            text = response.text or ""
            missing = [part for part in case["expect"] if part not in text]
            if response.status_code != 200:
                response.failure(f"HTTP {response.status_code}")
            elif missing:
                # Fast but wrong is still a failure.
                response.failure("Trang trả về sai nội dung")

    return visit


class Visitor(FastHttpUser):
    # Reading time between two pages.
    wait_time = between(0.5, 1.5)
    connect_timeout = network_timeout = 60
    tasks = {_open(function): function["weight"] for function in PLAN}
