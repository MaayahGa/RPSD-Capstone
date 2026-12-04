# Stream 1 – Track 4: Review Dashboard

A Streamlit dashboard for exploring RPSD review ratings, sentiment, severity, and topics. It displays analysis supplied by [Track 2](../track2/README.md), using reviews collected by [Track 1](../track1/README.md); it does not run either pipeline itself.

## Features

- Average rating, review count, positive sentiment share, and High severity count.
- Sentiment trends, severity distribution, and multi-label topic summaries.
- Date, source, sentiment, severity, and additional review filters.
- Record cards, analysis details, table view, and filtered CSV export.
- Fixed English date controls; select **Apply date range** to apply changes.

## Setup and run

Use Python **3.12 or 3.13**. From the repository root:

```bash
cd stream1/track4
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows, use `python` instead of `python3` and activate with `.venv\Scripts\Activate.ps1`.

Obtain the analyzed review CSV privately from the Stream 1 team, create a local `data/` folder, and save it as **`data/reviews.csv`**. Then run:

```bash
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502
```

Open [http://127.0.0.1:8502](http://127.0.0.1:8502). Keep the terminal running; press **Control+C** to stop.

To use a private CSV elsewhere, set **`RPSD_TRACK4_CSV`** to its path. Without an available input file, the app displays setup instructions.

### Preview without private data

The repository includes 12 hand-authored fictional records for tests and interface previews. No patient records are included.

```bash
RPSD_TRACK4_CSV=tests/fixtures/synthetic_reviews.csv python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502
```

For PowerShell, set `$env:RPSD_TRACK4_CSV = "tests/fixtures/synthetic_reviews.csv"` before running the normal startup command. The page clearly marks this input as synthetic. Unset the variable before switching back to the default private dataset.

## Data contract

Required columns:

```text
review_id, review_date, source, rating,
sentiment_label, sentiment_score, severity_level, severity_score
```

Use `YYYY-MM-DD` dates. A header-only template is provided in **`templates/reviews_template.csv`**. Optional fields include confidence, severity basis, subtopics, topic flags, owner reply, and duplicate indicators.

- Sentiment categories: **Positive, Neutral, Negative**.
- Severity levels: **None, Mild, Moderate, High**. None is a classification, not a missing result.
- Missing or unrecognized labels display as **Unclassified**.
- Positive sentiment share excludes Unclassified records; trend percentages include them.
- Scores are read directly. Averages exclude missing values; classifications are not inferred from ratings.
- Topic summaries use `topic_*` flags. One review can belong to several topics.
- If review text is absent, cards show metadata and analysis rather than reconstructing the original wording. Severity explanations are labeled **Classification basis**.

**Privacy:** this is a public repository. Real review exports and analysis files belong in the gitignored `data/` directory or another approved private location. Do not commit patient data, local secrets, or exported review files. Share real inputs through the team's private channel.

## Files

| File / folder | Purpose |
| --- | --- |
| `app.py` | Dashboard layout, charts, record views, and export |
| `analytics.py` | Parsing, filtering, and metrics |
| `date_controls.py` | English date selection |
| `styles.css`, `.streamlit/` | Styling and configuration |
| `assets/` | Supplied clinic logos |
| `templates/` | Header-only input template |
| `tests/fixtures/` | Fictional test and preview records |
| `test_analytics.py`, `test_app.py` | Offline data and interface tests |

## Tests and updates

From `stream1/track4/`:

```bash
python -m unittest -v test_analytics.py test_app.py
```

All 10 tests use the synthetic fixture and require no private data or model API access. They cover scores, missing labels, filters, trends, topics, duplicate flags, exports, record views, and English date controls.

For a real data update, replace the private input and rerun the dashboard; filters reset when changed data is loaded. Review a few records against the upstream analysis before sharing results.

If deployed on Streamlit Community Cloud, the entrypoint is **`stream1/track4/app.py`**. Coordinate repository-root theme settings and an approved private input source with the team. Do not commit real CSVs to make deployment work. A local `127.0.0.1` URL is not a shared online URL.
