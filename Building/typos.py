"""Find medications in a parsed note and check their names against RxNorm.

Runs at the new check stage, after a file is parsed but before anything is extracted: a
mistake in the text would become a mistake in the record, so the doctor fixes the text first.
"""
import re

import llm
import reading
import rxnorm

MED_SCHEMA = reading._obj({"medications": reading._list(
    reading._obj({"name": reading._text("The medication's name exactly as written, without dose, strength or frequency")}),
    "Every medication the text mentions, including insulin and other injectables. Empty list if none")})
MED_RULES = """You copy medication names out of a hospital note into JSON. You never interpret or advise.
- Copy each name word for word as written, PRESERVING ANY MISSPELLING: write "asprin" if the note says "asprin". Never correct the spelling. Leave out dose, strength and frequency.
- One entry per medication. Empty list if the text mentions none."""


def all_spans(quote, note):
    """Every (start, end) of a quote in the text, so a screen can highlight them all. [] if absent."""
    words = [re.escape(w) for w in reading._plain(quote).split()]
    if not words:
        return []
    text = note.replace("\u2019", "'").replace("\u2011", "-")
    return [(m.start(), m.end()) for m in re.finditer(r"[\s|*#_`\\-]+".join(words), text, re.I)]


def _near(a, b):
    """True when two words differ by at most two edits."""
    if abs(len(a) - len(b)) > 2:
        return False
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        nxt = [i]
        for j, cb in enumerate(b, 1):
            nxt.append(min(nxt[-1] + 1, row[j] + 1, row[j - 1] + (ca != cb)))
        row = nxt
    return row[-1] <= 2


def _mentioned(name, text):
    """Words the text might have been copied from, even with a spelling slip."""
    return {w for w in re.findall(r"[A-Za-z][a-z-]{3,}", text) if _near(name.lower(), w.lower())} - {name.lower()}


def check_note(text):
    """Parsed note -> typos: [{"start", "end", "original", "suggestion"}], one entry per mention."""
    if not text or len(text) < 40:
        return []
    ask = "List the medications in this hospital note.\n\n<note>\n" + text + "\n</note>"
    try:
        got = llm.ask_json(MED_RULES, ask, MED_SCHEMA)
    except llm.LLMError:  # no key or no network: no names known, so nothing to check
        return []
    out, seen = [], set()
    names = {" ".join((m.get("name") or "").split()) for m in got.get("medications") or []}
    # The LLM sometimes corrects a misspelling while copying; if its name isn't in the text word for
    # word, check the near-miss words it could have come from instead.
    names |= {w for n in names if n and not all_spans(n, text) for w in _mentioned(n, text)}
    for name in sorted(n for n in names if n):
        if len(name) > 60 or name.lower() in seen:
            continue
        verdict = rxnorm.check(name)
        if verdict["state"] != "typo":
            continue  # a real medication, or one RxNorm can't vouch a correction for
        seen.add(name.lower())
        for start, end in all_spans(name, text):
            out.append({"start": start, "end": end, "original": name, "suggestion": verdict["suggestion"]})
    return out
