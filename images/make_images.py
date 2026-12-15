"""Draw the explanatory images of the wiki article (diagrams and worked examples).

Usage (from the repository root):

    python images/make_images.py

The worked examples are read from the result files (method A: impresso-search/1000-articles_run/,
method B: web-search/Resolutions_70.xlsx), so their text is the actual pipeline output.
Only matplotlib is needed. The PNG files are written next to this script.
"""

import json
import re
import sys
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "analysis"))
from make_figures import read_xlsx  # noqa: E402

matplotlib.rcdefaults()  # drop the chart styles set by make_figures

BLUE, RED = "#1E88E5", "#E53935"  # Material Blue 600, Red 600
BLUE_LIGHT, RED_LIGHT, GREY_LIGHT = "#E3F2FD", "#FFEBEE", "#F5F5F5"  # Blue 50, Red 50, Grey 100
INK, INK_2, INK_3 = "#212121", "#616161", "#9E9E9E"
BODY, TITLE = 11, 12  # font sizes (pt) of box text and box titles in the diagrams

plt.rcParams.update({"font.family": "Inter", "savefig.dpi": 300, "savefig.bbox": "tight",
                     "figure.facecolor": "white"})


_MEASURE = None  # (figure, renderer) used only to measure text, at high resolution to avoid pixel rounding
_MEASURE_DPI = 720


def text_width(text, size, bold=False):
    """Width of a single line of text in points, as matplotlib lays it out."""
    global _MEASURE
    if _MEASURE is None:
        fig = plt.figure(dpi=_MEASURE_DPI)
        _MEASURE = (fig, fig.canvas.get_renderer())
    fig, renderer = _MEASURE
    t = fig.text(0, 0, text, fontsize=size, fontweight="bold" if bold else "normal",
                 fontfamily="Inter")
    width = t.get_window_extent(renderer).width * 72 / _MEASURE_DPI
    t.remove()
    return width


def space_width(size, bold=False):
    return text_width("a a", size, bold) - text_width("aa", size, bold)


def wrap(text, max_width, size, bold=False):
    """Greedy word wrap to a width in points, keeping explicit line breaks."""
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split(" "):
            candidate = f"{line} {word}" if line else word
            if line and text_width(candidate, size, bold) > max_width:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
    return "\n".join(lines)


def _scale(ax):
    """Data units per typographic point (the canvas is 100 units wide)."""
    return 100 / (ax.figure.get_figwidth() * 72)


def rich_lines(text, max_width, size):
    """Wrap text with **bold** markup to a width in points.

    Returns lines of words, each word a list of (text, bold) runs, so that punctuation right after
    a bold phrase stays attached to it."""
    space = space_width(size)
    lines = []
    for paragraph in text.split("\n"):
        words = []
        glue = False  # the next token continues the previous word (no space in between)
        for k, part in enumerate(paragraph.split("**")):
            bold = k % 2 == 1
            tokens = part.split(" ")
            for t, token in enumerate(tokens):
                if token and glue and t == 0 and words:
                    words[-1].append((token, bold))
                elif token:
                    words.append([(token, bold)])
            glue = bool(part) and not part.endswith(" ")
        line, width = [], 0
        for word in words:
            w = sum(text_width(t, size, b) for t, b in word)
            if line and width + space + w > max_width:
                lines.append(line)
                line, width = [], 0
            width += (space if line else 0) + w
            line.append(word)
        lines.append(line)
    return lines


def layout(ax, w, title, body, size, title_size, reserve=0):
    """Wrap title (avoiding the icon area) and body to the box width; return the box height needed."""
    u = _scale(ax)
    inner = (w - 3.2) / u
    title_text = wrap(title, inner - reserve / u, title_size, bold=True)
    body_lines = rich_lines(body, inner, size) if body else []
    n_title = title_text.count("\n") + 1
    n_body = len(body_lines)
    height = 3.2 + (n_title * title_size * 1.25 + (0.6 * size + n_body * size * 1.45 if n_body else 0)) * u
    return title_text, body_lines, height, n_title


