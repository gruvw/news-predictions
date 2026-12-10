"""Shared file and API helpers for the three pipeline steps."""

import argparse
import json
import os
import re
import sys
from contextlib import contextmanager
from http import HTTPStatus
from io import TextIOWrapper
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EXISTING = ROOT / "outcome-oriented"
DATA = HERE / "data"
ARTICLE_CACHE = DATA / "articles"
MODEL = "gpt-6-luna"
STRING = {"type": "string"}
OPTIONAL_STRING = {"type": ["string", "null"]}

sys.path.append(str(ROOT))
from impresso_quota import UsageCounter


def data_parser(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--data-dir", type=Path, default=DATA)
    return parser


def read_jsonl(path):
    with path.open(encoding="utf-8") as file:
        for line in file:
            if line.strip():
                yield json.loads(line)


def write_jsonl_row(file, row):
    file.write(json.dumps(row, ensure_ascii=False) + "\n")


def article_path(article_id):
    if not re.fullmatch(r"[\w.-]+", article_id):
        raise ValueError(f"Invalid Impresso article ID: {article_id!r}")
    return ARTICLE_CACHE / f"{article_id}.json"


def save_article(article_id, article):
    with output_file(article_path(article_id)) as file:
        json.dump(article, file, ensure_ascii=False, indent=2)
        file.write("\n")


def read_sample(path, *, migrate=False):
    for row in read_jsonl(path):
        if "text" in row:
            if migrate:
                save_article(row["article_id"], row)
            yield row
        else:
            yield json.loads(article_path(row["article_id"]).read_text(encoding="utf-8"))


@contextmanager
def output_file(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="", delete=False,
                            dir=path.parent, suffix=".tmp") as file:
        temporary = Path(file.name)
        try:
            yield file
            file.close()
            temporary.replace(path)
        finally:
            file.close()
            temporary.unlink(missing_ok=True)


def credential(name):
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"Set {name} in the repository .env or environment.")
    return value


def impresso_client():
    from impresso.client import ImpressoClient

    # The pinned SDK uses the newer name for status 422 when parsing errors.
    if not hasattr(HTTPStatus, "UNPROCESSABLE_CONTENT"):
        HTTPStatus.UNPROCESSABLE_CONTENT = HTTPStatus.UNPROCESSABLE_ENTITY
    if isinstance(sys.stdout, TextIOWrapper):
        # The SDK prints Unicode characters in retry messages, even on legacy Windows consoles.
        sys.stdout.reconfigure(errors="backslashreplace")
    return ImpressoClient(
        api_url="https://dev.impresso-project.ch/public-api/v1",
        api_bearer_token=credential("IMPRESSO_API_TOKEN"),
    )


def search(client, usage, **query):
    result = client.search.find(**query)
    usage.record("search_results", len(result.raw["data"]))
    return result


def cached_article(client, usage, hit):
    article_id = hit["id"]
    path = article_path(article_id)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    from httpx import TransportError
    from impresso.util.error import ImpressoError

    try:
        article = article_from_hit(client, usage, hit)
    except ImpressoError as error:
        if error.error.status not in (404, 503):
            raise
        print(f"Skipping {article_id}: Impresso returned HTTP {error.error.status}", flush=True)
        return None
    except (json.JSONDecodeError, TransportError):
        print(f"Skipping {article_id}: Impresso did not return a readable article response", flush=True)
        return None
    save_article(article_id, article)
    return article


def article_from_hit(client, usage, hit):
    info = hit.get("text") or {}
    meta = hit.get("meta") or {}
    if info.get("itemType") not in (None, "ar", "article"):
        return None
    if not (info.get("content") and info.get("itemType") and meta.get("date")):
        print(f"Downloading {hit['id']}", flush=True)
        item = client.content_items.get(hit["id"])
        usage.record("item_fetches", 1)
        hit = {**hit, **item.raw}
        info = hit.get("text") or {}
        meta = hit.get("meta") or {}
    text = info.get("content") or ""
    publication_date = meta.get("date")
    if (info.get("itemType") not in ("ar", "article") or not publication_date
            or not text.strip() or "[REDACTED]" in text):
        return None
    return {
        "article_id": hit["id"],
        "publication_date": publication_date[:10],
        "newspaper_id": meta.get("mediaId") or hit["id"].rsplit("-", 5)[0],
        "language": info.get("originalLangCode") or info.get("langCode"),
        "title": info.get("title"),
        "text": text,
    }


def object_schema(**properties):
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


def ask_model(key, instructions, payload, schema):
    request = Request(
        "https://api.openai.com/v1/responses",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        data=json.dumps({
            "model": MODEL,
            "store": False,
            "reasoning": {"effort": "low"},
            "instructions": instructions,
            "input": json.dumps(payload, ensure_ascii=False),
            "text": {"format": {"type": "json_schema", "name": "result", "strict": True,
                                "schema": schema}},
        }).encode("utf-8"),
    )
    with urlopen(request, timeout=180) as response:
        raw = json.load(response)
    if raw["status"] != "completed":
        raise RuntimeError(f"OpenAI response {raw['id']} ended with status {raw['status']}")
    parts = [part["text"] for item in raw["output"] if item["type"] == "message"
             for part in item["content"] if part["type"] == "output_text"]
    if not parts:
        raise RuntimeError(f"OpenAI response {raw['id']} did not return structured text")
    return json.loads("".join(parts))
