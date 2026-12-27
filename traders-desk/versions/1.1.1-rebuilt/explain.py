"""What a headline usually means for gold, Bitcoin and Brent, and why.

Fixed rules, no guessing: each rule looks for a subject ("the dollar") and a direction ("slips") in the
same part of the headline, then gives the usual effect and the economics behind it. If no rule fits, the
headline gets no explanation. It describes what usually happens. It doesn't predict a price.
"""
import re

G, B, O = "gold", "btc", "brent"


def _c(words):
    return re.compile(rf"\b(?:{words})\b", re.I)


UP = _c(r"rise[sn]?|rose|rising|gain\w*|jump\w*|surg\w+|soar\w*|climb\w*|rall(?:y|ies|ied|ying)|advanc\w+|higher|up|firm\w*|strong\w*|strength\w*|robust|rebound\w*"
        r"|recover\w*|spik\w+|highs?|hot|hotter|accelerat\w+|sticky|persistent|stubborn|beats?|build\w*|swell\w*|increas\w+|grow\w*|expand\w*|boost\w*|rais\w+|hik\w+|lift\w*|record")
DOWN = _c(r"fall\w*|fell|drop\w*|declin\w*|slip\w*|slid\w*|slump\w*|sink\w*|sank|tumbl\w+|plung\w+|plummet\w*|lower|down|weak\w*|soft\w*|eas(?:e|es|ed|ing)|cool\w*"
          r"|retreat\w*|lows?|miss|misses|missed|shrink\w*|shrank|contract\w*|slow\w*|crash\w*|los(?:e|es|ing)|dip\w*|pullback|draw|draws|drawdown|cut\w*|reduc\w+|curb\w*|halt\w*|sell-?off")
PARTS = re.compile(r"\s+(?:as|after|amid|while|but|despite|following|on|with|and|because|since|before|ahead of|even though)\s+|[;:,]|\s[-\u2013\u2014]\s", re.I)

US = _c(r"us|u\.s\.?|fed|fomc|federal reserve|powell|american?|treasur(?:y|ies)|wall street|washington|white house|trump|non-?farm|core pce|pce")
ABROAD = _c(r"ecb|boe|boj|rba|rbnz|snb|pboc|rbi|riksbank|bank of \w+|euro\w*|pound|sterling|yen|rupee|rupiah|yuan|franc|peso|canad\w+|mexic\w+|spain\S*|spanish|german\w*|french|france|ital\w+"
            r"|uk|britain|british|japan\w*|india\w*|austral\w+|new zealand|dutch|turk\w+|brazil\w*|pakistan|bangladesh|korea\w*|swiss|swed\w+|norw\w+|poland|polish|china|chinese|asia\w*")
OIL = _c(r"oil|crude|brent|wti|opec\+?|petroleum|barrels?|hormuz|pipelines?|refiner\w+|tankers?")
COIN = _c(r"bitcoin\S*|btc|crypto\w*|stablecoins?|coinbase|binance|ether\w*")
GOLD = _c(r"gold|bullion|xau\S*|precious metals?")
HOT = _c(r"iran\w*|israel\w*|russia\w*|ukrain\w+|houthis?|hormuz|middle east\w*|west asia|gulf|saudi\w*|iraq\w*|leban\w+|yemen\w*|hezbollah|taiwan\w*|north korea\w*|red sea|tankers?|qatar\w*|venezuela\w*|nato")

HIKE = _c(r"rate[- ]hikes?|hik(?:e|es|ed|ing)|rais\w+ (?:interest )?rates?|hawkish\w*|tighten\w*|tighter policy|higher for longer|rate (?:increase|rise)s?|rates? (?:to )?(?:rise|higher)|higher (?:interest )?rates")
CUT = _c(r"rate[- ]cuts?|cut\w* (?:interest )?rates?|dovish\w*|(?:policy|monetary|fed) easing|lower (?:interest )?rates|slash\w* rates|rate reductions?")
UNDO = _c(r"fewer|slower|less|no|not|delay\w*|paus\w+|rul\w+ out|fad\w+|unlikely|par(?:e|es|ed|ing)|trim\w*|doubts?|end(?:s|ed|ing)?|scal\w+ back|against|skip\w*|push\w* back"
          r"|(?:bets|odds|hopes|expectations) (?:\w+ ){0,2}(?:fade|fall|drop|shrink|slip|ease|cool|recede)\w*|cut\w* (?:\w+ ){1,4}(?:bets|odds|hopes|expectations)")
