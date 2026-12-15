"""Collect a target number of unique articles from the Impresso seed queries."""

import json
from collections import Counter, deque
from itertools import islice
from random import Random

from pipeline import (UsageCounter, cached_article, data_parser, impresso_client, output_file,
                      read_sample, search, write_jsonl_row)


LANGUAGES = ("fr", "de", "en")
TARGET_ARTICLES = 1000
YEARS = range(1732, 2022)
PAGE_SIZE = 20
RESULT_WINDOW = 100
MIN_ARTICLE_CHARS = 200
MAX_ARTICLE_CHARS = 15_000
MIN_OCR_QUALITY = 0.7


def count_by_year(articles):
    return Counter(int(article["publication_date"][:4]) for article in articles)


def allocate(quotas, years, slots):
    while years and slots > 0:
        lowest_quota = min(quotas[year] for year in years)
        lowest_years = [year for year in years if quotas[year] == lowest_quota]
        count = min(slots, len(lowest_years))
        # Spread extra slots across tied years in chronological order.
        for i in range(count):
            index = (2 * i + 1) * len(lowest_years) // (2 * count)
            quotas[lowest_years[index]] += 1
        slots -= count


def sample_year(client, usage, iter_queries, existing_ids, year, rejections):
    from impresso import DateRange

    date_range = DateRange(f"{year}-01-01", f"{year}-12-31")
    seen = set(existing_ids)
    queries = [(language, family, query) for language in LANGUAGES
               for family, query in iter_queries(language)]
    Random(year).shuffle(queries)
    pending = deque(
        sample_query(client, usage, language, family, query, date_range, year, seen, rejections)
        for language, family, query in queries
    )
    # Give each query one eligible article per turn, resuming from its current page.
    while pending:
        candidates = pending.popleft()
        article = next(candidates, None)
        if article is not None:
            pending.append(candidates)
            yield article


def sample_query(client, usage, language, family, query, date_range, year, seen, rejections):
    offset = 0
    while offset < RESULT_WINDOW:
        print(f"Searching {year} {language}/{family} at offset {offset}", flush=True)
        page = search(client, usage, **query, date_range=date_range, offset=offset,
                      limit=min(PAGE_SIZE, RESULT_WINDOW - offset))
        hits = page.raw["data"]
        for hit in hits:
            article_id = hit["id"]
            if article_id in seen:
                rejections["duplicate article"] += 1
                continue
            seen.add(article_id)
            title = (hit.get("text") or {}).get("title") or ""
            if "[REDACTED]" in title:
                rejections["redacted title"] += 1
                continue
            ocr_quality = (hit.get("semanticEnrichments") or {}).get("ocrQuality")
            if ocr_quality is None:
                rejections["missing OCR score"] += 1
                continue
            if ocr_quality < MIN_OCR_QUALITY:
                rejections[f"OCR score below {MIN_OCR_QUALITY:.2f}"] += 1
                continue
            article = cached_article(client, usage, hit, rejections=rejections)
            if article is None:
                continue
            if article["publication_date"][:4] != str(year):
                rejections["publication year mismatch"] += 1
                continue
            article_length = len(article["text"].strip())
            if article_length < MIN_ARTICLE_CHARS:
                rejections[f"OCR shorter than {MIN_ARTICLE_CHARS} characters"] += 1
                continue
            if article_length > MAX_ARTICLE_CHARS:
                rejections[f"OCR longer than {MAX_ARTICLE_CHARS:,} characters"] += 1
                continue
            yield {**article, "language": language, "seed_query_family": family}
        offset += len(hits)
        if not hits or offset >= page.total:
            break


def write_sample(index, articles):
    with output_file(index) as file:
        for article_id, article in articles.items():
            write_jsonl_row(file, {
                "article_id": article_id,
                "language": article["language"],
                "seed_query_family": article["seed_query_family"],
            })
    audit = {
        "article_count": len(articles),
        "by_year": count_by_year(articles.values()),
        "by_newspaper_id": Counter(article["newspaper_id"] for article in articles.values()),
        "by_language": Counter(article["language"] for article in articles.values()),
        "by_seed_query_family": Counter(article["seed_query_family"] for article in articles.values()),
    }
    with output_file(index.with_name("article_audit.json")) as file:
        json.dump(audit, file, indent=2, sort_keys=True)
        file.write("\n")


def main():
    parser = data_parser(__doc__)
    parser.add_argument("--target", type=int, default=TARGET_ARTICLES,
                        help=f"Total unique source articles to collect (default: {TARGET_ARTICLES})")
    parser.add_argument("--start-year", type=int, default=YEARS.start,
                        help=f"First publication year to search (default: {YEARS.start})")
    args = parser.parse_args()
    if args.target < 1:
        parser.error("--target must be positive")
    if args.start_year not in YEARS:
        parser.error(f"--start-year must be between {YEARS.start} and {YEARS.stop - 1}")
    years = range(args.start_year, YEARS.stop)
    index = args.data_dir / "articles.jsonl"
    articles = {}
    if index.exists():
        articles = {article["article_id"]: article for article in read_sample(index, migrate=True)}
    usage = UsageCounter()
    print(f"Starting with {len(articles)} articles. Target: {args.target}.", flush=True)
    try:
        if len(articles) < args.target:
            from impresso_prediction_seed_queries import iter_queries

            client = impresso_client()
            counts = count_by_year(articles.values())
            quotas = counts.copy()
            allocate(quotas, years, args.target - len(articles))
            for i, year in enumerate(years):
                missing = quotas[year] - counts[year]
                if not missing:
                    continue
                rejections = Counter()
                requested = missing
                candidates = sample_year(client, usage, iter_queries, articles, year, rejections)
                try:
                    for article in islice(candidates, requested):
                        article_id = article["article_id"]
                        articles[article_id] = article
                        missing -= 1
                        print(f"[{len(articles)}/{args.target}] Selected {article_id}", flush=True)
                finally:
                    reasons = ", ".join(f"{reason}: {count:,}" for reason, count in rejections.most_common())
                    print(f"{year}: selected {requested - missing}/{requested} | {reasons or 'No rejections'}",
                          flush=True)
                allocate(quotas, years[i + 1:], missing)
    finally:
        write_sample(index, articles)
        print(f"Saved {len(articles)} article IDs to {index}", flush=True)
        print(usage.summary(), flush=True)
    if len(articles) < args.target:
        raise SystemExit(f"Seed queries yielded {len(articles)} eligible articles, below the target of {args.target}.")


if __name__ == "__main__":
    main()
