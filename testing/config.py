"""Settings of the test system. Pure Python: no Django import here."""

from pathlib import Path

DEFAULT_SEED = 20261229
DATA_SIZES = [5, 10, 100, 1_000, 10_000]
DEFAULT_DATA_SIZE = 1_000
MAX_SIZE = 200_000

LOAD_SIZES = [100, 1_000, 5_000, 10_000]
LOAD_USERS = [1, 10, 25, 50, 100]
LOAD_SECONDS = 12
LOAD_PORT = 8099
SERVER_THREADS = 8

# Default goals, chosen for this demo and not an official standard. Change them here.
MAX_P95_MS = 1_000
MAX_FAILURE_PERCENT = 1.0
# With fewer requests than this, P99 is just the slowest request.
MIN_REQUESTS_FOR_P99 = 100
SLOW_QUERY_MS = 100

# Every database this system writes to starts with this prefix.
DB_PREFIX = "pczone_qa"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}

REPORTS_DIR = Path(__file__).parent / "reports"
RUNS_DIR = REPORTS_DIR / "runs"
HISTORY_FILE = RUNS_DIR / "history.json"

# A data run only counts as complete when every one of these groups has run.
REQUIRED_GROUPS = [
    "Dữ liệu kiểm thử",
    "Toàn vẹn dữ liệu",
    "Tìm kiếm",
    "Phân trang",
    "Bộ lọc",
    "Sắp xếp",
    "Tự kiểm tra bộ kiểm thử",
]
