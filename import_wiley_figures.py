#!/usr/bin/env python3
"""Import Wiley figures for DOI 10.1002/app.56784 into FigureLab.

Run from the FigureLab repository root:
    python import_wiley_figures.py

The script reads images from ./wiley_figures/, copies matching numbered images
into data/playtest/images/, and updates the compressed curated manifest.
It validates all manifest matches before changing the manifest.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IMAGE_SOURCE = ROOT / "wiley_figures"
IMAGE_DEST = ROOT / "data" / "playtest" / "images"
MANIFEST = ROOT / "data" / "playtest" / "figures.json.gz.b64"
DOI = "10.1002/app.56784"


def normalized_doi(value: object) -> str:
    return str(value or "").lower().replace("https://doi.org/", "").replace("doi:", "").strip()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--images", type=Path, default=IMAGE_SOURCE,
                        help="Folder containing app56784-fig-NNNN-m image files")
    args = parser.parse_args()

    if not MANIFEST.is_file():
        raise SystemExit(f"Manifest not found: {MANIFEST}")
    if not args.images.is_dir():
        raise SystemExit(f"Image folder not found: {args.images}")

    image_by_number = {}
    for path in args.images.iterdir():
        match = re.fullmatch(r"app56784-fig-(\d{4})-m\.(jpg|jpeg|png|webp)", path.name, re.I)
        if match:
            image_by_number[int(match.group(1))] = path
    if not image_by_number:
        raise SystemExit("No matching Wiley figure images were found.")

    compressed = base64.b64decode(MANIFEST.read_text(encoding="ascii").strip())
    payload = json.loads(gzip.decompress(compressed).decode("utf-8"))
    papers = payload.get("papers", {})
    figures = payload.get("figures", [])

    matches = []
    for row in figures:
        paper = papers.get(row.get("paper_id"), {}) if isinstance(papers, dict) else {}
        doi = normalized_doi(row.get("doi") or paper.get("doi"))
        if doi != DOI:
            continue
        raw_number = row.get("original_figure_number")
        try:
            number = int(str(raw_number).strip())
        except (TypeError, ValueError):
            raise SystemExit(
                f"Wiley record {row.get('figure_id', '<unknown>')} has no numeric "
                "original_figure_number. No files or manifest were changed."
            )
        matches.append((number, row))

    numbers = [number for number, _ in matches]
    if not matches:
        raise SystemExit(f"No manifest records found for DOI {DOI}.")
    if len(numbers) != len(set(numbers)):
        raise SystemExit(f"Duplicate Wiley figure numbers in manifest: {numbers}")
    missing = sorted(set(numbers) - set(image_by_number))
    if missing:
        raise SystemExit(
            f"Manifest references Wiley figure numbers with no image: {missing}. "
            "No files or manifest were changed."
        )

    IMAGE_DEST.mkdir(parents=True, exist_ok=True)
    for number, row in matches:
        source = image_by_number[number]
        destination = IMAGE_DEST / source.name
        shutil.copy2(source, destination)
        row["image"] = destination.name

    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    MANIFEST.write_text(base64.b64encode(gzip.compress(raw, mtime=0)).decode("ascii") + "\n",
                        encoding="ascii")

    unused = sorted(set(image_by_number) - set(numbers))
    print(f"Imported {len(matches)} Wiley figures into {IMAGE_DEST}")
    print(f"Updated {MANIFEST}")
    if unused:
        print(f"Note: image numbers {unused} were not matched to manifest records and were not imported.")
    print("Restart FigureLab; the imported Wiley figures should now display in their existing records.")


if __name__ == "__main__":
    main()
