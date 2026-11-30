#!/usr/bin/env python3
"""Deterministic charcoal B&W conversion for Pilgrim duty-action images.

Reproduces the approved grayscale gamma-0.84 brightness review exactly.
Only RGB values change; dimensions, pixels' positions and alpha are preserved.

Requires:
    python -m pip install Pillow numpy

Examples:
    python pilgrim_charcoal_batch.py duty_actions_active.zip
    python pilgrim_charcoal_batch.py ./active_images --out-dir ./inactive_images
    python pilgrim_charcoal_batch.py duty_actions_active.zip --gamma 0.80
    python pilgrim_charcoal_batch.py duty_actions_active.zip --gamma 0.88 --zip alternate.zip

Input: ZIP or directory of filenames ending in ``_active.png``.
Output: PNG filenames ending in ``_inactive.png``, plus a ZIP archive.
"""

import argparse
import io
from pathlib import Path, PurePosixPath
import zipfile

import numpy as np
from PIL import Image


# Original luminance (0..255) to the approved Cool Slate RGB tonal curve.
# Converting the palette to grayscale gives the neutral CHARCOAL curve used
# for the previous 14-image brightness comparison. Values are not generative.
SLATE_STOPS = np.array(
    [
        (0, 8, 14, 19),
        (24, 20, 31, 40),
        (48, 33, 48, 61),
        (72, 48, 65, 80),
        (96, 64, 82, 96),
        (120, 84, 101, 116),
        (144, 102, 119, 132),
        (168, 123, 140, 151),
        (192, 146, 161, 171),
        (216, 167, 180, 188),
        (240, 186, 197, 204),
        (255, 199, 207, 215),
    ],
    dtype=np.float32,
)
LUMINANCE_WEIGHTS = np.array([0.2126, 0.7152, 0.0722])
CHARCOAL_STOPS = np.column_stack(
    [SLATE_STOPS[:, 0], SLATE_STOPS[:, 1:4] @ LUMINANCE_WEIGHTS]
)


def grade_image(image: Image.Image, gamma: float = 0.84) -> Image.Image:
    """Apply the approved grayscale palette and brightness gamma.

    This mirrors the review's rounding order: first round mapped grayscale
    to uint8, then apply gamma and round again. The alpha channel is unchanged.
    A smaller gamma means brighter shadows/midtones; 1.0 is darkest here.
    """
    pixels = np.asarray(image.convert("RGBA"), dtype=np.uint8)
    rgb = pixels[:, :, :3].astype(np.float32)
    luminance = (
        0.2126 * rgb[:, :, 0]
        + 0.7152 * rgb[:, :, 1]
        + 0.0722 * rgb[:, :, 2]
    )
    grayscale = np.rint(
        np.interp(luminance, CHARCOAL_STOPS[:, 0], CHARCOAL_STOPS[:, 1])
    ).astype(np.uint8)
    adjusted = np.rint(
        255.0 * np.power(grayscale.astype(np.float32) / 255.0, gamma)
    ).astype(np.uint8)

    result = pixels.copy()
    result[:, :, :3] = adjusted[:, :, None]
    # result[:, :, 3] intentionally remains the original alpha channel.
    return Image.fromarray(result, mode="RGBA")


def load_images(source: Path):
    """Yield (original_name, decoded_image) from a directory or ZIP."""
    if source.is_dir():
        for path in sorted(source.iterdir()):
            if path.is_file() and path.name.lower().endswith("_active.png"):
                with Image.open(path) as image:
                    image.load()
                    yield path.name, image.copy()
    elif source.is_file() and source.suffix.lower() == ".zip":
        with zipfile.ZipFile(source) as archive:
            for info in sorted(archive.infolist(), key=lambda x: x.filename):
                if info.is_dir() or not info.filename.lower().endswith("_active.png"):
                    continue
                if PurePosixPath(info.filename).name != info.filename:
                    raise ValueError(f"Expected root-level PNG, got {info.filename!r}")
                with Image.open(io.BytesIO(archive.read(info))) as image:
                    image.load()
                    yield info.filename, image.copy()
    else:
        raise ValueError("Input must be a ZIP or directory containing *_active.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="ZIP or folder with *_active.png files")
    parser.add_argument(
        "--gamma", type=float, default=0.84,
        help="Brightness exponent; approved default is 0.84 (smaller = brighter)",
    )
    parser.add_argument(
        "--out-dir", type=Path, default=Path("pilgrim_duty_actions_inactive_charcoal"),
        help="Folder to save converted PNGs",
    )
    parser.add_argument(
        "--zip", dest="zip_file", type=Path,
        default=Path("pilgrim_duty_actions_inactive_charcoal_gamma084.zip"),
        help="ZIP filename for converted PNGs",
    )
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing output files")
    args = parser.parse_args()

    if not 0.1 <= args.gamma <= 3.0:
        parser.error("--gamma must be between 0.1 and 3.0")
    if args.input.resolve() == args.zip_file.resolve():
        parser.error("Output ZIP must not overwrite input ZIP")

    originals = list(load_images(args.input))
    if not originals:
        parser.error("No PNG names ending in _active.png were found")

    outputs = [
        (args.out_dir / (name[:-len("_active.png")] + "_inactive.png"), image)
        for name, image in originals
    ]
    if len({path.name for path, _ in outputs}) != len(outputs):
        parser.error("Two sources would have the same output filename")

    existing = [path for path, _ in outputs if path.exists()]
    if args.zip_file.exists():
        existing.append(args.zip_file)
    if existing and not args.overwrite:
        parser.error("Output already exists; choose other output names or use --overwrite")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.zip_file.parent.mkdir(parents=True, exist_ok=True)

    for path, image in outputs:
        result = grade_image(image, gamma=args.gamma)
        options = {"optimize": True}
        if image.info.get("icc_profile"):
            options["icc_profile"] = image.info["icc_profile"]
        result.save(path, format="PNG", **options)
        print(f"{path.name}  {result.width}x{result.height}")

    # ZIP contains only the converted PNGs, not an enclosing directory.
    with zipfile.ZipFile(
        args.zip_file,
        mode="w" if args.overwrite else "x",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:
        for path, _ in outputs:
            archive.write(path, arcname=path.name)

    print(f"Converted {len(outputs)} images; ZIP: {args.zip_file}")


if __name__ == "__main__":
    main()
