"""
checker.py - the rule-based message checker.

This file has NO web-framework code, so you can read it and test it on its own.

How it works, in plain steps:
  1. Clean up the text (lowercase, collapse spaces).
  2. Look for "signals": small patterns such as an urgent deadline or a request
     for a verification code. Each signal has a number of points.
  3. Add bonus points when risky signals appear TOGETHER (for example, a request
     for a code AND a threat). One keyword alone is never enough.
  4. Turn the total into a category and a plain-language summary.

Privacy rules this file follows:
  * The message is only used inside check_message() and is never stored,
    written to a file, or logged.
  * Links are only read as text. Nothing is ever fetched, opened or contacted.
  * No internet or outside service is used.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from urllib.parse import urlparse

# ----------------------------------------------------------------------------
# Limits (the browser page shows the same number; the server is the final judge)
# ----------------------------------------------------------------------------
MAX_MESSAGE_LENGTH = 2000   # characters in the message
MAX_BODY_BYTES = 16_000     # size of the whole request body

LIKELY_PHISHING = "likely_phishing"
POSSIBLE_SPAM = "possible_spam"
NO_STRONG_WARNING = "no_strong_warning_signs"

CATEGORY_LABELS = {
    LIKELY_PHISHING: "Likely phishing",
    POSSIBLE_SPAM: "Possible spam or suspicious",
    NO_STRONG_WARNING: "No strong warning signs",
}

DISCLAIMER = (
    "This is a rough, rule-based estimate. It cannot confirm who sent a message, "
    "and it cannot promise a message is safe. Genuine messages can contain warning "
    "signs, and new scams may not match these rules. When in doubt, contact the "
    "company using contact details you find yourself."
)


# ----------------------------------------------------------------------------
# Input validation (kept here so it can be tested without FastAPI)
# ----------------------------------------------------------------------------
class InputProblem(Exception):
    """Raised when a request is not usable. Never contains the user's text."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def parse_check_request(raw_body: bytes) -> str:
    """Turn the raw request body into a clean message string, or raise InputProblem."""
    if len(raw_body) > MAX_BODY_BYTES:
        raise InputProblem(413, "request_too_large", "That request is too large to check.")
    try:
        data = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise InputProblem(
            400, "invalid_request", 'The request must be valid JSON like {"message": "..."}.'
        ) from None
    if not isinstance(data, dict) or "message" not in data:
        raise InputProblem(400, "invalid_request", 'The request must include a "message" field.')
    message = data["message"]
    if not isinstance(message, str):
        raise InputProblem(400, "invalid_request", 'The "message" field must be text.')
    if not message.strip():
        raise InputProblem(400, "empty_message", "Paste a message first, then press Check.")
    if len(message) > MAX_MESSAGE_LENGTH:
        raise InputProblem(
            413,
            "message_too_long",
            f"That message is longer than {MAX_MESSAGE_LENGTH} characters. "
            "Paste only the part you are unsure about.",
        )
    return message


# ----------------------------------------------------------------------------
# Rules
# ----------------------------------------------------------------------------
@dataclass(frozen=True)
class Rule:
    id: str
    label: str
    group: str  # request | pressure | lure | link | promo
    severity: str  # high | medium | low
    points: int
    explanation: str
    pattern: re.Pattern


def _rx(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.IGNORECASE)


# Phrases like "do not share this code with anyone" are warnings, not requests.
# We remove them before looking for requests so genuine one-time-code texts
# are not mistaken for scams.
NEGATED_SHARE = _rx(
    r"\b(?:please |kindly )?(?:do not|don't|dont|never|not to)\s+"
    r"(?:share|give|tell|disclose|reveal|forward|send)\b[^.!?]{0,40}"
)

