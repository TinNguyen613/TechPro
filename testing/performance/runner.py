"""Load test: every number of products times every number of visitors."""

import csv
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from testing import config

NAME = f"{config.DB_PREFIX}_load"
URL = f"http://127.0.0.1:{config.LOAD_PORT}"
TOTAL = "Aggregated"


def run_load(args):
    os.environ["PCZONE_QA_DB"] = NAME
    os.environ["PYTHONUTF8"] = "1"
    from testing.reports import writer
    from testing.safety import real_database_state

    sizes, users = sorted(set(args.size)), sorted(set(args.users))
    before = real_database_state()
    run = writer.new_run("load", max(sizes), args.seed)
    started = time.time()
    run |= {"sizes": sizes, "users": users, "level_seconds": args.seconds,
            "datasets": [], "queries": {}, "levels": []}  # fmt: skip
    _create_database()
    try:
        for size in sizes:
            _run_size(run, size, users, args)
    finally:
        _drop_database()
    after = real_database_state()
    run["seconds"] = round(time.time() - started, 1)
    run["safety"] = {
        "database": _real_name(),
        "before": before,
        "after": after,
        "unchanged": before == after if before and after else None,
    }
    _judge(run, writer)
    path = writer.save(run, _sections(run, writer), _csv(run))
    print(f"{run['verdict']}\n{path}")
    return int(run["verdict"] != writer.PASS)


def _real_name():
    from django.conf import settings

    return settings.REAL_DATABASE


def _create_database():
    import django
    from django.core.management import call_command

    from testing.safety import connect

    django.setup()
    _drop_database()
    with connect("postgres", autocommit=True) as connection:
        connection.execute(f"CREATE DATABASE {NAME}")
    call_command("migrate", verbosity=0)


def _drop_database():
    """NAME is a constant of this module, so this can only remove our own database."""
    from django.db import connection as django_connection

    from testing.safety import connect

    django_connection.close()
    with connect("postgres", autocommit=True) as connection:
        connection.execute(f"DROP DATABASE IF EXISTS {NAME} WITH (FORCE)")


def _run_size(run, size, users, args):
    from testing.data_testing.reference import Reference
    from testing.factories.dataset import build_dataset
    from testing.factories.loader import load

    from .queries import analyse
    from .scenarios import build_plan

    dataset = build_dataset(size, args.seed)
    load(dataset)
    run["datasets"].append(dataset.summary())
    plan = build_plan(Reference(dataset))
    run["queries"][str(size)] = analyse(plan)
    with tempfile.TemporaryDirectory() as folder:
        plan_file = Path(folder) / "plan.json"
        plan_file.write_text(json.dumps(plan), encoding="utf-8")
        server = subprocess.Popen([sys.executable, "-m", "testing.performance.serve"])
        try:
            _wait_until_ready(server)
            for count in users:
                level = _run_level(server, size, count, args.seconds, plan_file)
                run["levels"].append(level)
                print(
                    f"{size:>6} sản phẩm, {count:>3} người dùng: P95 {level['p95']} ms, "
                    f"P99 {level['p99']} ms, {level['rps']} yêu cầu/giây, "
                    f"lỗi {level['failure_percent']}% ({level['requests']} yêu cầu)",
                    flush=True,
                )
        finally:
            _stop(server)


def _wait_until_ready(server):
    for _ in range(60):
        if server.poll() is not None:
            sys.exit(f"Máy chủ thử tải không khởi động được. Cổng {config.LOAD_PORT} có đang bận?")
        try:
            # Several requests, so no level pays for loading templates.
            for _ in range(5):
                urlopen(f"{URL}/san-pham/", timeout=60).read()
            return
        except OSError:
            time.sleep(0.5)
    sys.exit("Máy chủ thử tải không trả lời.")


def _stop(server):
    import psutil

    for process in [*psutil.Process(server.pid).children(recursive=True), server]:
        process.kill()
    server.wait()


