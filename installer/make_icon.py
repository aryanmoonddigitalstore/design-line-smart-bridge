"""Generate crisp multi-resolution Windows `.ico` emblem for Design Line Smart Bridge."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw


def generate_bridge_icon(out_ico: Path) -> Path:
    size = 512
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded emerald-green background tile
    pad = 24
    radius = 96
    draw.rounded_rectangle([pad, pad, size - pad, size - pad], radius=radius, fill=(15, 81, 50, 255))
    # Subtle lighter inner highlight band
    draw.rounded_rectangle([pad + 14, pad + 14, size - pad - 14, size - pad - 14], radius=radius - 12, outline=(45, 212, 191, 90), width=6)

    white = (255, 255, 255, 255)
    mint = (167, 243, 208, 255)

    # Main arch curve (above deck)
    arch_box = [96, 132, size - 96, 420]
    draw.arc(arch_box, start=180, end=360, fill=white, width=22)

    # Vertical hangers from arch down to deck
    deck_y = 298
    for hx in (156, 206, 256, 306, 356):
        # Compute ellipse y on arch_box
        rx = (arch_box[2] - arch_box[0]) / 2.0
        ry = (arch_box[3] - arch_box[1]) / 2.0
        cx = (arch_box[0] + arch_box[2]) / 2.0
        cy = (arch_box[1] + arch_box[3]) / 2.0
        dx = (hx - cx) / rx
        if abs(dx) < 0.98:
            hy = cy - ry * ((1.0 - dx * dx) ** 0.5)
            draw.line([(hx, int(hy) + 6), (hx, deck_y)], fill=mint, width=10)

    # Bridge Deck Girder (bold crisp horizontal bar)
    draw.rounded_rectangle([72, deck_y, size - 72, deck_y + 30], radius=10, fill=white)

    # Twin Piers + Footings
    for px in (148, size - 148):
        draw.rounded_rectangle([px - 18, deck_y + 26, px + 18, 418], radius=6, fill=white)
        draw.rounded_rectangle([px - 36, 404, px + 36, 426], radius=6, fill=mint)

    # Subtle water wave line below piers
    draw.rounded_rectangle([88, 434, size - 88, 446], radius=6, fill=(94, 234, 212, 180))

    out_ico.parent.mkdir(parents=True, exist_ok=True)
    img.save(
        out_ico,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )
    return out_ico


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    out = generate_bridge_icon(root / "assets" / "app_icon.ico")
    print(f"ICON_GENERATED: {out} ({out.stat().st_size} bytes)")
