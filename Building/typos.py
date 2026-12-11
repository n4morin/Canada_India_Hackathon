"""Find misspelled medicine names in a note, before anything is read from it.

Every word is compared with a list of common medicines (medicines.txt). A word that is one or two letters
away from one, without being one, is probably a typo. This takes milliseconds and needs no AI or internet,
so it never holds up the reading or uses up the rate limit everyone shares.
"""
import re
from pathlib import Path

import reading

MEDICINES = set((Path(__file__).resolve().parent / "medicines.txt").read_text(encoding="utf-8").split())
_BY_LETTER = {}
for _m in sorted(MEDICINES):
    _BY_LETTER.setdefault(_m[0], []).append(_m)


def all_spans(quote, note):
    """Every (start, end) of a quote in the text, so a screen can highlight them all. [] if absent."""
    words = [re.escape(w) for w in reading._plain(quote).split()]
    if not words:
        return []
    text = note.replace("’", "'").replace("‑", "-")
    return [(m.start(), m.end()) for m in re.finditer(r"[\s|*#_`\\-]+".join(words), text, re.I)]


def _distance(a, b, most):
    """How many letters have to change to turn one word into the other, giving up past `most`."""
    if abs(len(a) - len(b)) > most:
        return most + 1
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        new = [i]
        for j, cb in enumerate(b, 1):
            new.append(min(new[-1] + 1, row[j] + 1, row[j - 1] + (ca != cb)))
        if min(new) > most:
            return most + 1
        row = new
    return row[-1]


def correction(word):
    """The medicine this word was probably meant to be, or None."""
    w = word.lower()
    if len(w) < 6 or w in MEDICINES or w.rstrip("s") in MEDICINES:
        return None
    most = 2 if len(w) >= 8 else 1  # a short word needs a closer match
    near = sorted((_distance(w, m, most), m) for m in _BY_LETTER.get(w[0], []))
    return near[0][1] if near and near[0][0] <= most else None


def check_note(text):
    """[{"start", "end", "original", "suggestion"}], one for every mention."""
    known, out = {}, []
    for m in re.finditer(r"[A-Za-z]{6,}", text or ""):
        if m[0] not in known:
            known[m[0]] = correction(m[0])
        if known[m[0]]:
            out.append({"start": m.start(), "end": m.end(), "original": m[0], "suggestion": known[m[0]]})
    return out
