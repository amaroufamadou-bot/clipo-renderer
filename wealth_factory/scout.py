from __future__ import annotations

import argparse
import datetime as dt
import difflib
import email.utils
import html
import json
import re
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from wealth_factory.ops import connect, normalize

MAX_FEED_BYTES = 2 * 1024 * 1024
KEYWORDS = {
    "personal-finance": {"budget", "saving", "savings", "debt", "credit score", "emergency fund", "mortgage", "rent", "insurance"},
    "business-building": {"small business", "small businesses", "startup", "start-up", "business owner", "customer", "marketing", "cash flow"},
    "income-skills": {"skill", "skills", "employment", "career", "job", "jobs", "freelance", "training", "workforce"},
    "entrepreneurship": {"entrepreneur", "entrepreneurship", "founder", "launch", "self-employed", "new business"},
    "financial-literacy": {"financial literacy", "interest rate", "inflation", "consumer finance", "financial education", "banking"},
    "case-studies": {"survey", "report", "research", "study", "data", "annual report"},
}


class _TextOnly(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def text(self, value: str) -> str:
        self.feed(value or "")
        return re.sub(r"\s+", " ", html.unescape(" ".join(self.parts))).strip()


def clean_text(value: str) -> str:
    parser = _TextOnly()
    return parser.text(value)[:1200]


def parse_feed(payload: bytes, feed_url: str, publisher: str, allowed_domains: set[str]) -> list[dict[str, str]]:
    if b"<!DOCTYPE" in payload.upper() or b"<!ENTITY" in payload.upper():
        raise ValueError("DTD and entity declarations are not permitted in RSS/Atom feeds.")
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise ValueError(f"Feed is not valid RSS/Atom XML: {exc}") from exc
    entries = [node for node in root.iter() if node.tag.rsplit("}", 1)[-1] == "item"]
    if not entries:
        entries = [node for node in root.iter() if node.tag.rsplit("}", 1)[-1] == "entry"]
    results: list[dict[str, str]] = []
    for node in entries[:100]:
        def child(*names: str) -> str:
            for element in node:
                local = element.tag.rsplit("}", 1)[-1]
                if local in names:
                    if local == "link":
                        if element.attrib.get("rel", "alternate") not in {"alternate", ""}:
                            continue
                        return element.attrib.get("href", element.text or "").strip()
                    return "".join(element.itertext()).strip()
            return ""
        title = clean_text(child("title"))
        summary = clean_text(child("description", "summary", "content", "encoded"))
        link = child("link", "guid", "id")
        published = child("pubDate", "published", "updated", "date")
        if not title or not link:
            continue
        parsed_link = urllib.parse.urlparse(link)
        try:
            story_port = parsed_link.port
        except ValueError:
            continue
        story_host = (parsed_link.hostname or "").lower().rstrip(".")
        exact_allowlist = {domain.lower().strip().rstrip(".") for domain in allowed_domains}
        if (parsed_link.scheme.lower() != "https" or not story_host
                or parsed_link.username is not None or parsed_link.password is not None
                or story_port not in (None, 443) or story_host not in exact_allowlist
                or not parsed_link.path.startswith("/")):
            continue
        results.append({
            "title": title, "summary": summary, "url": link,
            "published": published, "feed_url": feed_url, "publisher": publisher,
        })
    return results


def _validate_feed_url(url: str, allowed_domains: set[str]) -> None:
    parsed = urllib.parse.urlparse(url)
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Feed URL contains an invalid port.") from exc
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or port not in (None, 443) or parsed.hostname.lower() not in allowed_domains):
        raise ValueError("Feed URL must use HTTPS on port 443, without credentials, and match an explicitly allowed domain.")


class _AllowlistedRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed_domains: set[str]):
        super().__init__()
        self.allowed_domains = allowed_domains

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_feed_url(newurl, self.allowed_domains)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _fetch_feed(url: str, allowed_domains: set[str], timeout: int = 20) -> bytes:
    _validate_feed_url(url, allowed_domains)
    request = urllib.request.Request(url, headers={"User-Agent": "WealthFactoryResearchScout/1.0"})
    opener = urllib.request.build_opener(_AllowlistedRedirectHandler(allowed_domains))
    try:
        with opener.open(request, timeout=timeout) as response:
            _validate_feed_url(response.geturl(), allowed_domains)
            payload = response.read(MAX_FEED_BYTES + 1)
    except urllib.error.URLError as exc:
        raise ValueError(f"Unable to fetch feed: {exc}") from exc
    if len(payload) > MAX_FEED_BYTES:
        raise ValueError("Feed exceeds the 2 MB safety limit.")
    return payload

