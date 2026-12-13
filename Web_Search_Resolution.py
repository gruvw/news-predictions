import os
import re
import json
import time
import difflib
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests
import trafilatura
from bs4 import BeautifulSoup
from ddgs import DDGS
from openai import OpenAI

# ===================== CONFIGURATION =====================
API_BASE_URL = "https://api.mammouth.ai/v1"
#MODEL = "claude-haiku-5-5"
MODEL = "gpt-6-luna"
BASE_DIR = Path(__file__).resolve().parent
#INPUT_CSV = BASE_DIR / "llm" / "predictions_sport_election.csv"
INPUT_FILE = BASE_DIR / "Resolutions" / "Pred_sorted.xlsx"
OUTPUT_CSV = BASE_DIR / "Resolutions" / "resolutions_sorted_pred_1072-1101.csv" 
CSV_SEP = ";"   # séparateur lisible directement dans Excel FR
#SAMPLE_SIZE = 50
#SEED = 42
LIGNE_DEBUT =1072
LIGNE_FIN = 1101        # incluse
RESULTS_PER_QUERY = 8
MAX_CANDIDATE_PAGES = 12               # pages téléchargées par tour de recherche
MAX_SOURCES = 6                        # sources envoyées au LLM par tour
MAX_CHARS_PER_PAGE = 12000
MAX_LINKS_PER_PAGE = 40                # liens internes proposés au LLM pour le suivi de liens
MAX_LINKS_FOLLOWED = 3                 # pages ouvertes via le suivi de liens
QUOTE_MATCH_THRESHOLD = 0.85
PRICE_IN_PER_M = 1.0
PRICE_OUT_PER_M = 5.0
#BUDGET_USD = 1.8
EXCLUDED_DOMAINS = ["impresso-project.ch"]
VERDICTS = {"vrai", "faux", "partiellement vrai", "invérifiable"}
HEADERS = {"User-Agent": "Mozilla/5.0 (research project, digital humanities)"}

STATUT_RESOLUE = "résolue"
STATUT_SUBJECTIVE = "subjective"
STATUT_ABSENCE = "absence d'info sur le web"
# =========================================================

client = OpenAI(base_url=API_BASE_URL, api_key=os.environ["MAMMOUTH_API_KEY"])
spent_usd = 0.0

SYS_TRIAGE = """You help historians check whether predictions published in old newspapers came true.
You receive one prediction with its publication context. Do NOT say whether it came true and do NOT use your own knowledge of the outcome.
Tasks:
1. Decide if the prediction is SUBJECTIVE. Mark it subjective ONLY if it is a pure opinion, value judgement, vague mood or unfalsifiable statement for which NO documented fact could ever settle the question. If the prediction mentions a specific person, organisation, place, event, number or date, it is NOT subjective: treat it as verifiable even if it is hard to check.
2. If not subjective, extract the ENTITIES that identify the topic, so that a search engine can find the page about it:
   - "entities": 1 to 4 short names (person, organisation, treaty, competition, place, rare technical term). Each one 1 to 3 words, in the language in which it is most commonly written (original spelling of a treaty or foreign term if distinctive).
   - "year": the year or season of the expected outcome (4 digits, or "1970-1971" for a season), or "" if unknown.
   - "alt_entities": 0 to 2 alternative names or translations of the main entity (e.g. English/French/German form).
Do NOT write full queries, do NOT describe the document you hope to find: give only the names.
Answer with JSON only: {"subjective": true or false, "reason": "...", "entities": ["..."], "year": "...", "alt_entities": ["..."]}"""