def draw_rich(ax, x, y, lines, size, color):
    """Draw wrapped (word, bold) runs word by word, starting at the top-left corner (x, y)."""
    u = _scale(ax)
    for n, line in enumerate(lines):
        # Merge the words of the line into runs of the same weight, spaces included.
        runs = []
        for k, word in enumerate(line):
            for m, (text, bold) in enumerate(word):
                text = (" " if k > 0 and m == 0 else "") + text
                if runs and runs[-1][1] == bold:
                    runs[-1][0] += text
                else:
                    runs.append([text, bold])
        cx = x
        for text, bold in runs:
            lead = len(text) - len(text.lstrip(" "))
            cx += lead * space_width(size) * u
            body = text.strip(" ")
            ax.text(cx, y - n * size * 1.45 * u, body, fontsize=size, color=INK if bold else color,
                    fontweight="bold" if bold else "normal", va="top")
            cx += text_width(body, size, bold) * u


def box(ax, x, y, w, h, title, body="", color=BLUE, fill=BLUE_LIGHT, size=8.5, title_size=9.5, reserve=0):
    """Rounded box (top-left at x, y) with a bold title and wrapped body. h=None fits the text.
    reserve keeps room for an icon at the right of the title; **words** in the body are set in bold."""
    u = _scale(ax)
    title_text, body_lines, needed, n_title = layout(ax, w, title, body, size, title_size, reserve)
    h = needed if h is None else h
    ax.add_patch(FancyBboxPatch((x, y - h), w, h, boxstyle="round,pad=0,rounding_size=1.2",
                                facecolor=fill, edgecolor=color, linewidth=1.2))
    ax.text(x + 1.5, y - 1.6, title_text, fontsize=title_size, fontweight="bold", color=INK, va="top",
            linespacing=1.15)
    if body_lines:
        draw_rich(ax, x + 1.5, y - 1.6 - (n_title * title_size * 1.25 + 0.6 * size) * u, body_lines, size,
                  INK_2)
    return h


def stack(width, blocks, name, gap=3):
    """Vertical chain of boxes joined by arrows, with the canvas height fitted to the content."""
    probe, pax = canvas(width, 1)
    heights = [layout(pax, 96, t, b, BODY, TITLE)[2] for t, b, _, _ in blocks]
    plt.close(probe)
    total = sum(heights) + gap * (len(blocks) - 1) + 4
    fig, ax = canvas(width, width * total / 100)
    top = total - 2
    for i, ((title, body, color, fill), h) in enumerate(zip(blocks, heights)):
        box(ax, 2, top, 96, h, title, body, color=color, fill=fill, size=BODY, title_size=TITLE)
        if i < len(blocks) - 1:
            arrow(ax, (50, top - h), (50, top - h - gap))
        top -= h + gap
    save(fig, name)


def arrow(ax, start, end, label=None, color=INK_3, label_offset=(0, 1.2)):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=12, color=color, lw=1.2,
                                 shrinkA=0, shrinkB=0))
    if label:
        ax.text((start[0] + end[0]) / 2 + label_offset[0], (start[1] + end[1]) / 2 + label_offset[1],
                label, fontsize=10.5, color=INK_2, ha="center", va="bottom", style="italic")


def canvas(width, height):
    fig = plt.figure(figsize=(width, height))
    ax = fig.add_axes([0, 0, 1, 1])  # the drawing area spans the whole figure, so 100 units = width
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100 * height / width)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def save(fig, name):
    """Save under the wiki upload name, e.g. 3_final_pipeline.png -> PSHP_img3_final_pipeline.png."""
    path = HERE / f"PSHP_img{name}"
    fig.savefig(path)
    plt.close(fig)
    print("wrote", path)


# ------------------------------------------------------------------ images


def lead_card():
    """Lead image: an article quote and the statement extracted from it (first pipeline)."""
    fig, ax = canvas(10, 2.0)
    left = ("La Liberté, 20 February 1995",
            "\"Selon toute vraisemblance Kent Ruhnke sera à la bande mardi à Coire.\"")
    right = ("Extracted prediction",
             "Kent Ruhnke, coach of HC Olten, will be behind the bench on Tuesday 21 February 1995 "
             "in Chur.\nConfidence: likely.")
    h = max(layout(ax, 41, *left, BODY, TITLE)[2], layout(ax, 43, *right, BODY, TITLE)[2])
    top = 10 + h / 2
    box(ax, 1, top, 41, h, *left, color=INK_3, fill=GREY_LIGHT, size=BODY, title_size=TITLE)
    box(ax, 56, top, 43, h, *right, size=BODY, title_size=TITLE)
    arrow(ax, (43, 10), (55, 10), "normalization")
    save(fig, "1_lead_quote_to_statement.png")


