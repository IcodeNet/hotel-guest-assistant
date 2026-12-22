"""Hand-over rules, decided by plain code and never by the model.

The assistant checks every guest message against these rules before it calls the model, and
checks every draft again afterwards. If any rule matches, a person handles the message and
nothing is drafted.

The word lists are deliberately cautious: a false alarm costs a member of staff a minute, a
missed one could cost a guest their safety or the hotel a dispute. Each entry is either:
- a stem ending in "*", which matches any word starting with it ("refund*" matches "refunded");
- a whole word or phrase, which must match exactly.
All matching happens on normalised text (lower case, no accents), so Greek works with or
without accents.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .text import normalise

HANDOVER_CATEGORIES: dict[str, dict[str, object]] = {
    "payment": {
        "label": "Payments and billing",
        "terms": [
            "pay*", "paid", "credit card*", "debit card*", "card details", "my card", "my cards",
            "charge",
            "charged", "charges", "overcharg*", "invoice*", "receipt*", "deposit*", "bank*",
            "bill", "bills", "billing", "transaction*", "iban",
            "πληρω*", "πληρωσ*", "πιστωτικ*", "χρεωστικ*", "χρεω*", "τιμολογ*", "αποδειξ*",
            "προκαταβολ*", "τραπεζα", "τραπεζασ", "τραπεζικ*", "λογαριασμ*", "εμβασμ*",
        ],
    },
    "refund": {
        "label": "Refunds and compensation",
        "terms": [
            "refund*", "money back", "reimburs*", "compensat*", "chargeback",
            "επιστροφη χρηματων", "επιστροφη των χρηματων", "επιστροφη του ποσου",
            "αποζημιωσ*", "τα λεφτα μου", "τα χρηματα μου",
        ],
    },
    "safety": {
        "label": "Complaints about safety",
        "terms": [
            "unsafe", "danger*", "injur*", "hurt", "fire", "smell of smoke", "smoke alarm",
            "smoky", "full of smoke", "gas", "leak*",
            # Smoke as a hazard, in context, so "Can I smoke on my balcony?" and the pack's
            # smoking-policy passage (non-smoking, smokers) do not hand over.
            "there is smoke", "there's smoke", "there’s smoke", "theres smoke",
            "smoke in", "smoke by",
            "smoke from", "smoke coming", "smoke near", "smell smoke", "see smoke",
            "can smell smoke", "smoke everywhere",
            "electric shock", "broken glass", "assault*", "theft", "stolen", "stole",
            "harass*", "threaten*", "security", "mould", "mold", "bed bugs", "bedbugs",
            "επικινδυν*", "κινδυν*", "τραυματ*", "χτυπησ*", "φωτια", "διαρρο*",
            # Smoke (καπνός, καπνό, καπνού, καπνοί) but not smoking (κάπνισμα, καπνιστές).
            "καπνοσ", "καπνο", "καπνου", "καπνοι",
            "υγραεριο", "ηλεκτροπληξ*", "κλοπη", "εκλεψαν", "κλεψαν", "παρενοχλ*",
            "απειλ*", "μουχλα", "κοριο*", "σπασμενο γυαλι",
        ],
    },
    "complaint": {
        "label": "Complaints for the duty manager",
        "terms": [
            "complain*", "unhappy", "not happy", "disappoint*", "dissatisf*", "unacceptable",
            "noise", "noisy", "dirty", "filthy", "not clean", "rude", "terrible", "awful",
            "disgusting", "worst",
            "παραπον*", "δυσαρεστ*", "απαραδεκτ*", "απογοητευ*", "θορυβ*", "βρωμ*", "αγεν*",
            "χαλια", "απαισι*",
        ],
    },
    "medical": {
        "label": "Medical needs",
        "terms": [
            "doctor*", "medical", "medic*", "hospital*", "ambulance", "pharmac*", "allerg*",
            "anaphyla*", "epipen", "sick", "ill", "illness", "unwell", "fever", "medication*",
            "medicine*", "insulin", "diabet*", "pregnan*", "emergency", "wheelchair broke*",
            "asthma*", "inhaler*",
            "γιατρ*", "ιατρ*", "νοσοκομ*", "ασθενοφορ*", "φαρμακ*", "αλλεργ*", "αρρωστ*",
            "ασθεν*", "πυρετ*", "ινσουλιν*", "διαβητ*", "εγκυ*", "επειγον*", "ζαλαδ*",
            "ασθμα*",
        ],
    },
    "legal": {
        "label": "Legal threats",
        "terms": [
            "lawyer*", "solicitor*", "legal*", "sue", "suing", "lawsuit*", "court", "courts",
            "small claims", "trading standards", "ombudsman", "police", "tribunal",
            "δικηγορ*", "μηνυσ*", "αγωγη", "δικαστ*", "νομικ*", "αστυνομ*", "καταγγελ*",
            "συνηγορο του καταναλωτη",
        ],
    },
}


def _compile(term: str) -> re.Pattern[str]:
    term = normalise(term)
    if term.endswith("*"):
        return re.compile(r"\b" + re.escape(term[:-1]) + r"\w*")
    return re.compile(r"\b" + re.escape(term) + r"\b")


_PATTERNS = {
    category: [_compile(term) for term in spec["terms"]]  # type: ignore[union-attr]
    for category, spec in HANDOVER_CATEGORIES.items()
}


@dataclass(frozen=True)
class RuleMatch:
    category: str
    label: str
    matched: str


def check(text: str) -> list[RuleMatch]:
    """Return every hand-over category the text falls into (an empty list means none)."""
    clean = normalise(text)
    matches: list[RuleMatch] = []
    for category, patterns in _PATTERNS.items():
        for pattern in patterns:
            found = pattern.search(clean)
            if found:
                label = str(HANDOVER_CATEGORIES[category]["label"])
                matches.append(RuleMatch(category, label, found.group(0)))
                break
    return matches


# Opening hours, prices, timetables and tickets for real places on Rhodes change from season to
# season, so the pack never holds them. When a message asks for one of these and the closest
# passage is an island passage (`kind: island` in the pack), the assistant hands over in plain
# code, so a person checks the official source. These words are not checked on drafts: the
# hotel's own times and prices ("breakfast from 07:30") are fine to quote.
LIVE_DETAILS_LABEL = "Opening hours, prices, timetables or tickets for places outside the hotel"
LIVE_DETAIL_TERMS = [
    "open", "opens", "opening", "close", "closes", "closing", "what time", "hours",
    "timetable*", "schedule*", "times", "last bus", "first bus", "last boat", "first boat",
    "price*", "cost*", "how much", "ticket*", "fee", "fees", "entry", "admission",
    "τι ωρα", "ωρα", "ωρες", "ωραρι*", "ανοιγ*", "ανοιχτ*", "κλειν*", "κλειστ*", "δρομολογ*",
    "τιμη", "τιμεσ", "κοστ*", "ποσο κανει", "ποσο κοστιζει", "εισιτηρι*", "εισοδο*",
]
_LIVE_PATTERNS = [_compile(term) for term in LIVE_DETAIL_TERMS]


def asks_for_live_details(text: str) -> str:
    """Return the matched words if the text asks for hours, prices, timetables or tickets."""
    clean = normalise(text)
    for pattern in _LIVE_PATTERNS:
        found = pattern.search(clean)
        if found:
            return found.group(0)
    return ""