def _run_level(server, size, users, seconds, plan_file):
    from .monitor import Monitor

    prefix = plan_file.parent / f"u{users}"
    command = [
        sys.executable, "-m", "locust", "-f", str(Path(__file__).with_name("locustfile.py")),
        "--headless", "--host", URL, "-u", str(users), "-r", str(users), "-t", f"{seconds}s",
        # Let pages already requested finish; dropping them would hide the slowest ones.
        "--stop-timeout", "60", "--csv", str(prefix), "--only-summary", "--loglevel", "ERROR",
    ]  # fmt: skip
    root = str(Path(__file__).resolve().parents[2])
    env = {**os.environ, "PCZONE_QA_PLAN": str(plan_file), "PYTHONPATH": root}
    with Monitor(server.pid) as monitor:
        done = subprocess.run(command, env=env, capture_output=True, encoding="utf-8")
    stats_file = Path(f"{prefix}_stats.csv")
    if not stats_file.exists():
        sys.exit(f"Locust không chạy được:\n{done.stdout}\n{done.stderr}")
    with stats_file.open(encoding="utf-8", newline="") as file:
        rows = {row["Name"]: _numbers(row) for row in csv.DictReader(file)}
    with Path(f"{prefix}_failures.csv").open(encoding="utf-8", newline="") as file:
        errors = [f"{r['Name']}: {r['Error']} ({r['Occurrences']})" for r in csv.DictReader(file)]
    total = rows.pop(TOTAL)
    return {"size": size, "users": users, **total, **monitor.summary(), "functions": rows,
            "errors": errors[:10]}  # fmt: skip


def _numbers(row):
    count, failures = int(row["Request Count"]), int(row["Failure Count"])
    # Locust writes N/A when there was no request.
    value = lambda name: round(float(row[name]), 1) if count else None  # noqa: E731
    return {
        "requests": count,
        "failures": failures,
        "failure_percent": round(failures * 100 / count, 2) if count else 100.0,
        "average": value("Average Response Time"),
        "p50": value("50%"),
        "p95": value("95%"),
        "p99": value("99%"),
        "slowest": value("Max Response Time"),
        "rps": value("Requests/s") or 0.0,
    }


def _judge(run, writer):
    previous = {}
    for old in writer.read_history():
        if old["kind"] == "load":
            for x in old["levels"]:
                previous[x["size"], x["users"]] = x["p95"]
    for level in run["levels"]:
        level["previous_p95"] = previous.get((level["size"], level["users"]))
        level["ok"] = (
            level["requests"] > 0
            and level["p95"] <= config.MAX_P95_MS
            and level["failure_percent"] <= config.MAX_FAILURE_PERCENT
        )
    if run["safety"]["unchanged"] is None or any(not x["requests"] for x in run["levels"]):
        run["verdict"] = writer.INCOMPLETE
    elif all(x["ok"] for x in run["levels"]) and run["safety"]["unchanged"]:
        run["verdict"] = writer.PASS
    else:
        run["verdict"] = writer.FAIL


def _products(size):
    return f"{size:,} sản phẩm".replace(",", ".")


def _bottleneck(level):
    """What the CPU numbers say about a level that is too slow."""
    if (level["web_cpu"] or 0) >= 85:
        return ("Tiến trình Python đã dùng hết một nhân. Chạy nhiều tiến trình web; giữ kết nối "
                "database bằng CONN_MAX_AGE (không dùng với runserver).")  # fmt: skip
    if (level["db_cpu"] or 0) >= 200:
        return "Database dùng nhiều nhân nhất: tối ưu truy vấn chậm, rồi mới xét cache."
    return "CPU chưa đầy: xem số luồng của máy chủ và thời gian chờ database."


def _advice(run):
    """Problems shown by the measurements, each with the numbers that show it."""
    found = []
    for size, functions in run["queries"].items():
        for f in functions:
            where = f"{f['name']}, {_products(int(size))}"
            if f["repeated"]:
                found.append([where, f"{f['repeated']} truy vấn lặp lại cùng dạng",
                              "Gộp bằng select_related, prefetch_related hoặc truyền kết quả đã có."])  # fmt: skip
            if f["slow"]:
                s = f["slowest"]
                found.append([where, f"Truy vấn {s['ms']} ms, đọc {s['rows_read']} dòng: "
                              + ", ".join(s["scans"]),
                              "Xem lại truy vấn trước, rồi mới xét thêm index hoặc cache."])  # fmt: skip
    sizes = list(run["queries"])
    for functions in zip(*run["queries"].values()):
        counts = [f["queries"] for f in functions]
        if len(set(counts)) > 1:
            found.append([functions[0]["name"], f"Số truy vấn đổi theo dữ liệu: {dict(zip(sizes, counts))}",
                          "Kiểm tra N+1 query."])  # fmt: skip
    for level in run["levels"]:
        if not level["ok"]:
            slowest = max(level["functions"].items(), key=lambda item: item[1]["p95"] or 0)
            found.append([
                f"{_products(level['size'])}, {level['users']} người dùng",
                f"P95 {level['p95']:.0f} ms, lỗi {level['failure_percent']}%; chậm nhất là {slowest[0]}; "
                f"CPU web {level['web_cpu']}%, CPU database {level['db_cpu']}%",
                _bottleneck(level),
            ])  # fmt: skip
    return found