def certainty_chart():
    """Two properties of a target prediction: uncertain at publication and checkable later."""
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.add_patch(Rectangle((0.5, 0.5), 0.5, 0.5, facecolor=BLUE_LIGHT, edgecolor="none"))
    ax.text(0.98, 0.97, "target predictions", ha="right", va="top", fontsize=12, fontweight="bold",
            color=BLUE)
    ax.axhline(0.5, color=INK_3, lw=0.8)
    ax.axvline(0.5, color=INK_3, lw=0.8)
    examples = [
        (0.2, 0.9, "\"There will be a full\nmoon next month\"", "no real uncertainty"),
        (0.3, 0.66, "\"The 1962 World Cup will\nbe held in Chile\"", "decision already taken"),
        (0.75, 0.74, "\"Party A could win\nSunday's election\"", "uncertain and checkable"),
        (0.75, 0.26, "\"This winter might\nbe harsh\"", "no place, period or measure"),
        (0.25, 0.26, "\"The new year will bring\njoys and sorrows\"", "a truism, nothing to check"),
    ]
    for x, y, text, note in examples:
        target = x > 0.5 and y > 0.5
        ax.scatter([x], [y], s=70, color=BLUE if target else INK_3, zorder=3, edgecolors="white")
        ax.text(x, y - 0.035, text, ha="center", va="top", fontsize=11, color=INK)
        ax.text(x, y + 0.03, note, ha="center", va="bottom", fontsize=10, color=INK_2, style="italic")
    ax.set_xticks([0.01, 0.99], ["certain", "uncertain"])
    ax.set_yticks([0.02, 0.98], ["not verifiable", "verifiable"], rotation=90)
    ax.get_xticklabels()[0].set_ha("left")
    ax.get_xticklabels()[1].set_ha("right")
    ax.get_yticklabels()[0].set_va("bottom")
    ax.get_yticklabels()[1].set_va("top")
    ax.tick_params(length=0, labelsize=11, colors=INK_2)
    ax.set_xlabel("Outcome at the time of publication", color=INK_2, fontsize=11)
    ax.set_ylabel("Outcome can be checked later", color=INK_2, fontsize=11)
    for side in ax.spines.values():
        side.set_color(INK_3)
        side.set_linewidth(0.6)
    save(fig, "2_certainty_verifiability.png")


def icon(ax, kind, cx, cy, size, color):
    """Very simple line icons drawn with patches (size = icon width in data units)."""
    from matplotlib.patches import Circle, Ellipse, Polygon
    r = size / 2
    lw = 1.3
    kw = dict(fill=False, edgecolor=color, linewidth=lw)
    if kind == "search":  # magnifying glass
        ax.add_patch(Circle((cx - r * 0.2, cy + r * 0.2), r * 0.55, **kw))
        ax.plot([cx + r * 0.2, cx + r * 0.8], [cy - r * 0.2, cy - r * 0.8], color=color, lw=lw * 1.4,
                solid_capstyle="round")
    elif kind == "document":  # page with text lines
        ax.add_patch(Rectangle((cx - r * 0.65, cy - r), r * 1.3, r * 2, **kw))
        for k in range(3):
            y = cy + r * 0.45 - k * r * 0.45
            ax.plot([cx - r * 0.4, cx + r * 0.4], [y, y], color=color, lw=lw * 0.8)
    elif kind == "check":  # check mark in a circle
        ax.add_patch(Circle((cx, cy), r * 0.9, **kw))
        ax.plot([cx - r * 0.45, cx - r * 0.1, cx + r * 0.5], [cy, cy - r * 0.4, cy + r * 0.4], color=color,
                lw=lw * 1.2, solid_capstyle="round", solid_joinstyle="round")
    elif kind == "funnel":
        ax.add_patch(Polygon([(cx - r, cy + r * 0.8), (cx + r, cy + r * 0.8), (cx + r * 0.2, cy - r * 0.1),
                              (cx + r * 0.2, cy - r * 0.9), (cx - r * 0.2, cy - r * 0.6),
                              (cx - r * 0.2, cy - r * 0.1)], closed=True, **kw))
    elif kind == "newspaper":  # page with a headline and two columns
        ax.add_patch(Rectangle((cx - r, cy - r * 0.8), r * 2, r * 1.6, **kw))
        ax.plot([cx - r * 0.75, cx + r * 0.75], [cy + r * 0.45, cy + r * 0.45], color=color, lw=lw * 1.4)
        for x0 in (-0.75, 0.1):
            for k in range(2):
                y = cy - k * r * 0.4
                ax.plot([cx + r * x0, cx + r * (x0 + 0.65)], [y, y], color=color, lw=lw * 0.7)
    elif kind == "globe":
        ax.add_patch(Circle((cx, cy), r * 0.9, **kw))
        ax.add_patch(Ellipse((cx, cy), r * 0.8, r * 1.8, **kw))
        ax.plot([cx - r * 0.9, cx + r * 0.9], [cy, cy], color=color, lw=lw * 0.8)
    elif kind == "list":  # table of results
        for k in range(3):
            y = cy + r * 0.6 - k * r * 0.6
            ax.add_patch(Circle((cx - r * 0.7, y), r * 0.12, facecolor=color, edgecolor="none"))
            ax.plot([cx - r * 0.35, cx + r * 0.9], [y, y], color=color, lw=lw)