HOLD = _c(r"(?:hold|keep|leave)\w* (?:interest |key )?rates?|rates? (?:unchanged|steady|on hold)")

CALM = _c(r"ceasefire|truce|peace|de-?escalat\w*|talks|agree\w*|deal|eas(?:e|es|ed|ing)|defer\w*|restrain\w*|delay\w*|calls? off|withdraw\w*|reopen\w*|curb\w*|giv\w+ back|premium fades|postpon\w+")
FIGHT = _c(r"strikes?|attack\w*|missiles?|war|invasion|invad\w+|escalat\w+|tensions?|blockade\w*|retaliat\w*|airstrikes?|bomb\w*|troops|drones?|seiz\w+|flar\w+|conflict")
BROKEN = _c(r"collaps\w+|fail\w*|break\w* down|broke|breach\w*|violat\w+|reject\w*|stall\w*")

# headlines that are adverts, opinion, price tables, single companies or just chart talk
SKIP = _c(r"price forecasts?|price predictions?|price analysis|technical analysis|according to fxstreet data|price today|elliott|how to|explained|best|top \d+|to watch|to buy|per tola|mines?|mining|miners?"
          r"|drill\w*|copper-gold|assays?|jewel\w*|medals?|golden|gold loans?|b2gold|top metals picks|crossword|presale|memecoins?|shiba\S*|price targets?|urge[sd]?|wants|podcast|webinar|dollar (?:general|tree)|term sheet"
          r"|worth now|horoscope|quiz")
LOUD = _c(r"breaking|urgent|just in|emergency|shock\w*|unexpected\w*|surprise\w*|plung\w+|crash\w*|soar\w*|plummet\w*|halts?")

HIGHER_RATES = "When US rates rise, cash and bonds pay more. Gold and Bitcoin pay no interest, so money tends to move out of them. The dollar usually firms too, which weighs on oil."
LOWER_RATES = "When US rates fall, cash and bonds pay less, so holding gold or Bitcoin costs less in lost interest. The dollar usually softens too, which helps anything priced in dollars."

