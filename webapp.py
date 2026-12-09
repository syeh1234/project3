"""Serve the curated, manually labeled FigureLab playtest library.

Run with: python webapp.py
Playtest data lives in data/playtest/ and is independent of the PMC pipeline.
"""

import argparse
import base64
import gzip
import json
import mimetypes
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from config import DATA_DIR, PROJECT_ROOT

WEB_DIR = PROJECT_ROOT / "web"
PLAYTEST_DIR = DATA_DIR / "playtest"
PLAYTEST_JSON = PLAYTEST_DIR / "figures.json"
PLAYTEST_IMAGES = PLAYTEST_DIR / "images"


def _records():
    """Load manually curated records and adapt them to the gallery's UI schema."""
    payload = None
    if PLAYTEST_JSON.exists():
        with PLAYTEST_JSON.open(encoding="utf-8") as handle:
            payload = json.load(handle)

    # The full curated manifest is stored as a compact gzip/base64 text file
    # in Git to avoid an oversized pretty-printed JSON commit. It is expanded
    # automatically when the ordinary local manifest is still empty.
    if not payload:
        packed = PLAYTEST_DIR / "figures.json.gz.b64"
        if packed.exists():
            compressed = base64.b64decode(packed.read_text(encoding="ascii"))
            payload = json.loads(gzip.decompress(compressed).decode("utf-8"))
    if payload is None:
        return []

    papers = payload.get("papers", {}) if isinstance(payload, dict) else {}
    rows = payload.get("figures", []) if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise ValueError("data/playtest/figures.json must contain a list of figures.")

    result = []
    for raw_row in rows:
        if not isinstance(raw_row, dict):
            continue
        row = dict(raw_row)
        paper = papers.get(row.get("paper_id"), {}) if isinstance(papers, dict) else {}
        for key, value in paper.items():
            row.setdefault(key, value)

        image_name = str(row.get("image", "")).strip()
        image_url = ""
        if image_name:
            # Only allow a filename, never an arbitrary filesystem path.
            if Path(image_name).name != image_name:
                raise ValueError(
                    f"Image for {row.get('figure_id', 'unknown figure')} "
                    "must be a filename inside data/playtest/images/."
                )
            image_url = "/api/image?file=" + image_name

        # PaperFigureLib's category taxonomy describes the figure's role:
        # background (intro), method, data (results), example, table, or prompt.
        # Here the section is assigned from the figure's in-text location, not
        # from the visual content or caption. Keep explicit manual values if set.
        doi = str(row.get("doi", "")).lower().replace("https://doi.org/", "").strip()
        fig_num = str(row.get("original_figure_number", "")).strip()
        paper_section = str(row.get("section", "")).strip()
        if not paper_section:
            if doi == "10.1007/s10973-024-13630-6":
                paper_section = "Results and Discussion"
            elif doi == "10.1002/app.56784":
                paper_section = "Introduction" if fig_num in {"1", "3"} else ("Materials and Methods" if fig_num == "2" else "Results and Discussion")
            elif doi == "10.1039/d4dd00267a":
                paper_section = "Introduction" if fig_num == "1" else ("Computational Methods" if fig_num == "2" else "Results and Discussion")
            elif doi == "10.3390/polym12091857":
                paper_section = "Materials and Methods" if fig_num == "1" else "Results and Discussion"
            elif doi == "10.3390/app122312251":
                paper_section = "Introduction" if fig_num == "1" else ("Materials and Methods" if fig_num == "2" else "Results and Discussion")
        section_key = " ".join(paper_section.casefold().replace("&", "and").split())
        if section_key.startswith("introduction") or section_key.startswith("background"):
            inferred_category = "background"
        elif any(token in section_key for token in ("method", "experimental", "materials")):
            inferred_category = "method"
        elif any(token in section_key for token in ("result", "discussion", "conclusion")):
            inferred_category = "data"
        else:
            inferred_category = "other"

        # Older manifest rows may contain the placeholder "other". Prefer
        # the section-derived label in that case. Normalize display variants
        # so the category filter always receives one of its canonical IDs.
        raw_category = str(row.get("category") or "").strip().casefold()
        aliases = {
            "background": "background", "introduction": "background",
            "method": "method", "methods": "method", "materials and methods": "method",
            "data": "data", "result": "data", "results": "data", "results and discussion": "data",
            "example": "example", "examples": "example",
            "prompt": "prompt", "prompts": "prompt",
            "table": "table", "tables": "table",
            "other": "other", "unclassified": "other", "": inferred_category,
        }
        category = aliases.get(raw_category, inferred_category)
        if category == "other" and inferred_category != "other":
            category = inferred_category
        figure_characterization = {
            "paper_figure_category": category or "other",
            "visual_types": row.get("visual_type", []) or [],
            "chart_types": row.get("chart_type", []) or [],
            "experimental_techniques": row.get("technique", []) or [],
            "visualization_purposes": row.get("purpose", []) or [],
            "description": row.get("description", "") or "",
            "variables": row.get("variables", []) or [],
            "x_axis": row.get("x_axis") or row.get("x_axis_label"),
            "y_axis": row.get("y_axis") or row.get("y_axis_label"),
            "other_variables": row.get("other_variables", []) or [],
            "panel_count": row.get("panel_count"),
            "style_tags": row.get("keywords", []) or [],
        }
        paper_characterization = {
            "research_fields": row.get("research_field", []) or [],
            "subfields": row.get("subfields", []) or [],
        }

        authors = row.get("authors", [])
        if isinstance(authors, str):
            authors = [authors] if authors else []

        result.append({
            "figure_uid": row.get("figure_id", ""),
            "figure_id": row.get("figure_id", ""),
            "figure_label": f"Figure {row.get('original_figure_number')}" if row.get("original_figure_number") else row.get("figure_id", ""),
            "image_url": image_url,
            "paper_title": row.get("paper_title", "Untitled paper"),
            "authors": authors,
            "journal": row.get("journal", ""),
            "publication_year": row.get("year", ""),
            "caption": row.get("caption", ""),
            "section": paper_section,
            "doi": row.get("doi", ""),
            "source_url": row.get("source_url", ""),
            "figure_characterization": figure_characterization,
            "paper_characterization": paper_characterization,
        })

    return result


class FigureLabHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            return self._json({
                "ok": True,
                "source": "curated_playtest",
                "figure_file": str(PLAYTEST_JSON),
            })
        if parsed.path == "/api/figures":
            records = _records()
            return self._json({
                "figures": records,
                "count": len(records),
                "source": "curated_playtest",
            })
        if parsed.path == "/api/image":
            params = parse_qs(parsed.query)
            value = params.get("file", [""])[0]
            return self._image(value)
        return super().do_GET()

    def _json(self, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _image(self, filename):
        if not filename or Path(filename).name != filename:
            self.send_error(404, "Invalid image filename")
            return
        candidate = (PLAYTEST_IMAGES / filename).resolve()
        try:
            candidate.relative_to(PLAYTEST_IMAGES.resolve())
        except (ValueError, OSError):
            self.send_error(403, "Image path is outside the playtest image directory")
            return
        if not candidate.is_file():
            self.send_error(404, "Playtest image not found")
            return

        content_type = mimetypes.guess_type(str(candidate))[0] or "application/octet-stream"
        try:
            body = candidate.read_bytes()
        except OSError:
            self.send_error(404, "Unable to read image")
            return

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=300")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("[FigureLab] " + fmt % args)


def main():
    parser = argparse.ArgumentParser(description="Run the FigureLab playtest gallery.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if not WEB_DIR.exists():
        raise SystemExit(f"Frontend folder not found: {WEB_DIR}")

    PLAYTEST_IMAGES.mkdir(parents=True, exist_ok=True)
    if not PLAYTEST_JSON.exists():
        PLAYTEST_JSON.parent.mkdir(parents=True, exist_ok=True)
        PLAYTEST_JSON.write_text("[]\n", encoding="utf-8")

    server = ThreadingHTTPServer((args.host, args.port), FigureLabHandler)
    print(f"FigureLab playtest is running at http://{args.host}:{args.port}")
    print(f"Reading manually curated figures from: {PLAYTEST_JSON}")
    print("No PMC extraction or AI classification is used by the website.")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping FigureLab.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