SYS_RESOLVE = """You check whether a historical prediction came true, using ONLY the source texts provided (web pages and search snippets). Do not use your own knowledge of the outcome.
Rules:
- Any verdict other than "invérifiable" requires a passage that reports what actually happened. A passage that only repeats the prediction or an expectation is NOT evidence.
- The passage must concern the same people/event and the same time period as the prediction. Reasonable inference from a clear passage is allowed (e.g. a report that the event took place on a date within the expected period).
- "quote": copy 1 to 3 consecutive sentences from the chosen source as faithfully as possible. No translation, no paraphrase, no ellipsis.
- verdict: "vrai", "faux" (did not happen, or the opposite happened), "partiellement vrai" (main element happened but a detail differs), "invérifiable" (no source establishes the outcome).
- If "invérifiable", explain precisely in failure_reason (sources off-topic, event mentioned but outcome missing, wrong year, ambiguous identity...).
- "resolution": 1 to 3 sentences in French describing what actually happened according to the source and why this leads to the verdict.
- "evidence": "directe" if the passage states the outcome explicitly, "indirecte" if inference is needed.
JSON only: {"verdict": "...", "source_id": number or null, "quote": "...", "resolution": "...", "evidence": "directe or indirecte", "failure_reason": "..."}"""

SYS_REFORMULATE = """You help a researcher find a web source reporting the ACTUAL outcome of a historical prediction. A first search round failed.
You receive the prediction, the queries already tried, and the titles of the pages found (relevant or not).
Propose a NEW set of search queries, different from those already tried. Learn from the pages found:
- if the pages found were about the right topic but did not contain the outcome, target the page that would (e.g. the season, the final results, the later event, the year after);
- if the pages were off-topic, change the entity (other spelling, other language, broader or narrower concept).
Each query: 2 to 4 keywords maximum, names + year, no full sentences, no description of an ideal document.
JSON only: {"queries": ["...", "...", "...", "..."], "reason": "short explanation in French"}"""

SYS_LINKS = """You help a researcher find the page containing the outcome of a historical prediction.
You receive the prediction and, for several web pages already read, a list of internal links (numbered). The pages were on the right topic but did not state the outcome.
Choose the links (at most 3) most likely to lead to a page that reports what actually happened (for example a page about the corresponding season, event, year, or final results). Choose none if no link looks useful.
JSON only: {"links": [numbers], "reason": "short explanation in French"}"""


def call_llm(system, user):
    """Envoie une requête au LLM, comptabilise le coût estimé et renvoie la réponse JSON parsée."""
    global spent_usd
    last_error = None
    for attempt in range(3):
        try:
            r = client.chat.completions.create(
                model=MODEL,
                #temperature=0,
                max_tokens=5000,
                messages=[{"role": "system", "content": system},
                          {"role": "user", "content": user}],
            )
            if r.usage:
                spent_usd += (r.usage.prompt_tokens * PRICE_IN_PER_M
                              + r.usage.completion_tokens * PRICE_OUT_PER_M) / 1e6
            text = r.choices[0].message.content
            match = re.search(r"\{.*\}", text, re.S)
            return json.loads(match.group(0))
        except Exception as e:
            last_error = e
            print(f"   [LLM tentative {attempt+1}/3] {type(e).__name__}: {e}")
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Échec de l'appel LLM : {last_error}")


def horizon_days(publication_date, resolution_date):
    """Calcule l'écart en jours entre la publication et la date de résolution attendue (dates partielles acceptées)."""
    try:
        p = date.fromisoformat(str(publication_date)[:10])
        parts = str(resolution_date).split("-")
        r = date(int(parts[0]),
                 int(parts[1]) if len(parts) > 1 else 1,
                 int(parts[2]) if len(parts) > 2 else 1)
        return max(0, (r - p).days)
    except Exception:
        return None