def pipeline_diagram():
    """Final pipeline: method A (top lane) and method B with the first pipeline (bottom lane)."""
    lanes = [
        ("Method A: Impresso search", BLUE, BLUE_LIGHT, [
            ("Article selection", "topic-neutral cues, 1732-2021: 1'000 articles", "search"),
            ("Extraction and\nnormalization", "gpt-6-luna: 564 predictions", "document"),
            ("Evaluation", "gpt-6-luna checks each prediction: 517 kept", "check"),
            ("Outcome\nverification", "later Impresso newspapers: 45 resolved", "newspaper"),
        ]),
        ("Method B: online search", RED, RED_LIGHT, [
            ("Article selection", "14 topics, 1930-2018: 819 articles", "search"),
            ("Extraction and\nnormalization", "deepseek-flash: 3'473 predictions", "document"),
            ("Selection", "verifiable, not certain: about 1.1k checked", "funnel"),
            ("Outcome\nverification", "web search, cited source: 70 resolved", "globe"),
        ]),
    ]
    width, w = 13, 16.5
    xs = [14, 32.5, 51, 69.5]
    size, title_size, reserve = 10.5, 11, 3
    probe, pax = canvas(width, 1)
    heights = [max(layout(pax, w, t, b, size, title_size, reserve)[2] for t, b, _ in steps) - 1
               for _, _, _, steps in lanes]
    plt.close(probe)
    label_h, lane_gap, margin = 3.6, 2.2, 1.5
    total = margin + label_h + heights[0] + lane_gap + label_h + heights[1] + margin
    fig, ax = canvas(width, width * total / 100)
    top = total - margin - label_h
    tops = [top, top - heights[0] - lane_gap - label_h]
    span_top, span_bottom = tops[0], tops[1] - heights[1]
    box(ax, 0.5, span_top, 10.5, span_top - span_bottom, "Impresso", "historical newspapers",
        color=INK_3, fill=GREY_LIGHT, size=size, title_size=title_size)
    box(ax, 88.5, span_top, 11, span_top - span_bottom, "Resolved\npredictions",
        "outcome and evidence for each prediction", color=INK_3, fill=GREY_LIGHT, size=size,
        title_size=title_size)
    for (label, color, fill, steps), top, h in zip(lanes, tops, heights):
        ax.text(xs[0], top + 0.8, label, fontsize=12, fontweight="bold", color=color, va="bottom")
        for x, (title, body, kind) in zip(xs, steps):
            box(ax, x, top, w, h, title, body, color=color, fill=fill, size=size, title_size=title_size,
                reserve=reserve)
            icon(ax, kind, x + w - 2.1, top - 2.3, 1.7, color)
        mid = top - h / 2
        arrow(ax, (11, mid), (xs[0], mid))
        for a, b in zip(xs, xs[1:]):
            arrow(ax, (a + w, mid), (b, mid))
        arrow(ax, (xs[-1] + w, mid), (88.5, mid))
    save(fig, "3_final_pipeline.png")


