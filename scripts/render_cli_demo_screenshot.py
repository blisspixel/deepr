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

    title = "deepr  -  $0 local practitioner loop, TKG promotion, and $5 monthly ceiling"
    draw.text((W // 2 - 255, 14), title, fill=DIM, font=font_title)

    lines: list[tuple[str, tuple[int, int, int], bool]] = [
        ("$ deepr capacity readiness", FG, False),
        ("  Text generation:  exercised (backend=llama_cpp, model=qwen4-35b-a3b-local, $0.00)", GREEN, True),
        ("  Text-to-image:    unconfigured (backend=none)", YELLOW, False),
        ("", FG, False),
        ('$ deepr expert memory-status "Rust Systems Programming"', FG, False),
        ("  === Memory Lifecycle: Rust Systems Programming ===", CYAN, True),
        ("  Retained Corpus:      present (3 sources, SHA-256 verified)", FG, False),
        ("  Draft Brief & Study:  present (study_fingerprint=matched)", GREEN, False),
        ("  Draft Evidence Graph: present (2 positions -> 2 findings -> 3 sources)", BLUE, True),
        ("  Canonical TKG:        populated (2 beliefs, 3 edges: contradicts/supports)", GREEN, True),
        ("", FG, False),
        ('$ deepr expert promote-beliefs "Rust Systems Programming" --apply', FG, False),
        ("  Promoted canonical TKG ($0.00): beliefs_added=2, edges_added=3, skipped=0", GREEN, False),
        ("", FG, False),
        ('$ deepr expert reflect-outcomes "Rust Systems Programming" --stage-playbooks', FG, False),
        ("  Outcome reflection ($0.00): active=2 (failed=1, succeeded=1), alerts=1", BLUE, True),
        ("  Staged draft playbooks: 1 (Incident RS-204 counterexample; review-gated)", GREEN, False),
        ("", FG, False),
        ("$ deepr budget status", FG, False),
        ("  === Budget Status ===", CYAN, True),
        ("  Settled this month: $0.00  |  Active durable holds: $0.00", GREEN, False),
        ("  Mode: Paid API frozen (provider account controls required before metered dispatch)", YELLOW, True),
        ("  Configured monthly ceiling: $5.00  |  Effective ceiling: $0.00", FG, True),
        ("  Local Ollama and pinned native llama.cpp execute at $0.00 marginal cost.", DIM, False),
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
