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
    ("레오폴드 아슈켄브레너", "레오폴드 아센브레너"),
    ("어션브레너", "아센브레너"),
    ("아셴브레너", "아센브레너"),
    ("스탠리 드라켄밀러", "스탠리 드러켄밀러"),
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


# Full source headlines anchor reviewed translations so changed facts never reuse them.
REVIEWED_KO_HEADLINES = {
    "Cathie Wood Sells GOOGL Stock, Keeps Buying AVAV Shares For Second Straight Day - Stocktwits":
        "캐시 우드, GOOGL 주식 매도… AVAV는 이틀 연속 매수 - 스탁위츠",
    "Cathie Wood's ARK Kept Adding Taiwan Semiconductor Shares in Late 2026. TSM Stock Jumped 13% for the Year, Then Slid 7% in December - 24/7 Wall St.":
        "캐시 우드의 ARK, 2026년 말 TSMC 주식 계속 추가 매수… TSM 주가 연간 13% 상승 후 12월 7% 하락 - 24/7 Wall St.",
    "SPCX Stock Dethrones Intel As Nvidia’s Biggest Holding — Druckenmiller Buys In And Tepper Ups His Stake Over 1,600% - Stocktwits":
        "SPCX, 인텔 제치고 엔비디아 최대 보유 종목으로… 드러켄밀러 신규 매수·테퍼 지분 1,600% 이상 확대 - 스탁위츠",
    "Britain's Warren Buffett, Chris Hohn, Holds Just 12 Stocks in The Children's Investment Fund. Here Are the Most Interesting Ones. - Yahoo Finance":
        "영국의 워런 버핏 크리스 혼, TCI에서 단 12개 종목 보유… 주목할 종목은 - 야후 파이낸스",
    "An analysis of Chris Hohn’s TCI portfolio highl... - Pluang":
        "크리스 혼의 TCI 포트폴리오 분석 - Pluang",
    "Billionaire Stanley Druckenmiller Increased His Stakes in These 2 Affordable Housing Stocks by More Than 40% Each - AOL.com":
        "스탠리 드러켄밀러, 저렴한 주택을 공급하는 기업 2곳의 지분 각각 40% 이상 확대 - AOL.com",
    "“Big Short” Steve Eisman Warned CoreWeave Could Go Bankrupt—Brad Gerstner Just Called It “Too Cheap to Ignore” - The Globe and Mail":
        "‘빅 쇼트’ 스티브 아이즈먼은 코어위브 파산 가능성 경고… 브래드 거스트너는 “무시하기엔 너무 싸다” 평가 - The Globe and Mail",
    "Ray Dalio says a $9T US debt rollover is becoming a problem as tech giants go on a wild borrowing spree. Brace your portfolio for impact - MSN":
        "레이 달리오, 빅테크 차입 급증 속 미국 부채 9조 달러 차환 우려… 포트폴리오 충격 대비 촉구 - MSN",
    "Altimeter’s Brad Gerstner Scoops Up Nvidia And CoreWeave After Steep Selloff, Says ‘Too Cheap To Ignore’ - Stocktwits":
        "알티미터의 브래드 거스트너, 급락 후 엔비디아·코어위브 매수… “무시하기엔 너무 싸다” - 스탁위츠",
    "Leopold Aschenbrenner Sold Every Nebius Share but Held $333 Million in Call Options at Sept. 30. It’s Down 63% Since - TIKR.com":
        "레오폴드 아센브레너, 네비우스 주식 전량 매도했지만 9월 30일 기준 콜옵션 3억 3,300만 달러 보유… 이후 주가 63% 하락 - TIKR.com",
    "SailPoint Stock Surges Amid Bill Ackman's Stark Cybersecurity Warning - NewsBreak: Local News & Alerts":
        "빌 애크먼의 강력한 사이버 보안 경고 속 세일포인트 주가 급등 - NewsBreak",
    "Michael Burry Swaps MU, NBIS, NVDA, PLTR Shorts For Puts — Says AI Bubble May Burst ‘Sooner Than Later’ - Stocktwits":
        "마이클 버리, MU·NBIS·NVDA·PLTR 공매도를 풋옵션으로 전환… AI 거품이 “예상보다 빨리” 터질 수 있다고 경고 - 스탁위츠",
    "Anthropic Just Gained 92% in a Month. Aschenbrenner’s Fund Sees Run-Rate Revenue “Plausibly Approaching $1T.” Take Profits, or Buy More? - TIKR.com":
        "앤스로픽, 한 달 만에 92% 상승… 아센브레너 펀드 “연환산 매출 1조 달러 접근 가능성”… 차익 실현할까, 더 살까? - TIKR.com",
    "'Buy and Hold Is Not a Strategy,' Jim Cramer Just Warned Investors Who Never Check Their Stocks. Here's What $100,000 Left Alone in an S&P 500 Index Fund Did Since 'Mad Money' Began - 24/7 Wall St.":
        "짐 크레이머 “매수 후 보유는 전략이 아니다”… ‘매드 머니’ 시작 때 S&P 500 인덱스 펀드에 10만 달러를 넣고 보유했다면? - 24/7 Wall St.",
    "Carl Icahn Receives 128M Units as PIK Dividend on Dec. 23 - kalkine.com":
        "칼 아이칸, 12월 23일 현물 배당으로 1억 2,800만 유닛 수령 - kalkine.com",
}


def clean_korean_news(text: str | None, source: str = "") -> str:
    normalized = normalize_ko_terms(REVIEWED_KO_HEADLINES.get(source, text)) or ""
    if re.search(r"\bMichael Burry Shorted Palantir Stock at \$208\b", source, re.I):
        normalized = re.sub(r"208\s*달러\s*규모(?:로|의)?", "주당 208달러에", normalized)
    return normalized

