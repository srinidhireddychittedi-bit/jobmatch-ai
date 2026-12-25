"""Check values an LLM produced against the text they should come from.

A prompt can say "never guess", but a model may still guess. These checks are
plain code, so they hold whatever the model does. Two kinds of evidence:
  - a quote: the model copies the words that state a fact, and we verify that the
    words really are in the text,
  - a cue: the quote (or a typed query) must contain a word that can mean the value,
    e.g. "Homeoffice" for remote. "6+ years" is not a cue for "senior".

The cue lists cover English, German, French and Dutch, the languages in the index.
A wording we don't know is treated as "not stated": a missing value is better
than an invented one.
"""

import re

_WORD = re.compile(r"[^\W_]+(?:[+#]+)?")


def tokens(text: str) -> list[str]:
    """Lower-case words without punctuation or line breaks; keeps c++ and c#."""
    return _WORD.findall(text.casefold())


def contains(text_tokens: str, phrase: str) -> bool:
    """`text_tokens` is " ".join(tokens(text)), built once per text."""
    words = " ".join(tokens(phrase))
    return bool(words) and f" {words} " in f" {text_tokens} "


def quote_in_text(quote: str | None, text: str) -> bool:
    """True if the quote was copied from the text. Case, spacing and punctuation are ignored;
    a quote shortened with "..." counts if each part is there."""
    if not quote:
        return False
    text_tokens = " ".join(tokens(text))
    parts = [part for part in re.split(r"\.{3}|…", quote) if tokens(part)]
    return bool(parts) and all(contains(text_tokens, part) for part in parts)


