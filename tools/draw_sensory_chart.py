from __future__ import annotations

import argparse
import math
import statistics
import textwrap
from pathlib import Path

import openpyxl
from PIL import Image, ImageDraw, ImageFont


METRICS = ["香柏味", "烟味", "木味", "酸味", "焦味"]
FONT_REGULAR = Path(r"C:\Windows\Fonts\msyh.ttc")
FONT_BOLD = Path(r"C:\Windows\Fonts\msyhbd.ttc")


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold and FONT_BOLD.exists() else FONT_REGULAR
    if path.exists():
        return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def text_wh(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.ImageFont) -> tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=fnt)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def draw_centered(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    fnt: ImageFont.ImageFont,
    fill: str,
) -> None:
    w, h = text_wh(draw, text, fnt)
    draw.text((xy[0] - w / 2, xy[1] - h / 2), text, font=fnt, fill=fill)


def rounded(draw: ImageDraw.ImageDraw, box, radius: int, fill, outline=None, width: int = 1) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def load_entries(path: Path) -> list[dict]:
    wb = openpyxl.load_workbook(path, data_only=True)

    if "汇总评分" in wb.sheetnames:
        ws = wb["汇总评分"]
        headers = [cell.value for cell in ws[2]]
        rows: list[dict] = []
        for raw in ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=True):
            if not raw or raw[0] is None:
                continue
            row = dict(zip(headers, raw))
            total_value = row.get("总分")
            index_value = row.get("电烤适配指数")
            rank_value = row.get("排名")
            if isinstance(total_value, (int, float)) and all(isinstance(row.get(metric), (int, float)) for metric in METRICS):
                rows.append(
                    {
                        "sample": str(row["样品"]),
                        **{metric: float(row[metric]) for metric in METRICS},
                        "total": float(total_value),
                        "index": float(index_value if isinstance(index_value, (int, float)) else total_value),
                        "rank": int(rank_value if isinstance(rank_value, (int, float)) else 0),
                        "advice": str(row.get("建议") or ""),
                    }
                )
        if rows:
            return rows

    ws = wb["模拟原始评分"]
    headers = [cell.value for cell in ws[1]]
    grouped: dict[str, list[dict]] = {}
    for raw in ws.iter_rows(min_row=2, max_row=ws.max_row, values_only=True):
        row = dict(zip(headers, raw))
        if not row.get("原料") or not row.get("粒度"):
            continue
        sample = f"{row['原料']}-{row['粒度']}"
        grouped.setdefault(sample, []).append(row)

    rows = []
    for sample, group in grouped.items():
        means = {metric: statistics.mean(float(r[metric]) for r in group) for metric in METRICS}
        total = statistics.mean(float(r["总分"]) for r in group)
        rows.append({"sample": sample, **means, "total": total, "index": total, "rank": 0, "advice": ""})

    for rank, row in enumerate(sorted(rows, key=lambda item: item["total"], reverse=True), start=1):
        row["rank"] = rank
    return rows


def polygon_points(
    center: tuple[int, int],
    radius: float,
    values: list[float],
    max_value: float,
) -> list[tuple[float, float]]:
    n = len(values)
    points = []
    for i, value in enumerate(values):
        angle = math.radians(-90 + i * 360 / n)
        r = radius * value / max_value
        points.append((center[0] + math.cos(angle) * r, center[1] + math.sin(angle) * r))
    return points


def wrap_cn(text: str, width: int) -> list[str]:
    if len(text) <= width:
        return [text]
    return textwrap.wrap(text, width=width, break_long_words=True, replace_whitespace=False)


