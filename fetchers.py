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


DEGREE_ALIASES = {
    "btech": [r"\bb\.?\s*tech\b", r"\bb\.?\s*e\.?\b", r"\bengineering graduate\b"],
    "mtech": [r"\bm\.?\s*tech\b", r"\bm\.?\s*e\.?\b"],
    "bca": [r"\bbca\b"],
    "mca": [r"\bmca\b"],
    "bba": [r"\bbba\b"],
    "mba": [r"\bmba\b", r"\bpgdm\b"],
    "bsc": [r"\bb\.?\s*sc\b"],
    "msc": [r"\bm\.?\s*sc\b"],
    "bcom": [r"\bb\.?\s*com\b"],
    "mcom": [r"\bm\.?\s*com\b"],
}

DEGREE_LABELS = {
    "btech": "B.Tech/B.E",
    "mtech": "M.Tech/M.E",
    "bca": "BCA",
    "mca": "MCA",
    "bba": "BBA",
    "mba": "MBA/PGDM",
    "bsc": "B.Sc",
    "msc": "M.Sc",
    "bcom": "B.Com",
    "mcom": "M.Com",
}

SKILL_KEYWORDS = [
    "python", "java", "javascript", "typescript", "react", "angular", "vue", "node", "sql",
    "mysql", "postgresql", "mongodb", "html", "css", "git", "docker", "kubernetes", "aws",
    "azure", "gcp", "linux", "rest api", "graphql", "dsa", "oops", "spring", "django",
    "flask", "fastapi", "machine learning", "deep learning", "nlp", "llm", "genai",
    "pandas", "numpy", "power bi", "tableau", "excel", "tally", "gst", "accounting",
    "audit", "financial", "crm", "seo", "marketing", "product", "agile", "scrum", "figma",
    "ui/ux", "testing", "selenium", "playwright", "c++", "c#", ".net", "flutter",
    "android", "ios", "spark", "airflow", "snowflake", "cybersecurity", "networking",
    "devops", "sre", "terraform", "golang", "go", "rust", "php", "ruby",
]


def _normalize_degree(raw: str) -> str:
    low = (raw or "").strip().lower()
    if not low:
        return ""
    for key, patterns in DEGREE_ALIASES.items():
        if key in low or any(re.search(p, low, re.IGNORECASE) for p in patterns):
            return key
    return low


