"""Headlines and the economic calendar, from free public feeds."""
import html
import json
import re
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree

import store

FEEDS = [
    ["FXStreet", "https://www.fxstreet.com/rss/news"],
    ["Investing.com", "https://www.investing.com/rss/news.rss"],
    ["CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"],
    ["MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories"],
    ["Bloomberg", "https://feeds.bloomberg.com/markets/news.rss"],
    ["OilPrice", "https://oilprice.com/rss/main"],
    ["CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/"],
    ["Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml"],
    ["ECB", "https://www.ecb.europa.eu/rss/press.html"],
]
CALENDAR = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
# topic: (name, words, markets, what this project's own tests found)
TOPICS = {
    "gold": ("Gold", r"gold|bullion|xau|precious metal", ["gold"], ""),
    "silver": ("Silver", r"silver|xag", ["silver"], ""),
    "btc": ("Bitcoin", r"bitcoin|btc|crypto", ["btc"], "Your tests found no real weekly link between Bitcoin and gold."),
    "brent": ("Oil", r"oil|brent|wti|crude|opec\+?", ["brent"], "Oil has only a weak weekly link with gold (+0.07 since 2022)."),
    "stocks": ("Stocks", r"nasdaq|s&p|stocks|wall street|dow jones", ["us100", "us500"], "Stock market stress had no real link with gold in your tests."),
    "fed": ("Fed", r"fed|fomc|federal reserve|rate cuts?|rate hikes?|interest rates?|hawkish|dovish", ["gold"],
            "When expected US rates rise, gold tends to fall (weekly link \u22120.22 since 2022)."),
    "dollar": ("Dollar", r"dollar|dxy|greenback|usd", ["gold"], "The dollar is gold's strongest link in your tests: gold tends to fall when it rises (\u22120.36 since 2022)."),
    "yields": ("Yields", r"yields?|treasur(?:y|ies)|bonds?", ["gold"], "Gold tends to fall when real yields rise (\u22120.22 since 2022, weaker than before)."),
    "inflation": ("Inflation", r"inflation|cpi|pce|ppi|consumer prices", ["gold"], "Inflation expectations have had no weekly link with gold since 2022. Watch what it does to rate expectations."),
    "jobs": ("Jobs", r"payrolls?|nfp|jobless|unemployment|jobs report|adp", ["gold"], "Gold jumps on US jobs data, but following the jump lost money in your test."),
    "war": ("War and politics", r"war|missiles?|sanctions?|geopolitic\w*|ceasefire|invasion|airstrikes?|tariffs?", ["gold", "brent"],
            "War risk showed no reliable weekly link with gold in your tests (+0.09 since 2022)."),
    "central": ("Central banks", r"central banks?|pboc|ecb|bank of england|boe|boj", ["gold"], ""),
}
WORDS = {k: re.compile(rf"\b(?:{v[1]})\b", re.I) for k, v in TOPICS.items()}
_lock, _busy = threading.Lock(), False


def _get(url, limit=4_000_000):
    if not re.match(r"https?://", url):
        raise ValueError("not a web address")
    q = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Accept": "*/*"})
    with urllib.request.urlopen(q, timeout=15) as r:
        return r.read(limit)


def _text(s):
    return html.unescape(re.sub(r"<[^>]+>|\s+", " ", html.unescape(s or ""))).strip()


def parse(raw, source):
    if b"<!ENTITY" in raw:
        raise ValueError("unsafe feed")
    out = []
    for it in ElementTree.fromstring(raw).iter():
        if it.tag.split("}")[-1] not in ("item", "entry"):
            continue
        d = {}
        for c in it:
            k = c.tag.split("}")[-1]
            if k == "link":
                d.setdefault("link", (c.text or "").strip() or c.get("href", ""))
            elif k in ("title", "description", "summary", "pubDate", "published", "updated", "date"):
                d.setdefault(k, "".join(c.itertext()))
        title, when = _text(d.get("title")), d.get("pubDate") or d.get("published") or d.get("date") or d.get("updated")
        try:
            at = parsedate_to_datetime(when.strip()).timestamp()
        except Exception:
            try:
                at = datetime.fromisoformat(when.strip().replace("Z", "+00:00")).timestamp()
            except Exception:
                continue
        if not title or at > time.time() + 3600:
            continue
        body = _text(d.get("description") or d.get("summary"))[:400]
        link = d.get("link", "")
        out.append(dict(title=title[:300], body=body, link=link if re.match(r"https?://", link) else "", at=int(at), source=source,
                        topics=[k for k, w in WORDS.items() if w.search(title)] or [k for k, w in WORDS.items() if w.search(body)][:3]))
    return out


def feeds():
    return store.read("feeds.json", FEEDS)


def refresh(force=False):
    global _busy
    old = store.read("news.json", {"at": 0, "items": [], "feeds": {}, "calendar": [], "cal_at": 0, "cal_ok": None})
    if _busy or (not force and time.time() - old["at"] < 600) or time.time() - old["at"] < 30:
        return old
    with _lock:
        _busy = True
        try:
            def one(f):
                try:
                    return f[0], parse(_get(f[1]), f[0]), None
                except Exception as e:
                    return f[0], [], f"{type(e).__name__}: {e}"[:160]
            fs = feeds()
            with ThreadPoolExecutor(6) as p:
                got = list(p.map(one, fs))
            seen, items = set(), []
            names = {f[0] for f in fs}
            for it in sorted([x for _, g, _ in got for x in g] + [x for x in old["items"] if x["source"] in names], key=lambda x: -x["at"]):
                k = re.sub(r"\W+", "", it["title"].lower())
                if k not in seen and it["at"] > time.time() - 10 * 86400:
                    seen.add(k)
                    items.append(it)
            new = dict(old, at=int(time.time()), items=items[:600], feeds={n: dict(n=len(g), error=e) for n, g, e in got})
            if time.time() - old["cal_at"] > 3600:            # the calendar's owner limits how often it can be read
                try:
                    rows = json.loads(_get(CALENDAR))
                    new["calendar"] = [dict(title=str(r["title"])[:120], country=str(r["country"])[:6], impact=str(r["impact"])[:10],
                                            at=int(datetime.fromisoformat(r["date"]).timestamp()),
                                            forecast=str(r.get("forecast") or "")[:20], previous=str(r.get("previous") or "")[:20]) for r in rows]
                    new.update(cal_at=int(time.time()), cal_ok=True)
                except Exception as e:
                    new["cal_ok"] = False
                    new["cal_error"] = f"{type(e).__name__}: {e}"[:160]
            store.write("news.json", new)
            return new
        finally:
            _busy = False
