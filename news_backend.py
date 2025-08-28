# news_backend.py
from __future__ import annotations
import os, re, math, json, asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple

import httpx, feedparser, trafilatura
from trafilatura.settings import use_config
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from datasketch import MinHash, MinHashLSH

UTC = timezone.utc
NOW = lambda: datetime.now(tz=UTC)

SOURCES = [
    {"name":"RBI Press Releases","type":"rss","tier":"official","url":"https://www.rbi.org.in/pressreleases_rss.xml","category":"finance"},
    {"name":"RBI Notifications","type":"rss","tier":"official","url":"https://www.rbi.org.in/notifications_rss.xml","category":"finance"},
    {"name":"PIB Press Releases (All)","type":"rss","tier":"gov","url":"https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3","category":"finance",
     "filter_regex": r"Ministry of Finance|Dept(?:\.|artment) of Economic Affairs|CBDT|CBIC|Department of Financial Services"},
    {"name":"SEBI Press Releases Index","type":"html_list","tier":"regulator",
     "url":"https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=6&smid=0&ssid=23","category":"markets",
     "item_regex": r"/(press-releases|news)/*[\w\-]*/?\d*\.html"},
    {"name":"NSE Circulars (Index)","type":"html_list","tier":"exchange",
     "url":"https://www.nseindia.com/resources/exchange-communication-circulars","category":"markets",
     "item_regex": r'/resources/exchange-communication-circulars[^"]*'},
]

SOURCE_BOOSTS = {
    "rbi.org.in": 1.0, "pib.gov.in": 0.8, "sebi.gov.in": 0.8, "nseindia.com": 0.6,
}

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
HTTP_TIMEOUT = 25.0
MAX_FEED_ITEMS = 60
MAX_ARTICLES = 200
NUM_PERMS = 64
LSH_THRESHOLD = 0.8

# in-memory cache
EVENTS: Dict[str, "Event"] = {}
CLUSTERS: Dict[str, List[str]] = {}

class FetchError(Exception): pass

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10),
       reraise=True, retry=retry_if_exception_type(FetchError))
async def fetch_text(client: httpx.AsyncClient, url: str) -> str:
    headers = {"User-Agent": USER_AGENT, "Accept":"text/html,application/xhtml+xml"}
    r = await client.get(url, headers=headers, follow_redirects=True, timeout=HTTP_TIMEOUT)
    if r.status_code != 200 or not r.text:
        raise FetchError(f"bad status {r.status_code} for {url}")
    return r.text

TRAF_CFG = use_config()
TRAF_CFG.set("DEFAULT","EXTRACTION_TIMEOUT","0")
TRAF_CFG.set("DEFAULT","EXTRACTION_TECHNIQUE","fast")

def clean_extract(html: str, url: str) -> Optional[str]:
    return trafilatura.extract(html, url=url, config=TRAF_CFG, include_links=False)

def normalize_title(title: str) -> str:
    return re.sub(r"\s+", " ", (title or "").strip())[:300]

def dom
