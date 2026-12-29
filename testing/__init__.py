"""Scalable test system for PCZONE. Run it with `python -m testing`; see README.md here."""


def load_tests(loader, standard_tests, pattern):
    """Keep `manage.py test` out of this package: these tests need pytest and a dataset."""
    return standard_tests
