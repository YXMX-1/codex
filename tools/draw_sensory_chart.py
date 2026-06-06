from __future__ import annotations

import argparse
import math
from html import escape
from pathlib import Path
from typing import Iterable

import openpyxl


DEFAULT_COLORS = [
    "#126782",
    "#F28C28",
    "#256D3C",
    "#16A6C9",
    "#A23E9E",
    "#4E9F3D",
    "#B91C1C",
    "#7C3AED",
]


def text(
    x: float,
    y: float,
    value: object,
    *,
    size: int = 24,
    weight: int = 400,
    fill: str = "#1B1F23",
    anchor: str = "start",
    opacity: float = 1,
) -> str:
    font = "Microsoft YaHei, Noto Sans CJK SC, SimHei, Arial, sans-serif"
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}" opacity="{opacity}">{escape(str(value))}</text>'
    )


def line(x1: float, y1: float, x2: float, y2: float, *, color: str = "#D8DEE4", width: int = 2) -> str:
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}"/>'


def rect(
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    fill: str,
    stroke: str | None = None,
    radius: int = 0,
    opacity: float = 1,
) -> str:
    stroke_attr = f' stroke="{stroke}"' if stroke else ""
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}" '
        f'rx="{radius}" fill="{fill}" opacity="{opacity}"{stroke_attr}/>'
    )


def polygon(points: Iterable[tuple[float, float]], *, fill: str, stroke: str, width: int, opacity: float = 1) -> str:
    attrs = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    return (
        f'<polygon points="{attrs}" fill="{fill}" stroke="{stroke}" '
        f'stroke-width="{width}" stroke-linejoin="round" opacity="{opacity}"/>'
    )


def polar(cx: float, cy: float, radius: float, angle: float) -> tuple[float, float]:
    return cx + radius * math.cos(angle), cy + radius * math.sin(angle)


def load_summary(path: Path) -> tuple[str, list[str], list[dict[str, object]]]:
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["\u6c47\u603b\u8bc4\u5206"] if "\u6c47\u603b\u8bc4\u5206" in wb.sheetnames else wb[wb.sheetnames[2]]

    title = str(ws["A1"].value or "\u98ce\u5473\u6a21\u62df\u6c47\u603b")
    headers = [cell.value for cell in ws[2]]
    header_index = {str(name): idx for idx, name in enumerate(headers)}
    metrics = [str(name) for name in headers[1:6]]

    rows: list[dict[str, object]] = []
    for raw in ws.iter_rows(min_row=3, values_only=True):
        if not raw or raw[0] is None:
            continue
        row = {str(header): raw[idx] for idx, header in enumerate(headers) if header is not None}
        total_value = row.get("\u603b\u5206", 0)
        if not isinstance(total_value, (int, float)):
            continue
        if not all(isinstance(row.get(metric), (int, float)) for metric in metrics):
            continue
        rows.append(
            {
                "sample": str(row.get("\u6837\u54c1", raw[0])),
                "metrics": {metric: float(row[metric]) for metric in metrics},
                "total": float(total_value),
                "std": float(row.get("\u6807\u51c6\u5dee", 0) or 0),
                "index": float(row.get("\u7535\u70e4\u9002\u914d\u6307\u6570", row.get("\u603b\u5206", 0)) or 0),
                "rank": int(row.get("\u6392\u540d", 0) or 0),
                "advice": str(row.get("\u5efa\u8bae", "") or ""),
            }
        )

    if not rows:
        raise ValueError(f"No summary rows found in {path}")
    if "\u6392\u540d" not in header_index:
        for rank, row in enumerate(sorted(rows, key=lambda item: float(item["total"]), reverse=True), start=1):
            row["rank"] = rank

    return title, metrics, rows


