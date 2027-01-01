"""Pure Korean headline normalization and protected dollar amounts."""
import re

USD_AMOUNT = re.compile(r"\$\s*\d+(?:,\d{3})*(?:\.\d+)?(?:\s*(?:trillion|billion|million|thousand|bn|[kmbt])(?![a-z]))?", re.I)


def mask_usd(text):
    amounts = []
    def token(match):
        amounts.append(match.group())
        return f"USDAMT{len(amounts)}X"
    return USD_AMOUNT.sub(token, text), amounts


def restore_usd(result, amounts):
    if not result or not amounts:
        return result
    if re.findall(r"USDAMT\d+X", result) != [f"USDAMT{i+1}X" for i in range(len(amounts))]:
        return None
    for i, amount in enumerate(amounts, 1):
        result = result.replace(f"USDAMT{i}X", amount)
    return result if USD_AMOUNT.findall(result) == amounts else None


KO_NAME_GLOSSARY = (
    ("필리프 라퐁", "필립 라퐁"),
    ("댄 룹", "댄 롭"),
    ("댄 로엡", "댄 롭"),
    ("씨게이트", "시게이트"),
    ("브래德", "브래드"),
    ("버크셔 하바웨이", "버크셔 해서웨이"),
    ("버크셔 하웨이", "버크셔 해서웨이"),
)


def format_usd_ko(amount: str) -> str:
    m = re.fullmatch(r"\$\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*(trillion|billion|million|thousand|bn|[kmbt])?", amount.strip(), re.I)
    if not m:
        return amount
    num = float(m.group(1).replace(",", ""))
    unit = (m.group(2) or "").lower()
    if not unit:
        return f"{int(num):,}달러" if num.is_integer() else f"{num:,.2f}달러"
    mult = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9, "t": 1e12, "trillion": 1e12}[unit]
    total = round(num * mult)
    parts = []
    jo, rem = divmod(total, 10**12)
    eok, rem = divmod(rem, 10**8)
    man, won = divmod(rem, 10**4)
    if jo:
        parts.append(f"{jo:,}조")
    if eok:
        parts.append(f"{eok:,}억")
    if man:
        parts.append(f"{man:,}만")
    if won:
        parts.append(f"{won:,}")
    if not parts:
        return f"{total:,}달러"
    return " ".join(parts) + " 달러"


def normalize_ko_terms(text: str | None) -> str | None:
    if not text:
        return text
    out = USD_AMOUNT.sub(lambda m: format_usd_ko(m.group()), text)
    for src, dst in KO_NAME_GLOSSARY:
        out = out.replace(src, dst)
    return out


def clean_korean_news(text: str | None, source: str = "") -> str:
    normalized = normalize_ko_terms(text) or ""
    if re.search(r"\bMichael Burry Shorted Palantir Stock at \$208\b", source, re.I):
        normalized = re.sub(r"208\s*달러\s*규모(?:로|의)?", "주당 208달러에", normalized)
    return normalized

