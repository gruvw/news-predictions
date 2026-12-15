# Images

`make_images.py` draws the explanatory images of the wiki article (the data charts are in
`analysis/figures/`, made by `analysis/make_figures.py`).

```sh
python images/make_images.py
```

| Image | Content |
| --- | --- |
| `1_lead_quote_to_statement.png` | A predictive sentence from La Liberté (20 February 1995) and the statement extracted from it |
| `2_certainty_verifiability.png` | The two properties of a target prediction, with four examples |
| `3_final_pipeline.png` | The final pipeline: method A (Impresso search) and method B (online search) |
| `4_methodA_worked_example.png` | A complete example of method A: the Panama Canal prediction of 30 September 1915 |
| `5_methodB_worked_example.png` | A complete example of method B: the election of Pascal Couchepin, 6 March 1998 |

The two worked examples are read from the result files (`impresso-search/1000-articles_run/` and
`web-search/Resolutions_70.xlsx`), so their text is the actual pipeline output. Numbers in
`3_final_pipeline.png` are written in the script and come from the same files.
Only matplotlib is needed (the script reuses the spreadsheet reader of `analysis/make_figures.py`).