# key: (name, usual effect, why, big enough to count as breaking)
SAY = {
    "hike": ("Higher US rates", {G: -1, B: -1, O: -1}, HIGHER_RATES, False),
    "cut": ("Lower US rates", {G: 1, B: 1, O: 1}, LOWER_RATES, False),
    "hold": ("US rates on hold", {G: 0, B: 0}, "A hold is usually expected, so the decision itself moves little. Watch the wording: hints of rises weigh on gold and Bitcoin, hints of cuts help them.", True),
    "dollar+": ("Stronger dollar", {G: -1, B: -1, O: -1}, "All three are priced in dollars, so a stronger dollar makes them dearer for buyers abroad. In your own tests this was gold's strongest link.", False),
    "dollar-": ("Weaker dollar", {G: 1, B: 1, O: 1}, "All three are priced in dollars, so a weaker dollar makes them cheaper for buyers abroad. In your own tests this was gold's strongest link.", False),
    "yields+": ("Higher bond yields", {G: -1, B: -1}, "Bonds that pay more compete with gold and Bitcoin, which pay nothing. Your tests found gold tends to fall when real yields rise.", False),
    "yields-": ("Lower bond yields", {G: 1, B: 1}, "Bonds that pay less make it cheaper to hold gold or Bitcoin instead. Your tests found gold tends to rise when real yields fall.", False),
    "inflation+": ("Hotter US inflation", {G: -1, B: -1}, "Sticky prices push the Fed towards higher rates, and that usually hits gold and Bitcoin first. Inflation can help gold over years, but your tests found no weekly link.", True),
    "inflation-": ("Cooler US inflation", {G: 1, B: 1}, "Slower price rises take pressure off the Fed to raise rates, which helps assets that pay no interest.", True),
    "jobs+": ("Strong US jobs", {G: -1, B: -1, O: 1}, "More people in work means more spending and a Fed with less reason to cut rates. That weighs on gold and Bitcoin, while a busier economy burns more oil.", True),
    "jobs-": ("Weak US jobs", {G: 1, B: 1, O: -1}, "Fewer jobs make rate cuts more likely, which helps gold and Bitcoin. A slower economy uses less oil.", True),
    "growth+": ("Stronger US economy", {G: -1, O: 1}, "A busier economy uses more oil. It also gives the Fed room to keep rates high, which weighs on gold.", False),
    "growth-": ("Weaker US economy", {G: 1, O: -1}, "A slower economy uses less oil. Worried investors tend to look for safety and expect rate cuts, which helps gold.", False),
    "china+": ("Stronger China", {O: 1}, "China buys more oil from abroad than any other country, so a stronger Chinese economy means more demand.", False),
    "china-": ("Weaker China", {O: -1}, "China buys more oil from abroad than any other country, so a weaker Chinese economy means less demand.", False),
    "war+": ("Conflict getting worse", {G: 1, B: -1, O: 1}, "Traders pay up for oil when supply routes are at risk, and some move money from riskier assets into gold. These jumps often fade: your tests found no reliable weekly link between war risk and gold.", True),
    "war-": ("Conflict easing", {G: -1, B: 1, O: -1}, "The extra price paid for oil supply risk comes out, and there is less need for a safe place like gold. Calmer markets tend to suit Bitcoin.", True),
    "trade+": ("Trade fight growing", {G: 1, B: -1, O: -1}, "Tariffs and export bans slow trade and growth, so less oil is needed. Nervous investors tend to cut risk, which hurts Bitcoin and can help gold.", False),
    "trade-": ("Trade tension easing", {G: -1, B: 1, O: 1}, "Freer trade means more goods moved and more oil used. Investors take more risk, which suits Bitcoin more than gold.", False),
    "supply+": ("More oil supply", {O: -1}, "More barrels for the same demand push the price down.", False),
    "supply-": ("Less oil supply", {O: 1}, "Fewer barrels for the same demand push the price up. If oil stays high it also feeds inflation, which can keep rates up and weigh on gold.", True),
    "stocks+": ("Oil stockpiles rising", {O: -1}, "Fuller tanks mean more oil is being produced than used, which weighs on the price.", False),
    "stocks-": ("Oil stockpiles falling", {O: 1}, "Emptier tanks mean more oil is being used than produced, which supports the price.", False),
    "demand+": ("Oil demand rising", {O: 1}, "More oil being used with the same supply pushes the price up.", False),
    "demand-": ("Oil demand falling", {O: -1}, "Less oil being used with the same supply pushes the price down.", False),
    "flows+": ("Money into Bitcoin funds", {B: 1}, "When people put money into Bitcoin funds, the funds have to buy real Bitcoin, which adds demand.", False),
    "flows-": ("Money out of Bitcoin funds", {B: -1}, "When people take money out of Bitcoin funds, the funds have to sell real Bitcoin, which adds supply.", False),
    "hack": ("Crypto hack or failure", {B: -1}, "Stolen coins are often sold quickly, and a failure makes people pull money out of crypto as a whole.", True),
    "quantum+": ("Quantum computing worry", {B: -1}, "Bitcoin's safety rests on codes that a strong enough quantum computer could break, so new worries hurt trust in it.", False),
    "quantum-": ("Quantum worry easing", {B: 1}, "Bitcoin's safety rests on codes that a strong enough quantum computer could break, so progress on protection lifts trust in it.", False),
    "rules+": ("Friendlier crypto rules", {B: 1}, "Clearer or kinder rules let banks and funds hold Bitcoin, which widens the pool of buyers.", False),
    "rules-": ("Tougher crypto rules", {B: -1}, "Bans, lawsuits and tighter rules shrink the pool of buyers and make holders nervous.", False),
    "whale+": ("Big Bitcoin buyer", {B: 1}, "Large buyers take coins off the market, though one buyer rarely moves the price for long.", False),
    "whale-": ("Big Bitcoin seller", {B: -1}, "Large sales add coins to the market, though one seller rarely moves the price for long.", False),
    "forced": ("Forced crypto selling", {B: -1}, "Traders using borrowed money get closed out automatically when the price falls, and those sales push it down further.", True),
    "buying+": ("More gold buying", {G: 1}, "Central banks and funds buy in large amounts and tend to hold, which adds steady demand.", False),
    "buying-": ("Less gold buying", {G: -1}, "Central banks and funds are the biggest buyers. When they slow down or sell, a main support for the price weakens.", False),
    "mood+": ("Investors taking more risk", {B: 1}, "Bitcoin tends to move with shares when investors feel confident. Your tests found no real link between shares and gold.", False),
    "mood-": ("Investors avoiding risk", {B: -1}, "Bitcoin tends to fall with shares when investors get nervous. Your tests found no real link between shares and gold.", False),
    "trust": ("Doubts about US finances", {G: 1, B: 0}, "Shutdowns, downgrades and pressure on the Fed make people trust the dollar and US debt less, and gold is the usual alternative.", True),
    "fed": ("Fed news", {G: 0, B: 0}, "The headline gives no direction. Anything that points to higher rates weighs on gold and Bitcoin, and anything that points to cuts helps them.", False),
}

