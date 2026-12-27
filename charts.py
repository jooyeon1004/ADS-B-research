"""Self-contained SVG charts for the readsb study. No external fonts or packages."""
import math
import statistics as st
from html import escape

NAVY, MUTED, GRID = "#132747", "#435b76", "#d8e2ee"
BLUE, CORAL, TEAL = "#3c65cc", "#cc4740", "#007e79"


class Chart:
    def __init__(self, title, sub, height):
        self.items = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 {height}" width="1080" height="{height}">',
                      f'<title>{escape(title)}</title><desc>{escape(sub)}</desc>',
                      '<rect width="100%" height="100%" fill="#f8faff" rx="16"/>',
                      '<g font-family="Arial, Helvetica, sans-serif">']
        self.text(34, 43, title, 27, NAVY, bold=True)
        self.text(35, 73, sub, 17, MUTED)

    def text(self, x, y, label, size=16, color=MUTED, align="start", bold=False):
        weight = 700 if bold else 400
        self.items.append(f'<text x="{x:.2f}" y="{y:.2f}" fill="{color}" font-size="{size}" '
                          f'text-anchor="{align}" font-weight="{weight}">{escape(str(label))}</text>')

    def line(self, x, y, x2, y2, color=GRID, width=1):
        self.items.append(f'<path d="M{x:.2f} {y:.2f} L{x2:.2f} {y2:.2f}" stroke="{color}" stroke-width="{width}"/>')

    def save(self, path):
        path.write_text("\n".join(self.items + ["</g></svg>"]) + "\n", encoding="utf-8")


def ceiling(number):
    if number <= 0:
        return 1
    factor = 10 ** math.floor(math.log10(number))
    return math.ceil(number / factor) * factor


def scatter(out, rows, r):
    xs, ys = [v["aircraft_count"] for v in rows], [v["bad"] for v in rows]
    xmax, ymax = max(1, max(xs)), ceiling(max(ys))
    value = f"{r:.4f}" if r is not None else "N/A"
    c = Chart("Aircraft count and decoder errors",
              f"{len(rows):,} observations    /    One dot per snapshot    /    Red line: least-squares fit", 610)
    c.text(1030, 48, f"r = {value}", 25, CORAL, "end", True)
    x = lambda n: 124 + n * 880 / xmax
    y = lambda bad: 490 - bad * 356 / ymax
    c.text(35, 110, "Bad count in the last minute", 17, NAVY, bold=True)
    for i in range(7):
        level = ymax * i / 6
        c.line(99, y(level), 1032, y(level))
        c.text(85, y(level)+5, f"{level:,.0f}", align="end")
    for n in range(0, xmax+1, max(1, math.ceil(xmax/12))):
        c.text(x(n), 522, n, 19, NAVY, "middle", True)
        c.text(x(n), 548, f"n={xs.count(n):,}", 15, MUTED, "middle")
    for a, b in zip(xs, ys):
        c.items.append(f'<circle cx="{x(a):.2f}" cy="{y(b):.2f}" r="4" fill="{BLUE}" fill-opacity="0.36"/>')
    if r is not None:
        slope, offset = st.linear_regression(xs, ys)
        c.items.append('<clipPath id="bounds"><rect x="100" y="130" width="930" height="362"/></clipPath><g clip-path="url(#bounds)">')
        c.line(x(min(xs)), y(offset + slope*min(xs)), x(max(xs)), y(offset + slope*max(xs)), CORAL, 4)
        c.items.append("</g>")
    c.text(564, 585, "Aircraft tracked at snapshot time", 18, NAVY, "middle", True)
    c.save(out / "correlation.svg")


def hourly_chart(out, hours):
    c = Chart("Mean counts by local hour", "Korea Standard Time (UTC+9)    /    n = observed snapshots    /    Dash = no observations", 610)
    for field, title, top, color in (("mean_aircraft", "Aircraft per snapshot", 111, BLUE),
                                     ("mean_bad", "Bad count per minute", 330, TEAL)):
        peak = max(g[field] for g in hours if g["n"])
        cap = ceiling(peak)
        c.text(36, top, title, 18, NAVY, bold=True)
        c.text(1043, top, f"Highest mean: {peak:,.2f}", 17, color, "end", True)
        for i in range(3):
            y = top + 178 - i * 76
            c.line(98, y, 1046, y)
            c.text(84, y+5, f"{cap*i/2:,.1f}" if cap<10 else f"{cap*i/2:,.0f}", align="end")
        for h, g in enumerate(hours):
            x = 116 + h * 39.6
            if not g["n"]:
                c.text(x, top+110, "–", 23, MUTED, "middle")
                continue
            height = g[field] / cap * 152
            shade = color if g[field] != peak else CORAL
            c.items.append(f'<rect x="{x-13:.2f}" y="{top+178-height:.2f}" width="26" height="{height:.2f}" fill="{shade}" rx="2"/>')
    c.text(84, 540, "Hour", 16, NAVY, "end", True)
    c.text(84, 572, "n", 16, MUTED, "end")
    for h, g in enumerate(hours):
        x = 116 + h * 39.6
        c.text(x, 540, f"{h:02d}", 16, NAVY, "middle", True)
        c.text(x, 572, g["n"], 15, MUTED, "middle")
    c.save(out / "hourly.svg")


def timeline(out, sessions, clock):
    c = Chart("Within-session time series", "KST    /    Each row spans one recording session. Pauses between sessions are omitted.", 157 + 224*len(sessions))
    c.text(36, 114, "Aircraft per snapshot", 17, BLUE, bold=True)
    c.text(554, 114, "Bad count per minute", 17, TEAL, bold=True)
    for i, group in enumerate(sessions):
        y = 135 + 224 * i
        first, last = group[0], group[-1]
        span = max(1, last["timestamp"] - first["timestamp"])
        label = f'{i+1:02}     {clock(first):%Y-%m-%d %H:%M}   –   {clock(last):%Y-%m-%d %H:%M}      /      n={len(group):,}'
        c.text(35, y+19, label, 17, NAVY, bold=True)
        for left, key, color in [(110, "aircraft_count", BLUE), (626, "bad", TEAL)]:
            cap = ceiling(max(v[key] for v in group))
            for z in (0, cap):
                level = y + 177 - 126 * z / cap
                c.line(left, level, left+408, level)
                c.text(left-10, level+5, f"{z:,}", 15, MUTED, "end")
            points = [(left + (v["timestamp"] - first["timestamp"]) / span * 408,
                       y + 177 - 126 * v[key] / cap) for v in group]
            coords = " ".join(f"{x:.2f},{value:.2f}" for x, value in points)
            c.items.append(f'<polyline fill="none" points="{coords}" stroke="{color}" stroke-width="1.2" opacity=".84"/>')
            for row, x, align in [(first, left, "start"), (last, left+408, "end")]:
                c.text(x, y+201, clock(row).strftime("%H:%M"), 15, MUTED, align)
    c.save(out / "sessions.svg")


def draw(out, rows, hours, sessions, clock, r):
    scatter(out, rows, r)
    hourly_chart(out, hours)
    timeline(out, sessions, clock)