def draw_chart(entries: list[dict], output: Path) -> None:
    width, height = 2200, 1400
    image = Image.new("RGBA", (width, height), "#F8FAFC")
    draw = ImageDraw.Draw(image)

    title_font = font(50, True)
    subtitle_font = font(25)
    section_font = font(31, True)
    label_font = font(24, True)
    body_font = font(22)
    small_font = font(19)
    tiny_font = font(16)

    colors = {
        "茶树枝-40目": "#4F46E5",
        "茶树枝-60目": "#0F766E",
        "茶树枝-80目": "#0284C7",
        "杨梅枝-40目": "#F59E0B",
        "杨梅枝-60目": "#E11D48",
        "杨梅枝-80目": "#7C3AED",
    }
    fallback = ["#2563EB", "#16A34A", "#EA580C", "#9333EA", "#0D9488", "#BE123C"]
    for i, entry in enumerate(entries):
        colors.setdefault(entry["sample"], fallback[i % len(fallback)])

    sorted_entries = sorted(entries, key=lambda item: item.get("rank") or 999)
    best = min(entries, key=lambda item: item.get("rank") or 999)

    draw.text((90, 55), "烟熏液风味感官图", font=title_font, fill="#0F172A")
    draw.text(
        (92, 122),
        "五项感官评分为20分制；焦味为焦糊感受控评分，高分表示更干净、更协调。",
        font=subtitle_font,
        fill="#475569",
    )
    draw.line((90, 180, 2110, 180), fill="#CBD5E1", width=2)

    center = (610, 675)
    radius = 405
    max_value = 20

    draw.text((100, 220), "五维感官雷达图", font=section_font, fill="#111827")
    draw.text((100, 262), "分值越靠外，偏好/协调度越高", font=small_font, fill="#64748B")

    # Radar grid
    for ring in [5, 10, 15, 20]:
        pts = polygon_points(center, radius, [ring] * len(METRICS), max_value)
        draw.line(pts + [pts[0]], fill="#CBD5E1", width=2 if ring == 20 else 1)
        draw.text((center[0] + 10, center[1] - radius * ring / max_value - 11), str(ring), font=tiny_font, fill="#64748B")

    outer = polygon_points(center, radius, [20] * len(METRICS), max_value)
    for point in outer:
        draw.line((center[0], center[1], point[0], point[1]), fill="#E2E8F0", width=1)

    for i, metric in enumerate(METRICS):
        angle = math.radians(-90 + i * 360 / len(METRICS))
        x = center[0] + math.cos(angle) * (radius + 72)
        y = center[1] + math.sin(angle) * (radius + 55)
        draw_centered(draw, (x, y), metric, label_font, "#1E293B")

    # Draw all non-best profiles first, then highlight the first-ranked profile.
    radar_order = [e for e in entries if e["sample"] != best["sample"]] + [best]
    for entry in radar_order:
        values = [entry[metric] for metric in METRICS]
        pts = polygon_points(center, radius, values, max_value)
        color = colors[entry["sample"]]
        overlay = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        odraw = ImageDraw.Draw(overlay)
        alpha = 58 if entry["sample"] == best["sample"] else 24
        line_width = 8 if entry["sample"] == best["sample"] else 4
        rgba = tuple(int(color.lstrip("#")[j : j + 2], 16) for j in (0, 2, 4))
        odraw.polygon(pts, fill=(*rgba, alpha))
        odraw.line(pts + [pts[0]], fill=(*rgba, 230), width=line_width, joint="curve")
        for point in pts:
            odraw.ellipse((point[0] - 5, point[1] - 5, point[0] + 5, point[1] + 5), fill=(*rgba, 255))
        image.alpha_composite(overlay)
        draw = ImageDraw.Draw(image)

    # Legend
    legend_y = 1120
    legend_x = 110
    col_gap = 365
    row_gap = 55
    for i, entry in enumerate(sorted(entries, key=lambda item: item["sample"])):
        col = i // 3
        row = i % 3
        x = legend_x + col * col_gap
        y = legend_y + row * row_gap
        color = colors[entry["sample"]]
        rounded(draw, (x, y + 5, x + 32, y + 27), 6, color)
        label = f"{entry['sample']}  {entry['total']:.1f}分"
        draw.text((x + 45, y), label, font=body_font, fill="#1F2937")

    # Ranking bars
    panel_x = 1175
    draw.line((1115, 235, 1115, 1240), fill="#CBD5E1", width=2)
    draw.text((panel_x, 220), "综合表现排名", font=section_font, fill="#111827")
    draw.text((panel_x, 262), "条形为总分；右侧同时标注电烤适配指数", font=small_font, fill="#64748B")

    bar_x = panel_x + 195
    bar_w = 620
    bar_h = 34
    row_y = 330
    row_h = 135
    for entry in sorted_entries:
        y = row_y + (entry["rank"] - 1) * row_h
        color = colors[entry["sample"]]
        badge = f"#{entry['rank']}"
        rounded(draw, (panel_x, y + 3, panel_x + 58, y + 37), 12, "#E2E8F0")
        draw_centered(draw, (panel_x + 29, y + 20), badge, small_font, "#334155")
        draw.text((panel_x + 72, y), entry["sample"], font=label_font, fill="#0F172A")

        rounded(draw, (bar_x, y + 4, bar_x + bar_w, y + 4 + bar_h), 14, "#E5E7EB")
        fill_w = max(2, int(bar_w * entry["total"] / 100))
        rounded(draw, (bar_x, y + 4, bar_x + fill_w, y + 4 + bar_h), 14, color)
        draw.text((bar_x + bar_w + 20, y + 1), f"{entry['total']:.1f}分", font=body_font, fill="#111827")
        draw.text((bar_x + bar_w + 20, y + 32), f"指数 {entry['index']:.1f}", font=small_font, fill="#64748B")

        advice = entry.get("advice", "")
        if advice:
            for line_no, line in enumerate(wrap_cn(advice, 28)[:2]):
                draw.text((panel_x + 72, y + 52 + line_no * 27), line, font=small_font, fill="#475569")

    # Best-sample callout
    callout_y = 1195
    rounded(draw, (panel_x, callout_y, panel_x + 910, callout_y + 88), 18, "#FFF1F2", outline="#FDA4AF", width=2)
    draw.text((panel_x + 24, callout_y + 18), "推荐首选", font=label_font, fill="#9F1239")
    draw.text(
        (panel_x + 145, callout_y + 18),
        f"{best['sample']}：{best['total']:.1f}分，五项指标整体最均衡。",
        font=body_font,
        fill="#334155",
    )

    # Save at high quality.
    output.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(output, "PNG", optimize=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    entries = load_entries(args.input)
    draw_chart(entries, args.output)


if __name__ == "__main__":
    main()
