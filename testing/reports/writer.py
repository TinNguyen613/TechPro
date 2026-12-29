"""Saves a run as JSON, CSV and HTML, and keeps the history used to compare versions."""

import csv
import hashlib
import html
import json
import subprocess
from datetime import datetime
from pathlib import Path

from testing.config import HISTORY_FILE, REPORTS_DIR, REQUIRED_GROUPS, RUNS_DIR

PASS, FAIL, INCOMPLETE = "ĐẠT", "KHÔNG ĐẠT", "CHƯA ĐỦ CĂN CỨ"

STYLE = """
:root{color-scheme:light}*{box-sizing:border-box}
body{margin:0;background:#f6f7f9;color:#1c2430;font:15px/1.5 "Segoe UI",system-ui,sans-serif}
main{max-width:1180px;margin:auto;padding:28px 20px 60px}h1{font-size:24px;margin:0}
h2{font-size:18px;margin:32px 0 10px}p{margin:6px 0}.muted{color:#5b6675}
.box{background:#fff;border:1px solid #dfe3e8;border-radius:8px;padding:14px 16px}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:16px}
.facts b{display:block;font-size:20px;font-variant-numeric:tabular-nums}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;background:#fff;font-size:14px}
th,td{border:1px solid #dfe3e8;padding:6px 9px;text-align:left;vertical-align:top}
th{background:#eef1f4}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.tag{display:inline-block;border-radius:4px;padding:1px 8px;font-weight:600;white-space:nowrap}
.good{background:#dff3e4;color:#14532d}.bad{background:#fde2e1;color:#8a1c1c}
.warn{background:#fdf0d0;color:#6b4a00}pre{white-space:pre-wrap;overflow-wrap:anywhere;margin:0;font-size:13px}
"""


def new_run(kind, size, seed):
    now = datetime.now().astimezone()
    return {
        "run_id": f"{kind}-{now:%Y%m%d-%H%M%S}-{size}",
        "kind": kind,
        "started_at": now.isoformat(timespec="seconds"),
        "size": size,
        "seed": seed,
        "version": _version(),
    }


def _version():
    """The commit, and a hash of the website's files that also tells uncommitted versions apart."""

    def git(*args):
        done = subprocess.run(["git", *args], capture_output=True, encoding="utf-8")
        return done.stdout.strip()

    files = git("-c", "core.quotepath=off", "ls-files", "-co", "--exclude-standard").splitlines()
    digest = hashlib.sha256()
    for name in sorted(files):
        path = Path(name)
        if path.suffix in {".py", ".html"} and path.parts[0] != "testing" and path.exists():
            digest.update(name.encode() + path.read_bytes())
    return {
        "commit": git("rev-parse", "--short", "HEAD"),
        "changed": bool(git("status", "--short")),
        "code": digest.hexdigest()[:8],
    }


def version_text(version):
    text = version["commit"] + (" + thay đổi" if version["changed"] else "")
    return f"{text}, mã web {version['code']}" if version.get("code") else text


def judge_data_run(run):
    """Counts and verdict. A pass needs every required group and nothing skipped."""
    outcomes = [t["outcome"] for t in run["tests"]]
    run["totals"] = {
        "run": sum(o != "skipped" for o in outcomes),
        "passed": outcomes.count("passed"),
        "failed": outcomes.count("failed"),
        "skipped": outcomes.count("skipped"),
    }
    groups = {t["group"] for t in run["tests"] if t["outcome"] != "skipped"}
    run["missing_groups"] = [g for g in REQUIRED_GROUPS if g not in groups]
    broken_data = any(t["fault"] == "Dữ liệu kiểm thử" for t in run["tests"])
    unchanged = run["safety"]["unchanged"]
    if broken_data or run["missing_groups"] or run["totals"]["skipped"] or unchanged is None:
        run["verdict"] = INCOMPLETE
    elif run["totals"]["failed"] or run["exit_status"] or not unchanged:
        run["verdict"] = FAIL
    else:
        run["verdict"] = PASS


