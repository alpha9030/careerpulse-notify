import os
import sqlite3
import threading
from datetime import datetime, timedelta, timezone

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "careerpulse.db")
_db_lock = threading.Lock()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init_db() -> None:
    with _db_lock:
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS notices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fingerprint TEXT UNIQUE NOT NULL,
                    title TEXT NOT NULL,
                    company TEXT NOT NULL DEFAULT 'Unknown',
                    platform TEXT NOT NULL,
                    source_name TEXT NOT NULL,
                    job_type TEXT NOT NULL DEFAULT 'Job',
                    work_mode TEXT NOT NULL DEFAULT 'Any',
                    location TEXT NOT NULL DEFAULT 'Not specified',
                    url TEXT NOT NULL,
                    summary TEXT NOT NULL DEFAULT '',
                    published_at TEXT NOT NULL,
                    discovered_at TEXT NOT NULL,
                    is_read INTEGER NOT NULL DEFAULT 0,
                    is_saved INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS sources (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    url TEXT NOT NULL UNIQUE,
                    career_url TEXT NOT NULL DEFAULT '',
                    keywords TEXT NOT NULL DEFAULT '',
                    enabled INTEGER NOT NULL DEFAULT 1,
                    last_checked TEXT DEFAULT NULL,
                    last_status TEXT DEFAULT 'Pending',
                    last_error TEXT DEFAULT ''
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS user_profile (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    degree TEXT NOT NULL DEFAULT '',
                    graduation_year TEXT NOT NULL DEFAULT '',
                    marks_value TEXT NOT NULL DEFAULT '',
                    marks_type TEXT NOT NULL DEFAULT 'CGPA',
                    skills TEXT NOT NULL DEFAULT '',
                    experience_years TEXT NOT NULL DEFAULT '0',
                    preferred_roles TEXT NOT NULL DEFAULT '',
                    preferred_locations TEXT NOT NULL DEFAULT '',
                    preferred_work_mode TEXT NOT NULL DEFAULT 'All',
                    auto_filter INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL DEFAULT ''
                )
                """
            )
            cur.execute("INSERT OR IGNORE INTO user_profile (id, updated_at) VALUES (1, ?)", (utc_now_iso(),))

            # Migrate older DBs that lack career_url or experience_level column
            cols = [r["name"] for r in cur.execute("PRAGMA table_info(sources)").fetchall()]
            if "career_url" not in cols:
                cur.execute("ALTER TABLE sources ADD COLUMN career_url TEXT NOT NULL DEFAULT ''")
            notice_cols = [r["name"] for r in cur.execute("PRAGMA table_info(notices)").fetchall()]
            if "experience_level" not in notice_cols:
                cur.execute("ALTER TABLE notices ADD COLUMN experience_level TEXT NOT NULL DEFAULT 'Any'")

            default_settings = {
                "poll_interval_minutes": "15",
                "max_age_days": "2",
                "keywords_filter": "",
                "work_mode_filter": "All",
                "job_type_filter": "All",
                "webhook_url": "",
                "sound_enabled": "true",
                "daily_digest_hour": "09:00",
                "last_daily_digest": "",
            }
            for k, v in default_settings.items():
                cur.execute(
                    "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                    (k, v),
                )

            # Seed default sources covering LinkedIn, Indeed, Naukri, Glassdoor, Superset,
            # public remote/hybrid APIs, and live company career pages.
            default_sources = [
                (
                    "Remotive Live Jobs",
                    "Public Feeds",
                    "remotive_api",
                    "https://remotive.com/api/remote-jobs?limit=30",
                    "https://remotive.com/remote-jobs",
                    "",
                ),
                (
                    "Arbeitnow Live Jobs",
                    "Public Feeds",
                    "arbeitnow_api",
                    "https://www.arbeitnow.com/api/job-board-api",
                    "https://www.arbeitnow.com/",
                    "",
                ),
                (
                    "LinkedIn Jobs & Internships Alerts",
                    "LinkedIn",
                    "google_news_rss",
                    "https://news.google.com/rss/search?q=site:linkedin.com/jobs+(hiring+OR+internship+OR+remote+OR+hybrid)+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
                    "https://www.linkedin.com/jobs/",
                    "",
                ),
                (
                    "Indeed Jobs & Internships Alerts",
                    "Indeed",
                    "google_news_rss",
                    "https://news.google.com/rss/search?q=site:indeed.com+(hiring+OR+internship+OR+remote+OR+hybrid)+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
                    "https://in.indeed.com/",
                    "",
                ),
                (
                    "Naukri Jobs & Internships Alerts",
                    "Naukri",
                    "google_news_rss",
                    "https://news.google.com/rss/search?q=site:naukri.com+(hiring+OR+internship+OR+remote+OR+hybrid)+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
                    "https://www.naukri.com/",
                    "",
                ),
                (
                    "Glassdoor Jobs & Internships Alerts",
                    "Glassdoor",
                    "google_news_rss",
                    "https://news.google.com/rss/search?q=site:glassdoor.co.in+OR+site:glassdoor.com+(hiring+OR+internship+OR+remote)+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
                    "https://www.glassdoor.co.in/Job/index.htm",
                    "",
                ),
                (
                    "Superset Campus & Internship Notices",
                    "Superset",
                    "google_news_rss",
                    "https://news.google.com/rss/search?q=(\"Superset\"+OR+\"joinsuperset\"+OR+\"Unstop\"+OR+\"Internshala\")+(placement+OR+internship+OR+hiring)+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
                    "https://app.joinsuperset.com/",
                    "",
                ),
                (
                    "GitLab Careers (Greenhouse)",
                    "Company Career",
                    "greenhouse",
                    "https://boards-api.greenhouse.io/v1/boards/gitlab/jobs",
                    "https://about.gitlab.com/jobs/",
                    "",
                ),
                (
                    "Stripe Careers (Greenhouse)",
                    "Company Career",
                    "greenhouse",
                    "https://boards-api.greenhouse.io/v1/boards/stripe/jobs",
                    "https://stripe.com/jobs/search",
                    "",
                ),
                (
                    "Figma Careers (Greenhouse)",
                    "Company Career",
                    "greenhouse",
                    "https://boards-api.greenhouse.io/v1/boards/figma/jobs",
                    "https://www.figma.com/careers/",
                    "",
                ),
                (
                    "Databricks Careers (Greenhouse)",
                    "Company Career",
                    "greenhouse",
                    "https://boards-api.greenhouse.io/v1/boards/databricks/jobs",
                    "https://www.databricks.com/company/careers",
                    "",
                ),
                (
                    "Cloudflare Careers (Greenhouse)",
                    "Company Career",
                    "greenhouse",
                    "https://boards-api.greenhouse.io/v1/boards/cloudflare/jobs",
                    "https://www.cloudflare.com/careers/jobs/",
                    "",
                ),
                (
                    "Anthropic Careers (Greenhouse)",
                    "Company Career",
                    "greenhouse",
                    "https://boards-api.greenhouse.io/v1/boards/anthropic/jobs",
                    "https://www.anthropic.com/careers",
                    "",
                ),
                (
                    "Discord Careers (Greenhouse)",
                    "Company Career",
                    "greenhouse",
                    "https://boards-api.greenhouse.io/v1/boards/discord/jobs",
                    "https://discord.com/careers",
                    "",
                ),
                (
                    "FreshersDunia (Telegram)",
                    "Telegram",
                    "telegram_public",
                    "https://t.me/s/freshersdunia",
                    "https://t.me/freshersdunia",
                    "",
                ),
                (
                    "Walkin Jobs (Telegram)",
                    "Telegram",
                    "telegram_public",
                    "https://t.me/s/walkinjobss",
                    "https://t.me/walkinjobss",
                    "",
                ),
                (
                    "Job4Freshers (Telegram)",
                    "Telegram",
                    "telegram_public",
                    "https://t.me/s/job4fresherss",
                    "https://t.me/job4fresherss",
                    "",
                ),
                (
                    "FresherOffCampus (Telegram)",
                    "Telegram",
                    "telegram_public",
                    "https://t.me/s/fresheroffcampus",
                    "https://t.me/fresheroffcampus",
                    "",
                ),
            ]
            for name, platform, source_type, url, career_url, keywords in default_sources:
                cur.execute(
                    """
                    INSERT OR IGNORE INTO sources (name, platform, source_type, url, career_url, keywords)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (name, platform, source_type, url, career_url, keywords),
                )
                cur.execute(
                    "UPDATE sources SET career_url = ? WHERE url = ?",
                    (career_url, url),
                )

            # Remove dead Spotify Lever feed if present (Spotify moved off Lever)
            cur.execute("DELETE FROM sources WHERE url = 'https://api.lever.co/v0/postings/spotify?mode=json'")

            # Migrate old Google News RSS sources from when:7d or missing when: to when:2d
            old_gnews = cur.execute(
                "SELECT id, url FROM sources WHERE source_type = 'google_news_rss' AND (url NOT LIKE '%when:%' OR url LIKE '%when:7d%')"
            ).fetchall()
            for row in old_gnews:
                old_url = row["url"]
                if "when:7d" in old_url:
                    new_url = old_url.replace("when:7d", "when:2d")
                elif "&hl=" in old_url:
                    new_url = old_url.replace("&hl=", "+when:2d&hl=", 1)
                else:
                    new_url = old_url + "+when:2d"
                exists = cur.execute("SELECT id FROM sources WHERE url = ?", (new_url,)).fetchone()
                if not exists:
                    cur.execute("UPDATE sources SET url = ? WHERE id = ?", (new_url, row["id"]))
                else:
                    cur.execute("DELETE FROM sources WHERE id = ?", (row["id"],))

            # Remove old Superset query if the updated one is already present
            cur.execute(
                """
                DELETE FROM sources
                WHERE name = 'Superset Campus & Internship Notices'
                  AND url LIKE '%\"joinsuperset\"+OR+%'
                """
            )

            conn.commit()
        finally:
            conn.close()

    # Purge stale unsaved notices from before max_age_days
    settings = get_settings()
    try:
        max_age = int(settings.get("max_age_days", "7"))
    except ValueError:
        max_age = 7
    purge_old_notices(max_age)


