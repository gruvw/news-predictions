# Historical newspaper predictions and outcomes

The pipeline finds predictions in Impresso newspapers and builds a CSV of claims settled by later newspaper evidence. It uses the existing [target prediction definition](../outcome-oriented/target_predictions_def.md) and [French, German, and English seed queries](impresso_prediction_seed_queries.py).

Run these commands from the repository root with Python 3.10 or newer. The scripts load `IMPRESSO_API_TOKEN` and `OPENAI_API_KEY` from the repository `.env` or the environment. Downloads use the Impresso developer API. Both LLM steps use `gpt-6-luna`. [Impresso SDK](https://impresso.github.io/impresso-py/) · [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna)

```sh
python -m pip install -r outcome-oriented/requirements.txt
python outcome-oriented-lite/download_articles.py
python outcome-oriented-lite/extract_predictions.py
python outcome-oriented-lite/resolve_outcomes.py
```

| Step | What it does | Output in `outcome-oriented-lite/data/` |
| --- | --- | --- |
| `download_articles.py` | Pages through the seed queries in turn across all dates until the sample reaches 100 unique articles with at least 200 characters of unredacted OCR. Prints search, download, and selection progress. | `articles.jsonl` with one article ID per line. `article_audit.json` counts sampled articles by year, newspaper ID, language, and the seed family that first selected them. |
| `extract_predictions.py` | Reads each article once. Extracts verbatim quotes, restates the claims as standalone English sentences, and proposes a yes/no question, search terms, and an optional reporting window for each claim. | `predictions.jsonl` with one row per prediction, including the forecaster's expressed uncertainty and the inputs for outcome search. |
| `resolve_outcomes.py` | Searches strictly later Impresso articles using the proposed terms and reporting window. Checks the first two readable articles for evidence that settles the question and verifies the supporting quote against the OCR. | `outcomes.jsonl` with candidate article IDs and the result for each prediction. `dataset.csv` contains the resolved predictions. |

The download and resolution steps share the gitignored `outcome-oriented-lite/data/articles/` cache. Rerunning the downloader keeps the existing sample and reuses cached articles. It moves OCR from older `articles.jsonl` files into the cache automatically. Use `--target 200` to grow a sample to 200. Each query is limited to its first 5,000 hits. If the queries fall short, the downloader saves the partial sample and reports the shortfall.

Both Impresso steps record search results and article fetches in the repository's `impresso_usage.json` using `impresso_quota.py`. Run these steps sequentially because they share the counter file.

Each CSV row has the source article ID, prediction date, original prediction quote, English prediction resolution, uncertainty, binary outcome, outcome date, outcome article ID, original outcome quote, and English outcome resolution. The prediction date is the source article's publication date. Uncertainty records the forecaster's wording as `certain`, `likely`, `possible`, `unlikely`, or `unclear`. An outcome of `1` means the forecast held and `0` means the evidence contradicted it. The outcome date is when the claim was settled, recorded to the precision supported by the article and left blank when unknown.

Run the steps in order and inspect the outputs between steps. Pass the same `--data-dir` to all three commands to keep a separate sample and outputs. The article cache is shared across samples. The outcome search uses the source article's language.