def save(run, sections, csv_rows):
    folder = RUNS_DIR / run["run_id"]
    folder.mkdir(parents=True)
    text = json.dumps(run, ensure_ascii=False, indent=2)
    (folder / "report.json").write_text(text, encoding="utf-8")
    # utf-8-sig so Excel shows Vietnamese correctly.
    with (folder / "report.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(csv_rows[0]))
        writer.writeheader()
        writer.writerows(csv_rows)
    (folder / "report.html").write_text(page(run["run_id"], sections), encoding="utf-8")
    _add_to_history(run)
    return folder / "report.html"


def _add_to_history(run):
    history = read_history()
    entry = {
        key: run[key] for key in ("run_id", "kind", "started_at", "size", "seed", "version", "verdict")
    }
    entry["seconds"] = run["seconds"]
    if run["kind"] == "data":
        entry["totals"] = run["totals"]
    else:
        entry["levels"] = [
            {k: level[k] for k in ("size", "users", "p95", "p99", "rps", "failure_percent")}
            for level in run["levels"]
        ]
    history.append(entry)
    HISTORY_FILE.write_text(json.dumps(history, ensure_ascii=False, indent=1), encoding="utf-8")
    write_index(history)


def read_history():
    return json.loads(HISTORY_FILE.read_text(encoding="utf-8")) if HISTORY_FILE.exists() else []


def write_index(history):
    """One page listing all runs, so versions can be compared."""
    data_rows, load_rows = [], []
    for run in reversed(history):
        when = datetime.fromisoformat(run["started_at"]).strftime("%d/%m/%Y %H:%M:%S")
        commit = version_text(run["version"])
        link = Raw(f'<a href="runs/{run["run_id"]}/report.html">{esc(run["run_id"])}</a>')
        if run["kind"] == "data":
            t = run["totals"]
            data_rows.append([link, when, commit, run["size"], str(run["seed"]),
                              f"{t['passed']}/{t['run']}", run["seconds"], tag(run["verdict"])])  # fmt: skip
        else:
            for level in run["levels"]:
                load_rows.append([link, when, commit, level["size"], level["users"], level["p95"],
                                  level["p99"], level["rps"], level["failure_percent"]])  # fmt: skip
    sections = [
        "<h1>Lịch sử kiểm thử PCZONE</h1>",
        "<h2>Kiểm thử dữ liệu</h2>",
        table(["Lần chạy", "Lúc", "Phiên bản", "Sản phẩm", "Seed", "Đạt", "Giây", "Kết luận"], data_rows),
        "<h2>Kiểm thử tải</h2>",
        table(["Lần chạy", "Lúc", "Phiên bản", "Sản phẩm", "Người dùng", "P95 (ms)", "P99 (ms)",
               "Yêu cầu/giây", "Lỗi (%)"], load_rows),  # fmt: skip
    ]
    (REPORTS_DIR / "index.html").write_text(page("Lịch sử kiểm thử", sections), encoding="utf-8")


class Raw(str):
    """Text that is already HTML."""


def esc(value):
    if isinstance(value, Raw):
        return value
    if isinstance(value, bool) or value is None:
        value = {True: "có", False: "không", None: "không đo được"}[value]
    elif isinstance(value, int):
        value = f"{value:,}".replace(",", ".")
    elif isinstance(value, float):
        value = f"{value:,.1f}".removesuffix(".0").translate(str.maketrans(",.", ".,"))
    return html.escape(str(value))


def tag(text):
    kind = {PASS: "good", "Đạt": "good", FAIL: "bad", "Lỗi": "bad"}.get(text, "warn")
    return Raw(f'<span class="tag {kind}">{esc(text)}</span>')


def table(headers, rows):
    if not rows:
        return '<p class="muted">Chưa có dữ liệu.</p>'
    numeric = [all(isinstance(r[i], (int, float)) for r in rows) for i in range(len(headers))]
    cell = lambda name, value, n: f"<{name}{' class=n' if n else ''}>{esc(value)}</{name}>"  # noqa: E731
    head = "".join(cell("th", h, n) for h, n in zip(headers, numeric))
    body = "".join(
        "<tr>" + "".join(cell("td", v, n) for v, n in zip(row, numeric)) + "</tr>" for row in rows
    )
    return f'<div class="scroll"><table><tr>{head}</tr>{body}</table></div>'


def facts(pairs):
    items = "".join(f'<div class="box">{esc(k)}<b>{esc(v)}</b></div>' for k, v in pairs)
    return f'<div class="facts">{items}</div>'


def page(title, sections):
    return (
        f'<!DOCTYPE html><html lang="vi"><meta charset="utf-8"><title>{esc(title)}</title>'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<style>{STYLE}</style><main>{''.join(sections)}</main></html>"
    )


def header(run, title):
    return (
        f"<h1>{esc(title)} {tag(run['verdict'])}</h1>"
        f'<p class="muted">Mã lần chạy {esc(run["run_id"])} · '
        f"{datetime.fromisoformat(run['started_at']):%d/%m/%Y %H:%M:%S} · "
        f"commit {esc(version_text(run['version']))} · "
        f"seed {run['seed']}</p>"
    )


def safety_section(safety):
    before, after = safety["before"], safety["after"]
    if safety["unchanged"] is None:
        text = "Không đọc được CSDL của web nên chưa xác nhận được."
    elif safety["unchanged"]:
        text = (
            f"CSDL của web ({safety['database']}) giữ nguyên: {before['rows']} dòng trong "
            f"{before['tables']} bảng, mã nội dung trước và sau đều là {before['hash']}."
        )
    else:
        text = (
            f"CSDL của web đã đổi trong lúc chạy ({before['hash']} thành {after['hash']}). "
            "Kiểm tra xem có ai đang dùng web lúc đó không, rồi chạy lại."
        )
    return f'<h2>An toàn dữ liệu thật</h2><p class="box">{esc(text)}</p>'


def data_sections(run):
    d, t = run["dataset"], run["totals"]
    evidence = lambda test: ", ".join(f"{k}: {esc(v)}" for k, v in test["evidence"].items())  # noqa: E731
    failed = [test for test in run["tests"] if test["outcome"] == "failed"]
    sections = [
        header(run, "Kiểm thử dữ liệu"),
        facts([
            ("Sản phẩm trong CSDL", d["valid"]), ("Phiên bản", d["variants"]),
            ("Bản ghi không hợp lệ", d["invalid"]), ("Test đã chạy", t["run"]),
            ("Thành công", t["passed"]), ("Thất bại", t["failed"]), ("Bỏ qua", t["skipped"]),
            ("Thời gian (giây)", run["seconds"]),
        ]),  # fmt: skip
        f'<p class="muted">Dấu vân tay bộ dữ liệu: {d["fingerprint"]}</p>',
    ]
    if run["missing_groups"]:
        names = ", ".join(run["missing_groups"])
        sections.append(f'<p class="box">Nhóm chưa chạy: {esc(names)}. Chưa thể kết luận.</p>')
    sections.append("<h2>Lỗi phát hiện và đề xuất</h2>")
    sections.append(
        table(
            ["Nhóm", "Kiểm tra", "Lỗi thuộc về", "Chi tiết", "Đề xuất"],
            [[x["group"], x["title"], x["fault"], Raw(f"<pre>{esc(x['error'])}</pre>"), x["advice"]]
             for x in failed],
        )
        if failed
        else '<p class="box">Không phát hiện lỗi trong phạm vi các kiểm tra bên dưới.</p>'
    )  # fmt: skip
    sections += [
        "<h2>Chi tiết từng kiểm tra</h2>",
        table(
            ["Nhóm", "Kiểm tra", "Kết quả", "Bằng chứng", "Giây"],
            [[x["group"], x["title"],
              tag({"passed": "Đạt", "failed": "Lỗi", "skipped": "Bỏ qua"}[x["outcome"]]),
              Raw(evidence(x)), x["seconds"]] for x in run["tests"]],
        ),
        "<h2>Bản ghi lỗi đã cài vào</h2>",
        table(["Loại lỗi", "Số bản ghi"], [[k, n] for k, n in d["injected"].items()]),
        safety_section(run["safety"]),
    ]  # fmt: skip
    if run.get("coverage"):
        rows = [[name, percent] for name, percent in run["coverage"].items()]
        sections += ["<h2>Độ bao phủ mã (chỉ từ lần chạy này)</h2>", table(["File", "%"], rows)]
    return sections


def data_csv(run):
    return [
        {
            "run_id": run["run_id"], "size": run["size"], "seed": run["seed"],
            "group": t["group"], "title": t["title"], "outcome": t["outcome"],
            "seconds": t["seconds"], "fault": t["fault"], "error": t["error"],
            "evidence": "; ".join(f"{k}={v}" for k, v in t["evidence"].items()),
        }
        for t in run["tests"]
    ]  # fmt: skip
