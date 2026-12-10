"""Collect a target number of unique articles from the Impresso seed queries."""

import json
from collections import Counter, deque

from pipeline import (UsageCounter, cached_article, data_parser, impresso_client, output_file,
                      read_sample, save_article, search, write_jsonl_row)


LANGUAGES = ("fr", "de", "en")
TARGET_ARTICLES = 100
PAGE_SIZE = 20
RESULT_WINDOW = 5_000
MIN_ARTICLE_CHARS = 200


def sample_articles(client, usage, iter_queries, existing_ids):
    seen = set(existing_ids)
    pending = deque((language, family, query, 0) for language in LANGUAGES
                    for family, query in iter_queries(language))
    while pending:
        language, family, query, offset = pending.popleft()
        print(f"Searching {language}/{family} at offset {offset}", flush=True)
        page = search(client, usage, **query, offset=offset, limit=min(PAGE_SIZE, RESULT_WINDOW - offset))
        hits = page.raw["data"]
        for hit in hits:
            article_id = hit["id"]
            if article_id in seen:
                continue
            seen.add(article_id)
            article = cached_article(client, usage, hit)
            if article is None or len(article["text"].strip()) < MIN_ARTICLE_CHARS:
                continue
            if "seed_query_family" not in article:
                article["language"] = language
                article["seed_query_family"] = family
                save_article(article_id, article)
            yield article
        next_offset = offset + len(hits)
        if hits and next_offset < min(page.total, RESULT_WINDOW):
            pending.append((language, family, query, next_offset))


def write_sample(index, articles):
    with output_file(index) as file:
        for article_id in articles:
            write_jsonl_row(file, {"article_id": article_id})
    audit = {
        "article_count": len(articles),
        "by_year": Counter(article["publication_date"][:4] for article in articles.values()),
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
    args = parser.parse_args()
    if args.target < 1:
        parser.error("--target must be positive")
    index = args.data_dir / "articles.jsonl"
    articles = {}
    if index.exists():
        articles = {article["article_id"]: article for article in read_sample(index, migrate=True)}
    usage = UsageCounter()
    print(f"Starting with {len(articles)} articles. Target: {args.target}.", flush=True)
    try:
        if len(articles) < args.target:
            from impresso_prediction_seed_queries import iter_queries

            for article in sample_articles(impresso_client(), usage, iter_queries, articles):
                article_id = article["article_id"]
                articles[article_id] = article
                print(f"[{len(articles)}/{args.target}] Selected {article_id}", flush=True)
                if len(articles) >= args.target:
                    break
    finally:
        write_sample(index, articles)
        print(f"Saved {len(articles)} article IDs to {index}", flush=True)
        print(usage.summary(), flush=True)
    if len(articles) < args.target:
        raise SystemExit(f"Seed queries yielded {len(articles)} eligible articles, below the target of {args.target}.")


if __name__ == "__main__":
    main()