# Words meaning "hand something over". "enter" is deliberately NOT used for codes,
# because genuine texts often say "enter this code on the website".
_GIVE_CODE = r"(?:share|send|give|tell|reply(?: with)?|respond with|provide|read(?: out)?|forward|text)"
_GIVE_OTHER = (
    r"(?:share|send|give|tell|reply(?: with)?|provide|enter|type|submit|confirm|"
    r"verify|reveal|update|re-?enter|text|fill(?: in)?|upload|entering|sharing|sending|providing|submitting|giving)"
)

RULES: tuple[Rule, ...] = (
    Rule(
        "asks_code", "Asks you to share a verification code", "request", "high", 30,
        "One-time and verification codes prove it is really you. Genuine companies "
        "never need you to read one back to them or send it to someone who contacted you.",
        _rx(
            r"\b" + _GIVE_CODE + r"\b[^.!?]{0,40}?\b(?:otp|"
            r"(?:\d[- ]?digit|verification|security|authentication|auth|one[- ]time|login|sms|"
            r"confirmation|access) (?:code|pin|password)|(?:the|that|this|your) code)\b"
        ),
    ),
    Rule(
        "asks_password", "Asks for a password, PIN or login details", "request", "high", 30,
        "Real companies do not ask you to send or type a password or PIN in reply to a text. "
        "Scammers use fake login pages to collect them.",
        _rx(
            r"\b" + _GIVE_OTHER + r"\b[^.!?]{0,40}?\b(?:password|passcode|pin|upi pin|mpin|cvv|cvc|"
            r"login details|login credentials|credentials|net ?banking (?:id|details)|card pin)\b"
        ),
    ),
    Rule(
        "asks_personal", "Asks for personal or financial details", "request", "medium", 20,
        "Messages that ask you to send ID numbers, bank or card details, or your date of birth "
        "are a common way to steal identities.",
        _rx(
            r"\b" + _GIVE_OTHER + r"\b[^.!?]{0,50}?\b(?:aadhaar|aadhar|pan (?:card|number)|passport|ssn|"
            r"social security|date of birth|dob|bank (?:account )?(?:details|number)|account number|"
            r"card (?:number|details)|home address|your address|id proof|selfie)\b"
        ),
    ),
    Rule(
        "asks_payment", "Asks for a payment or money transfer", "request", "high", 20,
        "Being asked to pay a small fee, send money, or buy gift cards or crypto is a "
        "classic scam step, especially when you were not expecting it.",
        _rx(
            r"\b(?:pay|transfer|send|wire|remit|deposit|settle)(?:ing)?\b[^.!?]{0,40}?\b(?:fee|fees|charge|charges|"
            r"duty|duties|customs|tax|fine|penalty|deposit|processing|shipping|redelivery|money|cash|"
            r"funds|bill|invoice|dues|amount|gift ?cards?|crypto|bitcoin|usdt|western union|"
            r"to (?:this|my|that) account|\d{1,3}(?:,\d{3})+|\d{4,}|[$₹€£]\s?\d|(?:rs\.?|inr|usd)\s?\d)"
        ),
    ),
    Rule(
        "urgency", "Pressures you to act quickly", "pressure", "medium", 12,
        "Scammers rush you so you do not stop to check. Genuine organizations usually "
        "allow reasonable time.",
        _rx(
            r"\b(?:urgent(?:ly)?|immediately|right away|right now|asap|act now|act fast|last chance|"
            r"final (?:notice|warning|reminder)|expires? (?:today|tonight|soon)|expiring|"
            r"within (?:\d+|one|two|three|a few) (?:hours?|hrs?|minutes?|mins?|days?)|"
            r"(?:today|tonight) only|before midnight|without delay|time[- ]sensitive|hurry)\b"
        ),
    ),
    Rule(
        "threat", "Threatens a bad outcome", "pressure", "medium", 12,
        "Threats such as blocked accounts, fines or arrest are used to frighten people into "
        "acting without thinking.",
        _rx(
            r"\b(?:(?:will|may|shall) be (?:blocked|suspended|locked|closed|disabled|deactivated|"
            r"terminated|cancelled|canceled|disconnected|frozen|returned|deleted|barred)|"
            r"(?:is|has been|was) (?:blocked|suspended|locked|frozen|deactivated|disabled)|"
            r"legal action|arrest(?:ed)?|warrant|police|penalt(?:y|ies)|prosecut\w*|lose (?:access|your))\b"
        ),
    ),
    Rule(
        "prize", "Mentions an unexpected prize or reward", "lure", "medium", 12,
        "Unexpected wins are a common bait. You cannot win a contest you did not enter.",
        _rx(
            r"\b(?:you(?:'ve| have)? (?:won|been selected|are selected)|winner|lucky (?:draw|winner|customer)|"
            r"congratulations|prize|lottery|jackpot|reward points|free (?:gift|iphone|voucher)|claim your)\b"
        ),
    ),
    Rule(
        "refund", "Mentions an unexpected refund or cashback", "lure", "low", 10,
        "Fake refunds are used to get you to open a link or share bank details.",
        _rx(r"\b(?:refund|cash ?back|reimbursement|overpaid|overpayment|tax rebate|rebate|compensation)\b"),
    ),
    Rule(
        "delivery_problem", "Describes a delivery problem", "lure", "low", 10,
        "Fake 'missed delivery' texts are very common. They often ask for a small fee or "
        "an address update through a link.",
        _rx(
            r"\b(?:parcel|package|courier|shipment|consignment|delivery|redelivery|customs)\b[^.!?]{0,80}?"
            r"\b(?:could not|couldn't|unable to|failed|missed|on hold|held|incomplete|undeliverable|"
            r"unclaimed|returned|reschedule)\b"
            r"|\b(?:could not|couldn't|unable to|failed|missed|on hold|incomplete|undeliverable|unclaimed)"
            r"\b[^.!?]{0,60}?\b(?:parcel|package|courier|shipment|delivery|customs)\b"
        ),
    ),
    Rule(
        "account_problem", "Claims there is a problem with an account or card", "lure", "medium", 12,
        "Fake account alerts try to scare you into 'verifying' details on a look-alike page.",
        _rx(
            r"\b(?:account|card|bank|wallet|upi|netbanking|login|subscription)\b[^.!?]{0,60}?"
            r"\b(?:unusual|suspicious|unauthori[sz]ed|locked|blocked|suspended|expired?|expiring|compromised|"
            r"verification (?:required|failed)|verify|re-?verify|kyc|security alert|action required|deactivat\w+)\b"
            r"|\b(?:kyc|security alert|unusual activity|suspicious activity)\b"
        ),
    ),
    Rule(
        "official_claim", "Claims to be an official team", "lure", "low", 8,
        "Scammers pretend to be banks, support teams, couriers or authorities. "
        "A name in a text is easy to fake.",
        _rx(
            r"\b(?:this is|we are|from|team|department|officer|agent)\b[^.!?]{0,30}?"
            r"\b(?:bank|tax|revenue|customs|police|government|support|customer care|security|fraud|courier|post)\b"
        ),
    ),
    Rule(
        "family_claim", "Looks like a 'new number' or family emergency message", "lure", "medium", 12,
        "Messages from an unknown number pretending to be a relative or friend who needs "
        "money are a well-known scam.",
        _rx(r"\b(?:new number|lost my phone|changed my number|it'?s me|hi mum|hi mom|hi dad)\b"),
    ),
    Rule(
        "generic_greeting", "Uses a generic greeting", "lure", "low", 5,
        "Messages that really come from your bank or a service usually do not start with "
        "'Dear customer'. This is a weak sign on its own.",
        _rx(r"\bdear (?:customer|user|client|sir|madam|valued|account holder)\b"),
    ),
)