def normalize(text):
    """Uniformise un texte (casse, apostrophes, guillemets, tirets, espaces) pour comparer citation et page."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"[‘’´`]", "'", text)
    text = re.sub(r"[“”«»„]", '"', text)
    text = re.sub(r"[–—‑]", "-", text)
    return re.sub(r"\s+", " ", text).strip()


def quote_in_source(quote, source_text):
    """Vérifie que la citation figure dans la page, exactement ou de façon approchée (tolère de petites variations)."""
    q = normalize(quote or "").replace("...", " ").replace("…", " ")
    q = re.sub(r"\s+", " ", q).strip()
    if len(q) < 20:
        return False
    s = normalize(source_text)
    if q in s:
        return True
    matcher = difflib.SequenceMatcher(None, s, q, autojunk=False)
    matched = sum(b.size for b in matcher.get_matching_blocks())
    return matched / len(q) >= QUOTE_MATCH_THRESHOLD


def extract_keywords(statement):
    """Extrait les termes discriminants de la prédiction (noms propres, nombres) pour classer les passages."""
    words = re.findall(r"\b[A-ZÀ-Ý][\wÀ-ÿ'-]+|\b\d{2,4}\b", statement)
    stop = {"The", "A", "An", "In", "On", "At", "Of", "He", "She", "It", "They",
            "This", "That", "Will", "Would", "Tuesday", "Monday", "Wednesday",
            "Thursday", "Friday", "Saturday", "Sunday"}
    return {w.lower() for w in words if w not in stop}


def build_short_queries(entities, year, alt_entities):
    """Construit nous-mêmes des requêtes courtes (entité + année, entité seule) à partir des entités extraites."""
    entities = [e.strip() for e in entities if isinstance(e, str) and e.strip()][:4]
    alts = [e.strip() for e in alt_entities if isinstance(e, str) and e.strip()][:2]
    year = str(year or "").strip()
    queries = []
    for e in entities:
        if year:
            queries.append(f"{e} {year}")
        queries.append(e)
    if len(entities) >= 2:
        queries.append(f"{entities[0]} {entities[1]}" + (f" {year}" if year else ""))
    for a in alts:
        queries.append(f"{a} {year}".strip())
    unique = list(dict.fromkeys(queries))     # dédoublonne en conservant l'ordre
    return unique[:6]


def search_web(queries):
    """Lance les requêtes de recherche une à une et renvoie une liste dédoublonnée de résultats hors domaines exclus."""
    seen, results = set(), []
    ddgs = DDGS()
    for q in queries:
        try:
            hits = ddgs.text(q, max_results=RESULTS_PER_QUERY) or []
        except Exception:
            hits = []
        for h in hits:
            url = h.get("href", "")
            if not url or url in seen or any(d in url for d in EXCLUDED_DOMAINS):
                continue
            seen.add(url)
            results.append({"title": h.get("title", ""), "url": url, "snippet": h.get("body", "")})
        time.sleep(1.5)
    return results


def fetch_page(url):
    """Télécharge une page HTML et renvoie (texte principal, liste de liens internes)."""
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        if r.status_code != 200 or "html" not in r.headers.get("Content-Type", ""):
            return None, []
        text = trafilatura.extract(r.text, include_comments=False, include_tables=True)
        return text, extract_links(r.text, url)
    except Exception:
        return None, []


def extract_links(html, base_url):
    """Extrait les liens internes (même domaine) d'une page, avec leur texte, pour le suivi de liens."""
    links, seen = [], set()
    try:
        soup = BeautifulSoup(html, "html.parser")
        base_domain = urlparse(base_url).netloc
        for a in soup.find_all("a", href=True):
            href = urljoin(base_url, a["href"]).split("#")[0]
            label = a.get_text(" ", strip=True)
            if (urlparse(href).netloc != base_domain or href in seen
                    or href == base_url or len(label) < 3 or len(label) > 120):
                continue
            seen.add(href)
            links.append({"label": label, "url": href})
            if len(links) >= MAX_LINKS_PER_PAGE:
                break
    except Exception:
        pass
    return links


def relevant_excerpt(text, keywords):
    """Classe les paragraphes selon les mots-clés trouvés ; si aucun ne correspond, garde le début de la page."""
    paragraphs = [p.strip() for p in text.split("\n") if len(p.strip()) > 40]
    if not paragraphs:
        return ""
    scored = [(sum(k in p.lower() for k in keywords), i, p) for i, p in enumerate(paragraphs)]
    ranked = sorted(scored, key=lambda s: (-s[0], s[1]))
    chosen, total = [], 0
    for _, i, p in ranked:
        if total + len(p) > MAX_CHARS_PER_PAGE:
            continue
        chosen.append((i, p))
        total += len(p)
    return "\n".join(p for _, p in sorted(chosen))


