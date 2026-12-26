"""Render the README CLI walkthrough for $0 local-first capacity and $5 spend ceilings."""

from __future__ import annotations

from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError as exc:  # pragma: no cover - developer tooling only
    raise SystemExit(
        "Pillow is required to render README CLI screenshots. Install with: uv pip install pillow"
    ) from exc

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "cli-demo.png"

W, H = 1320, 860
TITLEBAR_H = 36
PAD_X, PAD_Y = 22, 14
LINE_H = 19

BG = (18, 18, 20)
TITLE_BG = (32, 32, 36)
BORDER = (48, 48, 54)
FG = (220, 220, 224)
DIM = (140, 140, 148)
CYAN = (100, 200, 220)
GREEN = (110, 200, 140)
YELLOW = (220, 190, 100)
BLUE = (140, 170, 240)


def _font(name: str, size: int) -> ImageFont.ImageFont:
    path = Path("C:/Windows/Fonts") / name
    if path.exists():
        return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def main() -> None:
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([8, 8, W - 9, H - 9], radius=14, outline=BORDER, width=2, fill=BG)
    draw.rounded_rectangle([8, 8, W - 9, 8 + TITLEBAR_H], radius=14, fill=TITLE_BG)
    draw.rectangle([8, 8 + TITLEBAR_H - 14, W - 9, 8 + TITLEBAR_H], fill=TITLE_BG)

    for i, color in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        x = 28 + i * 20
        draw.ellipse([x, 18, x + 12, 30], fill=color)

    font_title = _font("segoeui.ttf", 14)
    font = _font("consola.ttf", 14)
    font_bold = _font("consolab.ttf", 14)

    title = "deepr  -  $0 local-first capacity, memory separation, and $5 monthly ceiling"
    draw.text((W // 2 - 225, 14), title, fill=DIM, font=font_title)

    lines: list[tuple[str, tuple[int, int, int], bool]] = [
        ("PS C:\\GitHub\\deepr> deepr capacity readiness", FG, False),
        ("", FG, False),
        ("  Text generation:  exercised (backend=llama_cpp, model=Qwen4-35B-A3B-UD-IQ4_XS)", GREEN, True),
        ("  Text-to-image:    unconfigured (backend=none)", YELLOW, False),
        ("    Image note: No local image backend attested; text readiness never implies image generation.", DIM, False),
        ("", FG, False),
        ("PS C:\\GitHub\\deepr> deepr expert memory-status \"Distributed Systems Strategist\"", FG, False),
        ("", FG, False),
        ("  === Memory Lifecycle: Distributed Systems Strategist ===", CYAN, True),
        ("  Retained Corpus:      present (18 sources, 142,810 bytes)", FG, False),
        ("  Draft Brief:          present (binding=matched)", GREEN, False),
        ("  Draft Evidence Graph: present (31 nodes, 44 edges, is_canonical_tkg=False)", BLUE, True),
        ("  Canonical TKG:        populated (4 active, 2 archived, 3 edges)", GREEN, True),
        ("  Derived Wiki:         present (authored_notes_preserved=True)", FG, False),
        ("", FG, False),
        ("PS C:\\GitHub\\deepr> deepr budget status", FG, False),
        ("", FG, False),
        ("  === Budget Status ===", CYAN, True),
        ("  Settled this month: $0.00", GREEN, False),
        ("  Active durable holds: $0.00", GREEN, False),
        ("  Mode: Paid API frozen (provider account controls required before metered dispatch)", YELLOW, True),
        ("  Configured monthly ceiling: $5.00", FG, True),
        ("  Effective monthly ceiling: $0.00", YELLOW, True),
        ("  Local Ollama and pinned native llama.cpp inference execute at $0.00 margin cost.", DIM, False),
        ("", FG, False),
        ("PS C:\\GitHub\\deepr> _", FG, False),
    ]

    y = 8 + TITLEBAR_H + PAD_Y
    for text, color, bold in lines:
        f = font_bold if bold else font
        # Soft wrap long lines
        if len(text) > 108:
            chunk = text
            while chunk:
                piece = chunk[:108]
                draw.text((PAD_X + 8, y), piece, fill=color, font=f)
                y += LINE_H
                chunk = chunk[108:]
                if chunk:
                    chunk = "    " + chunk
            continue
        draw.text((PAD_X + 8, y), text, fill=color, font=f)
        y += LINE_H
        if y > H - 28:
            break

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT, "PNG", optimize=True)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
