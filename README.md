# news-predictions

Predictive statements in the historical press: an EPFL DH-405 (Foundations of Digital Humanities)
student project, autumn 2026, by Lucas Jung, Moritz Friedrich and Samuel Zimmermann.

We extract predictions from digitised historical newspapers of the [Impresso](https://impresso-project.ch/)
corpus, rewrite each one as a dated, self-contained English statement (normalization), and look for
evidence of what actually happened (outcome verification), either in later Impresso newspapers
(method A) or on the web (method B).

## Repository layout

| Folder | Content |
| --- | --- |
| `llm/` | First language model pipeline: topic-based Impresso search (`manifest.csv`, 10k results), DeepSeek extraction of 819 articles (`extractions.jsonl`) and the 3,473 predictions (`predictions.csv`, `predictions.txt`). These predictions are the input of method B. |
| `outcome-oriented/` | November experiment: topic-neutral cue queries, extraction with gpt-6-luna and an automated reviewer. |
| `outcome-oriented-lite/` | Method A, the final Impresso pipeline: sampling, extraction, evaluation and outcome verification in later Impresso newspapers. Results of the 1,000-article run in `1000-articles_run/`. See its README. |
| `web-search/` | Method B: outcome verification by web search (`Web_Search_Resolution.py`), its input list of first-pipeline predictions (`Pred_sorted_by_dates.xlsx`) and the resolved predictions (`Resolutions_70.xlsx`). |
| `analysis/` | Figures and summary numbers for the report (`make_figures.py`). See its README. |
| `documents/` | Prediction definition, statement types and topics, roadmap, midterm notes, and the reference sample sorted by where each outcome can be found. |
| `exploration/` | Early experiments: keyword cue searches without a language model (`topics_first/`, `topics_second/`) and Impresso API tests (`impresso-api/`). |

`impresso_quota.py` and `impresso_usage.json` keep a shared count of Impresso searches and item
fetches for the scripts in `llm/`, `outcome-oriented/` and `outcome-oriented-lite/`.

## Setup

Use Python 3.10 or newer. The scripts read their keys from the environment: `IMPRESSO_API_TOKEN`
for Impresso, `DEEPSEEK_API_KEY` for `llm/`, `OPENAI_API_KEY` for `outcome-oriented/` and
`outcome-oriented-lite/`, and `MAMMOUTH_API_KEY` for `web-search/`. The `outcome-oriented` pipelines
also read a `.env` file at the repository root (see `outcome-oriented/.env.example`).
Dependencies of the Impresso pipelines:

```sh
python -m pip install -r outcome-oriented/requirements.txt
```

Method B also needs `pandas`, `openpyxl`, `requests`, `trafilatura`, `beautifulsoup4`, `ddgs` and
`openai`, and the analysis needs `numpy` and `matplotlib`.

Article texts downloaded from Impresso are cached locally and not committed (see `.gitignore`).
