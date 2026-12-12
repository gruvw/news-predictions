# How outcome resolution works

[`resolve_outcomes.py`](resolve_outcomes.py) searches for later newspaper evidence, not for a repetition of the prediction. A search hit alone never determines the outcome.

```mermaid
flowchart TD
    A["Load checked predictions and saved outcomes"] --> B{"Already saved or excluded?"}
    B -->|Yes| C["Skip prediction"]
    B -->|No| D{"Usable concepts and primary dates?"}
    D -->|No| N["Save no_candidates"]
    D -->|Yes| E["Schedule available stages: 3 groups, 2 groups, single terms"]
    E --> F["Run next stage and filter Impresso hits"]
    F --> G{"Any new usable articles?"}
    G -->|Yes| H["Rank passages and assess the original claim"]
    H --> I{"Final assessment for this stage?"}
    I -->|True or false with valid citations| J["Save resolved"]
    I -->|Claim mismatch| K["Save inconclusive and stop"]
    I -->|Other null| L{"More stages?"}
    G -->|No| L
    L -->|Yes| F
    L -->|No| M["Save latest status and assessment"]
```

## Search stages

The primary start is the later of `search_start` and the day after publication. The primary end is `search_end` capped at today, or today if unset. The extension, if any, starts the next day and ends on the one-year anniversary of the primary end, capped at today. Dates are inclusive.

| Stage | Date range | Queries per language | Hits per query |
| --- | --- | --- | ---: |
| 1 | Primary window | Every three-group AND combination | 15 |
| 2 | Extension only | Every two-group AND combination | 5 |
| 3 | Primary window and any extension, in one range | One query per distinct term | 3 |

Alternatives within a group are OR-connected. Empty stages are skipped. A later stage runs only if the earlier stages did not resolve the claim or find a claim mismatch. No hits, unusable hits, and inconclusive evidence all allow fallback.

## Evidence and output

1. Skip saved prediction IDs and predictions without a search start. Optional flags also skip `unlikely` predictions or predictions without a search end. The resolver expects current-format predictions and checkpoints; it does not migrate legacy rows.
2. Fetch one relevance-ranked result page per query without full OCR. Interleave query results by rank and deduplicate by article ID. Skip the source article, seen IDs, redacted titles, and reprints identified by language, date, and normalized title. Reuse cached content where possible; reject unusable OCR and articles outside the stage's dates.
3. Allow at most ten uncached article fetches per prediction, reserving two slots for each later stage. The Impresso SDK retries transient responses. If HTTP 429 or 418 persists after its retries, wait and retry the same search or fetch, beginning at 60 seconds and backing off to five minutes. These retries don't consume extra article slots.
4. Score overlapping 300-word OCR passages every 250 words against the full concept groups for that language. Score each group by exact match (100) or the best fuzzy match for a variant of at least five characters. Keep two passages per article. Send up to eight passages in date order, including up to two of the best new passages from the current stage.
5. Ask the model whether the passages settle the original quote, including any condition and deadline. False requires positive evidence against the prediction; silence and repeated forecasts do not count. Verify that every cited excerpt appears in the supplied OCR under the cited article ID, ignoring whitespace differences. If configured, a review model replaces a low-confidence assessment after the same checks.
6. Append each processed prediction to `outcomes.jsonl`, including candidate IDs and any assessment. `no_candidates` means no search hits or no usable query window; `no_transcript` means hits but no usable article; `inconclusive` means the evidence was assessed but did not settle the claim. Only `resolved` rows go into `dataset.csv`, with lowercase `true` or `false`.
