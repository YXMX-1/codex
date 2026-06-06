from __future__ import annotations

import argparse
import sys
from pathlib import Path


def parse_resize(value: str) -> tuple[int | None, int | None]:
    if "x" not in value.lower():
        raise argparse.ArgumentTypeError("Resize must look like 800x600, 800x, or x600.")

    width_text, height_text = value.lower().split("x", 1)
    width = int(width_text) if width_text else None
    height = int(height_text) if height_text else None

    if width is None and height is None:
        raise argparse.ArgumentTypeError("Resize needs at least one dimension.")
    if width is not None and width <= 0:
        raise argparse.ArgumentTypeError("Resize width must be greater than 0.")
    if height is not None and height <= 0:
        raise argparse.ArgumentTypeError("Resize height must be greater than 0.")

    return width, height


def parse_crop(value: str) -> tuple[int, int, int, int]:
    try:
        x, y, width, height = [int(part.strip()) for part in value.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Crop must look like x,y,width,height.") from exc

    if width <= 0 or height <= 0:
        raise argparse.ArgumentTypeError("Crop width and height must be greater than 0.")

    return x, y, width, height


def parse_position(value: str) -> str:
    allowed = {
        "top-left",
        "top-right",
        "bottom-left",
        "bottom-right",
        "center",
    }
    if value not in allowed:
        raise argparse.ArgumentTypeError(f"Position must be one of: {', '.join(sorted(allowed))}.")
    return value


def default_output_path(input_path: Path) -> Path:
    suffix = input_path.suffix or ".jpg"
    return input_path.with_name(f"{input_path.stem}_edited{suffix}")


def import_pillow():
    try:
        from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
    except ImportError:
        print("Missing dependency: Pillow", file=sys.stderr)
        print("Install it with: python -m pip install pillow", file=sys.stderr)
        raise SystemExit(1)

    return Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps


def fit_resize(image, size: tuple[int | None, int | None], Image):
    width, height = size
    current_width, current_height = image.size

    if width is None:
        ratio = height / current_height
        width = round(current_width * ratio)
    elif height is None:
        ratio = width / current_width
        height = round(current_height * ratio)

    return image.resize((width, height), Image.Resampling.LANCZOS)


def crop_image(image, crop: tuple[int, int, int, int]):
    x, y, width, height = crop
    return image.crop((x, y, x + width, y + height))


def clamp(value: int, minimum: int, maximum: int) -> int:
    return max(minimum, min(value, maximum))


def watermark_position(
    image_size: tuple[int, int],
    text_size: tuple[int, int],
    position: str,
    padding: int,
) -> tuple[int, int]:
    image_width, image_height = image_size
    text_width, text_height = text_size

    if position == "top-left":
        return padding, padding
    if position == "top-right":
        return image_width - text_width - padding, padding
    if position == "bottom-left":
        return padding, image_height - text_height - padding
    if position == "bottom-right":
        return image_width - text_width - padding, image_height - text_height - padding

    return (image_width - text_width) // 2, (image_height - text_height) // 2


def add_watermark(image, text: str, position: str, opacity: int, ImageDraw, ImageFont):
    opacity = clamp(opacity, 0, 255)
    base = image.convert("RGBA")
    overlay = base.copy()
    draw = ImageDraw.Draw(overlay)

    font = ImageFont.load_default(size=28)
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    padding = max(16, round(min(base.size) * 0.025))
    x, y = watermark_position(base.size, (text_width, text_height), position, padding)

    shadow = (0, 0, 0, clamp(opacity + 40, 0, 255))
    fill = (255, 255, 255, opacity)
    draw.text((x + 2, y + 2), text, font=font, fill=shadow)
    draw.text((x, y), text, font=font, fill=fill)

    return overlay


def save_image(image, output_path: Path, quality: int):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = output_path.suffix.lower()

    if suffix in {".jpg", ".jpeg"} and image.mode in {"RGBA", "LA", "P"}:
        image = image.convert("RGB")

    image.save(output_path, quality=clamp(quality, 1, 100))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Simple photo editor for brightness, contrast, crop, resize, watermark, and more.",
    )
    parser.add_argument("input", type=Path, help="Input image path.")
    parser.add_argument("-o", "--output", type=Path, help="Output image path.")
    parser.add_argument("--brightness", type=float, default=1.0, help="Brightness multiplier. Default: 1.0")
    parser.add_argument("--contrast", type=float, default=1.0, help="Contrast multiplier. Default: 1.0")
    parser.add_argument("--saturation", type=float, default=1.0, help="Color multiplier. Default: 1.0")
    parser.add_argument("--sharpness", type=float, default=1.0, help="Sharpness multiplier. Default: 1.0")
    parser.add_argument("--blur", type=float, default=0.0, help="Gaussian blur radius. Default: 0")
    parser.add_argument("--rotate", type=float, default=0.0, help="Rotate degrees counterclockwise. Default: 0")
    parser.add_argument("--crop", type=parse_crop, help="Crop rectangle as x,y,width,height.")
    parser.add_argument("--resize", type=parse_resize, help="Resize to WIDTHxHEIGHT, WIDTHx, or xHEIGHT.")
    parser.add_argument("--grayscale", action="store_true", help="Convert image to grayscale.")
    parser.add_argument("--auto-contrast", action="store_true", help="Apply automatic contrast adjustment.")
    parser.add_argument("--watermark", help="Watermark text.")
    parser.add_argument(
        "--watermark-position",
        type=parse_position,
        default="bottom-right",
        help="Watermark position. Default: bottom-right",
    )
    parser.add_argument("--watermark-opacity", type=int, default=190, help="Watermark opacity 0-255.")
    parser.add_argument("--quality", type=int, default=92, help="Save quality 1-100. Default: 92")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if not args.input.exists():
        parser.error(f"Input image does not exist: {args.input}")

    Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps = import_pillow()

    image = Image.open(args.input)
    image = ImageOps.exif_transpose(image)

    if args.crop:
        image = crop_image(image, args.crop)
    if args.resize:
        image = fit_resize(image, args.resize, Image)
    if args.rotate:
        image = image.rotate(args.rotate, expand=True)
    if args.grayscale:
        image = ImageOps.grayscale(image)
    if args.auto_contrast:
        image = ImageOps.autocontrast(image)
    if args.brightness != 1.0:
        image = ImageEnhance.Brightness(image).enhance(args.brightness)
    if args.contrast != 1.0:
        image = ImageEnhance.Contrast(image).enhance(args.contrast)
    if args.saturation != 1.0:
        image = ImageEnhance.Color(image).enhance(args.saturation)
    if args.sharpness != 1.0:
        image = ImageEnhance.Sharpness(image).enhance(args.sharpness)
    if args.blur > 0:
        image = image.filter(ImageFilter.GaussianBlur(args.blur))
    if args.watermark:
        image = add_watermark(
            image,
            args.watermark,
            args.watermark_position,
            args.watermark_opacity,
            ImageDraw,
            ImageFont,
        )

    output_path = args.output or default_output_path(args.input)
    save_image(image, output_path, args.quality)
    print(f"Saved edited image to: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