def collect_sources(results, keywords, already_read):
    """Télécharge les pages candidates (hors déjà lues) ; renvoie les sources utilisables et les liens trouvés."""
    sources, link_pool = [], []
    for res in results[:MAX_CANDIDATE_PAGES]:
        if res["url"] in already_read:
            continue
        text, links = fetch_page(res["url"])
        already_read.add(res["url"])
        excerpt = relevant_excerpt(text, keywords) if text else ""
        if not excerpt and len(res["snippet"]) > 60:
            excerpt = res["snippet"]
        if excerpt:
            sources.append({"title": res["title"], "url": res["url"], "text": excerpt})
            link_pool.append({"from": res["url"], "title": res["title"], "links": links})
        if len(sources) >= MAX_SOURCES:
            break
    return sources, link_pool


def follow_links(context, link_pool, keywords, already_read):
    """Demande au LLM quels liens internes ouvrir, puis télécharge ces pages comme nouvelles sources."""
    flat, lines = [], []
    for pool in link_pool:
        if not pool["links"]:
            continue
        lines.append(f"\nPage: {pool['title']} ({pool['from']})")
        for link in pool["links"]:
            flat.append(link)
            lines.append(f"  {len(flat)}. {link['label']}")
    if not flat:
        return []
    answer = call_llm(SYS_LINKS, f"{context}\n\nLINKS:{chr(10).join(lines)}")
    chosen = [n for n in answer.get("links", []) if isinstance(n, int) and 1 <= n <= len(flat)]
    new_sources = []
    for n in chosen[:MAX_LINKS_FOLLOWED]:
        link = flat[n - 1]
        if link["url"] in already_read:
            continue
        text, _ = fetch_page(link["url"])
        already_read.add(link["url"])
        excerpt = relevant_excerpt(text, keywords) if text else ""
        if excerpt:
            new_sources.append({"title": link["label"], "url": link["url"], "text": excerpt})
    return new_sources


def try_resolve(context, sources):
    """Soumet les sources au LLM et renvoie sa réponse brute (verdict, citation, résolution)."""
    sources_block = "\n\n".join(f"[{i}] {s['title']} — {s['url']}\n{s['text']}"
                                for i, s in enumerate(sources, 1))
    return call_llm(SYS_RESOLVE, f"{context}\n\nSOURCES:\n{sources_block}")


def validate_answer(answer, sources):
    """Contrôle le verdict, la source désignée et la citation. Renvoie (source, citation, verdict) ou (None, None, raison)."""
    verdict = str(answer.get("verdict", "")).strip().lower()
    if verdict not in VERDICTS:
        return None, None, f"Verdict non conforme renvoyé par le LLM : {verdict!r}."
    if verdict == "invérifiable":
        return None, None, "Sources consultées insuffisantes : " + str(answer.get("failure_reason", ""))
    sid = answer.get("source_id")
    if not isinstance(sid, int) or not 1 <= sid <= len(sources):
        return None, None, "Le LLM a désigné une source inexistante : réponse rejetée."
    source = sources[sid - 1]
    quote = str(answer.get("quote", ""))
    if not quote_in_source(quote, source["text"]):
        return None, None, f"Citation introuvable dans {source['url']} : réponse rejetée (risque d'hallucination)."
    return source, quote, verdict


