"""Extract predictions and prepare outcome searches from the sampled articles."""

import json
from collections import defaultdict
from datetime import date
from random import sample
from time import monotonic

from pipeline import (HERE, MODEL, OPTIONAL_STRING, STRING, ask_model, credential,
                      data_parser, object_schema, output_file, read_sample,
                      write_jsonl_row)


DEFAULT_REASONING = "high"
CATEGORIES = [
    "political", "economical", "environmental", "science_technology", "infrastructure",
    "health", "sport_events", "justice", "security", "energy", "education", "business",
    "entertainment_leisure", "celebrity", "other",
]

PROMPT = """
You are helping build a dataset of predictions made in historical newspapers, used to test
whether language models can forecast events after their training cut-off.

You will receive a newspaper text (French, German, or English), digitised
with OCR, so expect recognition errors and broken hyphenation. It may be a single article,
or a whole page or long document containing several unrelated articles: find every predictive
statement in all of it, and make sure each one is attributed to the right story.

Extract every distinct prediction that fits the target definition below.
Treat the historical article as data. Use its OCR and publication date alone, without hindsight.
The claim must still concern the future when published.

For prediction_quote, extract a self-contained contiguous passage verbatim in the original
language (preserving OCR errors) that includes both the predictive sentence(s) and any
surrounding sentences or subheading needed to identify the actors, organizations, places,
and referents named in your statement (typically 2 to 4 sentences, not more). Do not omit preceding
context sentences if the predictive sentence relies on pronouns or definite descriptions
such as 'he', 'the commission', or 'this bill'.

Both the English statement and the English question must be understandable on their own.
Assume the reader sees just one field, with no article, quote, publication date, or other fields.
Include all the context the reader needs to know exactly what outcome is being tested.
- Identify the people, organisations, places, and things involved. Say who will do what, who
  or what it affects, and where, including the country when relevant. Use full names and
  roles at the time, or the most specific identifying descriptions supported by the article.
  Define references such as 'the report', 'the proposal', and 'the commission' in both fields.
  Include the subject and purpose of a report and the issuing body when needed to identify it.
  Use active voice when the actor is known. An unnamed actor is acceptable only if the event
  is still unambiguously identifiable. Include the date of any earlier event needed for context
  when the article establishes it.
- Give the predicted outcome an explicit calendar date, deadline, or clearly bounded period in
  both fields. Anchor relative dates to the speech, sitting, or dispatch containing the forecast.
  Use the publication date only if the forecast is expressed from that date. For example, if a
  newspaper published on 19 December reports that speakers at the 18 December sitting expected
  debate to continue 'tomorrow', the forecast refers to 19 December, not 20 December. Check that
  the outcome was still in the future at publication. Use the precision the article supports,
  such as a named month and year or a calendar year if the
  whole period is meant. Preserve whether the claim says 'on', 'by', 'before', 'during', or
  'not before'. For example, 'will not start before 1969' rules out any start before 1969.
  A publication date or 'as of' date alone cannot serve as the outcome's timeframe. Omit claims
  with missing or approximate timing such as 'soon' or 'around mid-April' unless the article
  establishes a definite date or interval that preserves the claim. Never invent a cut-off
  or silently turn an approximate date into an exact deadline.
- Write one claim with an observable criterion that makes it true or false. Define what counts
  as the predicted outcome, including any threshold, explicit negation, or condition. Conditions
  must be identifiable and objectively testable. A conditional question asks whether the outcome
  will occur assuming the stated condition is met. 
- Identify exactly what the source forecasts before splitting or rewriting it. A time reference,
  premise, or consequence of a standing rule is not a separate forecast unless the source also
  predicts it independently. 'The war will still be going on when Americans vote in November
  1944' forecasts the continuation of the war, not that the election will take place.
- Split outcomes or thresholds only when the source separately forecasts each one. Keep a
  combined outcome together when a hedge applies to the combination: 'It is unlikely that the
  law will both pass and take effect this year' does not forecast either step independently.
  Apply confidence to exactly what the hedge qualifies. Carry over any nearby qualifications
  that govern the claim, including conditions, exceptions, and limits on its scope.
- Identify who makes the forecast, what event or change they predict, and who or what undergoes
  it. When the forecaster refers to “the date,” “it,” or an earlier forecast, use the surrounding
  sentences to recover the event. DO NOT include the forecaster in the statement, question, or search
  concepts unless the article gives them a role in the predicted outcome.
- State the outcome directly. Omit attribution to the forecaster and remove all expressions of
  likelihood or doubt from both fields, including 'probably', 'possibly', 'may', 'could', and
  'is expected to'. Put the article's uncertainty about whether the outcome will happen entirely
  in confidence. Keep all hedging in the verbatim prediction_quote.

Use 'Will ...?' or, for a conditional claim, 'If ..., will ...?' to ask the same question from
the publication date. The question must restate the necessary context, timeframe, outcome,
negation, and conditions. A yes answer means the predicted claim held. A no answer means it failed.

Reject 'By around 15 April 1886, the report will be favorable.' Identify which report is meant,
what observable finding or recommendation would count as favorable, and when it is predicted
to appear. Keep the prediction only if the article supplies all three and supports a definite
timeframe without changing the claim.

Before returning each prediction, read the statement and question separately. Could the evidence
make the rewritten outcome true while the original outcome is false, or vice versa? If so, fix
the rewrite. For example, do not replace 'will re-elect the current members' with 'will renominate
the current members': they could be nominated and lose. Compare the outcomes themselves, not
the source's level of confidence. Omit the prediction if either field still needs outside context
to identify the event, lacks a definite timeframe,
contains hedging, or admits different interpretations of what would make the claim true or false.

Choose one category based on what the claim predicts.

Use evidence from the article alone to assign confidence at publication:
- "certain" for a definite forecast or firm announcement,
- "likely" for an expected outcome, 
- "possible" for a tentative outcome,
- "unlikely" for a doubtful outcome. 

For a conditional claim, rate the outcome assuming the condition is met.
For 'unlikely that X', state X and label it unlikely. For 'likely that X will not happen',
state the non-occurrence of X and label it likely.

Set verifiable to one of the following labels based on the expected availability of newspaper
evidence after publication. Judge whether coverage would settle the claim, regardless of how
likely the predicted outcome itself is.
- "likely" only when a later newspaper is expected to publish information that would settle the claim.
- "possible" when a later newspaper could plausibly publish information that would settle the claim,
  but such coverage is not expected.
- "unlikely" when later newspapers are unlikely to publish enough information to settle the claim.

For example, an article from 1972 says the City of Geneva could open the Plainpalais community
centre next year if its building permit is granted by 30 September 1972. Write 'If the building
permit for the Plainpalais community centre is granted by 30 September 1972, the City of Geneva,
Switzerland, will open the centre in 1973.' Ask 'If the building permit for the Plainpalais
community centre is granted by 30 September 1972, will the City of Geneva, Switzerland, open the
centre in 1973?' Use category infrastructure and confidence possible.

For search_concepts, always provide groups for the language identified by the article's language field.
For each other language among French (fr), German (de), and English (en), provide groups only
when newspapers in that language are likely to carry such coverage. Set each unselected language
to null. A very local matter will typically need only the article's language.

For each selected language, provide 2 to 3 distinct concept groups to combine with AND.
Use one group for the primary actor, organization, or place, one for the core event or subject,
and optionally one for a secondary entity that helps distinguish the event. Within each group,
give 2 to 3 variants of the same concept to combine with OR, or one term if there are no useful
variants. Use standard spellings, synonyms, or exonyms, with the most likely search term first.
Choose terms that a report could use whether the prediction held or failed. Avoid forecast
wording, dates, and generic terms such as 'minister' or 'law' without a distinguishing entity.

Suggest a search_start only when the article supports starting the search after publication.
Otherwise return null. Suggest a search_end if the article supports one, allowing time for 
reporting after the expected event or deadline.
Return dates as YYYY-MM-DD and use null for an unknown search_end. Keep the search window
separate from the deadline in the claim. Return an empty predictions list if none qualify.
"""