PROMO_PATTERN = _rx(
    r"\b(?:sale|\d+ ?% ?(?:off|discount|cashback)|% ?off|discount|coupon|promo(?:tion|tional)? code|voucher|"
    r"limited[- ]time|offer|deal|exclusive|buy (?:now|one)|shop now|free shipping|new arrivals|clearance|"
    r"unsubscribe|opt[- ]out|reply stop|stop to (?:opt|unsubscribe)|text stop|terms apply)\b"
)

ONE_TIME_CODE = _rx(
    r"\b(?:otp|one[- ]time (?:password|code|pin)|verification code|security code|code (?:is|:) ?\d{4,8})\b"
)

# Link detection: full links (http, www) and bare domains with common endings.
_TLDS = (
    "com|net|org|in|co|io|info|biz|top|xyz|click|link|online|site|shop|icu|vip|live|cyou|cfd|sbs|"
    "buzz|support|app|ly|gl|cc|example|test"
)
URL_PATTERN = _rx(
    r"(?<![@\w.-])(?:(?:https?://|www\.)[^\s<>\"']+|"
    r"[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.(?:" + _TLDS + r")(?:/[^\s<>\"']*)?(?![\w@-]))"
)
SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "cutt.ly", "rb.gy", "ow.ly", "shorturl.at",
    "tiny.cc", "rebrand.ly", "bl.ink", "s.id", "t.ly", "lnkd.in", "buff.ly", "v.gd",
}
# Cheap endings that are often seen in scam links (many honest sites use them too).
RISKY_TLDS = {"top", "xyz", "click", "icu", "vip", "cyou", "cfd", "sbs", "buzz", "support", "link", "online", "site"}
URL_BAIT_WORDS = (
    "secure", "verify", "login", "update", "account", "kyc", "refund", "claim", "prize",
    "delivery", "track", "bank", "support", "pay",
)
IPV4 = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _short(text: str, limit: int = 60) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _signal(rule_id, label, group, severity, points, explanation, matched=None) -> dict:
    return {
        "id": rule_id,
        "label": label,
        "group": group,
        "severity": severity,
        "points": points,
        "explanation": explanation,
        "matched": [_short(m) for m in (matched or [])][:3],
    }


