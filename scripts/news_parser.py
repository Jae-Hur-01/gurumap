"""News identity filtering, ranking and event deduplication."""
import re
import datetime as dt

TIER1_SOURCES = {"cnbc", "reuters", "bloomberg", "the wall street journal", "financial times", "associated press"}
TIER2_SOURCES = {"thestreet", "yahoo finance", "business insider", "barron's", "marketwatch", "seeking alpha"}
NOISE_TITLE_RE = re.compile(r"\?|should you buy|better buy|is it time to buy", re.I)


def news_priority(item: dict) -> tuple:
    title = str(item.get("headline", "")).lower()
    transaction = bool(re.search(r"\b(buy|buys|bought|sell|sells|sold|stake|position|invests|options|purchase|trimmed|exit)\b", title))
    is_noise = bool(NOISE_TITLE_RE.search(title))
    source = str(item.get("source", "")).lower()
    source_tier = 2 if source in TIER1_SOURCES else (1 if source in TIER2_SOURCES else 0)
    return (not is_noise, item.get("dateISO", ""), transaction, source_tier, item.get("publishedAt", item.get("dateISO", "")))


def news_title(item: dict) -> str:
    title = str(item.get("headline") or item.get("title") or "").strip()
    source = str(item.get("source") or "").strip()
    if source and title.lower().endswith(" - " + source.lower()):
        title = title[:-(len(source) + 3)]
    return re.sub(r"[^a-z0-9가-힣]+", " ", title.lower()).strip()


def news_event_tokens(item: dict) -> set[str]:
    aliases = {"buys":"buy", "bought":"buy", "purchases":"buy", "purchased":"buy",
               "sells":"sell", "sold":"sell", "shares":"share", "stocks":"stock"}
    stop = {"a","an","the","of","in","on","to","for","as","and","with","by","is","says","that"}
    return {aliases.get(w,w) for w in news_title(item).split() if w not in stop}


BRIDGEWATER_RECAP_PREFIX = "ray dalio was the only employee left at bridgewater after"
BRIDGEWATER_OFF_TOPIC = re.compile(
    r"habits shape life experiences and manage negative emotions|"
    r"on superintelligence\s+sourcery", re.I
)


def repair_news_headline(row: dict) -> dict:
    """Repair the verified clipped ending of the Times of India headline."""
    if row.get("investorId") != "bridgewater" or row.get("source") != "The Times of India":
        return row
    headline = str(row.get("headline") or "")
    if headline.endswith("Trump Accoun - The Times of India") and "gift for Connecticut children" in headline:
        return {**row, "headline": headline.removesuffix("Trump Accoun - The Times of India")
                + "Trump Accounts - The Times of India"}
    return row


def same_news_event(a: dict, b: dict) -> bool:
    if a.get("investorId") != b.get("investorId"):
        return False
    ta, tb = news_title(a), news_title(b)
    if ta and ta == tb:
        return True
    try:
        da = dt.date.fromisoformat(str(a.get("publishedAt") or a.get("dateISO") or "")[:10])
        db = dt.date.fromisoformat(str(b.get("publishedAt") or b.get("dateISO") or "")[:10])
    except ValueError:
        return False
    if abs((da-db).days) > 3:
        return False
    if a.get("investorId") == "bridgewater" and BRIDGEWATER_RECAP_PREFIX in (ta, tb):
        complete = tb if ta == BRIDGEWATER_RECAP_PREFIX else ta
        return complete.startswith(BRIDGEWATER_RECAP_PREFIX + " one bad bet")
    x,y = news_event_tokens(a),news_event_tokens(b)
    # A repeated specific transaction can be described with different wording.
    # Require the same investor, asset, direction and exact dollar amount.
    def meta_stake_signature(item):
        title = str(item.get("headline") or item.get("title") or "").lower()
        if not re.search(r"\bmeta\b", title) or not re.search(r"\b(?:opened|new|initiated)\b", title):
            return None
        amount = re.search(r"\$\s*(\d+(?:\.\d+)?)\s*(million|m)\b\s+(?:meta\b|stake\b)", title)
        if not amount or not re.search(r"\b(?:stake|position)\b", title):
            return None
        return ("META", "new", float(amount.group(1)))
    sa, sb = meta_stake_signature(a), meta_stake_signature(b)
    if sa and sa == sb:
        return True
    if (x & {"buy","sell"}) != (y & {"buy","sell"}):
        return False
    if {w for w in x if w.isdigit()} != {w for w in y if w.isdigit()}:
        return False
    return len(x & y) >= 5 and len(x & y) / max(1,len(x | y)) >= 0.72


def deduplicate_news(rows: list[dict]) -> list[dict]:
    kept = []
    def priority(row):
        clipped = row.get("investorId") == "bridgewater" and news_title(row) == BRIDGEWATER_RECAP_PREFIX
        return (not clipped, news_priority(row))

    for row in sorted(map(repair_news_headline, rows), key=priority, reverse=True):
        if not any(same_news_event(row, prev) for prev in kept):
            kept.append(row)
    return kept


ENTITY_EXCLUDE_RE = {
    "bridgewater": re.compile(r"\b(bancshares|basketball|township|council|police|legal notices|local roads|high school|soccer|football|baseball)\b", re.I),
}


def investor_news_matches(item: dict, ent: dict) -> bool:
    """Require explicit headline evidence, not merely an RSS search match."""
    raw_title = str(item.get("headline") or item.get("title") or "")
    exclude = ENTITY_EXCLUDE_RE.get(ent["id"])
    if exclude and exclude.search(raw_title):
        return False
    title = news_title(item)
    if ent['id'] == 'bridgewater':
        if BRIDGEWATER_OFF_TOPIC.search(title):
            return False
        return bool(re.search(r"\b(?:ray dalio|bridgewater associates|bridgewater fund|bridgewater hedge fund)\b", title)) and not re.search(r"\b(?:bancshares|basketball|legal notices|local roads)\b", title)
    aliases = {
        "berkshire": ["Warren Buffett", "Berkshire Hathaway"],
        "scion": ["Burry"],
        "thirdpoint": ["Daniel Loeb"],
        "duquesne": ["Druckenmiller", "Duquesne"],
        "oaktree": ["Brookfield"],
        "appaloosa": ["Appaloosa"],
        "baupost": ["Baupost"],
        "ark": ["Cathie Wood", "ARK Invest"],
        "situational": ["Aschenbrenner"],
    }
    if ent["id"] == "bridgewater":
        names = ["Bridgewater Associates", "Ray Dalio", "Dalio"]
    else:
        names = [ent.get("name", "")] + aliases.get(ent["id"], [])
        if ent["id"] != "oaktree":
            names.append(ent.get("firm", ""))
    for name in names:
        normalized = news_title({"headline": name})
        if normalized and re.search(r"(?<!\w)" + re.escape(normalized) + r"(?!\w)", title):
            return True
    return False