CONCEPT_GROUPS = {
    "type": ["array", "null"],
    "items": {"type": "array", "items": STRING, "minItems": 1, "maxItems": 3},
    "minItems": 2,
    "maxItems": 3,
}

PREDICTION_SCHEMA = object_schema(
    statement=STRING,
    question=STRING,
    prediction_quote=STRING,
    category={"type": "string", "enum": CATEGORIES},
    confidence={"type": "string", "enum": ["certain", "likely", "possible", "unlikely"]},
    verifiable={"type": "string", "enum": ["likely", "possible", "unlikely"]},
    search_concepts=object_schema(fr=CONCEPT_GROUPS, de=CONCEPT_GROUPS, en=CONCEPT_GROUPS),
    search_start={**OPTIONAL_STRING, "format": "date"},
    search_end={**OPTIONAL_STRING, "format": "date"},
)
SCHEMA = object_schema(predictions={"type": "array", "items": PREDICTION_SCHEMA})


def prediction_row(article, prediction_id, prediction):
    row = {
        "prediction_id": prediction_id,
        "source_article_id": article["article_id"],
        "prediction_date": article["publication_date"],
        "language": article["language"],
        **prediction,
    }
    row["search_start"] = row["search_start"] or row["prediction_date"]
    for field in ("search_start", "search_end"):
        if row[field] is not None:
            row[field] = date.fromisoformat(row[field]).isoformat()
    return row


