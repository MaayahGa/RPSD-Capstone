# Stream 2: AI responses

This part of the project studies how AI assistants describe RPSD and San Diego
Fertility Center across general experiences, billing, scheduling, safety, and
communication. Neutral and negative questions are tracked separately from the
sentiment of the answers.

## Quarter 1 results

The approved public AI-response dataset is included in
[`stream2_data/ALL_GROUPS_SCORED/`](stream2_data/ALL_GROUPS_SCORED/): ten scored CSVs,
720 responses in total, and 72 responses per clinic/topic file. You do not need
API keys or access to a private spreadsheet to use these files.

Start with the [sentiment guide](track2/README.md) to set up Python, run
`explore_scores.ipynb` on the saved results, or score the response text again.
Run its commands from `stream2/track2/`. Published results are kept separate from
new local outputs so they are not overwritten.

The [AI dashboard prototype](track4/README.md) is a Figma mockup. It does not run
the sentiment pipeline or load the CSVs automatically.

## Collect a new batch

The [Quarter 1 collection guide](track3/quarter1/README.md) explains the 40 prompts,
model settings, batch collection, and merging into ten clinic/topic files. Run
those commands from `stream2/`. Collection needs provider keys and makes paid
requests only with `--spend`. New AI answers can differ from the saved Q1 dataset.

The original six-question workflow is retained in
[`track3/pilot/`](track3/pilot/README.md). It is separate from the topic-based Q1
results and should not be mixed into their response counts.

Generated batches and analysis outputs stay under the gitignored `stream2/data/`
folder. The published Q1 response files have approval for public sharing; this
does not include credentials, `.env` files, or patient-review data from Stream 1.
