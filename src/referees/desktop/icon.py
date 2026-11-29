"""Draw the app icon (a yellow and a red card on the Floodlight background) as a .ico file.

Pure Python (zlib + struct), so no image library is needed.
Run: `uv run python -m referees.desktop.icon` -> desktop/referees.ico
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

from referees.config import PROJECT_ROOT

ICON_FILE = PROJECT_ROOT / "desktop" / "referees.ico"
BG = (0x0D, 0x11, 0x17)
YELLOW = (0xF2, 0xC2, 0x30)
RED = (0xE5, 0x48, 0x4D)
# Shapes on a 0..1 square: (x0, y0, x1, y1, corner radius, colour), drawn in order.
SHAPES = [
    (0.0, 0.0, 1.0, 1.0, 0.2, BG),
    (0.2, 0.2, 0.52, 0.72, 0.05, YELLOW),
    (0.46, 0.3, 0.78, 0.82, 0.05, RED),
]


def _inside(x: float, y: float, shape) -> bool:
    x0, y0, x1, y1, r, _ = shape
    if not (x0 <= x <= x1 and y0 <= y <= y1):
        return False
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def pixels(size: int, samples: int = 4) -> bytes:
    """RGBA rows, each pixel averaged over samples x samples points (smooth edges)."""
    out = bytearray()
    n = samples * samples
    for py in range(size):
        out.append(0)  # PNG filter type "none" for this row
        for px in range(size):
            acc = [0, 0, 0, 0]
            for sy in range(samples):
                for sx in range(samples):
                    x = (px + (sx + 0.5) / samples) / size
                    y = (py + (sy + 0.5) / samples) / size
                    colour = None
                    for shape in SHAPES:
                        if _inside(x, y, shape):
                            colour = shape[5]
                    if colour:
                        acc[0] += colour[0]
                        acc[1] += colour[1]
                        acc[2] += colour[2]
                        acc[3] += 255
            a = acc[3]
            out += bytes(
                [
                    acc[0] * 255 // a if a else 0,
                    acc[1] * 255 // a if a else 0,
                    acc[2] * 255 // a if a else 0,
                    a // n,
                ]
            )
    return bytes(out)


def png(size: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data))
        )

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)  # 8-bit RGBA
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(pixels(size), 9))
        + chunk(b"IEND", b"")
    )


def ico(sizes=(16, 24, 32, 48, 64, 256)) -> bytes:
    images = [png(s) for s in sizes]
    head = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b""
    for s, data in zip(sizes, images):
        entries += struct.pack(
            "<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(data), offset
        )
        offset += len(data)
    return head + entries + b"".join(images)


def write(path: Path = ICON_FILE) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(ico())
    return path


if __name__ == "__main__":
    print(write())