def classify_item(item: dict[str, str], now: dt.datetime | None = None) -> dict[str, Any]:
    text = normalize(item.get("title", "") + " " + item.get("summary", ""))
    hits: list[tuple[str, int]] = []
    for pillar, terms in KEYWORDS.items():
        count = sum(1 for term in terms if re.search(r"\b" + re.escape(normalize(term)) + r"\b", text))
        if count:
            hits.append((pillar, count))
    hits.sort(key=lambda pair: pair[1], reverse=True)
    pillar = hits[0][0] if hits else None
    relevance = min(50, hits[0][1] * 15) if hits else 0
    freshness = 0
    published_at = ""
    raw_date = item.get("published", "")
    if raw_date:
        try:
            try:
                parsed_date = email.utils.parsedate_to_datetime(raw_date)
            except (TypeError, ValueError):
                parsed_date = dt.datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
            if parsed_date.tzinfo is None:
                parsed_date = parsed_date.replace(tzinfo=dt.timezone.utc)
            published_at = parsed_date.astimezone(dt.timezone.utc).isoformat()
            current = now or dt.datetime.now(dt.timezone.utc)
            if current.tzinfo is None or current.utcoffset() is None:
                current = current.replace(tzinfo=dt.timezone.utc)
            age_days = (current.astimezone(dt.timezone.utc) - parsed_date.astimezone(dt.timezone.utc)).total_seconds() / 86400
            freshness = 0 if age_days < -1 else 30 if age_days <= 7 else 20 if age_days <= 30 else 10 if age_days <= 90 else 0
        except (TypeError, ValueError, OverflowError):
            published_at = ""
    evidence = 20 if item.get("url", "").startswith("https://") else 0
    score = min(100, relevance + freshness + evidence)
    return {
        **item, "pillar": pillar or "needs-manual-classification",
        "score": score, "published_at": published_at,
        "status": "candidate" if pillar and score >= 35 else "manual-review",
    }


def scout(config: dict[str, Any], db_path: Path, now: dt.datetime | None = None) -> dict[str, Any]:
    if not isinstance(config, dict):
        raise ValueError("Scout config must be a JSON object.")
    allowed = config.get("allowed_domains", [])
    feeds = config.get("feeds", [])
    if not isinstance(allowed, list) or not allowed or not all(isinstance(x, str) and x.strip() for x in allowed):
        raise ValueError("Configure a non-empty allowed_domains array.")
    allowed_domains = {x.lower().strip() for x in allowed}
    if not isinstance(feeds, list):
        raise ValueError("feeds must be an array.")
    with connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS topic_candidates (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                pillar TEXT NOT NULL,
                source_url TEXT NOT NULL UNIQUE,
                publisher TEXT NOT NULL,
                published_at TEXT,
                score INTEGER NOT NULL,
                status TEXT NOT NULL,
                fingerprint TEXT NOT NULL,
                discovered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        seen = 0
        inserted = 0
        rejected: list[dict[str, str]] = []
        for feed in feeds:
            if not isinstance(feed, dict):
                rejected.append({"feed": "", "error": "Feed entry must be an object."})
                continue
            url = str(feed.get("url", "")).strip()
            publisher = str(feed.get("publisher", "")).strip()
            if not url or not publisher:
                rejected.append({"feed": url, "error": "Each feed requires url and publisher."})
                continue
            try:
                entries = parse_feed(_fetch_feed(url, allowed_domains), url, publisher, allowed_domains)
            except (ValueError, OSError) as exc:
                rejected.append({"feed": url, "error": str(exc)})
                continue
            for raw in entries:
                seen += 1
                item = classify_item(raw, now)
                fingerprint = normalize(item["title"])
                existing_titles = [row[0] for row in conn.execute(
                    "SELECT title FROM topics UNION SELECT title FROM topic_candidates"
                )]
                if any(
                    difflib.SequenceMatcher(None, fingerprint, normalize(existing_title)).ratio() >= 0.90
                    for existing_title in existing_titles
                ):
                    continue
                try:
                    conn.execute("""
                        INSERT INTO topic_candidates(title,summary,pillar,source_url,publisher,published_at,score,status,fingerprint)
                        VALUES(?,?,?,?,?,?,?,?,?)
                    """, (item["title"], item["summary"], item["pillar"], item["url"],
                          publisher, item["published_at"], item["score"], item["status"], fingerprint))
                    inserted += 1
                except sqlite3.IntegrityError:
                    pass
        conn.commit()
        candidates = [dict(row) for row in conn.execute(
            "SELECT id,title,summary,pillar,source_url,publisher,published_at,score,status FROM topic_candidates ORDER BY score DESC, discovered_at DESC LIMIT 50"
        )]
    return {"feeds": len(feeds), "items_seen": seen, "new_candidates": inserted,
            "rejected_feeds": rejected, "candidates": candidates}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Discover editorial topic candidates from configured RSS/Atom feeds.")
    parser.add_argument("--config", type=Path, default=Path("config/editorial-feeds.json"))
    parser.add_argument("--db", type=Path, default=Path("data/wealth_factory.sqlite3"))
    args = parser.parse_args(argv)
    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
        result = scout(config, args.db)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if not result["rejected_feeds"] else 1
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
