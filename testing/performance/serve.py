"""The shop on the test database, behind a real WSGI server with DEBUG off."""

import logging

import django
from waitress import serve

from testing.config import LOAD_PORT, SERVER_THREADS


def main():
    django.setup()
    from django.core.wsgi import get_wsgi_application

    from testing.factories.loader import require_test_database

    require_test_database()
    # A growing queue is expected here; the report shows it as response time.
    logging.getLogger("waitress.queue").setLevel(logging.ERROR)
    serve(
        get_wsgi_application(),
        listen=f"127.0.0.1:{LOAD_PORT}",
        threads=SERVER_THREADS,
        connection_limit=500,
        _quiet=True,
    )


if __name__ == "__main__":
    main()