# the same causes told for one market at a time, for the Gold, Bitcoin and Brent tabs
EACH = {
    "hike": {G: "Gold pays no interest. When cash and bonds pay more, holding gold costs you more in lost interest, so some money leaves it.",
             B: "Bitcoin does best when money is cheap and plentiful. Higher rates make borrowing dearer and safe savings more tempting, so there is less money for risky assets.",
             O: "Higher rates slow borrowing, building and travel, so less oil gets used. A firmer dollar also makes oil dearer outside the US."},
    "cut": {G: "Gold pays no interest. When cash and bonds pay less, you give up less by holding gold, so more money moves into it.",
            B: "Lower rates make borrowing cheaper and safe savings less tempting, which pushes money towards risky assets like Bitcoin.",
            O: "Lower rates help spending, building and travel, so more oil gets used. A softer dollar also makes oil cheaper outside the US."},
    "hold": {G: "A hold is usually expected, so watch the wording. Hints of higher rates weigh on gold, hints of cuts help it.",
             B: "A hold is usually expected, so watch the wording. Hints of cheaper money help Bitcoin, hints of dearer money hurt it."},
    "dollar+": {G: "Gold is priced in dollars, so a stronger dollar makes it dearer for buyers in India, China and Europe. In your own tests this was gold's strongest link.",
                B: "Bitcoin is mostly traded against the dollar. A stronger dollar usually comes with tighter money and more caution, and both hurt it.",
                O: "Oil is sold in dollars, so a stronger dollar makes each barrel dearer for countries that buy it from abroad, and they buy less."},
    "dollar-": {G: "Gold is priced in dollars, so a weaker dollar makes it cheaper for buyers in India, China and Europe. In your own tests this was gold's strongest link.",
                B: "Bitcoin is mostly traded against the dollar. A weaker dollar usually comes with easier money and more appetite for risk, and both help it.",
                O: "Oil is sold in dollars, so a weaker dollar makes each barrel cheaper for countries that buy it from abroad, and they can buy more."},
    "yields+": {G: "Bonds that pay more compete with gold, which pays nothing. Your tests found gold tends to fall when real yields rise.",
                B: "When safe bonds pay more, investors have less reason to hold something as jumpy as Bitcoin."},
    "yields-": {G: "Bonds that pay less make gold look better by comparison. Your tests found gold tends to rise when real yields fall.",
                B: "When safe bonds pay less, investors look further for a return, and some of that money goes to Bitcoin."},
    "inflation+": {G: "Hot inflation points to higher US rates, which usually hits gold first. Inflation can help gold over years, but your tests found no weekly link.",
                   B: "Hot inflation points to higher US rates and dearer money, which usually hits Bitcoin the same day."},
    "inflation-": {G: "Cooler inflation takes pressure off US rates, which helps gold because it pays no interest.",
                   B: "Cooler inflation makes cheaper money more likely, and Bitcoin tends to like cheap money."},
    "jobs+": {G: "Strong hiring gives the Fed less reason to cut rates. Gold often jumps on the release, but following that jump lost money in your test.",
              B: "Strong hiring gives the Fed less reason to cut rates, so money stays dearer, which weighs on Bitcoin.",
              O: "More people in work means more driving, flying and building, so more oil gets used."},
    "jobs-": {G: "Weak hiring makes rate cuts more likely, which helps gold. It often jumps on the release, but following that jump lost money in your test.",
              B: "Weak hiring makes cheaper money more likely, which helps Bitcoin, unless the news is bad enough to scare investors.",
              O: "Fewer people in work means less driving, flying and building, so less oil gets used."},
    "growth+": {G: "A strong economy lets the Fed keep rates high, and investors feel less need for a safe place like gold.",
                O: "A busier economy moves more goods and people, so it uses more oil."},
    "growth-": {G: "Worried investors look for safety and expect rate cuts, and both help gold.",
                O: "A slower economy moves fewer goods and people, so it uses less oil."},
    "war+": {G: "Some investors move money into gold when conflict grows. These jumps often fade: your tests found no reliable weekly link between war risk and gold.",
             B: "Bitcoin usually trades as a risky asset, so it tends to drop when conflict makes investors nervous.",
             O: "Much of the world's oil comes from or passes near conflict areas. Traders pay extra in case supply is cut off, even before a barrel is lost."},
    "war-": {G: "With less to fear, investors have less need for a safe place like gold. Your tests found no reliable weekly link, so the effect may be short.",
             B: "Calmer markets make investors readier to take risk, which tends to suit Bitcoin.",
             O: "The extra that traders were paying in case supply was cut off comes back out of the price."},
    "trade+": {G: "Tariffs and export bans hurt growth and trust between countries, and some investors move into gold.",
               B: "Trade fights make investors cut risk, and Bitcoin is one of the first things they sell.",
               O: "Fewer goods made and shipped means less oil used."},
    "trade-": {G: "Investors feel safer and move back towards shares, so gold loses some of its appeal.",
               B: "Investors feel readier to take risk, which tends to suit Bitcoin.",
               O: "More goods made and shipped means more oil used."},
    "trust": {G: "Shutdowns, downgrades and pressure on the Fed make people trust the dollar and US debt less, and gold is the usual alternative.",
              B: "Some see Bitcoin as another way out of the dollar, but nervous investors also sell it, so it could go either way."},
    "fed": {G: "The headline gives no direction. Anything that points to higher rates weighs on gold, and anything that points to cuts helps it.",
            B: "The headline gives no direction. Anything that points to dearer money weighs on Bitcoin, and anything that points to cheaper money helps it."},
}


