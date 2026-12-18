from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

MAX_PAGE_BYTES = 3 * 1024 * 1024
MAX_TEXT_CHARS = 24_000
USER_AGENT = "WealthFactoryResearch/1.0 (+https://github.com/amaroufamadou-bot/clipo-renderer)"


class ArticleText(HTMLParser):
    """Small dependency-free HTML text extractor; never executes page content."""

    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in self.SKIP:
            self.skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self.SKIP and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self.skip_depth:
            value = re.sub(r"\\s+", " ", html.unescape(data)).strip()
            if value:
                self.parts.append(value)

    def text(self) -> str:
        return re.sub(r"\\s+", " ", " ".join(self.parts)).strip()[:MAX_TEXT_CHARS]


def validate_source_url(url: str, allowed_domains: set[str]) -> str:
    parsed = urllib.parse.urlsplit(url)
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Source URL has an invalid port.") from exc
    host = (parsed.hostname or "").lower().rstrip(".")
    allowed = {domain.lower().rstrip(".") for domain in allowed_domains}
    if (parsed.scheme != "https" or not host or host not in allowed
            or parsed.username or parsed.password or port not in (None, 443)):
        raise ValueError("Source URL must be HTTPS on port 443 and match an exact allowlisted host.")
    if parsed.fragment:
        url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, parsed.query, ""))
    return url


class SafeRedirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed_domains: set[str]) -> None:
        super().__init__()
        self.allowed_domains = allowed_domains

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_source_url(newurl, self.allowed_domains)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_article(url: str, allowed_domains: set[str], timeout: int = 20) -> dict[str, Any]:
    safe_url = validate_source_url(url, allowed_domains)
    request = urllib.request.Request(safe_url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml;q=0.9",
    })
    opener = urllib.request.build_opener(SafeRedirects(allowed_domains))
    try:
        with opener.open(request, timeout=timeout) as response:
            final_url = validate_source_url(response.geturl(), allowed_domains)
            content_type = response.headers.get_content_type().lower()
            if content_type not in {"text/html", "application/xhtml+xml"}:
                raise ValueError(f"Unsupported source content type: {content_type}. Only HTML is accepted.")
            raw = response.read(MAX_PAGE_BYTES + 1)
    except urllib.error.URLError as exc:
        raise ValueError(f"Unable to retrieve source: {exc}") from exc
    if len(raw) > MAX_PAGE_BYTES:
        raise ValueError("Source page exceeds the 3 MB safety limit.")
    charset = "utf-8"
    try:
        text = raw.decode(charset)
    except UnicodeDecodeError:
        text = raw.decode("utf-8", errors="replace")
    parser = ArticleText()
    parser.feed(text)
    article_text = parser.text()
    if len(article_text) < 500:
        raise ValueError("Source page yielded too little readable text; manual research is required.")
    return {
        "url": final_url,
        "retrieved_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "content_type": content_type,
        "text": article_text,
    }


def build_research_package(url: str, publisher: str, title: str, config: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(config, dict) or not isinstance(config.get("allowed_domains"), list):
        raise ValueError("Research config must define allowed_domains.")
    domains = set(config["allowed_domains"])
    source = fetch_article(url, domains)
    return {
        "status": "UNVERIFIED_SOURCE_SNAPSHOT",
        "publisher": publisher.strip(),
        "title": title.strip(),
        "source": source,
        "notice": "Automated extraction is not fact-checking. Verify the original page and every claim manually.",
    }


def save_research_package(package: dict[str, Any], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