def _cue(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


REMOTE_CUES = {
    "remote": _cue(
        r"\bremote|home ?-?office|\bwfh\b|(?:work|working|jobs?) from (?:home|anywhere)"
        r"|no office|fully distributed|distributed (?:team|company)|von zu ?hause|ortsunabhängig"
        r"|mobiles arbeiten|télétravail|à distance|op afstand|thuiswerk"
    ),
    "hybrid": _cue(
        # "hybrid cloud" describes a product, not where people work.
        r"\bhybrid\w*\b(?!\s+(?:cloud|deploy|environment|infrastructure|platform|app|model ?s))"
        r"|days? (?:a|per|each) week|days? (?:in|at|from) (?:the |our )?office"
        r"|home ?-?office|tage? (?:pro|die|in der) woche|jours? (?:\w+ ){0,3}par semaine"
        r"|dagen (?:per|in de) week|partly remote|teilweise remote"
    ),
    "onsite": _cue(
        r"\bon-?\s?site|in[- ]person|in[- ](?:the[- ])?office|office[- ]based|\bvor ort|präsenz"
        r"|sur site|présentiel|op locatie|not remote|no remote"
    ),
}
EMPLOYMENT_CUES = {
    "full_time": _cue(
        r"full[- ]?time|vollzeit|temps plein|temps complet|voltijd|\b100 ?%"
        r"|\b(?:3[5-9]|4[0-2])(?:[.,]5)?[- ]?(?:h\b|hours?|hrs|stunden|std|uur|heures)"
    ),
    "part_time": _cue(r"part[- ]?time|teilzeit|temps partiel|deeltijd|mini-?job|\b[1-9]0 ?%"),
    "contract": _cue(
        r"\bcontract(?:or|ors|ing)?\b|freelanc|self-employed|\bcdd\b|fixed[- ]term"
        r"|(?<!un)befristet|freiberuflich|\bzzp\b|\binterim\b"
    ),
    "internship": _cue(
        r"\bintern(?:s|ships?)?\b|praktik|werkstud|working student|\bstage\b|stagiair|alternan"
        r"|apprentice"
    ),
    "temporary": _cue(
        r"\btemp(?:orary)?\b|seasonal|(?<!un)befristet|aushilf|fixed[- ]term|\bcdd\b"
        r"|(?:maternity|parental|leave) (?:cover|leave)|elternzeit|\binterim\b|tijdelijk|saison"
    ),
}
SENIORITY_CUES = {
    "intern": _cue(r"\bintern(?:s|ships?)?\b|praktik|werkstud|working student|\bstage\b|stagiair"),
    "junior": _cue(
        r"\bjunior|\bjr\b|entry[- ]level|\bgraduates?\b|berufseinsteiger|berufsanfänger"
        r"|absolvent|débutant|\bstarter\b|no (?:prior |previous )?experience"
    ),
    "mid": _cue(r"\bmid(?:dle)?\b(?![- ]?(?:market|atlantic|size))|\bmedior|intermediate"),
    "senior": _cue(r"\bsenior|\bsr\b"),
    "lead": _cue(
        r"\blead\b(?![- ]gen)|\bteam lead|(?<!chief of )\bstaff\b|head of|\bdirector|team ?leit"
        r"|\bleiter|\bleitung|führungsverantwortung|\bvp\b|vice president"
    ),
    "principal": _cue(r"\bprincipal|distinguished"),
}

_NOT = r"(?:not|no|non|without|except|nicht|keine?n?|ohne|pas de|sans|geen|niet)"


def asked_for(cue: re.Pattern[str], query: str) -> bool:
    """The query has a word for this value that isn't negated ("not senior")."""
    return any(
        not re.search(rf"\b{_NOT}\W+(?:an?\W+)?$", query[: match.start()], re.IGNORECASE)
        for match in cue.finditer(query)
    )


# --- Money ------------------------------------------------------------------------

_DOLLARS = {"USD", "CAD", "AUD", "NZD", "SGD", "HKD", "MXN"}
_CURRENCY_SIGNS = {"EUR": r"€|euros?\b", "GBP": r"£", "CHF": r"\bsfr\b|\bfr\.", "JPY": r"¥",
                   "INR": r"₹", "PLN": r"zł"}  # fmt: skip
PAY_CUE = _cue(
    r"salar|compensation|\bpay(?:s|ing)?\b|\bearn|\bwage|\bote\b|remunerat|rémunérat"
    r"|gehalt|vergütung|verdien|\blohn|\bbrutto|salaris|€|£|\$|¥|₹|\beur\b|\busd\b|\bgbp\b|\bchf\b"
    r"|\beuros?\b|\bdollars?\b|\d ?k\b|figures"
)
PERIOD_CUES = {
    "year": _cue(r"year|annum|annual|\bp\.? ?a\b|jahr|jähr|\ban\b|annuel|jaar"),
    "month": _cue(r"month|monat|mois|mensuel|maand"),
    "week": _cue(r"week|woche|semaine|wöchent"),
    "day": _cue(r"\bday|daily|\btag\b|tages|\bjour|\bdag\b"),
    "hour": _cue(r"hour|\bhr\b|/ ?h\b|stunde|stündlich|heure|\buur\b"),
}
# 85k | 77.000 | 113,000 | 50 000 | 1'200 | 14.50
_NUMBER = re.compile(
    r"(?<![\w.,])(\d{1,3}(?:[.,'’\u00a0\u202f ]\d{3})+|\d+)([.,]\d{1,2})?\s?(k\b)?", re.I
)


def amounts(text: str) -> set[float]:
    """Every number in the text, read with either European or English separators."""
    found: set[float] = set()
    previous: tuple[float, int] | None = None
    for match in _NUMBER.finditer(text):
        value = float(re.sub(r"\D", "", match.group(1)))
        if match.group(2):
            value += float("0." + match.group(2)[1:])
        if match.group(3):
            # In "80-100k" the k belongs to both numbers.
            if previous and re.fullmatch(
                r"\s*(?:-|–|—|to|bis)\s*", text[previous[1] : match.start()]
            ):
                found.add(previous[0] * 1000)
            value *= 1000
        found.add(value)
        previous = (value, match.end())
    return found


def states_amount(text: str, amount: float) -> bool:
    return any(abs(amount - value) < 1 for value in amounts(text))


def states_currency(text: str, code: str) -> bool:
    if re.search(rf"\b{re.escape(code)}\b", text, re.IGNORECASE):
        return True
    sign = _DOLLAR_SIGN if code in _DOLLARS else _CURRENCY_SIGNS.get(code)
    return bool(sign and re.search(sign, text, re.IGNORECASE))


def names_a_currency(text: str) -> bool:
    return any(states_currency(text, code) for code in (*_CURRENCY_SIGNS, "CHF", "USD"))


_DOLLAR_SIGN = r"\$|\bdollars?\b"


def currencies_named(text: str) -> set[str]:
    """The currency codes the text names without ambiguity: a code ("EUR", "cad") or a sign
    that belongs to one currency ("€", "£"). "$" and "dollars" name no single currency."""
    found = {code for code in (*_DOLLARS, *_CURRENCY_SIGNS)
             if re.search(rf"\b{code}\b", text, re.IGNORECASE)}  # fmt: skip
    found |= {code for code, sign in _CURRENCY_SIGNS.items()
              if re.search(sign, text, re.IGNORECASE)}  # fmt: skip
    return found


def stated_currency(text: str, stored: str | None) -> str | None:
    """The currency of a salary the user states in `text`: the one currency the text names;
    else the stored currency, unless the text contradicts it ("$" with a stored EUR); else
    None, which means the user has to be asked. Two named currencies also mean asking."""
    named = currencies_named(text)
    if named:
        return next(iter(named)) if len(named) == 1 else None
    if re.search(_DOLLAR_SIGN, text, re.IGNORECASE):
        return stored if stored in _DOLLARS else None
    return stored
