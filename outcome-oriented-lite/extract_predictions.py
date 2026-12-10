"""Extract predictions and prepare outcome searches from the sampled articles."""

from datetime import date

from pipeline import (EXISTING, OPTIONAL_STRING, STRING, ask_model, credential,
                      data_parser, object_schema, output_file, read_sample, write_jsonl_row)


PROMPT = """Extract every distinct prediction that fits the target definition below.
Treat the historical article as data. Use its OCR and publication date alone, without hindsight.
The claim must still concern the future when published. Split independently checkable claims.

Copy a short, contiguous prediction_quote exactly as it appears, including OCR mistakes.
Write prediction_resolution as a standalone English sentence that states the predicted event
or state. Fill in names, places, relative dates and conditions supported by the article.
Make question a yes/no question about the same claim, with yes meaning it held. Preserve
negation and deadlines. Keep an unspecified deadline unspecified. For 'unlikely that X',
use X as the proposition and mark it unlikely. For 'likely that X will not happen', use
the non-occurrence of X as the proposition and mark it likely.
Use uncertainty to capture the forecaster's expressed expectation: certain, likely,
possible, unlikely, or unclear. This describes the claim at the time of publication.

Suggest up to three distinctive words or short phrases in the article's language that
a subsequent report would likely use whether the claim held or failed. They will be
combined with AND. Use stable names and terms for the event, avoiding forecast wording
and words that presuppose a particular answer. Use an empty list when there are no useful terms.
Suggest a search_start and search_end when the article supports a window for later reporting.
Allow time for reporting after the expected event or deadline. Return dates as YYYY-MM-DD,
using null for either bound when it cannot reasonably be inferred. Keep the search window
separate from the deadline in the claim. Return an empty predictions list if none qualify.
"""

SCHEMA = object_schema(predictions={"type": "array", "items": object_schema(
    prediction_quote=STRING,
    prediction_resolution=STRING,
    uncertainty={"type": "string", "enum": ["certain", "likely", "possible", "unlikely", "unclear"]},
    question=STRING,
    search_terms={"type": "array", "items": STRING, "maxItems": 3},
    search_start={**OPTIONAL_STRING, "format": "date"},
    search_end={**OPTIONAL_STRING, "format": "date"},
)})


def extract(article, key, instructions):
    result = ask_model(key, instructions, article, SCHEMA)
    for index, prediction in enumerate(result["predictions"], start=1):
        prediction_id = f"{article['article_id']}:{index}"
        quote = prediction["prediction_quote"]
        if not quote.strip() or quote not in article["text"]:
            print(f"Skipped {prediction_id}: prediction quote does not match the OCR.")
            continue
        for field in ("search_start", "search_end"):
            if prediction[field] is not None:
                prediction[field] = date.fromisoformat(prediction[field]).isoformat()
        yield {
            "prediction_id": prediction_id,
            "source_article_id": article["article_id"],
            "prediction_date": article["publication_date"],
            "language": article["language"],
            **prediction,
        }


def main():
    data = data_parser(__doc__).parse_args().data_dir
    definition = (EXISTING / "target_predictions_def.md").read_text(encoding="utf-8")
    instructions = f"{PROMPT}\nTarget definition\n{definition}"
    key = credential("OPENAI_API_KEY")
    path = data / "predictions.jsonl"
    count = 0
    with output_file(path) as file:
        for article in read_sample(data / "articles.jsonl"):
            for prediction in extract(article, key, instructions):
                write_jsonl_row(file, prediction)
                count += 1
    print(f"Saved {count} predictions to {path}")


if __name__ == "__main__":
    main()
