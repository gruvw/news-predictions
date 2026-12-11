# Historical newspaper predictions and outcomes

The pipeline extracts forecasts from historical Impresso newspapers and uses later coverage to determine which forecasts held.

```mermaid
flowchart TD
    I["Impresso newspapers"] --> D["Download source articles"]
    D --> A["articles.jsonl and cached OCR"]
    A --> E["Extract predictions"]
    E --> P["predictions.jsonl"]
    P --> R["Resolve outcomes"]
    I -->|Later newspaper coverage| R
    R --> O["outcomes.jsonl"]
    O -->|Resolved predictions only| C["dataset.csv"]
```

## Run the pipeline

From the repository root, use Python 3.10 or newer. Set `IMPRESSO_API_TOKEN` and `OPENAI_API_KEY` in the repository's `.env` or your environment. Both model steps default to `gpt-6-luna` with low reasoning effort.

```sh
python -m pip install -r outcome-oriented/requirements.txt
python outcome-oriented-lite/download_articles.py
python outcome-oriented-lite/extract_predictions.py
python outcome-oriented-lite/resolve_outcomes.py
```

Outputs go to `outcome-oriented-lite/data/`. Pass the same `--data-dir` to all three scripts to keep a separate set of outputs. The article cache and Impresso usage counter are shared. Run the commands in order.

## Download articles

The downloader targets 300 unique articles across 1732–2022 using [French, German, and English seed queries](impresso_prediction_seed_queries.py). It requires an OCR quality score of at least 0.70 and at least 200 characters of unredacted OCR. It saves article IDs to `articles.jsonl`, article text to the gitignored `data/articles/` cache, and sample counts to `article_audit.json`. Reruns keep the saved sample. Use `--start-year 1907` to resume searching from that year.

## Extract predictions

The extractor makes one model request per article using the [expanded target prediction definition](target_predictions_def_expanded.md). It asks for a verbatim OCR quote, a standalone English statement and yes/no question with a definite timeframe, a category, and search terms grouped by language. `confidence` captures how strongly the source forecasts the event at publication (`certain`, `likely`, `possible`, or `unlikely`). `verifiable` estimates the chance that later newspaper coverage could settle it (`likely`, `possible`, or `unlikely`). The search window allows time for reporting after the claim's deadline. A missing `search_start` defaults to the publication date.

Full runs write `predictions.jsonl` and can resume from a checkpoint if the inputs match. Use `--test` to extract from up to 20 randomly selected articles and write `predictions_test.jsonl`.

## Resolve outcomes

The resolver reads `predictions.jsonl` and searches Impresso from the day after publication or a later `search_start`. A missing `search_end` defaults to today. If the initial search is inconclusive, it can search up to one year beyond the original window, through today at the latest.

In each selected language, it starts with all concept groups, then tries pairs where available and individual terms as needed. It ranks OCR passages with RapidFuzz, checks the evidence against the original prediction quote, and verifies that cited excerpts appear in the supplied passages. Conditional forecasts require evidence that the condition was met before they can be resolved.

`outcomes.jsonl` records each check, with a status of `resolved`, `inconclusive`, `no_candidates`, or `no_transcript`, plus candidate IDs, diagnostics, and any evidence. Reruns skip saved prediction IDs. `dataset.csv` includes resolved predictions and their principal evidence. `true` means the forecast held and `false` means the evidence contradicted it. The outcome date uses the precision supported by the evidence and is blank when unknown.

- `--skip-unlikely true` skips predictions whose `verifiable` value is `unlikely`.
- `--skip-missing-search-end true` skips predictions without an end date.
- `--review-model MODEL` rechecks low-confidence assessments with the specified model.
