"""Headlines and the economic calendar, from free public feeds and pages."""
import html
import json
import re
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

import store
from explain import explain

PAGES = [       # ordinary web pages, read every 15 minutes at most
    ["Trading Economics", "https://tradingeconomics.com/"],
    ["Trading Economics, gold", "https://tradingeconomics.com/commodity/gold"],
    ["Trading Economics, Brent", "https://tradingeconomics.com/commodity/brent-crude-oil"],
    ["Trading Economics, Bitcoin", "https://tradingeconomics.com/btcusd:cur"],
    ["NewsNow", "https://www.newsnow.co.uk/h/?type=home"],
    ["NewsNow, gold", "https://www.newsnow.co.uk/h/Business+&+Finance/Gold"],
    ["NewsNow, oil", "https://www.newsnow.co.uk/h/Business+&+Finance/Oil+Prices"],
    ["NewsNow, Brent", "https://www.newsnow.co.uk/h/Industry+Sectors/Commodities/Energy/Brent+Crude"],
    ["NewsNow, Bitcoin", "https://www.newsnow.co.uk/h/Business+&+Finance/Cryptocurrencies/Bitcoin"],
]
FEEDS = PAGES + [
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
    "gold": ("Gold", r"gold|bullion|xau\S*|precious metals?", ["gold"], ""),
    "silver": ("Silver", r"silver|xag", ["silver"], ""),
    "btc": ("Bitcoin", r"bitcoin|btc\S*|crypto\w*|stablecoins?", ["btc"], "Your tests found no real weekly link between Bitcoin and gold."),
    "brent": ("Oil", r"oil|brent|wti|crude|opec\+?|hormuz", ["brent"], "Oil has only a weak weekly link with gold (+0.07 since 2022)."),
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
RULES = 2           # raise this when explain.py changes
_lock, _busy = threading.Lock(), False


def _get(url, limit=4_000_000, agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64)"):
    if not re.match(r"https?://", url):
        raise ValueError("not a web address")
    q = urllib.request.Request(url, headers={"User-Agent": agent, "Accept": "*/*"})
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
        out.append(dict(title=title[:300], body=body, link=link if re.match(r"https?://", link) else "", at=int(at), source=source))
    return out


class _Flat(HTMLParser):
    """A page as a flat list: ("a", address) when a link opens, ("/a", "") when it closes, ("t", text), ("time", seconds)."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
        if tag == "a":
            self.out.append(("a", a.get("href") or ""))
        for k in ("data-time", "data-timestamp", "datetime"):
            v = a.get(k) or ""
            if re.fullmatch(r"\d{10}(?:\d{3})?", v):
                self.out.append(("time", int(v[:10])))
            elif re.match(r"\d{4}-\d\d-\d\dT", v):
                try:
                    self.out.append(("time", int(datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp())))
                except ValueError:
                    pass

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag == "a":
            self.out.append(("/a", ""))

    def handle_data(self, data):
        t = " ".join(data.split())
        if t and not self.skip:
            self.out.append(("t", t))


def _stories(raw, url, want):
    """[(title, link, [texts after it], [times after it])] for each link whose address passes want()."""
    f = _Flat()
    f.feed(raw.decode("utf-8", "replace"))
    got, inside = [], False
    for kind, v in f.out:
        if kind == "a" and want(urljoin(url, v)):
            got.append([[], urljoin(url, v), [], []])
            inside = True
        elif kind == "/a":
            inside = False
        elif got and kind == "t":
            got[-1][0 if inside else 2].append(v)
        elif got and kind == "time":
            got[-1][3].append(v)
    out = []
    for words, link, after, times in got:       # a picture and a headline can link to the same story
        title = " ".join(words)
        if not title and out and out[-1][1] == link:
            out[-1][2].extend(after)
            out[-1][3].extend(times)
        elif title:
            out.append((title, link, after, times))
    return out


NOT_READ = "the page answered, but no dated headlines were found on it"
AGO = re.compile(r"^(\d+)\s*(m|mins?|minutes?|h|hrs?|hours?|d|days?)(?:\s+ago)?$", re.I)
CLOCK = re.compile(r"^(\d\d):(\d\d)(?:\s+\w{3},?\s+(\d\d?)\s+(\w{3}))?$")


def _when(text, now):
    """Seconds for "6h", "23 min ago", "17:18" or "14:15 Wed, 02 Dec". None if it isn't a time."""
    m = AGO.match(text)
    if m:
        return int(now - int(m[1]) * {"m": 60, "h": 3600, "d": 86400}[m[2][0].lower()])
    m = CLOCK.match(text)
    if not m:
        return None
    d = datetime.fromtimestamp(now)
    try:
        if m[4]:
            t = datetime.strptime(f"{m[3]} {m[4]} {d.year} {m[1]}:{m[2]}", "%d %b %Y %H:%M")
            t = t.replace(year=d.year - 1) if t > d + timedelta(days=2) else t
        else:
            t = d.replace(hour=int(m[1]), minute=int(m[2]), second=0)
            t -= timedelta(days=1) if t > d + timedelta(minutes=10) else timedelta(0)
        return int(t.timestamp())
    except ValueError:
        return None


def newsnow(raw, url, now=None):
    """Only headlines the desk can tie to gold, Bitcoin or Brent. The rest of the page is dropped."""
    now, out, dated = now or time.time(), [], False
    for title, link, after, times in _stories(raw, url, lambda u: re.match(r"https?://c\.newsnow\.\w[\w.]*/A/\d+", u)):
        seen = [_when(t, now) for t in after[:8]]
        at = times[0] if times else next((s for s in seen if s), None)
        dated = dated or bool(at)
        if not at or at > now + 3600 or not explain(title):
            continue
        by = next((t for t, s in zip(after, seen) if not s and re.search(r"[A-Za-z]{2}", t) and "paywall" not in t.lower()), "")
        out.append(dict(title=title[:300], body="", link=link, at=int(at), source=f"{by[:40]}, via NewsNow" if by else "NewsNow"))
    if not dated:
        raise ValueError(NOT_READ)
    return out


def trading_economics(raw, url, known=(), now=None):
    now, out = now or time.time(), []
    if urlsplit(url).path in ("", "/"):
        # front page: a headline, a paragraph and "23 min ago"
        for title, link, after, times in _stories(raw, url, lambda u: re.match(r"https://tradingeconomics\.com/[\w-]+/[\w:-]+$", u)):
            at = next((s for s in (_when(t, now) for t in after) if s), None)
            body = " ".join(t for t in after if not _when(t, now))
            if at and len(title.split()) > 2 and len(body) > 40:
                out.append(dict(title=title[:300], body=body[:600], link=link, at=at, source="Trading Economics"))
        if not out:
            raise ValueError(NOT_READ)
        return out
    ask = 4
    for title, link, after, times in _stories(raw, url, lambda u: re.match(r"https://tradingeconomics\.com/[\w:/-]+/news/\d+$", u)):
        day = next((m[0] for m in (re.search(r"\d{4}-\d\d-\d\d", t) for t in after) if m), None)
        if not day or link in {x["link"] for x in out}:
            continue
        body = " ".join(after).split(day)[0].strip()
        noon = datetime.fromisoformat(day).replace(hour=12, tzinfo=timezone.utc).timestamp()
        item = dict(title=title[:300], body=body[:600], link=link, at=int(min(now, noon)), source="Trading Economics", day=day)
        old = next((x for x in known if x["link"] == link and not x.get("day")), None)
        if old:
            item.update(at=old["at"])
            del item["day"]
        elif ask and now - noon < 2 * 86400:            # the list gives only a date, the story's own page has the time
            ask -= 1
            try:
                m = re.search(rf"{day}[T ](\d\d):(\d\d)", _get(link, agent=AGENT).decode("utf-8", "replace"))
                at = datetime.fromisoformat(f"{day}T{m[1]}:{m[2]}:00+00:00").timestamp()
                item.update(at=int(min(now, at)))
                del item["day"]
            except Exception:
                pass                                    # keep the date only
        out.append(item)
    if not out:
        raise ValueError(NOT_READ)
    return out


AGENT = "Mozilla/5.0 (compatible; TradersDesk/1.1; personal news reader)"
READ = {"tradingeconomics.com": trading_economics, "www.newsnow.co.uk": newsnow}


def tag(x):
    """Adds the topics and the explanation."""
    x["topics"] = [k for k, w in WORDS.items() if w.search(x["title"])] or [k for k, w in WORDS.items() if w.search(x["body"])][:3]
    x["say"] = explain(x["title"], x["body"])
    return x


def feeds():
    saved = store.read("feeds.json", None)
    if saved is None:
        return FEEDS
    if not store.read("feeds_added.json", False):       # a list saved before version 1.1 gets the new pages once
        saved = [p for p in PAGES if p[1] not in {f[1] for f in saved}] + saved
        store.write("feeds.json", saved)
        store.write("feeds_added.json", True)
    return saved


def refresh(force=False):
    global _busy
    old = store.read("news.json", {"at": 0, "items": [], "feeds": {}, "calendar": [], "cal_at": 0, "cal_ok": None})
    if old.get("rules") != RULES:            # headlines saved by an older version get the current explanations
        old["items"], old["rules"] = [tag(x) for x in old["items"]], RULES
        store.write("news.json", old)
    if _busy or (not force and time.time() - old["at"] < 300) or time.time() - old["at"] < 30:
        return old
    with _lock:
        _busy = True
        try:
            fs, pages = feeds(), old.get("pages_at", 0)
            due = time.time() - pages > 880

            def one(f):
                read = READ.get(urlsplit(f[1]).hostname)
                if read and not due:
                    was = old["feeds"].get(f[0], {})
                    return f[0], [], was.get("error"), was.get("n", 0)
                try:
                    if read is trading_economics:
                        got = read(_get(f[1], agent=AGENT), f[1], old["items"])
                    elif read:
                        got = read(_get(f[1], agent=AGENT), f[1])
                    else:
                        got = parse(_get(f[1]), f[0])
                    return f[0], [dict(x, feed=f[0]) for x in got], None, len(got)
                except Exception as e:
                    return f[0], [], f"{type(e).__name__}: {e}"[:160], 0
            with ThreadPoolExecutor(6) as p:
                got = list(p.map(one, fs))
            names, seen = {f[0] for f in fs}, {}
            for it in [x for _, g, _, _ in got for x in g] + [x for x in old["items"] if x.get("feed", x["source"]) in names]:
                k = re.sub(r"\W+", "", it["title"].lower())
                if k not in seen:
                    seen[k] = it
                elif "day" not in it and ("day" in seen[k] or it["at"] < seen[k]["at"]):     # "6h" drifts, so the first time seen is the best one
                    seen[k]["at"] = it["at"]
                    seen[k].pop("day", None)
            items = [tag(x) for x in sorted(seen.values(), key=lambda x: -x["at"]) if x["at"] > time.time() - 10 * 86400]
            new = dict(old, at=int(time.time()), items=items[:600], feeds={n: dict(n=c, error=e) for n, _, e, c in got}, pages_at=int(time.time()) if due else pages)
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
