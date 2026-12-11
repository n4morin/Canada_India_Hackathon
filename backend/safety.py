"""The text filter every agent's words pass through before a clinician sees them.

WHY: the ML model is the only source of risk numbers, and the app never prescribes. Prompts ask the
agents to respect that, but prompts can be ignored, so code checks every sentence as well.
"""
import re

# Talk about risk in numbers or chances (the ML model owns those). A plain finding like "SpO2 94%" is fine.
NUMBERS_WE_OWN = re.compile(r"\bprobabilit|\blikelihood\b|\bodds\b|\bchances?\b|\bper ?cent\b|\d\s*%\s*(risk|chance)|\brisk (of|is|at) \d", re.I)
# A dose such as "160 mg". A lab unit such as "mmol/L" is not caught.
DOSE = re.compile(r"\b\d+(\.\d+)?\s*(mg|mcg|µg|g|units?|iu|ml|mmol)\b(?!\s*/)", re.I)


def is_safe_text(text):
    """True if the text is non-empty and states no risk number and no dose."""
    return bool(text.strip()) and not NUMBERS_WE_OWN.search(text) and not DOSE.search(text)
