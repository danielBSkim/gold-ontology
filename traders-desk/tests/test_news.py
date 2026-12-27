"""Checks the headline rules and the page readers on made-up pages. Run: python tests/test_news.py"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import news                       # noqa: E402
from explain import explain       # noqa: E402

CASES = [("Gold slips as the US dollar climbs", "dollar+", -1), ("Fed minutes point to slower rate cuts", "hike", -1),
         ("Traders cut Fed rate cut bets after hot CPI", "hike", -1), ("US jobless claims fall to 200,000", "jobs+", -1),
         ("Iran ceasefire talks collapse", "war+", 1), ("Oil prices fall after US House vote to curb Iran war", "war-", -1),
         ("OPEC+ cuts production by 1 million barrels", "supply-", None), ("Bitcoin ETFs see record outflows", "flows-", None),
         ("Mexico unemployment rate edges higher", None, None), ("Gold price forecast: dollar falls", None, None),
         ("A heart attack killed the actor", None, None), ("Rupee rises 12 paise against US dollar", None, None)]
for title, key, gold in CASES:
    got = explain(title)
    assert (got and got["key"]) == key and (not got or got["move"].get("gold") == gold), (title, got)
got = explain("Gold slips as the US dollar climbs")
assert got["about"] == ["gold"] and len(set(got["each"].values())) == 3, got
assert explain("Forex Today: US Dollar softens")["about"] == [] and explain("Bitcoin ETFs see record outflows")["about"] == ["btc"]
print("ok   headline rules")

now = time.time()
page = b"""<a href="https://c.newsnow.co.uk/A/1?x">Gold slips as US dollar climbs</a><span>Mint</span><span>6h</span>
<a href="https://c.newsnow.co.uk/A/2?x">Arsenal win on Boxing Day</a><span>BBC</span><span>5h</span>"""
got = news.newsnow(page, "https://www.newsnow.co.uk/h/", now)
assert [(x["source"], x["at"]) for x in got] == [("Mint, via NewsNow", int(now - 6 * 3600))], got
print("ok   NewsNow keeps only headlines with an effect")

day = time.strftime("%Y-%m-%d", time.gmtime(now - 5 * 86400))
page = f'<a href="/commodity/gold/news/9"><b>Gold Rises</b></a><p>Gold rose as the US dollar weakened.</p><small>{day}</small>'.encode()
got = news.trading_economics(page, "https://tradingeconomics.com/commodity/gold")
assert len(got) == 1 and got[0]["day"] == day and news.tag(got[0])["say"]["key"] == "dollar-", got
try:
    news.newsnow(b"<p>Please wait</p>", "https://www.newsnow.co.uk/h/")
    raise SystemExit("a blocked page was not reported")
except ValueError:
    print("ok   Trading Economics pages, and a page with no headlines is reported")
