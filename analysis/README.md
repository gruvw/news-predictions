# Analysis

`make_figures.py` computes the figures and the summary numbers used in the wiki article.

```sh
python analysis/make_figures.py
```

It needs Python 3.10+, `numpy` and `matplotlib` (spreadsheets are read with the standard library).
It only reads the result files and writes to `analysis/figures/`:

| Figure | Content | Data |
| --- | --- | --- |
| `PSHP_fig1_pipeline_funnel.png` | Articles and predictions left at each step of method A and method B | both methods |
| `PSHP_fig2_category_mix.png` | Share of predictions by category: first pipeline (Federal Gazette vs newspapers) and method A | `llm-extraction/`, method A |
| `PSHP_fig3_first_pipeline_horizon.png` | Horizon of the first-pipeline predictions (the input of method B) | `llm-extraction/` |
| `PSHP_fig4_methodA_extraction_yield.png` | Share of sampled articles with at least one prediction, by period, cue family and language | method A |
| `PSHP_fig5_methodA_resolution_rates.png` | Share of checked predictions resolved true or false, by verifiability label, category and period | method A |
| `PSHP_fig6_methodA_resolved_timeline.png` | Each resolved prediction: publication year and time until the evidence was printed | method A |
| `PSHP_fig7_methodB_results.png` | Resolved share for Federal Gazette vs newspaper predictions, and websites cited as evidence | method B |
| `PSHP_fig8_accuracy_by_confidence.png` | Outcome of resolved predictions by the confidence stated in the article | both methods |

`figures/summary.json` holds the counts behind the figures.

## Inputs

- First pipeline: `llm-extraction/predictions.csv`.
- Method A: `impresso-search/1000-articles_run/`.
- Method B: `web-search/Pred_sorted_by_dates.xlsx` (input list, sorted newest first) and
  `web-search/Resolutions_70.xlsx` (resolved predictions). The processed set is taken as rows 2 to
  1101 of the input list (`METHOD_B_LAST_ROW`), the end of the last batch configured in
  `web-search/Web_Search_Resolution.py`. Change this constant if the run covered a different range.

The older keyword experiments in `exploration/` are not analysed here.