def evaluate_notice_for_profile(notice: dict, profile: dict) -> dict:
    """
    Evaluate eligibility (Eligible / Not Eligible / Needs Verification) and
    skill/preference match percentage for a notice against user_profile.
    Never assumes missing eligibility criteria.
    """
    title = notice.get("title", "")
    summary = notice.get("summary", "")
    location = notice.get("location", "")
    blob = f"{title} {summary} {location}"
    blob_low = blob.lower()

    reasons: list[str] = []
    has_fail = False
    has_verify = False
    has_explicit_pass = False

    # 1. Degree check
    user_deg_key = _normalize_degree(profile.get("degree", ""))
    any_grad = bool(re.search(r"\b(any\s+graduate|any\s+degree|all\s+graduates)\b", blob_low))
    req_degrees = [
        key for key, pats in DEGREE_ALIASES.items()
        if any(re.search(p, blob_low, re.IGNORECASE) for p in pats)
    ]
    if any_grad:
        if user_deg_key:
            has_explicit_pass = True
            reasons.append("Degree: Any graduate eligible")
        else:
            has_verify = True
            reasons.append("Degree: Any graduate eligible (add your degree to confirm)")
    elif req_degrees:
        req_str = ", ".join(DEGREE_LABELS.get(k, k.upper()) for k in req_degrees)
        if not user_deg_key:
            has_verify = True
            reasons.append(f"Degree: Listing mentions {req_str} (add your degree to verify)")
        elif user_deg_key in req_degrees:
            has_explicit_pass = True
            reasons.append(f"Degree: Matches ({DEGREE_LABELS.get(user_deg_key, user_deg_key)})")
        else:
            has_fail = True
            reasons.append(
                f"Degree mismatch: Requires {req_str}, yours is {profile.get('degree') or user_deg_key}"
            )
    else:
        has_verify = True
        reasons.append("Degree: Not specified in listing")

    # 2. Graduation year / Batch check
    batch_years: set[str] = set()
    for m in re.finditer(r"\b(202[2-9])\s*(?:batch|passout|pass-out|graduates?|grad)\b", blob_low):
        batch_years.add(m.group(1))
    for m in re.finditer(r"\b(?:batch|passout|pass-out|class of|graduates?)\s*(?:of|:|-)?\s*(202[2-9])\b", blob_low):
        batch_years.add(m.group(1))

    user_year = (profile.get("graduation_year") or "").strip()
    if batch_years:
        sorted_yrs = ", ".join(sorted(batch_years))
        if not user_year:
            has_verify = True
            reasons.append(f"Batch: Requires {sorted_yrs} (add graduation year to verify)")
        elif user_year in batch_years:
            has_explicit_pass = True
            reasons.append(f"Batch: {user_year} matches")
        else:
            has_fail = True
            reasons.append(f"Batch mismatch: Requires {sorted_yrs}, yours is {user_year}")
    else:
        reasons.append("Batch: Not specified in listing")

    # 3. Marks / CGPA / Percentage check
    cgpa_match = re.search(
        r"(?:cgpa\s*(?:of|:|>=|>|min(?:imum)?)?\s*(\d(?:\.\d+)?)|(\d(?:\.\d+)?)\s*\+?\s*cgpa)",
        blob_low,
    )
    pct_match = re.search(
        r"(?:(?:minimum|min|>=|above)\s*(\d{2}(?:\.\d+)?)\s*%|(\d{2}(?:\.\d+)?)\s*%\s*(?:marks|aggregate|or above|minimum|throughout))",
        blob_low,
    )
    req_cgpa = float(cgpa_match.group(1) or cgpa_match.group(2)) if cgpa_match else None
    req_pct = float(pct_match.group(1) or pct_match.group(2)) if pct_match else None

    raw_marks = (profile.get("marks_value") or "").strip()
    marks_type = (profile.get("marks_type") or "CGPA").strip()
    user_marks_num = None
    if raw_marks:
        try:
            user_marks_num = float(raw_marks)
        except ValueError:
            user_marks_num = None

    if req_cgpa is not None or req_pct is not None:
        if user_marks_num is None:
            has_verify = True
            req_txt = f"{req_cgpa} CGPA" if req_cgpa is not None else f"{req_pct}%"
            reasons.append(f"Marks: Requires {req_txt} (add your marks to verify)")
        else:
            user_as_pct = user_marks_num * 9.5 if marks_type.lower() == "cgpa" else user_marks_num
            user_as_cgpa = user_marks_num if marks_type.lower() == "cgpa" else user_marks_num / 9.5
            passed_marks = True
            if req_cgpa is not None and user_as_cgpa < req_cgpa:
                passed_marks = False
            if req_pct is not None and user_as_pct < req_pct:
                passed_marks = False
            req_txt = f"{req_cgpa} CGPA" if req_cgpa is not None else f"{req_pct}%"
            if passed_marks:
                has_explicit_pass = True
                reasons.append(f"Marks: Meets {req_txt}")
            else:
                has_fail = True
                reasons.append(f"Marks below cutoff: Requires {req_txt}, yours is {raw_marks} {marks_type}")
    else:
        reasons.append("Marks: Not specified in listing")

    # 4. Experience check
    try:
        user_exp = float((profile.get("experience_years") or "0").strip() or "0")
    except ValueError:
        user_exp = 0.0

    exp_range = re.search(r"\b(\d+)\s*(?:-|to)\s*(\d+)\s*(?:yrs?|years?)\b", blob_low)
    exp_plus = re.search(r"\b(\d+)\s*\+\s*(?:yrs?|years?)\b", blob_low)
    min_exp_req = None
    if exp_range:
        min_exp_req = float(exp_range.group(1))
    elif exp_plus:
        min_exp_req = float(exp_plus.group(1))

    if min_exp_req is not None:
        if user_exp >= min_exp_req:
            has_explicit_pass = True
            reasons.append(f"Experience: {user_exp:g} yrs meets {min_exp_req:g}+ yrs")
        else:
            has_fail = True
            reasons.append(f"Experience mismatch: Requires {min_exp_req:g}+ yrs, you have {user_exp:g} yrs")
    elif SENIOR_PATTERNS.search(blob_low) and user_exp < 2:
        has_fail = True
        reasons.append("Experience mismatch: Senior/Lead role (you have <2 yrs)")
    elif FRESHER_PATTERNS.search(blob_low):
        has_explicit_pass = True
        reasons.append("Experience: Fresher / Entry / Student friendly")
    else:
        reasons.append("Experience: Not specified in listing")

    if has_fail:
        eligibility = "Not Eligible"
    elif has_explicit_pass and not has_verify:
        eligibility = "Eligible"
    else:
        eligibility = "Needs Verification"

    # 5. Match Percentage based on skills, preferred roles, work mode & location
    user_skills = [s.strip().lower() for s in (profile.get("skills") or "").split(",") if s.strip()]
    pref_roles = [r.strip().lower() for r in (profile.get("preferred_roles") or "").split(",") if r.strip()]
    pref_locs = [l.strip().lower() for l in (profile.get("preferred_locations") or "").split(",") if l.strip()]
    pref_wm = (profile.get("preferred_work_mode") or "All").strip()

    job_skills = [sk for sk in SKILL_KEYWORDS if re.search(rf"(?<!\w){re.escape(sk)}(?!\w)", blob_low)]
    matched_skills = [sk for sk in job_skills if any(us == sk or sk in us or us in sk for us in user_skills)]
    missing_skills = [sk for sk in job_skills if sk not in matched_skills]

    if job_skills:
        skill_score = (len(matched_skills) / len(job_skills)) * 70.0
    else:
        # Fallback to preferred roles & skill mentions in title/summary
        role_hits = sum(1 for r in pref_roles if r in blob_low)
        skill_hits = sum(1 for s in user_skills if s in blob_low)
        if pref_roles or user_skills:
            skill_score = min(70.0, (role_hits * 35.0) + (skill_hits * 20.0))
        else:
            skill_score = 0.0

    # Work mode fit (15 pts)
    notice_wm = notice.get("work_mode", "Any")
    if pref_wm == "All" or notice_wm == pref_wm:
        wm_score = 15.0
    elif notice_wm == "Any":
        wm_score = 7.5
    else:
        wm_score = 0.0

    # Location fit (15 pts)
    loc_low = location.lower()
    if not pref_locs or notice_wm == "Remote" or "remote" in loc_low or "anywhere" in loc_low:
        loc_score = 15.0
    elif any(pl in loc_low for pl in pref_locs):
        loc_score = 15.0
    elif loc_low in ("see notice", "career page", "not specified", "telegram update", "telegram group"):
        loc_score = 7.5
    else:
        loc_score = 0.0

    match_percent = int(round(max(0.0, min(100.0, skill_score + wm_score + loc_score))))

    return {
        "eligibility": eligibility,
        "eligibility_reasons": reasons,
        "match_percent": match_percent,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
    }