def get_profile() -> dict:
    with _db_lock:
        conn = get_connection()
        try:
            row = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
            if not row:
                return {
                    "degree": "",
                    "graduation_year": "",
                    "marks_value": "",
                    "marks_type": "CGPA",
                    "skills": "",
                    "experience_years": "0",
                    "preferred_roles": "",
                    "preferred_locations": "",
                    "preferred_work_mode": "All",
                    "auto_filter": True,
                    "updated_at": "",
                }
            d = dict(row)
            d["auto_filter"] = bool(d.get("auto_filter", 1))
            return d
        finally:
            conn.close()


def save_profile(data: dict) -> dict:
    allowed = {
        "degree",
        "graduation_year",
        "marks_value",
        "marks_type",
        "skills",
        "experience_years",
        "preferred_roles",
        "preferred_locations",
        "preferred_work_mode",
        "auto_filter",
    }
    updates = {k: v for k, v in data.items() if k in allowed}
    with _db_lock:
        conn = get_connection()
        try:
            conn.execute("INSERT OR IGNORE INTO user_profile (id, updated_at) VALUES (1, ?)", (utc_now_iso(),))
            if updates:
                sets = []
                vals = []
                for k, v in updates.items():
                    sets.append(f"{k} = ?")
                    if k == "auto_filter":
                        vals.append(1 if v in (True, 1, "1", "true", "True") else 0)
                    else:
                        vals.append(str(v).strip())
                sets.append("updated_at = ?")
                vals.append(utc_now_iso())
                conn.execute(f"UPDATE user_profile SET {', '.join(sets)} WHERE id = 1", vals)
                conn.commit()
            row = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
            d = dict(row)
            d["auto_filter"] = bool(d.get("auto_filter", 1))
            return d
        finally:
            conn.close()


