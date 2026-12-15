"""Shared file and API helpers for the pipeline."""

import argparse
import json
import logging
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
EXISTING = ROOT / "outcome-oriented-experiment"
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


def read_sample(path, *, migrate=False, article_ids=None):
    for row in read_jsonl(path):
        if article_ids is not None and row["article_id"] not in article_ids:
            continue
        if "text" in row:
            if migrate:
                save_article(row["article_id"], row)
            yield row
        else:
            article = json.loads(article_path(row["article_id"]).read_text(encoding="utf-8"))
            yield {**article, **row}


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
        api_url="https://impresso-project.ch/public-api/v1",
        api_bearer_token=credential("IMPRESSO_API_TOKEN"),
    )


def retry_impresso(request, *args, **kwargs):
    from time import sleep

    from impresso.api_client.errors import UnexpectedStatus
    from impresso.util.error import ImpressoError

    delay = 60
    while True:
        try:
            return request(*args, **kwargs)
        except (ImpressoError, UnexpectedStatus) as error:
            status = error.error.status if isinstance(error, ImpressoError) else error.status_code
            if status not in (418, 429):
                raise
            logging.getLogger(__name__).warning(
                "Impresso HTTP %d after SDK retries; retrying the same request in %ds", status, delay,
            )
            sleep(delay)
            delay = min(delay * 2, 300)


def search(client, usage, **query):
    result = retry_impresso(client.search.find, **query)
    usage.record("search_results", len(result.raw["data"]))
    return result


class ArticleDownloadLimitReached(Exception):
    """The caller declined a new article download."""


def cached_article(client, usage, hit, *, rejections=None, allow_download=None):
    article_id = hit["id"]
    path = article_path(article_id)
    if path.exists():
        record = json.loads(path.read_text(encoding="utf-8"))
        if record is not None and "rejection_reason" not in record:
            return record
        reason = record["rejection_reason"] if record is not None else "cached rejection (reason unavailable)"
    else:
        from httpx import TransportError
        from impresso.util.error import ImpressoError

        try:
            article, reason = article_from_hit(client, usage, hit, allow_download=allow_download)
        except ImpressoError as error:
            if error.error.status not in (404, 503):
                raise
            reason = f"Impresso HTTP {error.error.status}"
            print(f"Skipping {article_id}: {reason}", flush=True)
        except (json.JSONDecodeError, TransportError):
            reason = "unreadable article response"
            print(f"Skipping {article_id}: {reason}", flush=True)
        else:
            save_article(article_id, article if reason is None else {"rejection_reason": reason})
            if reason is None:
                return article
    if rejections is not None:
        rejections[reason] += 1
    return None


def article_from_hit(client, usage, hit, *, allow_download=None):
    info = hit.get("text") or {}
    meta = hit.get("meta") or {}
    if info.get("itemType") not in (None, "ar", "article"):
        return None, "ineligible item type"
    if not (info.get("content") and info.get("itemType") and meta.get("date")):
        if allow_download is not None and not allow_download():
            raise ArticleDownloadLimitReached
        print(f"Downloading {hit['id']}", flush=True)
        item = retry_impresso(client.content_items.get, hit["id"])
        usage.record("item_fetches", 1)
        hit = {**hit, **item.raw}
        info = hit.get("text") or {}
        meta = hit.get("meta") or {}
    text = info.get("content") or ""
    publication_date = meta.get("date")
    if info.get("itemType") not in ("ar", "article"):
        return None, "ineligible item type"
    if not publication_date:
        return None, "missing publication date"
    if not text.strip():
        return None, "empty OCR"
    if "[REDACTED]" in text:
        return None, "redacted OCR"
    return {
        "article_id": hit["id"],
        "publication_date": publication_date[:10],
        "newspaper_id": meta.get("mediaId") or hit["id"].rsplit("-", 5)[0],
        "language": info.get("originalLangCode") or info.get("langCode"),
        "title": info.get("title"),
        "text": text,
    }, None


def object_schema(**properties):
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


def ask_model(key, instructions, payload, schema, *, model=MODEL, reasoning_effort="high", audit=None):
    request = Request(
        "https://api.openai.com/v1/responses",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        data=json.dumps({
            "model": model,
            "store": False,
            "reasoning": {"effort": reasoning_effort},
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
    response_text = "".join(parts)
    if audit is not None:
        audit.update(prompt=instructions, input=payload, schema=schema, response=response_text,
                     model=model, reasoning_effort=reasoning_effort)
    return json.loads(response_text)