def method_a_example():
    """Worked example of method A, read from the outcome file of the 1'000-article run."""
    path = REPO / "impresso-search" / "1000-articles_run" / "outcomes_audited.jsonl"
    row = next(json.loads(line) for line in path.open(encoding="utf-8")
               if line.startswith('{"prediction_id": "GDL-1915-09-30-a-i0017:'))
    p = row["prediction"]
    groups = " AND ".join("(" + " OR ".join(t for t in g) + ")" for g in p["search_concepts"]["fr"])
    st = row["trace"]
    stack(10, [
        ("1. Gazette de Lausanne, 30 September 1915",
         "\"" + p["prediction_quote"].replace("recommencera probablement aujourd'hui",
                                               "**recommencera probablement aujourd'hui**") + "\"",
         INK_3, GREY_LIGHT),
        ("2. Normalization (gpt-6-luna)",
         "Question: " + p["question"].replace("resume on 30 September 1915", "**resume on 30 September 1915**")
         + f"\nConfidence: **{p['confidence']}**.",
         BLUE, BLUE_LIGHT),
        ("3. Search terms (French, also in German and English)", groups, BLUE, BLUE_LIGHT),
        ("4. Search in later Impresso newspapers",
         f"Stage 1, all terms, until {st[0]['end']}: **nothing readable**.\n"
         f"Stage 2, pairs of terms, until {st[1]['end']}: a report says the canal stays closed "
         f"until January, **not enough to answer**.\n"
         f"Stage 3, single terms: **answer found**.", BLUE, BLUE_LIGHT),
        ("5. Evidence: Le Matin, 16 April 1916",
         "\"" + row["outcome_quote"].replace("ouvert de nouveau", "**ouvert de nouveau**")
         .replace("fermeture de sept mois", "**fermeture de sept mois**") + "\"", BLUE, BLUE_LIGHT),
        (f"6. Outcome: {str(row['outcome']).lower()}", "The canal was **still closed on 30 September 1915** and "
         "reopened only on **15 April 1916**.", RED, RED_LIGHT),
    ], "4_methodA_worked_example.png")


def method_b_example():
    """Worked example of method B, read from the resolved predictions of the web search."""
    rows = read_xlsx(REPO / "web-search" / "Resolutions_70.xlsx")
    row = next(r for r in rows if r["article_id"] == "LCE-1998-03-06-a-i0024")
    queries = re.sub(r"^T1:\s*", "", row["mots_cles"]).split(" | ")
    verdict = {"1": "true", "0": "false"}.get(row["verdict"], row["verdict"])
    first_sentence = row["citation_source"].split(". ")[0] + "."
    stack(10, [
        ("1. Confédéré, 6 March 1998",
         "\"" + row["quote_originale"].split(". ")[0].replace("se présente sous de favorables auspices",
                                                             "**se présente sous de favorables auspices**")
         + ".\"", INK_3, GREY_LIGHT),
        ("2. First-pipeline statement (deepseek-flash)",
         row["statement"].replace("will be elected to the Swiss Federal Council",
                                  "**will be elected to the Swiss Federal Council**")
         .replace("of 11 March 1998", "of **11 March 1998**"), RED, RED_LIGHT),
        ("3. Web search (gpt-6-luna, DuckDuckGo)", "Queries: " + ", ".join(queries[:4]) + ", ...",
         RED, RED_LIGHT),
        ("4. Source: English Wikipedia, Pascal Couchepin",
         "\"" + first_sentence.replace("elected to the Swiss Federal Council on 11 March 1998",
                                        "**elected to the Swiss Federal Council on 11 March 1998**") + "\"",
         RED, RED_LIGHT),
        (f"5. Outcome: {verdict}", "**Elected on 11 March 1998.** The source does not say whether he was "
                                   "the third member from Valais, so **only the election is confirmed**.",
         BLUE, BLUE_LIGHT),
    ], "5_methodB_worked_example.png")


if __name__ == "__main__":
    lead_card()
    certainty_chart()
    pipeline_diagram()
    method_a_example()
    method_b_example()
