"""The "Rules and terms" docs tab: two generated pages and their gates (spec RULES-TERMS-TAB T1-T5).

The pages are views of their homes: `docs/rules.toml` for the drawing rules and `terms.toml` (beside the
guide) for the terms. A term row holds its own `definition`, or an `elecdef` class name whose docstring
summary is the definition. Not a package module: loaded by `internal/scripts/build_site.py` from `TREE/scripts/`.
"""

from __future__ import annotations

import inspect
import re
import tomllib
from typing import TYPE_CHECKING, Any

import elecdef

if TYPE_CHECKING:
    from pathlib import Path

MAX_WORDS = 30  # T5: one definition, one sentence
MAX_QUOTE_WORDS = 5  # T4: a longer quote beside a standard number is copied text
QUOTED = re.compile(r"[\"“]([^\"“”]+)[\"”]")
STANDARD = re.compile(r"\b(?:IEC|IEV)\s*\d")
MARK = re.compile(r"\[([^\[\]]+)\]")
SENTENCE_END = re.compile(r"[.!?]\s+\S")
# the finding codes of the features refused until they return (spec RULES-LAYERED RL19)
REFUSAL_CODES = frozenset({"MATES_DISABLED", "SCREEN_DISABLED", "BOARD_SHARES_UNIT", "TERMINAL_BLOCK_MORE_THAN_TWO_TERMINALS"})

Row = dict[str, Any]


def is_refusal(row: Row) -> bool:
    """A refused feature's row: its `codes` are all refusal codes (RL19)."""
    codes = set(row.get("codes", ()))
    return bool(codes) and codes <= REFUSAL_CODES


def load_rules(register: Path) -> list[Row]:
    """The register rows the page shows: a row with a `rule`, not retired and not a refused feature's."""
    with register.open("rb") as handle:
        data = tomllib.load(handle)
    retired = set(data.get("retired", ()))
    return [row for row in data.get("rule", []) if "rule" in row and row["id"] not in retired and not is_refusal(row)]


def definition(row: Row) -> str:
    """A term's definition: its own text, or the first paragraph of its elecdef class docstring."""
    if "elecdef" in row:
        return " ".join((inspect.getdoc(getattr(elecdef, row["elecdef"])) or "").split("\n\n")[0].split())
    return str(row["definition"])


def load_terms(path: Path) -> list[Row]:
    """The `[[term]]` rows of `terms.toml`, each with its `definition` resolved."""
    with path.open("rb") as handle:
        rows = tomllib.load(handle).get("term", [])
    return [{**row, "definition": definition(row)} for row in rows]


def quote_problems(text: str, where: str) -> list[str]:
    """T4: a quote of more than five words beside an IEC or IEV number is the signal of copied standard text."""
    if STANDARD.search(text) is None:
        return []
    return [
        f"{where}: quotes {len(q.split())} words beside an IEC/IEV number; write it in our own words"
        for q in QUOTED.findall(text)
        if len(q.split()) > MAX_QUOTE_WORDS
    ]


def term_problems(rows: list[Row]) -> list[str]:
    """T5: one sentence of at most 30 words, and every `[term]` it marks has a row on the page."""
    known = {row["term"].lower() for row in rows}
    found: list[str] = []
    for row in rows:
        text, where = row["definition"], f"term {row['term']}"
        if len(text.split()) > MAX_WORDS or SENTENCE_END.search(text):
            found.append(f"{where}: a definition is one sentence of at most {MAX_WORDS} words")
        found += [f"{where}: uses [{m}], which has no row" for m in MARK.findall(text) if m.lower() not in known]
        found += quote_problems(text, where)
    return found


def rule_problems(rules: list[Row]) -> list[str]:
    """T4 over the rule texts."""
    return [p for row in rules for p in quote_problems(row["rule"], f"rule {row['id']}")]


def slug(term: str) -> str:
    """The anchor of a term row."""
    return re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-")


def _cell(text: str) -> str:
    return _flat(text).replace("|", "\\|")


def general_rules(rules: list[Row]) -> list[Row]:
    """The rows with no `parent`: one page each, and the rows of the index."""
    return [row for row in rules if "parent" not in row]


def rule_file(row: Row) -> str:
    """The file name of a general rule's page."""
    return f"{row['id'].lower()}.md"


def rules_page(rules: list[Row]) -> str:
    """The Drawing rules index: each general rule, linked to its page. Internal fields are not shown."""
    lines = ["# Drawing rules", "", "Every drawing Fransys makes follows these rules. Each rule links to its page with its detail rules.", ""]
    lines += ["| Rule | Applies to | What the drawing does |", "|---|---|---|"]
    lines += [f"| [{row['id']}]({rule_file(row)}) | {_cell(row['applies_to'])} | {_cell(row['rule'])} |" for row in general_rules(rules)]
    return "\n".join(lines) + "\n"


def rule_page(general: Row, rules: list[Row]) -> str:
    """One general rule's page: an H2 for the rule and for each of its detail rows."""
    lines = [f"# {general['id']}", "", f"The drawing rule {general['id']} and its detail rules.", ""]
    for row in (general, *(row for row in rules if row.get("parent") == general["id"])):
        lines += [f"## {row['id']}", "", f"**Applies to:** {_flat(row['applies_to'])}", "", _flat(row["rule"]), ""]
    return "\n".join(lines)


def _flat(text: str) -> str:
    return " ".join(text.split())


def _linked(text: str) -> str:
    return MARK.sub(lambda m: f"[{m[1]}](#{slug(m[1])})", text)


def terms_page(rows: list[Row]) -> str:
    """The Terms page: each term, its one-sentence definition and the standard number it is compatible with."""
    lines = ["# Terms", "", "Each term below is defined in our own words. A word in a definition that links here is defined here too.", ""]
    lines += ["| Term | Definition | Compatible with |", "|---|---|---|"]
    for row in rows:
        term = f'<a id="{slug(row["term"])}"></a>{_cell(row["term"])}'
        lines.append(f"| {term} | {_cell(_linked(row['definition']))} | {_cell(row.get('compatible', ''))} |")
    return "\n".join(lines) + "\n"


def check(rules: list[Row], terms: list[Row]) -> list[str]:
    """Every gate problem of the two pages; the site build stops on any."""
    return [*rule_problems(rules), *term_problems(terms)]
