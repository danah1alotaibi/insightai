"""Small static line chart for the PDF.

Only numbers and dates are drawn here. Names are written by the HTML template, because the
SVG renderer does not join Arabic letters.
"""

from html import escape

INK, GRID, TEAL, ORANGE, INDIGO = "#526077", "#dde3ec", "#0b8f88", "#c2570c", "#4a5fc1"
FONT = "font-family='Noto Sans Arabic, Noto Naskh Arabic, DejaVu Sans, sans-serif'"


def short(value: float) -> str:
    for size, unit in ((1e9, "B"), (1e6, "M"), (1e3, "k")):
        if abs(value) >= size:
            return f"{value / size:.1f}".rstrip("0").rstrip(".") + unit
    return f"{value:.0f}"


def _step(top: float) -> float:
    step = 10 ** (len(str(int(max(top, 1)))) - 1)
    while top / step < 3:
        step /= 2
    while top / step > 6:
        step *= 2
    return step


def line_chart(
    labels: list[str],
    series: list[tuple[str, list[float | None]]],
    band: tuple[list[float | None], list[float | None]] | None = None,
) -> str:
    width, height, left, top, bottom = 680, 212, 52, 10, 24
    values = [v for _, ys in series for v in ys if v is not None]
    values += [v for side in band or () for v in side if v is not None]
    if not values:
        return ""
    high, low = max(max(values), 0) or 1, min(min(values), 0)
    step = _step(high - low)
    plot = height - top - bottom

    def x(i: int) -> float:
        return left + i * (width - left - 12) / max(len(labels) - 1, 1)

    def y(v: float) -> float:
        return top + plot * (high - v) / (high - low)

    out = [f"<svg viewBox='0 0 {width} {height}' width='100%' {FONT} font-size='10'>"]
    tick = -(-low // step) * step
    while tick <= high:
        out.append(
            f"<line x1='{left}' x2='{width - 12}' y1='{y(tick):.1f}' y2='{y(tick):.1f}'"
            f" stroke='{GRID}'/><text x='{left - 6}' y='{y(tick) + 3:.1f}' fill='{INK}'"
            f" text-anchor='end'>{short(tick)}</text>"
        )
        tick += step
    every = max(1, -(-len(labels) // 8))
    for i in range(0, len(labels), every):
        out.append(
            f"<text x='{x(i):.1f}' y='{height - 6}' fill='{INK}' text-anchor='middle'>"
            f"{escape(labels[i])}</text>"
        )
    if band:
        pairs = [(i, a, b) for i, (a, b) in enumerate(zip(*band, strict=True)) if a is not None]
        points = [f"{x(i):.1f},{y(b):.1f}" for i, _, b in pairs]
        points += [f"{x(i):.1f},{y(a):.1f}" for i, a, _ in reversed(pairs)]
        out.append(f"<polygon points='{' '.join(points)}' fill='{ORANGE}' fill-opacity='.15'/>")
    for color, ys in series:
        path, pen = [], "M"
        for i, v in enumerate(ys):
            if v is None:
                pen = "M"
            else:
                path.append(f"{pen}{x(i):.1f} {y(v):.1f}")
                pen = "L"
        out.append(f"<path d='{' '.join(path)}' fill='none' stroke='{color}' stroke-width='1.8'/>")
    return "".join(out) + "</svg>"