def build_svg(title: str, metrics: list[str], rows: list[dict[str, object]]) -> str:
    width, height = 1800, 1100
    best = min(rows, key=lambda row: int(row["rank"]) or 999)
    ranked = sorted(rows, key=lambda row: int(row["rank"]) or 999)
    max_metric = 20

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        rect(0, 0, width, height, fill="#FFFFFF"),
        rect(54, 48, 1692, 1000, fill="#FFFFFF", stroke="#D9E2E7"),
        text(90, 108, title, size=34, weight=700, fill="#16324F"),
        text(
            90,
            150,
            f"{best['sample']}  \u603b\u5206 {float(best['total']):.1f}  \u7535\u70e4\u9002\u914d\u6307\u6570 {float(best['index']):.1f}",
            size=24,
            weight=700,
            fill="#226957",
        ),
        text(1060, 205, "\u7efc\u5408\u8868\u73b0\u6392\u540d", size=30, weight=700, fill="#16324F"),
        text(1060, 242, "\u603b\u5206 / 100", size=20, fill="#687280"),
    ]

    radar = {"cx": 520, "cy": 510, "r": 300}
    angles = [-math.pi / 2 + i * 2 * math.pi / len(metrics) for i in range(len(metrics))]

    for level in [4, 8, 12, 16, 20]:
        radius = radar["r"] * level / max_metric
        grid_points = [polar(radar["cx"], radar["cy"], radius, angle) for angle in angles]
        parts.append(polygon(grid_points, fill="none", stroke="#D8DEE4", width=2))
        lx, ly = polar(radar["cx"], radar["cy"], radius, -math.pi / 2)
        parts.append(text(lx + 8, ly + 5, level, size=16, fill="#87909C"))

    for metric, angle in zip(metrics, angles):
        x2, y2 = polar(radar["cx"], radar["cy"], radar["r"], angle)
        parts.append(line(radar["cx"], radar["cy"], x2, y2, color="#D8DEE4"))
        tx, ty = polar(radar["cx"], radar["cy"], radar["r"] + 68, angle)
        anchor = "middle" if abs(math.cos(angle)) < 0.25 else ("start" if math.cos(angle) > 0 else "end")
        parts.append(text(tx, ty + 8, metric, size=24, weight=700, fill="#4A5560", anchor=anchor))

    radar_order = [row for row in rows if row["sample"] != best["sample"]] + [best]
    for row_index, row in enumerate(radar_order):
        original_index = rows.index(row)
        color = DEFAULT_COLORS[original_index % len(DEFAULT_COLORS)]
        values = [float(row["metrics"][metric]) for metric in metrics]  # type: ignore[index]
        points = [
            polar(radar["cx"], radar["cy"], radar["r"] * value / max_metric, angle)
            for value, angle in zip(values, angles)
        ]
        is_best = row["sample"] == best["sample"]
        parts.append(
            polygon(
                points,
                fill=color,
                stroke=color,
                width=6 if is_best else 4,
                opacity=0.92 if is_best else 0.82,
            ).replace(f'fill="{color}"', f'fill="{color}" fill-opacity="{0.10 if is_best else 0.025}"')
        )
        for x, y in points:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{5 if is_best else 4}" fill="{color}"/>')

    legend_x, legend_y = 120, 845
    for idx, row in enumerate(rows):
        color = DEFAULT_COLORS[idx % len(DEFAULT_COLORS)]
        x = legend_x + (idx % 3) * 250
        y = legend_y + (idx // 3) * 44
        parts.append(rect(x, y - 18, 24, 24, fill=color, radius=3))
        parts.append(text(x + 36, y + 2, row["sample"], size=22, fill="#38434D"))

    bar_x, bar_y, bar_w = 1060, 285, 600
    bar_h, gap = 48, 34
    for tick in [0, 20, 40, 60, 80, 100]:
        x = bar_x + bar_w * tick / 100
        parts.append(line(x, bar_y - 24, x, bar_y + len(rows) * (bar_h + gap) - gap + 24, color="#E5EAF0"))
        parts.append(text(x, bar_y + len(rows) * (bar_h + gap) + 20, tick, size=17, fill="#7A8490", anchor="middle"))

    for idx, row in enumerate(ranked):
        y = bar_y + idx * (bar_h + gap)
        color = DEFAULT_COLORS[rows.index(row) % len(DEFAULT_COLORS)]
        score = float(row["total"])
        is_best = row["sample"] == best["sample"]
        parts.append(text(bar_x - 24, y + 32, f"#{row['rank']} {row['sample']}", size=22, weight=700 if is_best else 500, fill="#38434D", anchor="end"))
        parts.append(rect(bar_x, y, bar_w, bar_h, fill="#EDF2F7", radius=4))
        parts.append(rect(bar_x, y, max(2, bar_w * score / 100), bar_h, fill=color, radius=4))
        parts.append(text(bar_x + bar_w * score / 100 + 14, y + 31, f"{score:.1f}", size=22, weight=700, fill="#1B1F23"))
        parts.append(text(bar_x + bar_w + 86, y + 31, f"\u6307\u6570 {float(row['index']):.1f}", size=18, fill="#687280"))

    details_y = 870
    parts.append(line(90, details_y - 38, 1710, details_y - 38, color="#D9E2E7"))
    parts.append(text(90, details_y, "\u63a8\u8350\u7ed3\u8bba", size=28, weight=700, fill="#16324F"))
    parts.append(
        text(
            90,
            details_y + 44,
            f"{best['sample']}: \u603b\u5206 {float(best['total']):.1f}\uff0c{best['advice']}",
            size=24,
            weight=700,
            fill="#226957",
        )
    )
    if len(ranked) > 1:
        second = ranked[1]
        parts.append(
            text(
                90,
                details_y + 86,
                f"{second['sample']}: \u603b\u5206 {float(second['total']):.1f}\uff0c{second['advice']}",
                size=22,
                fill="#4A5560",
            )
        )

    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a Chinese SVG sensory chart from a summary workbook.")
    parser.add_argument("input", type=Path, help="Source .xlsx workbook.")
    parser.add_argument("output", type=Path, help="Output .svg path.")
    args = parser.parse_args()

    title, metrics, rows = load_summary(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(build_svg(title, metrics, rows), encoding="utf-8")
    print(f"Saved SVG vector chart to: {args.output}")


if __name__ == "__main__":
    main()
