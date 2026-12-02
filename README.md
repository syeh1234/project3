# FigureLab

FigureLab is currently configured as a **curated playtest prototype**. The website displays only figures that you manually select and label. It does not run AI classification and does not read the old PMC extraction or Gemini characterization datasets.

## Playtest setup

### Requirements
- Python 3.10 or newer
- No Gemini API key
- No Node.js or frontend package manager

### Run locally

Clone the playtest branch:

```bash
git clone --branch frontend-prototype --single-branch https://github.com/syeh1234/project3.git
cd project3
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python webapp.py
```

Before starting the server, download the prepared figure image archive and extract it into `data/playtest/images/`:

```bash
mkdir -p data/playtest/images
unzip -o ~/Downloads/figure_images_repo.zip -d data/playtest/images
```

Then run `python webapp.py`, open http://127.0.0.1:8000, and stop the server with Ctrl+C.

## Add your own figures

The playtest website reads the curated manifest at `data/playtest/figures.json.gz.b64` (with `figures.json` taking precedence if you create a local override) and the image files in `data/playtest/images/`.

1. Put each figure image in `data/playtest/images/`.
2. Use one paper entry in the top-level `papers` object and one figure entry per image in the `figures` array.
3. Set each figure's `paper_id` to the matching key in `papers`, and set `image` to the image filename (not a path).
4. Leave visual-label fields empty until you are ready to classify the figure.
5. Refresh the website.

Example record:

```json
[
  {
    "figure_id": "FIG-001",
    "image": "fig_001.png",
    "paper_title": "Example research paper title",
    "authors": "Author et al.",
    "year": 2025,
    "journal": "Example Journal",
    "caption": "The original figure caption.",
    "section": "Results",
    "category": "data",
    "visual_type": ["line_chart"],
    "chart_type": ["line_plot"],
    "technique": ["tensile_testing"],
    "purpose": ["comparison"],
    "research_field": ["materials_science"],
    "subfields": ["polymer science"],
    "keywords": ["polymer", "mechanical properties"],
    "description": "Optional manually written description.",
    "panel_count": 3,
    "doi": "",
    "source_url": "https://example.com/paper"
  }
]
```

The playtest manifest can store paper-level fields once under `papers`; each figure then references that paper using `paper_id`. Figure-level fields such as `caption`, `original_figure_number`, and the visual-label fields belong under `figures`. Multi-label fields accept either a list of strings or a single string. Use the existing category values `background`, `method`, `data`, `example`, `prompt`, `table`, and `other` for the category filter. The other filter values are populated from the labels you enter.

The image files and curated dataset are local playtest materials. They are intentionally not committed to Git by default; add your own files locally after cloning. Check the original publication's permissions before sharing or distributing figure images with participants.

## What is not used by the playtest website

The old PMC extraction and Gemini classification scripts remain in the repository for possible future use, but the website does not call them or read their output. You do not need a Gemini API key. Existing `data/articles`, `data/figures`, and `data/metadata` files are ignored by the playtest site.

## Repository layout

```text
project3/
├── web/
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── data/
│   └── playtest/
│       ├── figures.json
│       └── images/
├── webapp.py
└── requirements.txt
```