def new_record(row):
    """Crée la ligne de sortie avec les métadonnées de la prédiction et des champs de résultat vides."""
    return {
        "statement": row["statement"],
        "statut": STATUT_ABSENCE,
        "verdict": "invérifiable",
        "resolution": "",
        "source_url": "",
        "mots_cles": "",
        "tour_resolution": "",
        "liens_suivis": "",
        "stage_echec": "",
        "citation_source": "",
        "citation_verifiee": False,
        "confiance_resolution": "aucune",
        "sources_consultees": "",
        "article_id": row["article_id"],
        "publication_date": row["publication_date"],
        "media": row["media"],
        "language": row["language"],
        "category": row["category"],
        "quote_originale": row["quote"],
        "resolution_date_attendue": row["resolution_date"],
        "horizon_jours": horizon_days(row["publication_date"], row["resolution_date"]),
        "confiance_predicteur": row["confidence"],
        "cout_cumule_usd": 0.0,
    }


def fail(record, statut, stage, reason):
    """Marque une prédiction comme non résolue avec son statut, l'étape d'échec et la raison détaillée."""
    record["statut"] = statut
    record["verdict"] = "invérifiable"
    record["stage_echec"] = stage
    record["resolution"] = reason
    return record


def succeed(record, source, quote, verdict, answer, tour):
    """Remplit la ligne de sortie d'une prédiction résolue."""
    record.update({
        "statut": STATUT_RESOLUE,
        "verdict": verdict,
        "resolution": str(answer.get("resolution", "")),
        "source_url": source["url"],
        "citation_source": quote,
        "citation_verifiee": True,
        "confiance_resolution": "élevée" if answer.get("evidence") == "directe" else "moyenne",
        "tour_resolution": tour,
        "stage_echec": "",
    })
    return record


def process_row(row):
    """Traite une prédiction : triage, tour 1 (entités), suivi de liens, tour 2 (reformulation), verdict validé."""
    rec = new_record(row)
    context = (f"Prediction: {row['statement']}\n"
               f"Original quote ({row['language']}): {row['quote']}\n"
               f"Published: {row['publication_date']} in {row['media']}\n"
               f"Expected resolution date: {row['resolution_date']}")
    keywords = extract_keywords(row["statement"])
    already_read = set()
    all_sources_urls = []
    last_reason, last_stage = "", "2_recherche"

    # --- Triage + entités ---
    triage = call_llm(SYS_TRIAGE, context)
    if triage.get("subjective"):
        return fail(rec, STATUT_SUBJECTIVE, "1_triage",
                    "Prédiction subjective : " + str(triage.get("reason", "")))

    # --- Tour 1 : requêtes courtes construites à partir des entités ---
    queries_t1 = build_short_queries(triage.get("entities", []), triage.get("year", ""),
                                     triage.get("alt_entities", []))
    if not queries_t1:
        return fail(rec, STATUT_ABSENCE, "1_triage", "Aucune entité exploitable extraite de la prédiction.")
    rec["mots_cles"] = "T1: " + " | ".join(queries_t1)

    results_t1 = search_web(queries_t1)
    sources_t1, link_pool = [], []
    if results_t1:
        sources_t1, link_pool = collect_sources(results_t1, keywords, already_read)
        all_sources_urls += [s["url"] for s in sources_t1]
    if sources_t1:
        answer = try_resolve(context, sources_t1)
        source, quote, outcome = validate_answer(answer, sources_t1)
        if source:
            rec["sources_consultees"] = " | ".join(all_sources_urls)
            return succeed(rec, source, quote, outcome, answer, "1")
        last_reason, last_stage = outcome, "4_verdict" if "insuffisantes" in outcome else "6_citation"
    else:
        last_reason = (f"{len(results_t1)} résultats mais aucune page lisible." if results_t1
                       else "Aucun résultat de recherche au tour 1.")
        last_stage = "3_lecture_pages" if results_t1 else "2_recherche"

    # --- Suivi de liens (pages du tour 1 sur le bon sujet) ---
    linked_sources = []
    if link_pool:
        linked_sources = follow_links(context, link_pool, keywords, already_read)
        if linked_sources:
            rec["liens_suivis"] = " | ".join(s["url"] for s in linked_sources)
            all_sources_urls += [s["url"] for s in linked_sources]
            answer = try_resolve(context, linked_sources + sources_t1[:3])
            pool = linked_sources + sources_t1[:3]
            source, quote, outcome = validate_answer(answer, pool)
            if source:
                rec["sources_consultees"] = " | ".join(all_sources_urls)
                return succeed(rec, source, quote, outcome, answer, "1+liens")
            last_reason, last_stage = outcome, "4_verdict" if "insuffisantes" in outcome else "6_citation"

    # --- Tour 2 : reformulation informée par les résultats du tour 1 ---
    seen_titles = "\n".join(f"- {r['title']} ({r['url']})" for r in results_t1[:15]) or "(aucun résultat)"
    refo = call_llm(SYS_REFORMULATE,
                    f"{context}\n\nQueries already tried: {queries_t1}\n\nPages found:\n{seen_titles}")
    queries_t2 = [q for q in refo.get("queries", []) if isinstance(q, str) and q not in queries_t1][:5]
    if queries_t2:
        rec["mots_cles"] += " || T2: " + " | ".join(queries_t2)
        results_t2 = search_web(queries_t2)
        sources_t2, _ = collect_sources(results_t2, keywords, already_read) if results_t2 else ([], [])
        if sources_t2:
            all_sources_urls += [s["url"] for s in sources_t2]
            answer = try_resolve(context, sources_t2)
            source, quote, outcome = validate_answer(answer, sources_t2)
            if source:
                rec["sources_consultees"] = " | ".join(all_sources_urls)
                return succeed(rec, source, quote, outcome, answer, "2")
            last_reason, last_stage = outcome, "4_verdict" if "insuffisantes" in outcome else "6_citation"
        elif not results_t2 and not sources_t1:
            last_reason, last_stage = "Aucun résultat aux deux tours de recherche.", "2_recherche"

    rec["sources_consultees"] = " | ".join(all_sources_urls)
    return fail(rec, STATUT_ABSENCE, last_stage, last_reason)


