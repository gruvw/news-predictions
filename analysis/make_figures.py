"""Generate the analysis figures and summary numbers for the wiki article.

Usage (from the repository root):

    python analysis/make_figures.py

Inputs (read-only):
- First pipeline: llm-extraction/predictions.csv (3,473 predictions, DeepSeek extraction).
- Method A (Impresso outcome search): impresso-search/1000-articles_run/.
- Method B (web outcome search): web-search/, the input sheet Pred_sorted_by_dates.xlsx and the
  resolved results Resolutions_70.xlsx.

Outputs: analysis/figures/*.png and analysis/figures/summary.json.
Only the standard library, numpy and matplotlib are needed.
"""

import csv
import io
import json
import re
import statistics
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter, PercentFormatter  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "analysis" / "figures"
METHOD_A_DIR = "impresso-search/1000-articles_run"
METHOD_B_DIR = REPO / "web-search"
# Web_Search_Resolution.py was run in batches over rows of Pred_sorted_by_dates.xlsx (sorted
# newest first). Its last batch ends at row 1101, so rows 2-1101 (the first 1,100 predictions)
# are taken as the processed set. Adjust if the run covered a different range.
METHOD_B_LAST_ROW = 1101
GAZETTES = {"Bundesblatt", "Feuille Fédérale"}

# Material Design palette: Blue 600 and Red 600 with a Grey 400 middle (colour-blind safe).
BLUE, RED, GREY = "#1E88E5", "#E53935", "#BDBDBD"  # Material Blue 600, Red 600, Grey 400
STAGE = "#90CAF9"  # lighter blue step for the intermediate stages
INK, INK_2, INK_3, GRID = "#212121", "#616161", "#9E9E9E", "#EEEEEE"
OUTCOME_COLORS = {"true": BLUE, "partly true": GREY, "false": RED}


def label_color(fill):
    """Dark text on light fills (grey), white text on the saturated ones."""
    return INK if fill == GREY else "white"

plt.rcParams.update({
    "font.family": "Inter", "font.size": 10.5, "axes.titlesize": 11.5, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.edgecolor": INK_3, "axes.labelcolor": INK_2,
    "axes.linewidth": 0.6, "xtick.color": INK_2, "ytick.color": INK_2, "xtick.major.width": 0.6,
    "ytick.major.width": 0.6, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "legend.frameon": False, "figure.dpi": 100, "savefig.dpi": 300, "savefig.bbox": "tight",
    "figure.facecolor": "white", "axes.facecolor": "white",
})


def fmt_int(n):
    """Swiss apostrophe thousands separator, as in the article."""
    return f"{n:,}".replace(",", "'")


# ---------------------------------------------------------------- loading


def read_repo_text(rel):
    return (REPO / rel).read_text(encoding="utf-8")


def read_jsonl(rel):
    return [json.loads(line) for line in read_repo_text(rel).splitlines() if line.strip()]


