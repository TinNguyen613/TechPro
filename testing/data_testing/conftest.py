"""Dataset fixtures, and the JSON result that `python -m testing` turns into a report."""

import json
import time
from pathlib import Path

import pytest

from testing.config import DEFAULT_DATA_SIZE, DEFAULT_SEED, MAX_SIZE
from testing.factories.dataset import build_dataset

from .compare import AppMismatch, DatasetError
from .reference import Reference

results = []


def pytest_addoption(parser):
    group = parser.getgroup("pczone")
    group.addoption("--size", type=int, default=DEFAULT_DATA_SIZE, help="Số sản phẩm")
    group.addoption("--seed", type=int, default=DEFAULT_SEED, help="Seed của bộ dữ liệu")
    group.addoption("--result-json", help="Ghi kết quả ra file này")


def pytest_configure(config):
    config.addinivalue_line("markers", "case(group, title, advice): thông tin cho báo cáo")
    size = config.getoption("--size", DEFAULT_DATA_SIZE)
    if not 5 <= size <= MAX_SIZE:
        raise pytest.UsageError(f"--size phải từ 5 đến {MAX_SIZE}")


@pytest.fixture(scope="session")
def dataset(request):
    return build_dataset(request.config.getoption("--size"), request.config.getoption("--seed"))


@pytest.fixture(scope="session")
def reference(dataset):
    return Reference(dataset)


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker, dataset):
    """Load the dataset once into the database pytest-django has just created."""
    from testing.factories.loader import load

    with django_db_blocker.unblock():
        load(dataset)


@pytest.fixture
def shop(db):
    from .shop import Shop

    return Shop()


@pytest.fixture
def evidence(request):
    """Numbers a test puts in the report, such as how many records it compared."""
    return request.node.stash.setdefault(EVIDENCE, {})


EVIDENCE = pytest.StashKey[dict]()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    # One entry per test: its call phase, or the setup/teardown phase that broke.
    if report.when == "call" or report.outcome != "passed":
        marker = item.get_closest_marker("case")
        case = marker.kwargs if marker else {}
        error = call.excinfo.value if call.excinfo and report.outcome == "failed" else None
        # Not the test id, where pytest escapes Vietnamese letters.
        values = item.callspec.params.values() if hasattr(item, "callspec") else []
        parameter = "".join(f": {value}" for value in values)
        results.append(
            {
                "id": item.name,
                "group": case.get("group", "Khác"),
                "title": case.get("title", item.name) + parameter,
                "advice": case.get("advice", ""),
                "outcome": report.outcome,
                "phase": report.when,
                "seconds": round(report.duration, 2),
                "evidence": item.stash.get(EVIDENCE, {}),
                "error": str(error)[:1500] if error else "",
                "fault": _fault(error, report.when),
            }
        )
    return report


def _fault(error, phase):
    """Whose mistake a failure is, so a broken test is never reported as a broken shop."""
    if error is None:
        return ""
    if isinstance(error, DatasetError):
        return "Dữ liệu kiểm thử"
    if phase == "call" and isinstance(error, AppMismatch):
        return "Ứng dụng"
    return "Cần xem lại (môi trường, bộ kiểm thử hoặc ứng dụng báo lỗi)"


def pytest_sessionstart(session):
    session.stash[STARTED] = time.time()


STARTED = pytest.StashKey[float]()


def pytest_sessionfinish(session, exitstatus):
    path = session.config.getoption("--result-json")
    if path:
        dataset = build_dataset(
            session.config.getoption("--size"), session.config.getoption("--seed")
        )
        content = {
            "dataset": dataset.summary(),
            "seconds": round(time.time() - session.stash[STARTED], 1),
            "exit_status": int(exitstatus),
            "tests": results,
        }
        Path(path).write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