def main():
    """Charge les prédictions, les traite dans l'ordre du fichier sur la plage choisie, reprend le travail déjà fait et écrit les résultats au fil de l'eau."""
    df = pd.read_excel(INPUT_FILE, dtype=str, keep_default_na=False)
    df.columns = df.columns.str.strip().str.lower()
    #df = pd.read_csv(INPUT_CSV, sep=CSV_SEP)
    #df = pd.read_csv(INPUT_CSV)

    # Numéro de ligne dans le fichier : la 1re ligne de données est la ligne 2 (après l'en-tête)
    df["_ligne"] = df.index + 2

    # Sélection de la plage, dans l'ordre du document
    selection = df[(df["_ligne"] >= LIGNE_DEBUT) & (df["_ligne"] <= LIGNE_FIN)]
    #selection = selection[selection["verifiable"].astype(str).str.lower() == "true"]

    done = set()
    if os.path.exists(OUTPUT_CSV):
        done = set(pd.read_csv(OUTPUT_CSV, sep=CSV_SEP)["statement"])

    print(f"Lignes {LIGNE_DEBUT} à {LIGNE_FIN} : {len(selection)} prédictions à traiter.")

    for i, (_, row) in enumerate(selection.iterrows(), 1):
        if row["statement"] in done:
            continue
        try:
            rec = process_row(row)
        except Exception as e:
            rec = fail(new_record(row), STATUT_ABSENCE, "0_erreur_technique", f"Erreur technique : {e}")
        rec["cout_cumule_usd"] = round(spent_usd, 4)
        pd.DataFrame([rec]).to_csv(OUTPUT_CSV, mode="a", index=False, sep=CSV_SEP,
                                   encoding="utf-8-sig", header=not os.path.exists(OUTPUT_CSV))
        print(f"[ligne {row['_ligne']} | {i}/{len(selection)}] {rec['statut']:<28} {rec['stage_echec']:<20} "
              f"T={rec['tour_resolution'] or '-':<8} {spent_usd:.3f} $  {row['statement'][:55]}")

    print(f"\nTerminé. Coût estimé de ce lancement : {spent_usd:.3f} $")

if __name__ == "__main__":
    main()