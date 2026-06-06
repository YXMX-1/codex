# Codex Tools

This repository contains small local utilities created with Codex.

## Contents

- `photo_editor.py` - command-line image editor for resize, crop, rotation, color adjustment, blur, grayscale, auto-contrast, watermarking, and export quality.
- `tools/build_sensory_chart.mjs` - builds sensory-chart workbook, PNG preview, and SVG report assets from a source Excel workbook.
- `tools/draw_sensory_chart.py` - renders a Chinese SVG vector sensory chart from an Excel workbook.
- `outputs/sensory_chart/` - generated sensory-chart output files.

## Setup

Install the Python dependency:

```powershell
python -m pip install -r requirements.txt
```

If `python` is not available on Windows, install Python first or run the scripts from an environment that already has Python and Pillow.

## Photo Editor

Basic usage:

```powershell
python photo_editor.py input.jpg -o output.jpg
```

Examples:

```powershell
python photo_editor.py input.jpg -o resized.jpg --resize 1200x
python photo_editor.py input.jpg -o cropped.jpg --crop 100,80,800,600
python photo_editor.py input.jpg -o edited.jpg --brightness 1.1 --contrast 1.2 --sharpness 1.15
python photo_editor.py input.jpg -o watermarked.jpg --watermark "YXMX-1" --watermark-position bottom-right
```

Useful options:

- `--resize WIDTHxHEIGHT`, `WIDTHx`, or `xHEIGHT`
- `--crop x,y,width,height`
- `--rotate degrees`
- `--brightness`, `--contrast`, `--saturation`, `--sharpness`
- `--blur radius`
- `--grayscale`
- `--auto-contrast`
- `--watermark text`
- `--quality 1-100`

## Sensory Chart Outputs

Existing generated files are stored in:

```text
outputs/sensory_chart/
```

The directory includes PNG, SVG, TIF, and XLSX chart artifacts.

Regenerate the SVG vector chart from the source workbook:

```powershell
python tools/draw_sensory_chart.py "C:\Users\23238\Downloads\烟熏液风味模拟评价_茶树杨梅_粒度.xlsx" outputs\sensory_chart\sensory_chart_teatree_yangmei.svg
```

## Git Notes

This repository ignores local dependency folders and the portable Git runtime:

- `node_modules/`
- `tools/MinGit/`
- `tools/*.zip`