def _way(part, subject):
    """+1 or -1 for the direction word closest to the subject, 0 if there is none."""
    s = subject.search(part)
    if not s:
        return 0
    best, way = 60, 0
    for words, d in ((UP, 1), (DOWN, -1)):
        for m in words.finditer(part):
            if m.start() < s.end() and m.end() > s.start():
                continue
            gap = m.start() - s.end() if m.start() >= s.end() else s.start() - m.end()
            if gap < best:
                best, way = gap, d
    return way


MOVES = [  # subject, key, sign, only US news, a word the whole headline must have
    (_c(r"(?<!australian )(?<!canadian )(?<!zealand )(?<!singapore )(?<!kong )(?<!billion )(?<!million )(?<![-/])(?:us dollar|dollar index|dollar|greenback|dxy|usd)(?!\s*/)"), "dollar", 1, False, None),
    (_c(r"(?<!dividend )yields?"), "yields", 1, True, None),
    (_c(r"inflation|cpi|pce|ppi|consumer prices"), "inflation", 1, True, None),
    (_c(r"payrolls?|nfp|jobs (?:report|data|growth)|labou?r market|hiring"), "jobs", 1, True, None),
    (_c(r"jobless claims|unemployment(?: rate)?|layoffs"), "jobs", -1, True, None),
    (_c(r"gdp|retail sales|pmi|ism|economy|consumer confidence|durable goods|industrial production|factory orders"), "growth", 1, True, None),
    (_c(r"inventor(?:y|ies)|stockpiles?|(?:crude|oil|petroleum) stocks"), "stocks", 1, False, OIL),
    (_c(r"output|production|supply|supplies|exports?|rig count"), "supply", 1, False, OIL),
    (_c(r"demand|consumption"), "demand", 1, False, OIL),
    (_c(r"(?<!crude )(?<!oil )(?<!petroleum )(?<!gold )(?:stocks|equities|s&p 500|nasdaq|wall street|dow jones|risk appetite)"), "mood", 1, True, None),
]