def read_xlsx(path):
    """Minimal .xlsx reader (first sheet) returning a list of dicts keyed by the header row."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
          "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    tag = "{%s}" % ns["m"]
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter(tag + "t")))
        workbook = ET.fromstring(z.read("xl/workbook.xml"))
        rels = {r.get("Id"): r.get("Target")
                for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        first = workbook.find("m:sheets", ns)[0]
        target = rels[first.get("{%s}id" % ns["r"])].lstrip("/")
        target = target if target.startswith("xl/") else "xl/" + target
        rows = []
        for row in ET.fromstring(z.read(target)).iter(tag + "row"):
            cells = {}
            for c in row.findall("m:c", ns):
                letters = re.match(r"[A-Z]+", c.get("r")).group(0)
                col = 0
                for ch in letters:
                    col = col * 26 + ord(ch) - 64
                v = c.find("m:v", ns)
                if c.get("t") == "s" and v is not None:
                    value = shared[int(v.text)]
                elif c.get("t") == "inlineStr":
                    value = "".join(x.text or "" for x in c.iter(tag + "t"))
                else:
                    value = v.text if v is not None else ""
                cells[col - 1] = value
            if cells:
                rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
    header = [h.strip().lower() for h in rows[0]]
    return [dict(zip(header, r)) for r in rows[1:]]


def excel_date(value):
    """Dates in Resolutions_70.xlsx are partly stored as Excel serial numbers."""
    if re.fullmatch(r"\d{5}(\.0+)?", value or ""):
        return (date(1899, 12, 30) + timedelta(days=int(float(value)))).isoformat()
    return value


def year_of(article_id):
    return int(re.search(r"-(\d{4})-\d\d-\d\d-", article_id).group(1))


def load_first_pipeline():
    with open(REPO / "llm-extraction" / "predictions.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_method_a():
    return {
        "articles": read_jsonl(f"{METHOD_A_DIR}/articles.jsonl"),
        "unchecked": read_jsonl(f"{METHOD_A_DIR}/predictions_unchecked.jsonl"),
        "checked": read_jsonl(f"{METHOD_A_DIR}/predictions_checked.jsonl"),
        "rejected": read_jsonl(f"{METHOD_A_DIR}/predictions_rejected.jsonl"),
        "outcomes": read_jsonl(f"{METHOD_A_DIR}/outcomes_audited.jsonl"),
    }


def load_method_b():
    selected = read_xlsx(METHOD_B_DIR / "Pred_sorted_by_dates.xlsx")
    resolved = read_xlsx(METHOD_B_DIR / "Resolutions_70.xlsx")
    for row in resolved:
        row["publication_date"] = excel_date(row["publication_date"])
        row["outcome"] = {"1": "true", "0": "false", "partiellement vrai": "partly true"}[row["verdict"]]
    processed = selected[:METHOD_B_LAST_ROW - 1]
    return {"selected": selected, "processed": processed, "resolved": resolved}


# ---------------------------------------------------------------- helpers


def horizon_days(publication_date, expected):
    """Same convention as the article: YYYY -> 1 July, YYYY-MM -> 15th of the month."""
    parts = expected.strip().split("-")
    if not parts[0]:
        return None
    try:
        y = int(parts[0])
        m, d = (7, 1) if len(parts) == 1 else (int(parts[1]), int(parts[2]) if len(parts) > 2 else 15)
        return (date(y, m, d) - date.fromisoformat(publication_date)).days
    except ValueError:
        return None


def pretty_category(c):
    return {"sport_events": "sport and events", "science_technology": "science and tech",
            "entertainment_leisure": "entertainment"}.get(c, c)


def bar_label(ax, x, y, text, **kw):
    ax.text(x, y, text, va="center", ha="left", fontsize=9.5, color=INK_2, **kw)


def save(fig, name):
    """Save under the wiki upload name, e.g. 1_pipeline_funnel.png -> PSHP_fig1_pipeline_funnel.png."""
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"PSHP_fig{name}"
    fig.savefig(path)
    plt.close(fig)
    print("wrote", path)


# ---------------------------------------------------------------- figures


def fig_funnel(a, b, summary):
    """1. From searched articles to resolved outcomes, for both outcome methods."""
    out_a = Counter(str(o["outcome"]).lower() for o in a["outcomes"] if o["status"] == "resolved")
    out_b = Counter(r["outcome"] for r in b["resolved"])
    with_pred = len({p["source_article_id"] for p in a["unchecked"]})
    searched_a = sum(o["status"] != "no_candidates" for o in a["outcomes"])
    stages_a = [("Articles sampled from Impresso", len(a["articles"])),
                ("Articles with at least one prediction", with_pred),
                ("Predictions extracted (gpt-6-luna)", len(a["unchecked"])),
                ("Predictions passing the evaluator", len(a["checked"])),
                ("Predictions with candidate articles", searched_a),
                ("Outcome resolved", sum(out_a.values()))]
    stages_b = [("Predictions of the first pipeline", 3473),
                ("Selected (verifiable, not 'certain')", len(b["selected"])),
                ("Processed with web search", len(b["processed"])),
                ("Outcome resolved", sum(out_b.values()))]
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 4.6),
                             gridspec_kw={"wspace": 0.95, "hspace": 0.6, "height_ratios": [5, 1]})
    for col, title, stages, outcome, order in (
            (0, "Method A: Impresso search (1'000-article run)", stages_a, out_a, ["true", "false"]),
            (1, "Method B: web search (first-pipeline predictions)", stages_b, out_b,
             ["true", "partly true", "false"])):
        ax = axes[0, col]
        y = list(range(len(stages)))[::-1]
        top = max(v for _, v in stages)
        for i, (yi, (_, v)) in enumerate(zip(y, stages)):
            last = i == len(stages) - 1
            ax.barh(yi, v, color=BLUE if last else STAGE, height=0.62)
            text = fmt_int(v) if not last else f"{v} ({v / stages[-2][1]:.1%} of the step above)"
            bar_label(ax, v + top * 0.015, yi, text)
        ax.set_yticks(y, [s for s, _ in stages])
        ax.set_title(title)
        ax.grid(axis="y", visible=False)
        ax.set_xlim(0, top * 1.35)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt_int(int(v))))
        # Outcome split of the resolved predictions, on its own 100% scale so it stays readable.
        ax = axes[1, col]
        total = sum(outcome.values())
        left = 0
        for key in order:
            n = outcome.get(key, 0)
            ax.barh(0, n / total, left=left, color=OUTCOME_COLORS[key], height=0.8, edgecolor="white",
                    linewidth=1.5, label=key)
            ax.text(left + n / total / 2, 0, str(n), ha="center", va="center", fontsize=9.5,
                    color=label_color(OUTCOME_COLORS[key]), fontweight="bold")
            left += n / total
        ax.set_xlim(0, 1)
        ax.set_yticks([])
        ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.tick_params(axis="x", labelsize=8.5)
        ax.grid(axis="y", visible=False)
        ax.spines["left"].set_visible(False)
        ax.set_title(f"Outcome of the {total} resolved predictions", fontsize=10.5, fontweight="normal")
        ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=9.5, handlelength=1.2)
    save(fig, "1_pipeline_funnel.png")
    summary["funnel"] = {"method_a": dict(stages_a) | {"resolved": dict(out_a)},
                         "method_b": dict(stages_b) | {"resolved": dict(out_b)}}


def fig_category_mix(first, a, summary):
    """2. Which topics the predictions are about, depending on how the articles were selected."""
    groups = [
        ("First pipeline, Federal Gazette", [p["category"] for p in first if p["media"] in GAZETTES], GREY),
        ("First pipeline, newspapers", [p["category"] for p in first if p["media"] not in GAZETTES], RED),
        ("Method A (topic-neutral search)", [p["category"] for p in a["checked"]], BLUE),
    ]
    shares = {name: {c: n / len(cats) for c, n in Counter(cats).items()} for name, cats, _ in groups}
    cats = sorted({c for _, cs, _ in groups for c in cs},
                  key=lambda c: -sum(s.get(c, 0) for s in shares.values()))
    main = [c for c in cats if max(s.get(c, 0) for s in shares.values()) >= 0.03 and c != "other"]
    rest = [c for c in cats if c not in main]
    fig, ax = plt.subplots(figsize=(8, 5))
    height = 0.26
    rows = main + ["other (smaller categories)"]
    for i, (name, cs, color) in enumerate(groups):
        vals = [shares[name].get(c, 0) for c in main] + [sum(shares[name].get(c, 0) for c in rest)]
        ys = [len(rows) - 1 - j + (1 - i) * height for j in range(len(rows))]
        ax.barh(ys, vals, height=height - 0.03, color=color, label=f"{name} (n={fmt_int(len(cs))})")
    ax.set_yticks(range(len(rows))[::-1], [pretty_category(c) for c in rows])
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xlabel("Share of the predictions of each group")
    ax.grid(axis="y", visible=False)
    ax.set_title("Prediction categories by article selection")
    ax.legend(loc="lower right")
    save(fig, "2_category_mix.png")
    summary["category_shares"] = {k: {c: round(v, 3) for c, v in d.items()} for k, d in shares.items()}


def fig_horizon(first, summary):
    """3. Horizons of the first pipeline (also the input of method B)."""
    bins = [(0, 1, "same day"), (1, 8, "1 to 7 days"), (8, 32, "8 days to 1 month"),
            (32, 92, "1 to 3 months"), (92, 366, "3 months to 1 year"), (366, 731, "1 to 2 years"),
            (731, 1827, "2 to 5 years"), (1827, 3653, "5 to 10 years"), (3653, 10 ** 9, "over 10 years")]
    counts = Counter()
    hs = []
    for p in first:
        h = horizon_days(p["publication_date"], p["resolution_date"])
        if h is None:
            continue
        hs.append(h)
        label = "before publication" if h < 0 else next(lab for lo, hi, lab in bins if lo <= h < hi)
        counts[label] += 1
    labels = ["before publication"] + [b[2] for b in bins]
    vals = [counts[label] for label in labels]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    x = range(len(labels))
    ax.bar(x, vals, color=[INK_3] + [BLUE] * len(bins), width=0.7)
    for xi, v in zip(x, vals):
        ax.text(xi, v + 8, str(v), ha="center", va="bottom", fontsize=9.5, color=INK_2)
    ax.set_xticks(list(x), labels, rotation=30, ha="right")
    ax.set_ylabel("Predictions")
    ax.set_ylim(0, max(vals) * 1.12)
    ax.grid(axis="x", visible=False)
    ax.set_title(f"Horizon of the first-pipeline predictions (n={fmt_int(len(hs))})")
    save(fig, "3_first_pipeline_horizon.png")
    hs.sort()
    summary["first_pipeline_horizon"] = {"n": len(hs), "median_days": statistics.median(hs),
                                         "negative": counts["before publication"],
                                         "bins": {label: counts[label] for label in labels}}


def fig_extraction_yield(a, summary):
    """4. Share of sampled articles that contained at least one prediction (method A)."""
    per_article = Counter(p["source_article_id"] for p in a["unchecked"])
    arts = a["articles"]

    def period(aid):
        y = year_of(aid)
        return "1760-1799" if y < 1800 else f"{y // 50 * 50}-{y // 50 * 50 + 49}" if y < 2000 else "2000-2021"

    family_names = {"forecast_frame": "forecast\nframe",
                    "likelihood_and_future": "likelihood\n+ future",
                    "long_horizon": "long\nhorizon",
                    "modal_or_future_form_and_calendar": "future\n+ calendar"}
    lang_names = {"fr": "French", "de": "German", "en": "English"}
    panels = [("By period of publication", period, None),
              ("By search cue family", lambda aid: fam[aid], family_names),
              ("By language", lambda aid: lang[aid], lang_names)]
    fam = {x["article_id"]: x["seed_query_family"] for x in arts}
    lang = {x["article_id"]: x["language"] for x in arts}
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 3.8), sharey=True,
                             gridspec_kw={"width_ratios": [6, 4, 3], "wspace": 0.08})
    result = {}
    for ax, (title, key, names) in zip(axes, panels):
        groups = defaultdict(list)
        for x in arts:
            groups[key(x["article_id"])].append(per_article[x["article_id"]])
        order = sorted(groups) if names is None else list(names)
        shares = [sum(n > 0 for n in groups[g]) / len(groups[g]) for g in order]
        ax.bar(range(len(order)), shares, color=BLUE, width=0.62)
        for i, g in enumerate(order):
            preds = sum(groups[g])
            ax.text(i, shares[i] + 0.01, f"{preds} pred.\n{len(groups[g])} art.", ha="center",
                    va="bottom", fontsize=8.5, color=INK_2)
        ax.set_xticks(range(len(order)), [names[g] if names else g for g in order],
                      fontsize=8.5 if names else 8, rotation=0 if names else 30,
                      ha="center" if names else "right")
        ax.set_title(title, fontsize=10.5)
        ax.grid(axis="x", visible=False)
        result[title] = {g: {"articles": len(groups[g]), "with_prediction": sum(n > 0 for n in groups[g]),
                             "predictions": sum(groups[g])} for g in order}
    axes[0].yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    axes[0].set_ylabel("Articles with at least one prediction")
    axes[0].set_ylim(0, 0.6)
    fig.suptitle("Method A: extraction yield of the 1'000 sampled articles", x=0.125, ha="left",
                 fontweight="bold", fontsize=11.5, y=1.02)
    save(fig, "4_methodA_extraction_yield.png")
    summary["method_a_yield"] = result


def fig_resolution_rates(a, summary):
    """5. Share of checked predictions resolved by method A, split into true and false."""
    outs = a["outcomes"]

    def period(o):
        y = int(o["prediction"]["prediction_date"][:4])
        return "before 1850" if y < 1850 else "1850-1899" if y < 1900 else "1900-1949" if y < 1950 \
            else "1950-1999" if y < 2000 else "2000-2021"

    cat_counts = Counter(o["prediction"]["category"] for o in outs)
    top = [c for c, n in cat_counts.most_common() if n >= 25 and c != "other"]
    panels = [
        ("By verifiability label", lambda o: o["prediction"]["verifiable"], ["likely", "possible", "unlikely"]),
        ("By category", lambda o: o["prediction"]["category"] if o["prediction"]["category"] in top
         else "others", top + ["others"]),
        ("By period of publication", period,
         ["before 1850", "1850-1899", "1900-1949", "1950-1999", "2000-2021"]),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4), sharex=True, gridspec_kw={"wspace": 0.55})
    result = {}
    for ax, (title, key, order) in zip(axes, panels):
        tot, tr, fa = Counter(), Counter(), Counter()
        for o in outs:
            k = key(o)
            tot[k] += 1
            if o["status"] == "resolved":
                (tr if o["outcome"] else fa)[k] += 1
        ys = list(range(len(order)))[::-1]
        t = [tr[k] / tot[k] for k in order]
        f = [fa[k] / tot[k] for k in order]
        ax.barh(ys, t, color=BLUE, height=0.6, edgecolor="white", linewidth=1,
                label="resolved true")
        ax.barh(ys, f, left=t, color=RED, height=0.6, edgecolor="white", linewidth=1,
                label="resolved false")
        for yi, k, ti, fi in zip(ys, order, t, f):
            bar_label(ax, ti + fi + 0.008, yi, f"{tr[k] + fa[k]} of {tot[k]}")
        ax.set_yticks(ys, [pretty_category(k) for k in order])
        ax.set_title(title, fontsize=10.5)
        ax.grid(axis="y", visible=False)
        result[title] = {k: {"checked": tot[k], "true": tr[k], "false": fa[k]} for k in order}
    axes[0].xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    axes[0].set_xlim(0, 0.24)
    for ax in axes:
        ax.set_xlabel("Share of checked predictions")
    axes[0].legend(loc="lower right", fontsize=9.5)
    fig.suptitle(f"Method A: predictions settled by later Impresso newspapers (n={len(outs)})",
                 x=0.125, ha="left", fontweight="bold", fontsize=11.5, y=1.03)
    save(fig, "5_methodA_resolution_rates.png")
    summary["method_a_resolution"] = result
    summary["method_a_status"] = dict(Counter(o["status"] for o in outs))
    summary["method_a_reason"] = dict(Counter(o["resolution_reason"] for o in outs))


def fig_resolved_timeline(a, summary):
    """6. Each resolved prediction of method A: when it was printed and how long until the evidence."""
    points = []
    for o in a["outcomes"]:
        if o["status"] != "resolved" or not o["outcome_date"]:
            continue
        p = o["prediction"]
        d0 = date.fromisoformat(p["prediction_date"])
        lag = (date.fromisoformat(o["outcome_date"]) - d0).days
        points.append((d0.year + d0.timetuple().tm_yday / 366, max(lag, 1), bool(o["outcome"]), p))
    fig, ax = plt.subplots(figsize=(9, 4))
    for outcome, color, marker, label in ((True, BLUE, "o", "true"), (False, RED, "^", "false")):
        xs = [x for x, _, o, _ in points if o == outcome]
        ys = [y for _, y, o, _ in points if o == outcome]
        ax.scatter(xs, ys, s=38, color=color, marker=marker, edgecolors="white", linewidths=1,
                   label=f"{label} ({len(xs)})", zorder=3)
    ax.set_yscale("log")
    ticks = [1, 7, 30, 365, 3650]
    ax.set_yticks(ticks, ["1 day", "1 week", "1 month", "1 year", "10 years"])
    ax.minorticks_off()
    ax.set_xlim(1795, 2025)
    ax.set_xlabel("Publication year of the prediction")
    ax.set_ylabel("Time until the evidence was printed")
    # Text positions (year, days) chosen by hand in empty areas of the plot.
    # (text, text position (year, days), horizontal alignment), placed in empty areas of the plot.
    notes = {"GDL-1915-09-30": ("Panama Canal to reopen 'today'\n(reopened in April 1916)", (1838, 1600), "left"),
             "EXP-1984-09-27": ("Hong Kong handed\nto China in 1997", (1932, 4200), "left"),
             "depechetoulouse-1898-12-12": ("Picquart to be released\n'tonight' (he was not)", (1895, 1.65),
                                            "right"),
             "oeuvre-1931-08-11": ("Reichsbank cuts its\nrate to 10% the next day", (1944, 1.9), "left")}
    done = set()
    for x, y, o, p in points:
        for prefix, (text, xytext, ha) in notes.items():
            if p["source_article_id"].startswith(prefix) and prefix not in done:
                done.add(prefix)
                ax.annotate(text, (x, y), xytext=xytext, textcoords="data", fontsize=8.5, color=INK_2,
                            va="center", ha=ha, arrowprops={"arrowstyle": "-", "color": INK_3, "lw": 0.6,
                                                     "shrinkA": 2, "shrinkB": 4})
    ax.set_ylim(0.6, 12000)
    med = statistics.median(y for _, y, _, _ in points)
    ax.axhline(med, color=INK_3, lw=0.8)
    ax.text(2023, med * 1.12, f"median {med:g} days", fontsize=8.5, color=INK_2, ha="right")
    ax.legend(loc="upper left", title="Outcome", title_fontsize=9.5, fontsize=9.5)
    ax.set_title(f"Method A: the {len(points)} resolved predictions")
    save(fig, "6_methodA_resolved_timeline.png")
    summary["method_a_lag_days"] = sorted(y for _, y, _, _ in points)


def source_group(url):
    host = urlparse(url).netloc.lower()
    if not host:
        return "no usable link"
    if "wikipedia.org" in host:
        return "Wikipedia"
    if "grokipedia" in host:
        return "Grokipedia"
    if host.endswith("swissvotes.ch") or host.endswith("anneepolitique.swiss"):
        return "Swissvotes, Année politique"
    if any(k in host for k in ("admin.ch", "parlament.ch", "weblaw.ch", "legifrance", "bister.li",
                               "lexaris")):
        return "official and legal texts"
    if any(k in host for k in ("arcinfo", "20min", "swissinfo", "humanite", "lemonde", "nrc.nl")):
        return "news media"
    return "other websites"


def fig_method_b(b, summary):
    """7. Method B: resolution by source title of the prediction, and which websites settled them."""
    names = {"Feuille Fédérale": "Feuille fédérale"}
    size = Counter(p["media"] for p in b["processed"])
    # Titles with at least 40 processed predictions get their own bar, the rest go to "Others".
    main = [m for m, n in size.most_common() if n >= 40]

    def group(media):
        return names.get(media, media) if media in main else "Others"

    processed = Counter(group(p["media"]) for p in b["processed"])
    res = defaultdict(Counter)
    for r in b["resolved"]:
        res[group(r["media"])][r["outcome"]] += 1
    order = [names.get(m, m) for m in main] + ["Others"]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.6), gridspec_kw={"wspace": 0.6, "width_ratios": [5, 4]})
    ax = axes[0]
    ys = list(range(len(order)))[::-1]
    for yi, k in zip(ys, order):
        left = 0
        for outcome in ("true", "partly true", "false"):
            v = res[k][outcome] / processed[k]
            ax.barh(yi, v, left=left, color=OUTCOME_COLORS[outcome], height=0.6, edgecolor="white",
                    linewidth=1, label=outcome if k == order[0] else None)
            left += v
        bar_label(ax, left + 0.004, yi, f"{sum(res[k].values())} of {fmt_int(processed[k])}")
    others = ", ".join(names.get(m, m) for m in size if m not in main)
    ax.set_yticks(ys, [k + (" (Federal Gazette)" if k in ("Bundesblatt", "Feuille fédérale") else "")
                       for k in order])
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xlim(0, 0.30)
    ax.set_xlabel("Share of processed predictions resolved")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="upper right", fontsize=9.5, title="Outcome", title_fontsize=9.5)
    ax.set_title("Resolved share, by title of the prediction", fontsize=10.5)
    ax = axes[1]
    groups = Counter(source_group(r["source_url"]) for r in b["resolved"])
    gorder = [g for g, _ in groups.most_common()]
    ys = list(range(len(gorder)))[::-1]
    ax.barh(ys, [groups[g] for g in gorder], color=BLUE, height=0.6)
    for yi, g in zip(ys, gorder):
        bar_label(ax, groups[g] + 0.4, yi, str(groups[g]))
    ax.set_yticks(ys, gorder)
    ax.set_xlabel("Resolved predictions")
    ax.grid(axis="y", visible=False)
    ax.set_title("Website cited as evidence", fontsize=10.5)
    fig.suptitle(f"Method B: {len(b['resolved'])} predictions settled by web search", x=0.125, ha="left",
                 fontweight="bold", fontsize=11.5, y=1.03)
    save(fig, "7_methodB_results.png")
    summary["method_b"] = {"processed": dict(processed), "others": others,
                           "resolved": {k: dict(v) for k, v in res.items()},
                           "source_groups": dict(groups),
                           "domains": dict(Counter(urlparse(r["source_url"]).netloc for r in b["resolved"]))}


def fig_accuracy_by_confidence(a, b, summary):
    """8. How often the resolved predictions came true, by the confidence the article expressed."""
    rows = []
    a_res = [o for o in a["outcomes"] if o["status"] == "resolved"]
    for conf in ("certain", "likely", "possible"):
        sel = [o for o in a_res if o["prediction"]["confidence"] == conf]
        rows.append(("Method A", conf, Counter("true" if o["outcome"] else "false" for o in sel)))
    for conf in ("likely", "possible"):
        sel = [r for r in b["resolved"] if r["confiance_predicteur"] == conf]
        rows.append(("Method B", conf, Counter(r["outcome"] for r in sel)))
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ys = [5.6, 4.6, 3.6, 1.6, 0.6]
    for yi, (method, conf, c) in zip(ys, rows):
        n = sum(c.values())
        left = 0
        for outcome in ("true", "partly true", "false"):
            v = c[outcome] / n if n else 0
            ax.barh(yi, v, left=left, color=OUTCOME_COLORS[outcome], height=0.7, edgecolor="white",
                    linewidth=1.5, label=outcome if yi in (5.6, 1.6) and (outcome != "partly true" or yi == 1.6)
                    else None)
            if c[outcome]:
                ax.text(left + v / 2, yi, str(c[outcome]), ha="center", va="center", fontsize=9.5,
                        color=label_color(OUTCOME_COLORS[outcome]), fontweight="bold")
            left += v
        ax.text(1.01, yi, f"n={n}", va="center", fontsize=9.5, color=INK_2)
    ax.set_yticks(ys, [f"{m}: {c}" for m, c, _ in rows])
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xlim(0, 1)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Share of resolved predictions")
    handles, labels = ax.get_legend_handles_labels()
    uniq = dict(zip(labels, handles))
    ax.legend([uniq[k] for k in ("true", "partly true", "false") if k in uniq],
              [k for k in ("true", "partly true", "false") if k in uniq],
              loc="upper center", bbox_to_anchor=(0.5, -0.25), ncol=3, fontsize=9.5)
    ax.set_title("Outcome of resolved predictions by the confidence stated in the article")
    save(fig, "8_accuracy_by_confidence.png")
    summary["accuracy_by_confidence"] = {f"{m}: {c}": dict(cnt) for m, c, cnt in rows}


def main():
    first = load_first_pipeline()
    a = load_method_a()
    b = load_method_b()
    summary = {}
    fig_funnel(a, b, summary)
    fig_category_mix(first, a, summary)
    fig_horizon(first, summary)
    fig_extraction_yield(a, summary)
    fig_resolution_rates(a, summary)
    fig_resolved_timeline(a, summary)
    fig_method_b(b, summary)
    fig_accuracy_by_confidence(a, b, summary)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str),
                                      encoding="utf-8")
    print("wrote", OUT / "summary.json")


if __name__ == "__main__":
    main()
