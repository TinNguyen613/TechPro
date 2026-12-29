"""Django settings for tests: same application, separate local database."""

import os

from techpro.settings import *  # noqa: F403
from techpro.settings import DATABASES

from .config import DB_PREFIX, LOCAL_HOSTS

REAL_DATABASE = DATABASES["default"]["NAME"]
_name = os.environ.get("PCZONE_QA_DB", DB_PREFIX)
_host = DATABASES["default"]["HOST"]

if not _name.startswith(DB_PREFIX) or REAL_DATABASE.startswith(DB_PREFIX):
    raise RuntimeError(f"CSDL kiểm thử phải có tên bắt đầu bằng {DB_PREFIX} và khác CSDL thật.")
if _host not in LOCAL_HOSTS:
    raise RuntimeError(f"Chỉ kiểm thử trên máy này, không chạy trên máy chủ {_host}.")

DATABASES["default"]["NAME"] = _name

# What a deployed site would use. It also stops Django keeping every query in memory.
DEBUG = False
# No request may leave this machine during a test.
CLOUDINARY_CLOUD_NAME = CLOUDINARY_API_KEY = CLOUDINARY_API_SECRET = ""
