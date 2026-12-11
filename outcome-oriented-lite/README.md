# Historical newspaper predictions and outcomes

The pipeline finds predictions in Impresso newspapers and builds a CSV of claims settled by later newspaper evidence. It uses [French, German, and English seed queries](impresso_prediction_seed_queries.py) and appends the [target prediction definition](../outcome-oriented/target_predictions_def.md) to the extractor's instructions on each model request.

Run these commands from the repository root with Python 3.10 or newer. The scripts load `IMPRESSO_API_TOKEN` and `OPENAI_API_KEY` from the repository `.env` or the environment. Downloads use the Impresso developer API. Both LLM steps use `gpt-6-luna` with `low` reasoning effort. [Impresso SDK](https://impresso.github.io/impresso-py/) · [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna)

```sh
python -m pip install -r outcome-oriented/requirements.txt
python outcome-oriented-lite/download_articles.py
python outcome-oriented-lite/extract_predictions.py
python outcome-oriented-lite/resolve_outcomes.py
```

| Step | What it does | Output in `outcome-oriented-lite/data/` |
| --- | --- | --- |
| `download_articles.py` | Targets 300 unique articles across 1732–2022 and spreads unused quota across the remaining years. New articles require an OCR quality score of at least 0.70 and 200 characters of unredacted OCR. Prints search, download, and selection progress with rejection counts by year. | `articles.jsonl` with one article ID per line. `article_audit.json` counts sampled articles by year, newspaper ID, language, and the seed family that first selected them. |
| `extract_predictions.py` | Makes one model request per article. Keeps verbatim quotes, names the responsible actor where supported by the article, and writes standalone statements and future-tense yes/no questions from the publication day's perspective. It also proposes search terms and reporting dates. | `predictions.jsonl` with one row per prediction, including its category, confidence, verifiability, and inputs for outcome search. |
| `resolve_outcomes.py` | Searches each selected language and broadens from full concept groups to pairs and individual terms. Ranks OCR passages with RapidFuzz, pools them across searches, and checks them against the original prediction quote. | `outcomes.jsonl` contains statuses, candidate IDs, evidence, and resolution diagnostics. `dataset.csv` contains the resolved predictions. |

The download and resolution steps share the gitignored `outcome-oriented-lite/data/articles/` cache. Rerunning the downloader keeps the existing sample and reuses cached articles. It moves OCR from older `articles.jsonl` files into the cache automatically. Each seed query is limited to its first 100 hits per year. Use `--start-year 1907` to resume searching from 1907 while keeping the full saved sample. The downloader saves the partial sample on Ctrl+C or if the queries fall short.

Both Impresso steps record search results and article fetches in the repository's `impresso_usage.json` using `impresso_quota.py`. Run these steps sequentially because they share the counter file.

Run `python outcome-oriented-lite/extract_predictions.py --test` to extract from five randomly chosen articles (or all if fewer than five are available). This writes `predictions_test.jsonl` in the data directory.

When the article provides no timeframe for a later search start, `search_start` defaults to the publication date. The resolver searches from the following day at the earliest. If `search_end` is missing, the search ends today by default. Use `--skip-missing-search-end true` to exclude these predictions. If the original window ends inconclusive, the resolver searches the year after `search_end`, up to today.

The resolver saves each completed check to `outcomes.jsonl` and skips saved `prediction_id` values on reruns. Use `--skip-unlikely true` to exclude predictions with `verifiable` set to `unlikely`. The default `--skip-unlikely false` includes them. In an existing `outcomes.jsonl` from the older resolver, `resolved` and `inconclusive` rows are converted to the flat format. Older `no_candidates` and `invalid_evidence` rows are eligible for a new check.

The `status` is `no_candidates` when the searches yield zero hits, `no_transcript` when hits yield zero usable articles, `inconclusive` when the model finds no clear answer, or `resolved` when the evidence settles the prediction. Use `--review-model MODEL` to recheck low-confidence assessments with a model you choose.

Each CSV row includes the source article ID, publication date, original prediction quote, English `statement`, `category`, `confidence`, `verifiable`, and the outcome and its evidence. Confidence reflects the article's perspective at publication as `certain`, `likely`, `possible`, or `unlikely`. The `verifiable` flag indicates a realistic chance that later publications could settle the claim. An outcome of `true` means the forecast held and `false` means the evidence contradicted it. Conditional claims remain unresolved if the condition was unmet or unknown. The outcome date is when the claim was settled, recorded to the precision supported by the article and left blank when unknown.

Run the steps in order and inspect the outputs between steps. Pass the same `--data-dir` to all three commands to keep a separate sample and outputs. The article cache is shared across samples.