def _part(part, title):
    """The rule keys that fit one part of a headline."""
    us, abroad = bool(US.search(title)), bool(ABROAD.search(title))
    out = []
    if HIKE.search(part) or CUT.search(part):
        if us or not abroad and (GOLD.search(title) or COIN.search(title)):
            up = bool(HIKE.search(part))
            out.append("hike" if up != bool(UNDO.search(part)) else "cut")
    elif HOLD.search(part) and us:
        out.append("hold")
    if HOT.search(title) and not re.search(r"trade (?:war|truce|deal|talks)", part, re.I):
        if CALM.search(part) and (FIGHT.search(title) or re.search(r"ceasefire|truce|peace", part, re.I)):
            out.append("war+" if BROKEN.search(part) else "war-")
        elif FIGHT.search(part):
            out.append("war+")
    if re.search(r"\btrade (?:truce|deal|agreement|talks)|tariff (?:cut|relief|pause|rollback|exemption)", part, re.I):
        out.append("trade+" if BROKEN.search(part) else "trade-")
    elif re.search(r"\btariffs?\b|\btrade war|\bexport (?:ban|curb|restriction|control)|\bchip (?:war|curb)", part, re.I):
        out.append("trade+")
    if OIL.search(title):
        if re.search(r"\b(?:glut|oversupply|surplus)\b", part, re.I):
            out.append("supply+")
        elif re.search(r"\bsupply (?:shock|worr|fear|risk|disrupt|crunch)|\boutages?\b|\bdisrupt|\bforce majeure|\bsanctions? (?:on|against)|\bnew sanctions", part, re.I):
            out.append("supply-")
    if COIN.search(title):
        if re.search(r"\binflows?\b", part, re.I):
            out.append("flows+")
        elif re.search(r"\boutflows?\b|\bETFs? (?:lose|lost|shed)", part, re.I):
            out.append("flows-")
        if re.search(r"\bquantum\b", part, re.I):
            out.append("quantum-" if re.search(r"\beas|defen|upgrade|protect|solution|shield|resist|secur|explor", part, re.I) else "quantum+" if re.search(r"threat|attack|risk|fear|break|damag", part, re.I) else "")
        elif re.search(r"\bhack|\bexploit|\bstolen\b|\bbankrupt|\binsolven", part, re.I):
            out.append("hack")
        if re.search(r"\bliquidat", part, re.I):
            out.append("forced")
        if re.search(r"\bban(?:s|ned)?\b|\bcrackdown|\blawsuit|\bsues\b|\bcharges\b|\bprobe\b", part, re.I):
            out.append("rules-")
        elif re.search(r"\bapprov|\blegali[sz]|\bstrategic reserve|\bclarity act|\badopts?\b", part, re.I):
            out.append("rules+")
        if re.search(r"\b(?:buys|bought|acquires?|adds|purchase[sd]?|accumulat\w+|raise[sd]?)\b.*(?:bitcoin|btc)", part, re.I):
            out.append("whale+")
        elif re.search(r"\b(?:sells|sold|dump\w*|offload\w*)\b.*(?:bitcoin|btc)", part, re.I):
            out.append("whale-")
    if GOLD.search(title) and re.search(r"\bcentral banks?\b|\bpboc\b|\betfs?\b|\bgold (?:reserves|demand)\b", part, re.I):
        if re.search(r"\bbuy|\bbought\b|\badds?\b|\binflow|\baccumulat", part, re.I) or _way(part, _c("gold demand|gold reserves")) > 0:
            out.append("buying+")
        elif re.search(r"\bsell|\bsold\b|\boutflow", part, re.I) or _way(part, _c("gold demand|gold reserves")) < 0:
            out.append("buying-")
    if us and re.search(r"\bshutdown|\bdebt ceiling|\bdowngrade|\bfed(?:'s|\u2019s)? independence|\bfir(?:e|es|ing) (?:powell|fed)", part, re.I):
        out.append("trust")
    if re.search(r"\brecession\b", part, re.I) and not (abroad and not us):
        out.append("growth-")
    clean = re.sub(r"\b(?:against|vs\.?|versus)\s+(?:the\s+)?(?:us\s+)?(?:dollar|usd|greenback)\b", " ", part, flags=re.I)
    for subject, key, sign, home, needs in MOVES:
        if needs and not needs.search(title):
            continue
        if key == "growth" and re.search(r"\bchin(?:a|ese)\b", part, re.I):
            key = "china"
        elif home and abroad and not us:
            continue
        if key == "supply" and any(k[:6] == "supply" for k in out):
            continue
        if key == "inflation" and re.search(r"\binflation (?:hedge|expectations)", part, re.I):
            continue
        d = _way(clean, subject) * sign
        if d:
            out.append(key + ("+" if d > 0 else "-"))
    return [k for k in out if k]


