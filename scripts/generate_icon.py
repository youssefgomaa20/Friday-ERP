# -*- coding: utf-8 -*-
"""Generate a multi-resolution Windows .ico file from the official Friday ERP logo."""
import os
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter


def _rounded_mask(size, radius):
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    return mask


def _prepare_base_icon(logo_path, size=512):
    src = Image.open(logo_path).convert("RGBA")
    # Crop slightly inward to give the 3D Friday wordmark stronger presence at small icon sizes
    w, h = src.size
    crop_x = int(w * 0.04)
    crop_top = int(h * 0.06)
    crop_bot = int(h * 0.94)
    cropped = src.crop((crop_x, crop_top, w - crop_x, crop_bot))
    base = cropped.resize((size, size), Image.Resampling.LANCZOS)

    # Apply rounded squircle alpha mask so corners are transparent on Windows Desktop
    pad = int(size * 0.03)
    inner_size = size - 2 * pad
    inner = base.resize((inner_size, inner_size), Image.Resampling.LANCZOS)
    mask = _rounded_mask(inner_size, int(inner_size * 0.22))

    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(inner, (pad, pad), mask)

    # Subtle crisp edge ring matching the Friday gold/cyan palette
    ring = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    rdraw = ImageDraw.Draw(ring)
    rdraw.rounded_rectangle(
        [pad, pad, size - pad - 1, size - pad - 1],
        radius=int(inner_size * 0.22),
        outline=(255, 197, 49, 120),
        width=max(2, size // 128),
    )
    return Image.alpha_composite(canvas, ring)


def create_erp_icon(out_path, logo_path=None):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if logo_path is None:
        logo_path = os.path.join(root, "app", "static", "icon-512.png")
    if not os.path.isfile(logo_path):
        raise FileNotFoundError(f"Official logo not found: {logo_path}")

    base = _prepare_base_icon(logo_path, 512)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    frames = []
    for s in sizes:
        img = base.resize((s, s), Image.Resampling.LANCZOS)
        if s <= 48:
            img = img.filter(ImageFilter.UnsharpMask(radius=0.8, percent=120, threshold=2))
            img = ImageEnhance.Contrast(img).enhance(1.06)
        frames.append(img)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    # Save multi-resolution ICO (Pillow embeds append_images into the ICO directory)
    frames[-1].save(
        out_path,
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=frames[:-1],
    )
    return out_path


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    app_ico = os.path.join(root, "assets", "icons", "application.ico")
    erp_ico = os.path.join(root, "assets", "icons", "erp.ico")
    create_erp_icon(app_ico)
    create_erp_icon(erp_ico)
    print(f"Generated icon: {app_ico} ({os.path.getsize(app_ico)} bytes)")
    print(f"Generated icon: {erp_ico} ({os.path.getsize(erp_ico)} bytes)")
