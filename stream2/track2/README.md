# Track 2: AI response sentiment

This folder scores the AI responses collected by Track 3 and explores the Quarter 1
results. The study covers two clinics, five topics, and neutral and negative question
sets. Question framing is separate from the sentiment assigned to an answer.

## Data

The ten published files are in [`../stream2_data/ALL_GROUPS_SCORED/`](../stream2_data/ALL_GROUPS_SCORED/).
These AI-generated responses have been approved for public sharing and come with
the repository. No API keys or private data access are needed to read them.

There are **720 responses**, with **72 in each clinic/topic file**. Each file has
36 neutral-question responses and 36 negative-question responses. Clinics are
RPSD and San Diego Fertility Center; topics are general, billing, scheduling,
safety, and communication. Each row retains its question, collector identifier,
platform, trial, full response, sources, and sentiment results.

## Setup

Use Python **3.12**. Start from a fresh clone:

```bash
git clone https://github.com/MaayahGa/RPSD-Capstone.git
cd RPSD-Capstone/stream2/track2
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install jupyterlab
```

On Windows, use `python` instead of `python3` and activate with
`.venv\Scripts\Activate.ps1` in PowerShell. The shell loop below is for macOS/Linux.
If you already cloned the repository, start at `stream2/track2/` without cloning again.

`requirements.txt` pins pandas, NumPy, Transformers, and PyTorch. JupyterLab is
used to open and execute the notebook. Keep this environment separate from the
optional Track 3 EDA environment, which has its own requirements.

## Explore the saved results

From `stream2/track2/` with the environment activated:

```bash
python -m jupyterlab explore_scores.ipynb
```

Select this environment as the notebook kernel, then restart the kernel and run
all cells from the top. Start the notebook from this folder: its paths are relative
to `stream2/track2/`. It reads the ten published scored files, so no collection or
rescoring is needed. The tokenizer used in the last cell downloads from Hugging
Face on first use and needs internet access unless already cached.

The notebook shows topic averages for each clinic, sentiment-label proportions,
neutral versus negative question comparisons, provider comparisons, and the share
of answers longer than the model's token limit. The combined table should contain
720 rows, with 360 per clinic. Restarting and running all cells recalculates the
tables rather than relying on the notebook's saved outputs.

For the published files, the overall labels are **471 neutral, 196 negative, and
53 positive**. These are answer sentiments, not counts of neutral and negative
questions.

## Score the saved responses again

`sentiment.py` reads one text column and writes the original rows with updated
sentiment columns. It works with both blank Track 3 placeholders and already-scored
files. Existing generated score columns are replaced; other columns are retained.
Rows with blank text keep blank scores. Scores are recalculated, not copied.

Run this from `stream2/track2/` to score all ten published files into a separate
local folder, leaving the published results unchanged:

```bash
mkdir -p ../data/track2/rescored
for input in ../stream2_data/ALL_GROUPS_SCORED/*_scored.csv; do
  python sentiment.py --input "$input" --text-col response_text --output "../data/track2/rescored/$(basename "$input")" --batch-size 32 --max-length 512 --device -1
done
```

The first scoring run downloads the model and tokenizer from Hugging Face. It
does not make paid generation requests. The script loads the model for each file.
To inspect these new files in the notebook, replace its two input-path patterns
`../stream2_data/ALL_GROUPS_SCORED/` with `../data/track2/rescored/` in a local copy.
Keep the original paths when checking the submitted saved results.

To score a newly combined Track 3 export instead:

```bash
mkdir -p ../data/track2/rescored
python sentiment.py --input ../data/track3/quarter1/combined/exports/rpsd_billing.csv --text-col response_text --output ../data/track2/rescored/rpsd_billing_scored.csv
```

The input must exist and its text column must be named explicitly. The command-line
default is `text`; the Quarter 1 files use **`response_text`**. Create the output
directory before running the script.

## Scores and settings

The model is `cardiffnlp/twitter-roberta-base-sentiment-latest`.

| Column | Meaning |
| --- | --- |
| `prob_negative`, `prob_neutral`, `prob_positive` | Model probabilities for the three labels |
| `sentiment_label` | Label with the highest probability |
| `sentiment_score` | Positive probability minus negative probability, from -1 to 1 |
| `sentiment_method` | `RoBERTa` |
| `sentiment_version` | Requested model name |

Defaults are batch size 32, maximum length 512 tokens, and CPU (`--device -1`).
`--eda` prints a basic input summary; `python sentiment.py --help` lists all options.

The Q1 method scores the full `response_text` input with truncation: answers longer
than 512 tokens are scored using the opening portion. It does not split answers
into passages or check whether every sentence refers to the target clinic. The
notebook reports truncation so this limitation can be considered alongside results.
The model was trained on tweets; its labels describe text tone, not clinical
quality or whether an allegation is true.

The published CSVs preserve the submitted scores. Fresh inference can differ with
hardware, library versions, or a change to the model hosted under the same name;
`sentiment_version` does not identify an immutable model revision. Use the saved
scores to check the submitted analysis and the pinned dependencies when rescoring.

## Tests

```bash
python -m unittest discover -s tests -v
```

The tests use synthetic text and fixed model probabilities, without downloading
model weights. They check the CSV handoff, existing score columns, blank rows,
label selection, and score calculation. They do not validate the model's accuracy.
