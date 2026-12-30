import hashlib
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin

import requests
from lxml import html as lxml_html

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
REQUEST_TIMEOUT = 15

INTERN_PATTERNS = re.compile(
    r"\b(intern|internship|trainee|apprentice|co-op|coop|summer analyst|winter intern|stipend)\b",
    re.IGNORECASE,
)
REMOTE_PATTERNS = re.compile(
    r"\b(remote|work from home|wfh|telecommute|anywhere|distributed)\b",
    re.IGNORECASE,
)
HYBRID_PATTERNS = re.compile(
    r"\b(hybrid|flexible work|days in office)\b",
    re.IGNORECASE,
)
ONSITE_PATTERNS = re.compile(
    r"\b(on-site|onsite|in-office|in office|relocation)\b",
    re.IGNORECASE,
)
FRESHER_PATTERNS = re.compile(
    r"\b(fresher|freshers|entry[\s-]?level|junior|jr\.?|graduate|new grad|0[\s-]*1\s*y|0[\s-]*2\s*y|2025|2026|2027|campus|trainee|intern|internship|apprentice)\b",
    re.IGNORECASE,
)
SENIOR_PATTERNS = re.compile(
    r"\b(senior|sr\.?|staff|principal|lead|director|vp|head of|manager|architect|5\+\s*y|6\+\s*y|7\+\s*y|8\+\s*y|10\+\s*y)\b",
    re.IGNORECASE,
)
JOB_LINK_HINTS = re.compile(
    r"(job|career|position|opening|role|intern|engineer|developer|analyst|designer|manager|apply|req)",
    re.IGNORECASE,
)


def make_fingerprint(platform: str, title: str, url: str) -> str:
    raw = f"{platform.lower()}|{title.strip().lower()}|{url.strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def classify_notice(title: str, summary: str = "", location: str = "") -> tuple[str, str]:
    """Deterministic zero-token classifier for job_type and work_mode."""
    blob = f"{title} {summary} {location}"
    job_type = "Internship" if INTERN_PATTERNS.search(blob) else "Job"

    if HYBRID_PATTERNS.search(blob):
        work_mode = "Hybrid"
    elif REMOTE_PATTERNS.search(blob):
        work_mode = "Remote"
    elif ONSITE_PATTERNS.search(blob):
        work_mode = "On-site"
    else:
        work_mode = "Any"
    return job_type, work_mode


def classify_experience(title: str, summary: str = "") -> str:
    """Zero-token classifier for Fresher/Entry vs Experienced."""
    blob = f"{title} {summary}"
    if FRESHER_PATTERNS.search(blob):
        return "Fresher"
    if SENIOR_PATTERNS.search(blob):
        return "Experienced"
    return "Any"


def strip_html(text: str, max_len: int = 240) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_len:
        return cleaned[: max_len - 3] + "..."
    return cleaned


