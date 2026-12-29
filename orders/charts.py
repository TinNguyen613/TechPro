"""Geometry for the dashboard's line chart, so the template only draws it."""

WIDTH, HEIGHT = 640, 240
LEFT, RIGHT, TOP, BOTTOM = 64, 620, 16, 206


def line_chart(points):
    """Turn (date, amount) pairs into SVG coordinates and axis ticks."""
    step = _tick_step(max(amount for _, amount in points))
    ticks = [step * index for index in range(5)]
    band = (RIGHT - LEFT) / len(points)

    def y(amount):
        return round(BOTTOM - (BOTTOM - TOP) * amount / ticks[-1])

    marks = [
        {
            "date": date,
            "amount": amount,
            "x": round(LEFT + band * (index + 0.5)),
            "y": y(amount),
            "band_x": round(LEFT + band * index),
        }
        for index, (date, amount) in enumerate(points)
    ]
    line = " ".join(f"{'L' if index else 'M'}{m['x']} {m['y']}" for index, m in enumerate(marks))
    return {
        "marks": marks,
        "line": line,
        "area": f"{line} L{marks[-1]['x']} {BOTTOM} L{marks[0]['x']} {BOTTOM} Z",
        "ticks": [{"label": f"{tick / 1_000_000:g}".replace(".", ","), "y": y(tick)} for tick in ticks],
        "band_width": round(band),
    }


def _tick_step(highest):
    """The smallest 1, 2, 2.5 or 5 x 10^n for which four steps cover `highest`."""
    scale = 100_000
    while True:
        for factor in (10, 20, 25, 50):
            if factor * scale // 10 * 4 >= highest:
                return factor * scale // 10
        scale *= 10
