"""Only fetch configured public feeds. URLs in their contents are never crawled."""
from __future__ import annotations

import concurrent.futures
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import http.client
import io
import gzip
import json
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener
import xml.etree.ElementTree as ET


BEIJING = timezone(timedelta(hours=8))
MAX_BYTES = 5 * 1024 * 1024
TIMEOUT = 12


def _host(url):
    if not isinstance(url, str) or len(url) > 2048 or re.search(r'[\s\x00-\x1f\\<>"\x7f]', url):
        raise ValueError("invalid URL")
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    if (parsed.scheme != "https" or parsed.username is not None
            or parsed.port not in (None, 443)
            or not re.fullmatch(r"(?:[a-z0-9-]{1,63}\.)+[a-z]{2,63}", host)
            or host.endswith((".local", ".localhost", ".internal"))):
        raise ValueError("invalid URL")
    return host


class _SameHost(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if _host(req.full_url) != _host(newurl):
            raise ValueError("cross-domain redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _read(url):
    host = _host(url)
    req = Request(url, headers={"User-Agent": "PersonalAIReader/1.0", "Accept-Encoding": "gzip"})
    # Do not forward credentials to redirects, feeds, or links in articles.
    token = os.getenv("GITHUB_TOKEN")
    if token and host == "api.github.com" and re.fullmatch(
            r"/repos/[\w.-]+/[\w.-]+/releases(?:/latest)?", urlsplit(url).path):
        req.add_unredirected_header("Authorization", f"Bearer {token}")
    start = time.monotonic()
    data = bytearray()
    with build_opener(_SameHost).open(req, timeout=TIMEOUT) as response:
        while True:
            chunk = response.read1(65536)
            if time.monotonic() - start > TIMEOUT:
                raise TimeoutError
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > MAX_BYTES:
                raise ValueError("download too big")
    if data.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("uncompressed feed too big")
    return data.decode("utf-8-sig")


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "svg"):
            self.hidden += 1
        elif tag in ("br", "p", "div", "h2", "h3", "li", "tr", "td"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg"):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def _plain(text):
    parser = _Text()
    parser.feed(text[:32000])
    parser.close()
    value = "".join(parser.parts).replace("\u200b", "")
    # Links come from the feed metadata only. Keep the text of Markdown links.
    value = re.sub(r"\[([^\]]{1,240})\]\(https?://[^)]{1,2048}\)", r"\1", value)
    value = re.sub(r"https?://\S+", "", value)
    return " ".join(value.split())


def _date(value):
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        dt = parsedate_to_datetime(value)
    if not dt.tzinfo:
        dt = dt.replace(tzinfo=BEIJING)
    return dt.astimezone(BEIJING).date()


def _rss(raw):
    if re.search(r"<!\s*(DOCTYPE|ENTITY)\b", raw, re.I):
        raise ValueError("DTD forbidden")
    root = ET.fromstring(raw)
    found = False
    for entry in root.iter():
        if entry.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        found = True
        fields = {}
        url = ""
        for child in entry:
            # Google puts an image caption in media:description before description.
            if child.tag.startswith("{http://search.yahoo.com/mrss/}"):
                continue
            key = child.tag.rsplit("}", 1)[-1]
            if key == "link" and child.get("rel", "alternate") == "alternate":
                url = child.get("href") or child.text or ""
            elif key in ("title", "pubDate", "published", "date", "summary",
                         "description", "encoded", "content"):
                text = " ".join(child.itertext()).strip()
                if text and key not in fields:
                    fields[key] = text
        body = next((fields[k] for k in ("encoded", "content", "description", "summary")
                     if fields.get(k)), "")
        published = fields.get("pubDate") or fields.get("published") or fields.get("date")
        yield fields.get("title"), url.strip(), published, body
    if not found:
        raise ValueError("missing feed items")


def _github(raw, source):
    releases = json.loads(raw)
    if isinstance(releases, dict) and "html_url" in releases:
        releases = [releases]
    if not isinstance(releases, list):
        raise ValueError("unexpected releases")
    path = urlsplit(source["url"]).path
    repo = re.fullmatch(r"/repos/([^/]+/[^/]+)/releases(?:/latest)?", path)
    if not repo:
        raise ValueError("unexpected repository")
    for row in releases:
        if not isinstance(row, dict) or row.get("draft") or row.get("prerelease"):
            continue
        link = row.get("html_url")
        if not isinstance(link, str) or not link.lower().startswith(
                f"https://github.com/{repo[1]}/releases/tag/".lower()):
            continue
        tag = row.get("tag_name") or row.get("name")
        if isinstance(tag, str):
            yield f"{source['name']} {tag}", link, row.get("published_at"), row.get("body")


def _deepseek(raw, source):
    # Each h2 starts a dated section. Several h3 announcements can share one date.
    headings = list(re.finditer(r"<h([23])\b([^>]*)>(.*?)</h\1>", raw, re.I | re.S))
    published = None
    found = False
    for i, heading in enumerate(headings):
        title = _plain(heading[3])
        if heading[1] == "2":
            day = re.search(r"\d{4}-\d\d-\d\d", title)
            published = day[0] if day else None
            continue
        anchor = re.search(r"""\bid=["']([^"']+)["']""", heading[2])
        if not (anchor and published):
            continue
        found = True
        stop = headings[i + 1].start() if i + 1 < len(headings) else len(raw)
        link = source["url"] + "#" + quote(anchor[1], safe="-._~")
        yield title, link, published, raw[heading.end():stop].split("</article>")[0]
    if not found:
        raise ValueError("missing DeepSeek release headings")


def _parse(source, raw, now):
    kind = source["type"]
    allowed = source.get("hosts", [_host(source["url"])])
    if kind == "github":
        rows = _github(raw, source)
        allowed = ["github.com"]
    elif kind in ("rss", "atom"):
        rows = _rss(raw)
    elif kind == "deepseek":
        rows = _deepseek(raw, source)
    else:
        raise ValueError("unsupported feed")

    today = now.astimezone(BEIJING).date()
    items = {}
    valid = 0
    seen = 0
    for title, url, date, text in rows:
        seen += 1
        if not all(isinstance(s, str) and s.strip() for s in (title, url, date, text)):
            continue
        try:
            if source.get("upgradeHttp") and url.startswith("http://"):
                url = "https://" + url[7:]
            if _host(url) not in allowed:
                continue
            day = _date(date)
            if day > today:
                continue
            if (today - day).days > 60:
                valid += 1
                continue
            title = _plain(title)[:240]
            text = _plain(text)[:1000]
        except (TypeError, ValueError, OverflowError, IndexError):
            continue
        if not title or len(text) < 30 or text.casefold() == title.casefold():
            continue
        valid += 1
        keywords = source.get("keywords")
        if keywords and not any(w.casefold() in (title + " " + text).casefold() for w in keywords):
            continue
        items[url] = {"source": source["name"], "url": url, "published": day.isoformat(),
                      "originalTitle": title, "text": text}
    if seen and not valid:
        raise ValueError("no usable entries")
    return sorted(items.values(), key=lambda x: x["published"], reverse=True)


def _one(source, now):
    log = {"name": "未知来源", "url": "", "status": "error", "count": 0, "message": "来源配置无效"}
    try:
        log["name"] = str(source["name"])[:80]
        _host(source["url"])
        log["url"] = source["url"]
        for attempt in range(2):
            try:
                items = _parse(source, _read(source["url"]), now)
                log.update(status="ok", count=len(items),
                           message="抓取成功" if items else "没有符合条件的近期更新")
                return items, log
            except HTTPError as err:
                limited = err.code in (403, 429) and (err.headers or {}).get("x-ratelimit-remaining") == "0"
                if limited:
                    log["message"] = f"HTTP {err.code} · 请求额度已用尽"
                else:
                    log["message"] = f"HTTP {err.code}"
                err.close()
                if limited or (err.code < 500 and err.code not in (408, 429)):
                    break
            except TimeoutError:
                log["message"] = "连接或读取超时"
            except (URLError, OSError, http.client.HTTPException, EOFError):
                log["message"] = "网络连接或数据读取失败"
            if not attempt:
                time.sleep(1)
    except Exception:
        # Never print server content or exception strings to a public status page.
        if log["url"]:
            log["message"] = "格式异常或没有可核实的正文，请检查订阅地址和来源域名"
    return [], log


def fetch_all(sources, now):
    """Fetch independently in parallel, then keep configuration order for ties."""
    by_url = {}
    logs = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for items, log in pool.map(lambda source: _one(source, now), sources):
            logs.append(log)
            for item in items:
                by_url.setdefault(item["url"], item)
    return sorted(by_url.values(), key=lambda item: item["published"], reverse=True), logs