def get_settings() -> dict:
    with _db_lock:
        conn = get_connection()
        try:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
            return {r["key"]: r["value"] for r in rows}
        finally:
            conn.close()


def update_settings(updates: dict) -> dict:
    with _db_lock:
        conn = get_connection()
        try:
            for k, v in updates.items():
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (str(k), str(v)),
                )
            conn.commit()
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
            return {r["key"]: r["value"] for r in rows}
        finally:
            conn.close()


def list_sources(only_enabled: bool = False) -> list[dict]:
    with _db_lock:
        conn = get_connection()
        try:
            q = "SELECT * FROM sources"
            if only_enabled:
                q += " WHERE enabled = 1"
            q += " ORDER BY id ASC"
            rows = conn.execute(q).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def add_source(
    name: str,
    platform: str,
    source_type: str,
    url: str,
    keywords: str = "",
    career_url: str = "",
) -> dict:
    with _db_lock:
        conn = get_connection()
        try:
            cur = conn.execute(
                """
                INSERT INTO sources (name, platform, source_type, url, career_url, keywords)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (name.strip(), platform.strip(), source_type.strip(), url.strip(), career_url.strip(), keywords.strip()),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM sources WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)
        finally:
            conn.close()


def purge_old_notices(max_age_days: int = 7) -> int:
    """Remove unsaved notices older than max_age_days so only live/recent updates remain."""
    if max_age_days <= 0:
        return 0
    cutoff_iso = (datetime.now(timezone.utc) - timedelta(days=max_age_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with _db_lock:
        conn = get_connection()
        try:
            cur = conn.execute(
                "DELETE FROM notices WHERE is_saved = 0 AND published_at < ?",
                (cutoff_iso,),
            )
            conn.commit()
            return cur.rowcount
        finally:
            conn.close()


def toggle_source(source_id: int, enabled: bool) -> dict | None:
    with _db_lock:
        conn = get_connection()
        try:
            conn.execute("UPDATE sources SET enabled = ? WHERE id = ?", (1 if enabled else 0, source_id))
            conn.commit()
            row = conn.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def delete_source(source_id: int) -> bool:
    with _db_lock:
        conn = get_connection()
        try:
            cur = conn.execute("DELETE FROM sources WHERE id = ?", (source_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def update_source_status(source_id: int, status: str, error: str = "") -> None:
    with _db_lock:
        conn = get_connection()
        try:
            conn.execute(
                """
                UPDATE sources
                SET last_checked = ?, last_status = ?, last_error = ?
                WHERE id = ?
                """,
                (utc_now_iso(), status, error[:500], source_id),
            )
            conn.commit()
        finally:
            conn.close()


def insert_notices(items: list[dict]) -> list[dict]:
    """Insert notices ignoring duplicates; returns only newly inserted rows."""
    inserted: list[dict] = []
    if not items:
        return inserted
    with _db_lock:
        conn = get_connection()
        try:
            for item in items:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO notices (
                        fingerprint, title, company, platform, source_name,
                        job_type, work_mode, experience_level, location, url, summary,
                        published_at, discovered_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["fingerprint"],
                        item["title"],
                        item.get("company", "Unknown"),
                        item["platform"],
                        item["source_name"],
                        item.get("job_type", "Job"),
                        item.get("work_mode", "Any"),
                        item.get("experience_level", "Any"),
                        item.get("location", "Not specified"),
                        item["url"],
                        item.get("summary", ""),
                        item.get("published_at", utc_now_iso()),
                        item.get("discovered_at", utc_now_iso()),
                    ),
                )
                if cur.rowcount > 0:
                    row = conn.execute("SELECT * FROM notices WHERE id = ?", (cur.lastrowid,)).fetchone()
                    if row:
                        inserted.append(dict(row))
            conn.commit()
        finally:
            conn.close()
    return inserted


def query_notices(
    search: str = "",
    platform: str = "All",
    job_type: str = "All",
    work_mode: str = "All",
    experience_level: str = "All",
    unread_only: bool = False,
    saved_only: bool = False,
    max_age_days: int = 7,
    limit: int = 150,
) -> list[dict]:
    with _db_lock:
        conn = get_connection()
        try:
            clauses = []
            params: list = []
            if search:
                clauses.append("(n.title LIKE ? OR n.company LIKE ? OR n.summary LIKE ? OR n.location LIKE ?)")
                like = f"%{search}%"
                params.extend([like, like, like, like])
            if platform and platform != "All":
                clauses.append("n.platform = ?")
                params.append(platform)
            if job_type and job_type != "All":
                clauses.append("n.job_type = ?")
                params.append(job_type)
            if work_mode and work_mode != "All":
                clauses.append("n.work_mode = ?")
                params.append(work_mode)
            if experience_level and experience_level != "All":
                clauses.append("n.experience_level = ?")
                params.append(experience_level)
            if unread_only:
                clauses.append("n.is_read = 0")
            if saved_only:
                clauses.append("n.is_saved = 1")
            elif max_age_days > 0:
                cutoff_iso = (datetime.now(timezone.utc) - timedelta(days=max_age_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
                clauses.append("(n.published_at >= ? OR n.is_saved = 1)")
                params.append(cutoff_iso)

            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            sql = f"""
                SELECT n.*, COALESCE(s.career_url, '') AS career_url
                FROM notices n
                LEFT JOIN sources s ON s.name = n.source_name
                {where}
                ORDER BY n.published_at DESC, n.id DESC
                LIMIT ?
            """
            params.append(limit)
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def get_stats() -> dict:
    with _db_lock:
        conn = get_connection()
        try:
            total = conn.execute("SELECT COUNT(*) FROM notices").fetchone()[0]
            unread = conn.execute("SELECT COUNT(*) FROM notices WHERE is_read = 0").fetchone()[0]
            internships = conn.execute("SELECT COUNT(*) FROM notices WHERE job_type = 'Internship'").fetchone()[0]
            remote_hybrid = conn.execute(
                "SELECT COUNT(*) FROM notices WHERE work_mode IN ('Remote', 'Hybrid')"
            ).fetchone()[0]
            saved = conn.execute("SELECT COUNT(*) FROM notices WHERE is_saved = 1").fetchone()[0]
            today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            today_count = conn.execute(
                "SELECT COUNT(*) FROM notices WHERE discovered_at LIKE ?",
                (f"{today_prefix}%",),
            ).fetchone()[0]
            return {
                "total": total,
                "unread": unread,
                "internships": internships,
                "remote_hybrid": remote_hybrid,
                "saved": saved,
                "today": today_count,
            }
        finally:
            conn.close()


def mark_notice(notice_id: int, is_read: bool | None = None, is_saved: bool | None = None) -> dict | None:
    with _db_lock:
        conn = get_connection()
        try:
            if is_read is not None:
                conn.execute("UPDATE notices SET is_read = ? WHERE id = ?", (1 if is_read else 0, notice_id))
            if is_saved is not None:
                conn.execute("UPDATE notices SET is_saved = ? WHERE id = ?", (1 if is_saved else 0, notice_id))
            conn.commit()
            row = conn.execute("SELECT * FROM notices WHERE id = ?", (notice_id,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def mark_all_read() -> int:
    with _db_lock:
        conn = get_connection()
        try:
            cur = conn.execute("UPDATE notices SET is_read = 1 WHERE is_read = 0")
            conn.commit()
            return cur.rowcount
        finally:
            conn.close()
