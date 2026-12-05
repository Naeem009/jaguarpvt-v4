"""Make opaque white (or black) logo canvases transparent.

Flood-fills from the image edges so enclosed artwork (white letters inside a
badge, oceans inside a globe) stays intact.
"""

from collections import deque
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CUSTOMERS = ROOT / "public" / "logos" / "customers"
PARTNERS = ROOT / "public" / "logos" / "partners"

# Newest uploads that are still opaque white rectangles.
TARGETS = [
    CUSTOMERS / "warner-music-group.png",
    CUSTOMERS / "universal music.png",
    CUSTOMERS / "sony-music-group.png",
    CUSTOMERS / "french-connection.png",
    CUSTOMERS / "fcuk.png",
]


def luminance(r: int, g: int, b: int) -> float:
    return 0.299 * r + 0.587 * g + 0.114 * b


def chroma(r: int, g: int, b: int) -> int:
    return max(r, g, b) - min(r, g, b)


def is_white_matte(r: int, g: int, b: int, a: int) -> bool:
    return a > 0 and luminance(r, g, b) >= 245 and chroma(r, g, b) <= 12


def is_black_matte(r: int, g: int, b: int, a: int) -> bool:
    return a > 0 and luminance(r, g, b) <= 12 and chroma(r, g, b) <= 12


def flood_knockout(img: Image.Image, matcher) -> Image.Image:
    rgba = img.convert("RGBA")
    width, height = rgba.size
    pixels = list(rgba.getdata())

    def idx(x: int, y: int) -> int:
        return y * width + x

    visited = [False] * len(pixels)
    queue: deque[tuple[int, int]] = deque()

    edge = []
    for x in range(width):
        edge.append((x, 0))
        edge.append((x, height - 1))
    for y in range(height):
        edge.append((0, y))
        edge.append((width - 1, y))

    for x, y in edge:
        i = idx(x, y)
        if visited[i]:
            continue
        r, g, b, a = pixels[i]
        if matcher(r, g, b, a):
            visited[i] = True
            queue.append((x, y))

    while queue:
        x, y = queue.popleft()
        i = idx(x, y)
        r, g, b, _a = pixels[i]
        pixels[i] = (r, g, b, 0)
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if nx < 0 or ny < 0 or nx >= width or ny >= height:
                continue
            ni = idx(nx, ny)
            if visited[ni]:
                continue
            nr, ng, nb, na = pixels[ni]
            if matcher(nr, ng, nb, na):
                visited[ni] = True
                queue.append((nx, ny))

    rgba.putdata(pixels)
    return punch_enclosed_white(rgba)


def punch_enclosed_white(img: Image.Image) -> Image.Image:
    """Clear leftover white counters (O, A, R) after the edge flood-fill."""
    rgba = img.convert("RGBA")
    pixels = list(rgba.getdata())
    cleaned = []
    for r, g, b, a in pixels:
        if is_white_matte(r, g, b, a):
            cleaned.append((r, g, b, 0))
        else:
            cleaned.append((r, g, b, a))
    rgba.putdata(cleaned)
    return rgba


def crop_with_padding(img: Image.Image, padding_ratio: float = 0.06) -> Image.Image:
    bbox = img.getbbox()
    if bbox is None:
        raise RuntimeError("No logo pixels left after knockout.")
    cropped = img.crop(bbox)
    pad = max(8, int(max(cropped.size) * padding_ratio))
    canvas = Image.new("RGBA", (cropped.size[0] + pad * 2, cropped.size[1] + pad * 2), (0, 0, 0, 0))
    canvas.paste(cropped, (pad, pad), cropped)
    return canvas


def process(path: Path) -> None:
    source = Image.open(path)
    sample = source.convert("RGBA").getpixel((0, 0))
    r, g, b, a = sample
    matcher = is_black_matte if luminance(r, g, b) < 40 and a > 0 else is_white_matte
    cleaned = crop_with_padding(flood_knockout(source, matcher))
    cleaned.save(path, optimize=True)
    trans = sum(1 for px in cleaned.getdata() if px[3] < 10)
    print(f"{path.name}: {cleaned.size[0]}x{cleaned.size[1]}  transparent={100 * trans / (cleaned.size[0] * cleaned.size[1]):.1f}%")


def main() -> None:
    for path in TARGETS:
        if not path.exists():
            print(f"skip missing {path}")
            continue
        process(path)


if __name__ == "__main__":
    main()