def _find_links(text: str) -> list[str]:
    links = []
    for match in URL_PATTERN.finditer(text):
        url = match.group(0).rstrip(".,;:!?)]}'\"")
        if url and url not in links:
            links.append(url)
    return links[:10]


def _url_reasons(url: str) -> tuple[str, list[str]]:
    """Return (host, reasons) for one link. Reads text only; never connects."""
    candidate = url if "://" in url else "http://" + url
    try:
        parsed = urlparse(candidate)
        host = (parsed.hostname or "").lower()
        has_user = parsed.username is not None
    except ValueError:
        return "", ["is written in an unusual, malformed way"]
    reasons = []
    if IPV4.match(host):
        reasons.append("uses a bare number address instead of a company name")
    if "xn--" in host:
        reasons.append("uses look-alike (punycode) characters")
    if has_user:
        reasons.append("hides the real address behind an '@' sign")
    labels = host.split(".")
    if len(labels) > 4:
        reasons.append("has an unusually long chain of sub-domains")
    if labels and labels[-1] in RISKY_TLDS:
        reasons.append("ends in an address ending that scam links often use")
    if "-" in host and any(word in host for word in URL_BAIT_WORDS):
        reasons.append("strings together hyphens and words like 'secure', 'verify' or 'delivery'")
    return host, reasons


def _band(score: int) -> str:
    return "high" if score >= 55 else "medium" if score >= 25 else "low"