def explain(title, body=""):
    """None, or {key, name, move: {market: 1 up, -1 down, 0 either way}, why, each: {market: why}, about: [markets], big}.

    "about" holds the markets the headline is really about: named in it, or the only one its cause affects."""
    if SKIP.search(title):
        return None
    keys = []
    for text in (title, " ".join(re.split(r"(?<=[.!?])\s+", body)[:3]) if (GOLD.search(title) or COIN.search(title) or OIL.search(title)) else ""):
        for part in PARTS.split(text):
            for k in _part(part, text):
                if k.rstrip("+-") not in [x.rstrip("+-") for x in keys]:   # the first mention of a subject wins
                    keys.append(k)
        if keys:
            break
    if not keys:
        if not re.search(r"\bfed\b(?!-)|\bfomc\b|\bfederal reserve\b", title, re.I) or re.search(r"\b(?:bank|enforcement|approval of|applications?)\b", title, re.I):
            return None
        keys = ["fed"]
    keys = keys[:2]
    move = {}
    for k in keys:
        for m, d in SAY[k][1].items():
            move[m] = d if m not in move or move[m] == d else 0
    said = [SAY[k] for k in keys]
    but = ""
    if len(said) > 1:
        name = said[1][0]
        but = f" But the headline also points to {name if name[:2] == 'US' else name[0].lower() + name[1:]}, and that pulls the other way."

    def against(markets):       # does the second cause push any of these markets the other way?
        return len(said) > 1 and any(m in said[0][1] and m in said[1][1] and said[0][1][m] != said[1][1][m] for m in markets)
    each = {}
    for m in move:
        k = next(k for k in keys if m in SAY[k][1])
        each[m] = EACH.get(k, {}).get(m, SAY[k][2]) + (but if against([m]) else "")
    about = [m for m, w in ((G, GOLD), (B, COIN), (O, OIL)) if m in move and (w.search(title) or len(move) == 1)]
    return dict(key=keys[0], name=said[0][0], move={m: move[m] for m in (G, B, O) if m in move}, why=said[0][2] + (but if against(move) else ""),
                each=each, about=about, big=any(f[3] for f in said) or bool(LOUD.search(title)))