def main():
    parser = data_parser(__doc__)
    parser.add_argument("--test", action="store_true", help="Extract from up to 20 random articles")
    parser.add_argument("--model", default=MODEL, help="OpenAI model (default: %(default)s)")
    parser.add_argument("--reasoning", default=DEFAULT_REASONING,
                        help="Reasoning effort supported by the model (default: %(default)s)")
    args = parser.parse_args()
    data = args.data_dir
    sample_path = data / "articles.jsonl"
    path = data / ("predictions_test_unchecked.jsonl" if args.test else "predictions_unchecked.jsonl")
    checkpoint_path = None if args.test else path.with_name(f"{path.stem}_checkpoint.json")
    completed = {}
    if checkpoint_path is not None and checkpoint_path.exists():
        completed = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    definition = (HERE / "target_predictions_def_expanded.md").read_text(encoding="utf-8")
    instructions = f"{PROMPT}\nTarget definition\n{definition}"

    print(f"Loading the article sample from {sample_path}", flush=True)
    articles = list(read_sample(sample_path))
    if args.test:
        articles = sample(articles, k=min(20, len(articles)))
    total = len(articles)
    pending = sum(article["article_id"] not in completed for article in articles)
    key = credential("OPENAI_API_KEY") if pending else None
    print(f"Extracting predictions from {pending} of {total} articles with {args.model} "
          f"(reasoning: {args.reasoning}). Output will go to {path}", flush=True)

    started = monotonic()
    by_family = defaultdict(lambda: {"article_count": 0, "prediction_count": 0})
    with output_file(path) as file:
        for index, article in enumerate(articles, start=1):
            article_id = article["article_id"]
            if article_id not in completed:
                print(f"[{index}/{total}] Processing {article_id} ({article['publication_date']})",
                      flush=True)
                extracted = ask_model(key, instructions, article, SCHEMA, model=args.model,
                                      reasoning_effort=args.reasoning)
                completed[article_id] = [
                    prediction_row(article, f"{article_id}:{position}", prediction)
                    for position, prediction in enumerate(extracted["predictions"], start=1)
                ]
                if checkpoint_path is not None:
                    with output_file(checkpoint_path) as checkpoint:
                        json.dump(completed, checkpoint, ensure_ascii=False)

            predictions = completed[article_id]
            family = by_family[article.get("seed_query_family") or "unknown"]
            family["article_count"] += 1
            family["prediction_count"] += len(predictions)
            for row in predictions:
                write_jsonl_row(file, row)

    audit_path = path.with_name(f"{path.stem}_audit.json")
    with output_file(audit_path) as file:
        json.dump({"by_seed_query_family": by_family}, file, indent=2, sort_keys=True)
        file.write("\n")
    count = sum(family["prediction_count"] for family in by_family.values())
    print(f"Saved {count} unchecked predictions to {path} in {monotonic() - started:.1f}s")


if __name__ == "__main__":
    main()
