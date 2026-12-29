"""Command line: python -m testing {data,load,history}. See testing/README.md."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import config

sys.stdout.reconfigure(encoding="utf-8")
os.environ["DJANGO_SETTINGS_MODULE"] = "testing.settings"


def product_count(text):
    size = int(text.replace(".", "").replace("_", ""))
    if not 5 <= size <= config.MAX_SIZE:
        raise argparse.ArgumentTypeError(f"phải từ 5 đến {config.MAX_SIZE}")
    return size


def run_pytest(size, args, folder):
    """Run the data tests in their own process and database; returns their JSON result."""
    result = Path(folder) / f"result-{size}.json"
    env = {**os.environ, "PCZONE_QA_DB": f"{config.DB_PREFIX}_data_{size}", "PYTHONUTF8": "1",
           "COVERAGE_FILE": str(Path(folder) / f"coverage-{size}")}  # fmt: skip
    python = [sys.executable, "-m"]
    if args.coverage:
        python += ["coverage", "run", "--source=catalog", "--omit=*/tests.py,*/migrations/*", "-m"]
    command = [*python, "pytest", str(Path(__file__).parent / "data_testing"), "--create-db", "-q",
               "--tb=short", f"--size={size}", f"--seed={args.seed}", f"--result-json={result}"]  # fmt: skip
    if args.only:
        command.append(f"-k={args.only}")
    done = subprocess.run(command, env=env, capture_output=True, encoding="utf-8")
    print(f"Đã chạy xong mức {size} sản phẩm", flush=True)
    if not result.exists():
        sys.exit(f"pytest không chạy được với {size} sản phẩm:\n{done.stdout}\n{done.stderr}")
    content = json.loads(result.read_text(encoding="utf-8"))
    if args.coverage:
        output = Path(folder) / f"coverage-{size}.json"
        subprocess.run([sys.executable, "-m", "coverage", "json", "-q", "-o", output], env=env)
        files = json.loads(output.read_text(encoding="utf-8"))["files"]
        content["coverage"] = {
            name: round(f["summary"]["percent_covered"], 1) for name, f in sorted(files.items())
        }
    return content


def data(args):
    from .reports import writer
    from .safety import real_database_state

    sizes = list(dict.fromkeys(args.size))
    before = real_database_state()
    runs = [writer.new_run("data", size, args.seed) for size in sizes]
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(args.jobs) as pool:
        contents = list(pool.map(lambda size: run_pytest(size, args, folder), sizes))
    after = real_database_state()
    unchanged = before == after if before and after else None
    failed = False
    for run, content in zip(runs, contents):
        run |= content
        run["safety"] = {"database": _real_name(), "before": before, "after": after,
                         "unchanged": unchanged}  # fmt: skip
        writer.judge_data_run(run)
        path = writer.save(run, writer.data_sections(run), writer.data_csv(run))
        t = run["totals"]
        print(f"{run['size']:>7} sản phẩm: {run['verdict']}, {t['passed']}/{t['run']} test đạt, "
              f"{t['skipped']} bỏ qua, {run['seconds']} giây")  # fmt: skip
        for test in run["tests"]:
            if test["outcome"] == "failed":
                print(f"        Lỗi [{test['fault']}] {test['title']}: {test['error'][:200]}")
        print(f"        {path}")
        failed |= run["verdict"] != writer.PASS
    return int(failed)


def _real_name():
    from django.conf import settings

    return settings.REAL_DATABASE


def load(args):
    from .performance.runner import run_load

    return run_load(args)


def history(args):
    from .reports import writer

    writer.write_index(writer.read_history())
    print(config.REPORTS_DIR / "index.html")
    return 0


def main():
    parser = argparse.ArgumentParser(prog="python -m testing", description="Kiểm thử PCZONE")
    commands = parser.add_subparsers(required=True)

    command = commands.add_parser("data", help="kiểm thử dữ liệu, tìm kiếm, lọc, phân trang")
    command.add_argument("--size", nargs="+", type=product_count, default=[config.DEFAULT_DATA_SIZE])
    command.add_argument("--jobs", type=int, default=2, help="số mức dữ liệu chạy cùng lúc")
    command.add_argument("--coverage", action="store_true", help="đo độ bao phủ mã của catalog")
    command.add_argument("--only", help="chỉ chạy test có tên chứa từ này (không đủ để kết luận)")
    command.set_defaults(run=data)

    command = commands.add_parser("load", help="kiểm thử tải và truy vấn")
    command.add_argument("--size", nargs="+", type=product_count, default=config.LOAD_SIZES)
    command.add_argument("--users", nargs="+", type=int, default=config.LOAD_USERS)
    command.add_argument("--seconds", type=int, default=config.LOAD_SECONDS, help="mỗi mức tải")
    command.set_defaults(run=load)

    for name in ("data", "load"):
        commands.choices[name].add_argument("--seed", type=int, default=config.DEFAULT_SEED)

    commands.add_parser("history", help="tạo lại trang lịch sử").set_defaults(run=history)
    args = parser.parse_args()
    sys.exit(args.run(args))


if __name__ == "__main__":
    main()
