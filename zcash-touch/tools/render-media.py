"""Turn recorded scenes into framed screenshots and GIFs. Called by make-media.sh."""

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

BODY = (38, 40, 44)
EDGE = (92, 96, 104)
MARGIN = 22
RADIUS = 46
SMOOTH = 4
# scenes which also become an animation
GIFS = ("wallets", "zcash", "send", "passphrase", "vizor", "vizor-send")
SHOT_MS = 1500
STEP_MS = 280


def _rounded(size, radius, fill, inset=0):
    mask = Image.new("L", (size[0] * SMOOTH, size[1] * SMOOTH), 0)
    box = [inset * SMOOTH, inset * SMOOTH]
    box += [(size[0] - inset) * SMOOTH - 1, (size[1] - inset) * SMOOTH - 1]
    ImageDraw.Draw(mask).rounded_rectangle(box, (radius - inset) * SMOOTH, fill=fill)
    return mask.resize(size, Image.LANCZOS)


def frame(screen: Image.Image) -> Image.Image:
    """Put a neutral dark bezel around a screen."""
    screen = screen.convert("RGB")
    size = (screen.width + 2 * MARGIN, screen.height + 2 * MARGIN)
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    image.paste(EDGE, (0, 0), _rounded(size, RADIUS, 255))
    image.paste(BODY, (0, 0), _rounded(size, RADIUS, 255, 2))
    image.paste(screen, (MARGIN, MARGIN), _rounded(screen.size, RADIUS - MARGIN, 255))
    return image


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
        framed = frame(Image.open(scene / file))
        flat = Image.new("RGB", framed.size, (13, 17, 23))
        flat.paste(framed, (0, 0), framed)
        images.append(flat.quantize(128, dither=Image.Dither.NONE))
    images[0].save(out, save_all=True, append_images=images[1:], duration=times, loop=0)


def main(raw: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for old in (*out.glob("*.png"), *out.glob("*.gif")):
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


main(Path(sys.argv[1]), Path(sys.argv[2]))
