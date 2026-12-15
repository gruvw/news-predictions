# news-predictions

Predictive statements in the historical press: EPFL DH-405 (Foundations of Digital Humanities)
student project, autumn 2026, by Lucas Jung, Moritz Friedrich and Samuel Zimmermann.

Find the full project report, with methods, results and examples, in the wiki article [Predictive Statements in the Historical Press](https://fdh.epfl.ch/index.php/Predictive_Statements_in_the_Historical_Press).

We extract predictions from digitised historical newspapers of the [Impresso](https://impresso-project.ch/)
corpus, rewrite each one as a dated, self-contained English statement (normalization), and look for
evidence of what actually happened (outcome verification), either in later Impresso newspapers
(method A) or on the web (method B).

## Terminology

- **Normalization**: rewriting a quote into a self-contained, dated English statement (and, in method A,
  a yes/no question), without any knowledge of what happened later.
- **Outcome verification**: searching later sources for what actually happened. A prediction is
  **resolved** only when the evidence settles it as true or false. A lack of evidence leaves it unresolved.

Some experimentation files and field names predate this terminology and still use the word "resolution" for other meanings: `resolution_date` is the expected outcome date, and `resolve_outcomes.py`, `Web_Search_Resolution.py` and `Resolutions_70.xlsx` belong to outcome verification.

## Repository layout

| Folder | Content |
| --- | --- |
| `llm-extraction/` | First language model pipeline: topic-based Impresso search (`manifest.csv`, 10k results), DeepSeek extraction of 819 articles (`extractions.jsonl`) and the 3,473 predictions (`predictions.csv`, `predictions.txt`). These predictions are the input of method B. |
| `outcome-oriented-experiment/` | November experiment: topic-neutral cue queries, extraction with gpt-6-luna and an automated reviewer. |
| `impresso-search/` | Method A, the final Impresso pipeline: sampling, extraction, evaluation and outcome verification in later Impresso newspapers. Results of the 1,000-article run in `1000-articles_run/`. See its README. |
| `web-search/` | Method B: outcome verification by web search (`Web_Search_Resolution.py`), its input list of first-pipeline predictions (`Pred_sorted_by_dates.xlsx`) and the resolved predictions (`Resolutions_70.xlsx`). |
| `analysis/` | Figures and summary numbers for the report (`make_figures.py`). See its README. |
| `images/` | Diagrams and worked examples for the report (`make_images.py`). See its README. |
| `documents/` | Prediction definition, statement types and topics, roadmap, midterm notes, and the reference sample sorted by where each outcome can be found. |
| `exploration/` | Early experiments: keyword cue searches without a language model (`topics_first/`, `topics_second/`) and Impresso API tests (`impresso-api/`). |

`impresso_quota.py` keeps a local count of Impresso searches and item fetches for the scripts in
`llm-extraction/`, `outcome-oriented-experiment/` and `impresso-search/`. It writes
`impresso_usage.json` at the repository root, which is not committed.

## Setup

Use Python `3.10`. The scripts read their keys from the environment: `IMPRESSO_API_TOKEN`
for Impresso, `DEEPSEEK_API_KEY` for `llm-extraction/`, `OPENAI_API_KEY` for `outcome-oriented-experiment/` and
`impresso-search/`, and `MAMMOUTH_API_KEY` for `web-search/`. The scripts in
`outcome-oriented-experiment/` and `impresso-search/` also read a `.env` file at the repository root
(see `outcome-oriented-experiment/.env.example`).
Dependencies of the Impresso pipelines:

```sh
python -m pip install -r outcome-oriented-experiment/requirements.txt
```

Modules: method B needs `pandas`, `openpyxl`, `requests`, `trafilatura`, `beautifulsoup4`, `ddgs` and
`openai`, and the analysis needs `numpy` and `matplotlib`.

Article texts searched or downloaded from Impresso are cached locally and not committed (see `.gitignore`).