def parse_date_iso(raw_date: str | None) -> str:
    if not raw_date:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        dt = parsedate_to_datetime(raw_date)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        try:
            dt = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except Exception:
            return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _epoch_to_iso(ts: int | float | None, millis: bool = False) -> str:
    if ts is None:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        sec = float(ts) / 1000.0 if millis else float(ts)
        dt = datetime.fromtimestamp(sec, tz=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_recent(published_iso: str, max_age_days: int) -> bool:
    if max_age_days <= 0:
        return True
    try:
        dt = datetime.fromisoformat(published_iso.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
        return dt >= cutoff
    except Exception:
        return True


def _matches_keywords(text: str, keywords: str) -> bool:
    if not keywords.strip():
        return True
    terms = [t.strip().lower() for t in keywords.split(",") if t.strip()]
    lowered = text.lower()
    return any(term in lowered for term in terms)


def fetch_remotive(source: dict) -> list[dict]:
    resp = requests.get(source["url"], headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    results = []
    for job in data.get("jobs", [])[:25]:
        title = job.get("title", "").strip()
        company = job.get("company_name", "Unknown").strip()
        location = job.get("candidate_required_location") or "Remote"
        summary = strip_html(job.get("description", ""))
        url = job.get("url", "")
        if not title or not url:
            continue
        if not _matches_keywords(f"{title} {company} {summary}", source.get("keywords", "")):
            continue
        job_type, work_mode = classify_notice(title, summary, location)
        if work_mode == "Any":
            work_mode = "Remote"
        results.append(
            {
                "fingerprint": make_fingerprint(source["platform"], title, url),
                "title": title,
                "company": company,
                "platform": source["platform"],
                "source_name": source["name"],
                "job_type": job_type,
                "work_mode": work_mode,
                "location": location,
                "url": url,
                "summary": summary,
                "published_at": parse_date_iso(job.get("publication_date")),
            }
        )
    return results


def fetch_arbeitnow(source: dict) -> list[dict]:
    resp = requests.get(source["url"], headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    results = []
    for job in data.get("data", [])[:25]:
        title = job.get("title", "").strip()
        company = job.get("company_name", "Unknown").strip()
        location = job.get("location") or "Not specified"
        remote_flag = job.get("remote", False)
        summary = strip_html(job.get("description", ""))
        url = job.get("url", "")
        if not title or not url:
            continue
        if not _matches_keywords(f"{title} {company} {summary}", source.get("keywords", "")):
            continue
        job_type, work_mode = classify_notice(title, summary, location)
        if remote_flag and work_mode == "Any":
            work_mode = "Remote"
        results.append(
            {
                "fingerprint": make_fingerprint(source["platform"], title, url),
                "title": title,
                "company": company,
                "platform": source["platform"],
                "source_name": source["name"],
                "job_type": job_type,
                "work_mode": work_mode,
                "location": location,
                "url": url,
                "summary": summary,
                "published_at": _epoch_to_iso(job.get("created_at"), millis=False),
            }
        )
    return results


def fetch_rss(source: dict) -> list[dict]:
    resp = requests.get(source["url"], headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    results = []

    # Support RSS 2.0 (<item>) and Atom (<entry>)
    items = root.findall(".//item")
    is_atom = False
    if not items:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        items = root.findall(".//atom:entry", ns) or root.findall(".//entry")
        is_atom = True

    for entry in items[:25]:
        if is_atom:
            title_el = entry.find("{http://www.w3.org/2005/Atom}title") or entry.find("title")
            link_el = entry.find("{http://www.w3.org/2005/Atom}link") or entry.find("link")
            desc_el = (
                entry.find("{http://www.w3.org/2005/Atom}summary")
                or entry.find("{http://www.w3.org/2005/Atom}content")
                or entry.find("summary")
            )
            pub_el = entry.find("{http://www.w3.org/2005/Atom}updated") or entry.find("updated")
            title = (title_el.text or "").strip() if title_el is not None else ""
            url = link_el.attrib.get("href", "").strip() if link_el is not None else ""
            summary = strip_html(desc_el.text if desc_el is not None else "")
            pub_raw = pub_el.text if pub_el is not None else None
        else:
            title = (entry.findtext("title") or "").strip()
            url = (entry.findtext("link") or "").strip()
            summary = strip_html(entry.findtext("description") or "")
            pub_raw = entry.findtext("pubDate")

        if not title or not url:
            continue

        # Extract company/source from Google News style titles ("Title - Source")
        company = source["platform"]
        if " - " in title:
            parts = title.rsplit(" - ", 1)
            if len(parts[1]) <= 45:
                company = parts[1].strip()

        if not _matches_keywords(f"{title} {company} {summary}", source.get("keywords", "")):
            continue

        job_type, work_mode = classify_notice(title, summary)
        results.append(
            {
                "fingerprint": make_fingerprint(source["platform"], title, url),
                "title": title,
                "company": company,
                "platform": source["platform"],
                "source_name": source["name"],
                "job_type": job_type,
                "work_mode": work_mode,
                "location": "See notice",
                "url": url,
                "summary": summary,
                "published_at": parse_date_iso(pub_raw),
            }
        )
    return results


def fetch_greenhouse(source: dict) -> list[dict]:
    resp = requests.get(source["url"], headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    board_name = source["name"].replace("(Greenhouse)", "").replace("Careers", "").strip() or "Company"
    raw_jobs = sorted(
        data.get("jobs", []),
        key=lambda j: j.get("first_published") or j.get("updated_at") or "",
        reverse=True,
    )
    results = []
    for job in raw_jobs[:50]:
        title = job.get("title", "").strip()
        url = job.get("absolute_url", "").strip()
        loc = (job.get("location") or {}).get("name", "Not specified")
        if not title or not url:
            continue
        if not _matches_keywords(f"{title} {loc} {board_name}", source.get("keywords", "")):
            continue
        job_type, work_mode = classify_notice(title, "", loc)
        pub_raw = job.get("first_published") or job.get("updated_at")
        results.append(
            {
                "fingerprint": make_fingerprint(source["platform"], title, url),
                "title": title,
                "company": board_name,
                "platform": source["platform"],
                "source_name": source["name"],
                "job_type": job_type,
                "work_mode": work_mode,
                "location": loc,
                "url": url,
                "summary": f"{board_name} open position in {loc}",
                "published_at": parse_date_iso(pub_raw),
            }
        )
    return results


def fetch_lever(source: dict) -> list[dict]:
    resp = requests.get(source["url"], headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    jobs = resp.json()
    board_name = source["name"].replace("(Lever)", "").replace("Careers", "").strip() or "Company"
    raw_jobs = sorted(
        jobs,
        key=lambda j: j.get("createdAt") or 0,
        reverse=True,
    )
    results = []
    for job in raw_jobs[:35]:
        title = job.get("text", "").strip()
        url = job.get("hostedUrl", "").strip()
        cats = job.get("categories") or {}
        loc = cats.get("location", "Not specified")
        commitment = cats.get("commitment", "")
        if not title or not url:
            continue
        if not _matches_keywords(f"{title} {loc} {commitment}", source.get("keywords", "")):
            continue
        job_type, work_mode = classify_notice(title, commitment, loc)
        results.append(
            {
                "fingerprint": make_fingerprint(source["platform"], title, url),
                "title": title,
                "company": board_name,
                "platform": source["platform"],
                "source_name": source["name"],
                "job_type": job_type,
                "work_mode": work_mode,
                "location": loc,
                "url": url,
                "summary": f"{board_name} • {commitment or 'Open Role'} • {loc}",
                "published_at": _epoch_to_iso(job.get("createdAt"), millis=True),
            }
        )
    return results


def fetch_career_page(source: dict) -> list[dict]:
    """Generic HTML scraper for any company career page."""
    resp = requests.get(source["url"], headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    doc = lxml_html.fromstring(resp.content)
    seen_urls: set[str] = set()
    results = []
    company = source["name"].replace("Careers", "").strip() or "Company"

    for anchor in doc.xpath("//a[@href]"):
        href = (anchor.get("href") or "").strip()
        text = " ".join((anchor.text_content() or "").split())
        if not href or len(text) < 4 or len(text) > 140:
            continue
        if href.startswith("#") or href.startswith("mailto:") or href.startswith("javascript:"):
            continue
        full_url = urljoin(source["url"], href)
        if full_url in seen_urls:
            continue
        if not (JOB_LINK_HINTS.search(text) or JOB_LINK_HINTS.search(href)):
            continue
        if not _matches_keywords(f"{text} {company}", source.get("keywords", "")):
            continue

        seen_urls.add(full_url)
        job_type, work_mode = classify_notice(text)
        results.append(
            {
                "fingerprint": make_fingerprint(source["platform"], text, full_url),
                "title": text,
                "company": company,
                "platform": source["platform"],
                "source_name": source["name"],
                "job_type": job_type,
                "work_mode": work_mode,
                "location": "Career Page",
                "url": full_url,
                "summary": f"Detected on {source['name']}",
                "published_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        )
        if len(results) >= 25:
            break
    return results


def _normalize_telegram_url(raw_url: str) -> tuple[str, str]:
    """Return (web_preview_url, channel_handle) for a Telegram channel/group link."""
    cleaned = raw_url.strip().rstrip("/")
    if cleaned.startswith("@"):
        handle = cleaned[1:]
        return f"https://t.me/s/{handle}", handle
    m = re.search(r"t\.me/(?:s/)?([A-Za-z0-9_]{3,})$", cleaned)
    if m:
        handle = m.group(1)
        return f"https://t.me/s/{handle}", handle
    return cleaned, "Telegram"


def fetch_telegram_public(source: dict) -> list[dict]:
    """Scrape public Telegram channel/group preview (https://t.me/s/<handle>)."""
    preview_url, handle = _normalize_telegram_url(source["url"])
    resp = requests.get(preview_url, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    doc = lxml_html.fromstring(resp.content)
    results = []

    messages = doc.xpath("//div[contains(@class, 'tgme_widget_message') and @data-post]")
    for msg in reversed(messages[-30:]):
        data_post = (msg.get("data-post") or "").strip()
        post_url = f"https://t.me/{data_post}" if data_post else preview_url

        text_nodes = msg.xpath(".//div[contains(@class, 'tgme_widget_message_text')]")
        raw_text = " ".join((text_nodes[0].text_content() or "").split()) if text_nodes else ""
        if not raw_text or len(raw_text) < 10:
            continue

        # Prefer a real external apply/job link inside the message if present
        # Skip Telegram auto-linked degree abbreviations like http://B.Tech/ or http://M.Tech/
        ext_links = [
            (a.get("href") or "").strip()
            for a in msg.xpath(".//div[contains(@class, 'tgme_widget_message_text')]//a[@href]")
            if (a.get("href") or "").startswith("http")
            and "t.me/" not in (a.get("href") or "")
            and not re.match(r"^https?://[bm]\.tech/?$", (a.get("href") or ""), re.IGNORECASE)
        ]
        target_url = ext_links[0] if ext_links else post_url

        time_nodes = msg.xpath(".//time[@datetime]")
        pub_raw = time_nodes[0].get("datetime") if time_nodes else None

        first_line = raw_text.split(" - ")[0][:110].strip()
        title = first_line if len(first_line) >= 8 else raw_text[:110].strip()
        summary = strip_html(raw_text, max_len=240)

        if not _matches_keywords(f"{title} {summary}", source.get("keywords", "")):
            continue

        job_type, work_mode = classify_notice(title, summary)
        results.append(
            {
                "fingerprint": make_fingerprint("Telegram", title, target_url),
                "title": title,
                "company": f"@{handle}",
                "platform": source.get("platform") or "Telegram",
                "source_name": source["name"],
                "job_type": job_type,
                "work_mode": work_mode,
                "experience_level": classify_experience(title, summary),
                "location": "Telegram Update",
                "url": target_url,
                "summary": summary,
                "published_at": parse_date_iso(pub_raw),
            }
        )
    return results


FETCHER_MAP = {
    "remotive_api": fetch_remotive,
    "arbeitnow_api": fetch_arbeitnow,
    "rss": fetch_rss,
    "google_news_rss": fetch_rss,
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "career_page": fetch_career_page,
    "telegram_public": fetch_telegram_public,
}


def run_source_fetch(source: dict, max_age_days: int = 2) -> list[dict]:
    fn = FETCHER_MAP.get(source["source_type"])
    if not fn:
        raise ValueError(f"Unsupported source_type: {source['source_type']}")
    effective_source = dict(source)
    if effective_source.get("source_type") == "google_news_rss" and max_age_days > 0:
        when_str = f"when:{max_age_days}d"
        effective_source["url"] = re.sub(r"when:\d+d", when_str, effective_source["url"])
    items = fn(effective_source)
    for item in items:
        if "experience_level" not in item:
            item["experience_level"] = classify_experience(item.get("title", ""), item.get("summary", ""))
    recent = [item for item in items if is_recent(item.get("published_at", ""), max_age_days)]
    recent.sort(key=lambda x: x.get("published_at", ""), reverse=True)
    return recent
