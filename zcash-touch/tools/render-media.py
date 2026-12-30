"""Turn recorded scenes into pictures of the device and GIFs. Called by make-media.sh."""

import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

# Trezor's drawing of the Safe 7 for the emulator, with a hole for the screen
DEVICE = Path(__file__).parents[2] / "core/embed/models/T3W1/foreground_T3W1.png"
SCREEN_AT = (107, 53)  # TOUCH_OFFSET_X and TOUCH_OFFSET_Y in boards/t3w1-unix.h
PADDING = 6
# Trezor's logo is left out, because this is not their firmware.
LOGO = (272, 654, 320, 718)
# The metal is almost black in the drawing. This makes it charcoal, as the real one.
METAL = 125
METAL_CURVE = 24
# scenes which also become an animation
GIFS = (
    "create-wallet",
    "restore-wallet",
    "pair-usb",
    "pair-bluetooth",
    "settings",
    "wallets",
    "zcash",
    "post-quantum",
    "send",
    "passphrase",
    "vizor",
)
SHOT_MS = 1500
STEP_MS = 280
TRANSPARENT = 128  # index of the color, after those of the picture


def _remove_logo(drawing: Image.Image) -> None:
    """Continue the metal next to the logo across it."""
    left, top, right, bottom = LOGO
    strips = [drawing.crop((x, top, x + 1, bottom)) for x in (left, right)]
    start, end = (strip.resize((right - left, bottom - top)) for strip in strips)
    ramp = Image.linear_gradient("L").rotate(90).resize(start.size)
    drawing.paste(Image.composite(end, start, ramp), (left, top))


def _load_device() -> tuple[Image.Image, Image.Image]:
    """Returns the body with a hole for the screen, and the silhouette of the device."""
    drawing = Image.open(DEVICE).convert("RGBA")
    _remove_logo(drawing)
    red, green, blue, hole = drawing.split()

    # The background is light, the device is dark. In between are smooth edges.
    light = red.getpixel((0, 0))
    outside = red.point(lambda v: 128 * (v > light - 10))
    for corner in ((0, 0), (red.width - 1, 0)):
        ImageDraw.floodfill(outside, corner, 255)
    outside = outside.point(lambda v: 255 * (v == 255))
    near = outside.filter(ImageFilter.MaxFilter(5))
    fade = red.point(lambda v: 255 - min(255, max(0, v - 30) * 255 // (light - 30)))
    solid = Image.new("L", red.size, 255)
    silhouette = Image.composite(fade, solid, near)

    metal = [
        channel.point(lambda v: int(METAL * (1 - math.exp(-v / METAL_CURVE))))
        for channel in (red, green, blue)
    ]
    body = Image.merge("RGBA", (*metal, hole))
    return body, silhouette


BODY, SILHOUETTE = _load_device()
LEFT, TOP, RIGHT, BOTTOM = SILHOUETTE.getbbox()
CROP = (LEFT - PADDING, TOP - PADDING, RIGHT + PADDING, BOTTOM + PADDING)


def frame(screen: Image.Image) -> Image.Image:
    """Put a screen into the picture of the device."""
    image = Image.new("RGBA", BODY.size, (0, 0, 0, 255))
    image.paste(screen.convert("RGB"), SCREEN_AT)
    image.alpha_composite(BODY)
    image.putalpha(SILHOUETTE)
    return image.crop(CROP)


def _quantize(image: Image.Image, colors: int = TRANSPARENT) -> Image.Image:
    """GIF has no partial transparency, so a pixel is either visible or not."""
    result = image.convert("RGB").quantize(colors, dither=Image.Dither.NONE)
    # Any color which is not in the picture, or it could be merged with another one.
    palette = result.getpalette()[: 3 * colors]
    palette += [0] * (3 * colors - len(palette))
    result.putpalette([*palette, 255, 0, 255])
    hidden = image.getchannel("A").point(lambda v: 255 * (v < 128))
    result.paste(colors, (0, 0), hidden)
    return result


def gif(scene: Path, shots: list, out: Path) -> None:
    files = sorted(p.name for p in scene.glob("*.png"))
    frames, times, previous = [], [], None
    for _, name in shots:
        position = files.index(name)
        # the last frames before a new screen show the touch that leads to it
        between = files[previous + 1 : position][-2:] if previous is not None else []
        for file in between:
            frames.append(file)
            times.append(STEP_MS)
        frames.append(name)
        times.append(SHOT_MS)
        previous = position
    times[-1] = 2 * SHOT_MS
    images = []
    for file in frames:
        images.append(_quantize(frame(Image.open(scene / file))))
    images[0].save(
        out,
        save_all=True,
        append_images=images[1:],
        duration=times,
        loop=0,
        transparency=TRANSPARENT,
        disposal=2,
    )


def main(raw: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for old in (*out.glob("*.png"), *out.glob("*.gif")):
        if not old.name.startswith("app-"):  # from render-vizor-media.py
            old.unlink()
    for scene in sorted(p for p in raw.iterdir() if (p / "shots.json").exists()):
        shots = json.loads((scene / "shots.json").read_text())
        for name, file in shots:
            if name.startswith("_"):
                continue
            frame(Image.open(scene / file)).save(out / f"{name}.png", optimize=True)
        if scene.name in GIFS:
            gif(scene, shots, out / f"{scene.name}.gif")
    print(f"{len(list(out.glob('*.png')))} screenshots, {len(GIFS)} animations: {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