# ----------------------------------------------------------------------------
# The checker
# ----------------------------------------------------------------------------
def check_message(message: str) -> dict:
    """Analyze one message in memory and return a result dictionary."""
    text = _normalize(message)
    scrubbed = NEGATED_SHARE.sub(" ", text)  # drop "do not share..." warnings
    signals: list[dict] = []

    # 1. Phrase-based rules
    for rule in RULES:
        found = [m.group(0) for m in rule.pattern.finditer(scrubbed)]
        if found:
            signals.append(
                _signal(rule.id, rule.label, rule.group, rule.severity, rule.points, rule.explanation, found)
            )

    # 2. Links (read as text only)
    links = _find_links(text)
    if links:
        signals.append(
            _signal(
                "has_link", "Contains a link", "link", "low", 8,
                "A link alone is not a problem, and many genuine messages have one. "
                "It matters more when combined with pressure or requests. Do not tap links you did not expect.",
                links,
            )
        )
        short = [u for u in links if _url_reasons(u)[0] in SHORTENERS]
        if short:
            signals.append(
                _signal(
                    "url_shortener", "Uses a shortened link", "link", "medium", 12,
                    "Link shorteners hide where a link really goes. Scammers use them for that reason, "
                    "though businesses use them too.",
                    short,
                )
            )
        odd, reasons = [], []
        for url in links:
            _host, why = _url_reasons(url)
            if why:
                odd.append(url)
                reasons.extend(r for r in why if r not in reasons)
        if odd:
            signals.append(
                _signal(
                    "suspicious_url", "Link has an unusual pattern", "link", "high", 15,
                    "The link " + "; it ".join(reasons[:3]) + ". Look-alike addresses are a common "
                    "way to imitate real websites. We did not open the link.",
                    odd,
                )
            )

    # 3. Promotional / bulk language (counted separately from scam signals)
    promo_hits = sorted({m.group(0) for m in PROMO_PATTERN.finditer(scrubbed)})
    promo_points = min(28, 10 + 6 * (len(promo_hits) - 1)) if promo_hits else 0
    if promo_hits:
        signals.append(
            _signal(
                "promo_language", "Sounds like a promotion or bulk message", "promo", "low", promo_points,
                "Sales words, discount codes and 'reply STOP' lines are typical of marketing texts. "
                "These are often unwanted but are not always scams.",
                promo_hits,
            )
        )

    # 4. A plain one-time-code message with a "do not share" warning (informational)
    ids = {s["id"] for s in signals}
    requests = {s["id"] for s in signals if s["group"] == "request"}
    if ONE_TIME_CODE.search(text) and NEGATED_SHARE.search(text) and not requests:
        signals.append(
            _signal(
                "standard_code_message", "Looks like a standard one-time-code message", "info", "info", 0,
                "This reads like a normal code message that tells you not to share it. If you did not "
                "just try to log in or pay, someone else may be trying to use your account. "
                "Never share the code, and consider changing your password.",
                [],
            )
        )

    # 5. Combinations: dangerous patterns that appear together
    groups = {s["group"] for s in signals if s["group"] not in ("promo", "info")}
    combos = []
    if requests and "pressure" in groups:
        combos.append(_signal(
            "combo_request_pressure", "Asks for something sensitive while pressuring you", "combo", "high", 15,
            "A request for a code, password, personal details or money, combined with urgency or threats, "
            "is one of the most common scam patterns.", []))
    if requests and ({"link", "lure"} & groups):
        combos.append(_signal(
            "combo_request_lure", "A request is paired with a link or an unexpected situation", "combo", "high", 10,
            "Scams often give you a reason (a prize, a problem, a delivery) and then ask you "
            "to hand something over.", []))
    if ids & {"prize", "refund"} and requests & {"asks_payment", "asks_personal"}:
        combos.append(_signal(
            "combo_pay_to_receive", "Asks you to pay or share details to receive a prize or refund", "combo", "high", 15,
            "Real prizes and refunds do not require you to pay or hand over bank details first. "
            "This is the 'advance fee' scam pattern.", []))
    if {"link", "pressure", "lure"} <= groups:
        combos.append(_signal(
            "combo_link_pressure_lure", "A link, pressure and an unexpected situation together", "combo", "high", 10,
            "A surprise situation, a deadline and a link to tap is a typical phishing recipe.", []))
    signals.extend(combos)

    # 6. Score and category
    phish_points = sum(s["points"] for s in signals if s["group"] not in ("promo", "info"))
    phish_score = min(100, phish_points)
    risk_score = min(100, phish_points + promo_points)
    scam_groups = {s["group"] for s in signals if s["group"] in ("request", "pressure", "lure", "link")}

    if phish_score >= 55 and (len(scam_groups) >= 2 or len(requests) >= 2):
        category = LIKELY_PHISHING
    elif promo_points >= 12 or phish_score >= 25:
        category = POSSIBLE_SPAM
    else:
        category = NO_STRONG_WARNING

    signals.sort(key=lambda s: -s["points"])
    all_ids = {s["id"] for s in signals}

    return {
        "category": category,
        "category_label": CATEGORY_LABELS[category],
        "risk_score": risk_score,
        "score_band": _band(risk_score),
        "score_explanation": (
            "The score (0 to 100) adds up warning signs found in the text. 0-24 means few were found, "
            "25-54 means some, and 55 or more means several that often appear together in scams. "
            "It is a rough guide, not a probability."
        ),
        "summary": _summary(category, signals, all_ids),
        "signals": signals,
        "next_steps": _next_steps(category, all_ids, groups),
        "disclaimer": DISCLAIMER,
    }