def _sections(run, writer):
    by_level = {(x["size"], x["users"]): x for x in run["levels"]}
    matrix = [
        [size, *(by_level[size, u]["p95"] for u in run["users"])]
        for size in run["sizes"]
    ]
    good = [
        [s, max((u for u in run["users"] if by_level[s, u]["ok"]), default=0)] for s in run["sizes"]
    ]
    limits = (
        f"P95 không quá {config.MAX_P95_MS} ms và lỗi không quá {config.MAX_FAILURE_PERCENT:g}%"
    )
    levels = [
        [x["size"], x["users"], x["requests"], x["average"], x["p50"], x["p95"],
         "chưa có" if x["previous_p95"] is None else x["previous_p95"],
         x["p99"], x["requests"] < config.MIN_REQUESTS_FOR_P99,
         x["rps"], x["failure_percent"], x["web_cpu"], x["web_mb"], x["db_cpu"], x["db_mb"],
         writer.tag("Đạt" if x["ok"] else "Vượt ngưỡng")]
        for x in run["levels"]
    ]  # fmt: skip
    functions = [
        [x["size"], x["users"], name, f["requests"], f["average"], f["p50"], f["p95"], f["p99"],
         f["failure_percent"]]
        for x in run["levels"] for name, f in x["functions"].items()
    ]  # fmt: skip
    queries = [
        [int(size), f["name"], f["queries"], f["repeated"], f["database_ms"], f["slowest"]["ms"],
         f["slowest"]["rows_read"], ", ".join(f["slowest"]["scans"])]
        for size, items in run["queries"].items() for f in items
    ]  # fmt: skip
    advice = _advice(run)
    errors = [[x["size"], x["users"], e] for x in run["levels"] for e in x["errors"]]
    note = lambda text: f'<p class="muted">{writer.esc(text)}</p>'  # noqa: E731
    return [
        writer.header(run, "Kiểm thử tải"),
        note(f"Ngưỡng đặt trong testing/config.py: {limits}. Đây là mức chọn cho bản demo, không "
             "phải cam kết chịu tải. Web, database và bộ tạo tải chạy chung một máy."),
        "<h2>P95 (ms) theo số sản phẩm và số người dùng</h2>",
        writer.table(["Sản phẩm", *(f"{u} người" for u in run["users"])], matrix),
        "<h2>Số người dùng cao nhất đã thử mà vẫn trong ngưỡng</h2>",
        writer.table(["Sản phẩm", "Người dùng (0 là không mức nào)"], good),
        "<h2>Vấn đề và đề xuất</h2>",
        writer.table(["Ở đâu", "Số liệu", "Đề xuất"], advice)
        if advice else '<p class="box">Không mức nào vượt ngưỡng, không có truy vấn chậm hay lặp.</p>',
        "<h2>Từng mức tải</h2>",
        note(f"Mỗi mức {run['level_seconds']} giây. CPU: 100% là một nhân. RAM là mức cao nhất."),
        writer.table(["Sản phẩm", "Người dùng", "Yêu cầu", "Trung bình", "P50", "P95",
                      "P95 lần trước", "P99", "Ít mẫu", "Yêu cầu/giây", "Lỗi (%)", "CPU web (%)",
                      "RAM web (MB)", "CPU database (%)", "RAM database (MB)", "Kết quả"], levels),
        "<h2>Truy vấn database của mỗi trang</h2>",
        writer.table(["Sản phẩm", "Chức năng", "Số truy vấn", "Lặp lại", "Tổng (ms)",
                      "Chậm nhất (ms)", "Dòng đã đọc", "Cách đọc"], queries),
        "<h2>Từng chức năng</h2>",
        writer.table(["Sản phẩm", "Người dùng", "Chức năng", "Yêu cầu", "Trung bình", "P50", "P95",
                      "P99", "Lỗi (%)"], functions),
        note("API danh sách và API chi tiết sản phẩm: không đo, vì website không có API này."),
        *(["<h2>Lỗi khi tải</h2>", writer.table(["Sản phẩm", "Người dùng", "Lỗi"], errors)]
          if errors else []),
        writer.safety_section(run["safety"]),
    ]  # fmt: skip


def _csv(run):
    rows = []
    for level in run["levels"]:
        shared = {"run_id": run["run_id"], "size": level["size"], "users": level["users"]}
        system = {k: level[k] for k in ("web_cpu", "web_mb", "db_cpu", "db_mb", "machine_cpu")}
        for name, numbers in [("Tất cả", level), *level["functions"].items()]:
            fields = {k: numbers[k] for k in ("requests", "failures", "failure_percent", "average",
                                              "p50", "p95", "p99", "slowest", "rps")}  # fmt: skip
            rows.append({**shared, "function": name, **fields, **system})
    return rows
