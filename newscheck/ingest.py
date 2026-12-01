"""Extract reviewable text from digital PDFs and publicly accessible article pages."""

import ipaddress
import json
import re
import socket
import time
from io import BytesIO
from urllib.parse import urljoin, urlsplit

import certifi
import urllib3
from bs4 import BeautifulSoup
from pypdf import PdfReader

MAX_BYTES = 10 * 1024 * 1024
MAX_CHARS = 200_000
MAX_PAGES = 50
REDIRECTS = {301, 302, 303, 307, 308}


def _readable(text):
    text = re.sub(r"[ \t]+", " ", text).strip()
    if len(text.split()) < 15:
        raise ValueError("Too little article text was available. Paste the article body instead.")
    if len(text) > MAX_CHARS:
        raise ValueError("This article is too long. Paste a single article of up to 200,000 characters.")
    return text


def extract_pdf(content):
    if len(content) > MAX_BYTES:
        raise ValueError("Choose a PDF smaller than 10 MB.")
    if b"%PDF-" not in content[:1024]:
        raise ValueError("That file does not appear to be a PDF.")
    try:
        reader = PdfReader(BytesIO(content), strict=False)
        if reader.is_encrypted and not reader.decrypt(""):
            raise ValueError("This PDF is password protected. Paste the article text instead.")
        if len(reader.pages) > MAX_PAGES:
            raise ValueError("Choose a PDF with 50 pages or fewer, or paste the article text.")
        pages = []
        total = 0
        for page in reader.pages:
            text = (page.extract_text() or "").strip()
            total += len(text)
            if total > MAX_CHARS:
                raise ValueError("The PDF contains too much text. Paste a single article.")
            if text:
                pages.append(text)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("This PDF could not be read. Try a PDF with selectable text.") from exc
    if not pages or len(" ".join(pages).split()) < 15:
        raise ValueError("The PDF has too little selectable text. For scans, paste the article text.")
    return _readable("\n\n".join(pages))


def _schema_bodies(value):
    if isinstance(value, list):
        for child in value:
            yield from _schema_bodies(child)
    elif isinstance(value, dict):
        body = value.get("articleBody")
        if isinstance(body, str) and len(body.split()) >= 30:
            yield BeautifulSoup(body, "html.parser").get_text(" ", strip=True)
        if "@graph" in value:
            yield from _schema_bodies(value["@graph"])


def article_from_html(content):
    soup = BeautifulSoup(content, "html.parser")
    structured = []
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            structured.extend(_schema_bodies(json.loads(script.get_text())))
        except (ValueError, RecursionError):
            continue
    if structured:
        return _readable(max(structured, key=len))
    for tag in soup.select("script, style, nav, footer, aside, form, header nav, noscript, [hidden], [role='navigation']"):
        tag.decompose()
    candidates = soup.select("[itemprop='articleBody'], article") or soup.select("main, [role='main']") or [soup]
    best = ""
    for block in candidates:
        paragraphs = []
        for paragraph in block.find_all("p"):
            line = paragraph.get_text(" ", strip=True)
            if len(line.split()) >= 6 and line not in paragraphs:
                linked = sum(len(a.get_text(" ", strip=True)) for a in paragraph.find_all("a"))
                if linked < len(line) * 0.7:
                    paragraphs.append(line)
        if paragraphs:
            title = block.find("h1") or soup.find("h1")
            if title:
                paragraphs.insert(0, title.get_text(" ", strip=True))
            article = "\n\n".join(paragraphs)
            if len(article) > len(best):
                best = article
    if not best:
        raise ValueError("No readable article was found. Subscriber-only or JavaScript-rendered pages may require pasted text.")
    return _readable(best)


def _public_target(url):
    try:
        parts = urlsplit(url)
        if parts.scheme not in {"https", "http"} or not parts.hostname:
            raise ValueError("Enter a complete public article URL beginning with https:// or http://.")
        if parts.username is not None or parts.password is not None:
            raise ValueError("Use a public article URL without sign-in details.")
        host = parts.hostname.encode("idna").decode("ascii")
        port = parts.port or (443 if parts.scheme == "https" else 80)
        records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (UnicodeError, OSError) as exc:
        raise ValueError("The article host could not be reached. Check the address or paste the text.") from exc
    addresses = list(dict.fromkeys(record[4][0] for record in records))
    parsed_addresses = [ipaddress.ip_address(address) for address in addresses]
    if not addresses or any(not ip.is_global or ip.is_multicast for ip in parsed_addresses):
        raise ValueError("Please use a publicly accessible news website.")
    addresses.sort(key=lambda ip: ":" in ip)
    return parts, host, port, addresses


def extract_url(url):
    current = url.strip()
    deadline = time.monotonic() + 25
    for _ in range(5):
        parts, host, port, addresses = _public_target(current)
        # Connect to the DNS address we validated. Preserve the original host for TLS and HTTP.
        host_header = f"[{host}]" if ":" in host else host
        if parts.port is not None:
            host_header += f":{port}"
        target = parts.path or "/"
        if parts.query:
            target += "?" + parts.query
        redirect = None
        for address in addresses[:3]:
            remaining = deadline - time.monotonic()
            if remaining < 1:
                raise ValueError("The website took too long to respond. Paste the article text instead.")
            options = dict(port=port, retries=False, timeout=urllib3.Timeout(connect=min(4, remaining), read=min(8, remaining)))
            if parts.scheme == "https":
                pool = urllib3.HTTPSConnectionPool(address, server_hostname=host, assert_hostname=host,
                                                   cert_reqs="CERT_REQUIRED", ca_certs=certifi.where(), **options)
            else:
                pool = urllib3.HTTPConnectionPool(address, **options)
            try:
                with pool.urlopen("GET", target, headers={"Host": host_header, "User-Agent": "NewsCheck/1.0 (local article reader)",
                                  "Accept": "text/html,application/xhtml+xml,text/plain,application/pdf", "Accept-Encoding": "identity"},
                                  redirect=False, preload_content=False) as response:
                    if response.status in REDIRECTS:
                        location = response.headers.get("Location")
                        if not location:
                            raise ValueError("The website returned an incomplete redirect.")
                        redirect = urljoin(current, location)
                        break
                    if response.status != 200:
                        raise ValueError(f"The website returned HTTP {response.status}. Paste the article text to continue.")
                    media = response.headers.get("Content-Type", "").partition(";")[0].lower().strip()
                    if media not in {"text/html", "application/xhtml+xml", "text/plain", "application/pdf"}:
                        raise ValueError("The link must open a readable article or a text-based PDF.")
                    body = bytearray()
                    for chunk in response.stream(64 * 1024, decode_content=True):
                        body.extend(chunk)
                        if len(body) > MAX_BYTES:
                            raise ValueError("This page is larger than 10 MB. Paste the article body.")
                        if time.monotonic() > deadline:
                            raise ValueError("The website took too long to respond. Paste the article text instead.")
                    if media == "application/pdf":
                        return extract_pdf(bytes(body))
                    if media == "text/plain":
                        return _readable(body.decode("utf-8-sig", errors="replace"))
                    return article_from_html(bytes(body))
            except (urllib3.exceptions.HTTPError, OSError) as exc:
                if address == addresses[:3][-1]:
                    raise ValueError("The website could not be reached securely. Try another link or paste the article.") from exc
            finally:
                pool.close()
        if redirect:
            current = redirect
    raise ValueError("The link redirects too many times. Paste the final article URL or the article text.")