def _summary(category: str, signals: list[dict], ids: set[str]) -> str:
    top = [s["label"][0].lower() + s["label"][1:] for s in signals if s["group"] not in ("info", "combo")][:3]
    if category == LIKELY_PHISHING:
        return (
            "This message has several warning signs that often appear together in phishing or scam texts "
            f"({'; '.join(top)}). Treat it as suspicious until you have checked it another way."
        )
    if category == POSSIBLE_SPAM:
        if "promo_language" in ids and not (ids & {"asks_code", "asks_password", "asks_payment", "asks_personal"}):
            return (
                "This looks like a promotional or bulk message. Those are often unwanted but not always harmful. "
                "Be careful with any link, and use the sender's official app or website if you are interested."
            )
        return (
            "This message has some warning signs"
            + (f" ({'; '.join(top)})" if top else "")
            + ". It may be unwanted or a scam attempt, but it does not match as many scam patterns as the "
            "most obvious cases. Check it independently before acting."
        )
    if "standard_code_message" in ids:
        return (
            "This looks like a standard one-time-code message. We did not find strong warning signs, but "
            "never share the code with anyone, and be cautious if you did not request it."
        )
    return (
        "We did not find strong warning signs in this message. That does not mean it is safe: "
        "scammers can write convincing messages. If it asks you to do something you did not expect, "
        "check with the company or person directly."
    )


def _next_steps(category: str, ids: set[str], groups: set[str]) -> list[str]:
    steps = []
    if ids & {"asks_code", "asks_password", "asks_personal"}:
        steps.append(
            "Do not share one-time codes, passwords, PINs or personal details with anyone who contacted you first, "
            "whether by text, call or a web page."
        )
    if "asks_payment" in ids:
        steps.append(
            "Do not send money, gift cards or cryptocurrency because of this message. Confirm the request using "
            "contact details you already have or find independently."
        )
    if "link" in groups:
        steps.append(
            "Do not tap the link. If the message might be real, open the company's official app or type its "
            "website address yourself."
        )
    if "family_claim" in ids:
        steps.append("Call the person on the number you already have saved before doing anything.")
    if ids & {"urgency", "threat"}:
        steps.append("Take a moment. Genuine organizations rarely need you to act within minutes.")
    if category == LIKELY_PHISHING:
        steps.append("Consider reporting the message (the Safety Guide lists options), then delete it. Do not reply, even with STOP.")
    if "standard_code_message" in ids:
        steps.append("Never share this code. If you did not request it, change the password for that account.")
    if category == NO_STRONG_WARNING or not steps:
        steps.append(
            "If you were not expecting this message, check with the company using its official app, website, "
            "or a phone number you find independently."
        )
    steps.append("If you already clicked, shared a code, installed an app or sent money, open the Safety Guide now.")
    return steps[:6]
