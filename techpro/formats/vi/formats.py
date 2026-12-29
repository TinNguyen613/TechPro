# Django's Vietnamese locale defines the separator but no grouping,
# so amounts would show as 1990000 instead of 1.990.000.
NUMBER_GROUPING = 3

# Day first: Django's fallback would read 05/12/2026 as 12 May.
DATE_INPUT_FORMATS = ["%d/%m/%Y", "%Y-%m-%d"]
DATE_FORMAT = "d/m/Y"
DATETIME_FORMAT = "H:i d/m/Y"
