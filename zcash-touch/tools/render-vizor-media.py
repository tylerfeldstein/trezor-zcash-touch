"""Put the Vizor app and the device next to each other: <recordings> <output directory>"""

import importlib
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

device = importlib.import_module("render-media")

HEIGHT = 742
GAP = 44
RADIUS = 14
STEP_MS = 2600
COLORS = 255
# name of the step, picture of the app, screen of the device
SETUP = (
    ("app-pick", "app-pick-ledger", "app-home-device"),
    ("app-connect", "app-connect", "app-home-device"),
    ("app-add", "app-approve", "app-add-device"),
    ("app-name", "app-name", "app-home-device"),
    ("app-home", "app-home", "app-home-device"),
    ("app-receive", "app-receive", "app-receive-device-text"),
)
PAYMENT = (
    ("app-send", "app-send", "app-home-device"),
    ("app-review", "app-review", "app-home-device"),
    ("app-check", "app-sign", "app-send-device-address"),
    ("app-amount", "app-sign", "app-send-device-amount"),
    ("app-memo", "app-sign", "app-send-device-memo"),
    ("app-total", "app-sign", "app-send-device-total"),
    ("app-sent", "app-sent", "app-home-device"),
    ("app-done", "app-done", "app-home-device"),
)
ANIMATIONS = {"app-setup": SETUP, "app-payment": PAYMENT}


def window(path: Path) -> Image.Image:
    image = Image.open(path).convert("RGBA")
    height = round(HEIGHT * 0.9)
    image = image.resize((round(image.width * height / image.height), height))
    mask = Image.new("L", image.size, 0)
    corners = (0, 0, image.width - 1, image.height - 1)
    ImageDraw.Draw(mask).rounded_rectangle(corners, RADIUS, fill=255)
    image.putalpha(mask)
    ImageDraw.Draw(image).rounded_rectangle(corners, RADIUS, outline=(72, 76, 84, 255))
    return image


def screens(raw: Path) -> "dict[str, Path]":
    result = {}
    for shots in raw.glob("*/shots.json"):
        for name, file in json.loads(shots.read_text()):
            result[name] = shots.parent / file
    return result


def main(raw: Path, out: Path) -> None:
    for old in (*out.glob("app-*.png"), *out.glob("app-*.gif")):
        old.unlink()
    recorded = screens(raw)
    for animation, steps in ANIMATIONS.items():
        frames = []
        for name, app, screen in steps:
            left = window(raw / "app" / f"{app}.png")
            right = device.frame(Image.open(recorded[screen]))
            size = (left.width + GAP + right.width, HEIGHT)
            image = Image.new("RGBA", size, (0, 0, 0, 0))
            image.paste(left, (0, (HEIGHT - left.height) // 2))
            image.paste(right, (left.width + GAP, 0))
            image.save(out / f"{name}.png", optimize=True)
            frames.append(device._quantize(image, COLORS))
        frames[0].save(
            out / f"{animation}.gif",
            save_all=True,
            append_images=frames[1:],
            duration=STEP_MS,
            loop=0,
            transparency=COLORS,
            disposal=2,
        )


main(Path(sys.argv[1]), Path(sys.argv[2]))
