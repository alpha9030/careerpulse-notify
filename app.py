import json
import os
import queue
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import requests
from flask import Flask, Response, jsonify, render_template, request, stream_with_context

import database as db
from fetchers import (
    classify_experience,
    classify_notice,
    evaluate_notice_for_profile,
    make_fingerprint,
    run_source_fetch,
)

app = Flask(__name__)

_sse_clients: list[queue.Queue] = []
_sse_lock = threading.Lock()
_scan_lock = threading.Lock()
_scan_state = {
    "scanning": False,
    "last_scan_at": None,
    "last_new_count": 0,
}


def broadcast_event(event_type: str, payload: dict) -> None:
    msg = f"event: {event_type}\ndata: {json.dumps(payload)}\n\n"
    with _sse_lock:
        dead = []
        for q in _sse_clients:
            try:
                q.put_nowait(msg)
            except queue.Full:
                dead.append(q)
        for q in dead:
            _sse_clients.remove(q)


def _passes_global_filters(notice: dict, settings: dict) -> bool:
    kw = settings.get("keywords_filter", "").strip()
    if kw:
        terms = [t.strip().lower() for t in kw.split(",") if t.strip()]
        blob = f"{notice['title']} {notice['company']} {notice.get('summary', '')} {notice.get('location', '')}".lower()
        if not any(t in blob for t in terms):
            return False

    wm = settings.get("work_mode_filter", "All")
    if wm != "All" and notice.get("work_mode") != wm:
        return False

    jt = settings.get("job_type_filter", "All")
    if jt != "All" and notice.get("job_type") != jt:
        return False

    return True


def _send_webhook(webhook_url: str, notices: list[dict]) -> None:
    if not webhook_url or not notices:
        return
    lines = [f"**CareerPulse: {len(notices)} new notice(s)**"]
    for n in notices[:8]:
        lines.append(
            f"• [{n['platform']}] **{n['title']}** @ {n['company']} ({n['job_type']} • {n['work_mode']}) — {n['url']}"
        )
    if len(notices) > 8:
        lines.append(f"...and {len(notices) - 8} more on your live dashboard.")
    payload = {"content": "\n".join(lines), "text": "\n".join(lines)}
    try:
        requests.post(webhook_url, json=payload, timeout=10)
    except Exception:
        pass


def scan_all_sources(source_id: int | None = None) -> dict:
    if not _scan_lock.acquire(blocking=False):
        return {"status": "already_scanning", "new_count": 0}

    _scan_state["scanning"] = True
    broadcast_event("scan_status", {"scanning": True})
    all_inserted: list[dict] = []

    try:
        settings = db.get_settings()
        try:
            max_age_days = max(1, int(settings.get("max_age_days", "7")))
        except ValueError:
            max_age_days = 7

        db.purge_old_notices(max_age_days)
        sources = db.list_sources(only_enabled=True)
        if source_id is not None:
            sources = [s for s in sources if s["id"] == source_id]

        def _fetch_one(src: dict):
            fetched = run_source_fetch(src, max_age_days=max_age_days)
            filtered = [item for item in fetched if _passes_global_filters(item, settings)]
            return src, fetched, filtered

        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = {pool.submit(_fetch_one, src): src for src in sources}
            for fut in as_completed(futures):
                src = futures[fut]
                try:
                    src, fetched, filtered = fut.result()
                    inserted = db.insert_notices(filtered)
                    all_inserted.extend(inserted)
                    db.update_source_status(src["id"], f"OK ({len(fetched)} recent, {len(inserted)} new)")
                except Exception as exc:
                    db.update_source_status(src["id"], "Error", str(exc))

        now_iso = db.utc_now_iso()
        _scan_state["last_scan_at"] = now_iso
        _scan_state["last_new_count"] = len(all_inserted)

        if all_inserted:
            broadcast_event("new_notices", {"notices": all_inserted, "count": len(all_inserted)})
            _send_webhook(settings.get("webhook_url", "").strip(), all_inserted)

        broadcast_event("stats", db.get_stats())
        return {
            "status": "ok",
            "new_count": len(all_inserted),
            "last_scan_at": now_iso,
        }
    finally:
        _scan_state["scanning"] = False
        broadcast_event(
            "scan_status",
            {
                "scanning": False,
                "last_scan_at": _scan_state["last_scan_at"],
                "last_new_count": _scan_state["last_new_count"],
            },
        )
        _scan_lock.release()


def background_scheduler() -> None:
    # Brief delay so Flask binds immediately on startup
    time.sleep(2)
    scan_all_sources()

    while True:
        settings = db.get_settings()
        try:
            interval_min = max(1, int(settings.get("poll_interval_minutes", "15")))
        except ValueError:
            interval_min = 15

        # Check daily digest trigger once per day
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if settings.get("last_daily_digest") != today_str:
            db.update_settings({"last_daily_digest": today_str})
            stats = db.get_stats()
            broadcast_event(
                "daily_digest",
                {
                    "date": today_str,
                    "stats": stats,
                    "message": f"Daily CareerPulse Update: {stats['unread']} unread notices ({stats['internships']} internships, {stats['remote_hybrid']} remote/hybrid).",
                },
            )

        # Sleep in 5-second increments so settings changes take effect reasonably fast
        for _ in range(interval_min * 12):
            time.sleep(5)

        scan_all_sources()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/api/stream")
def sse_stream():
    q: queue.Queue = queue.Queue(maxsize=100)
    with _sse_lock:
        _sse_clients.append(q)

    def event_generator():
        try:
            init_payload = {
                "stats": db.get_stats(),
                "scan_state": _scan_state,
            }
            yield f"event: connected\ndata: {json.dumps(init_payload)}\n\n"
            while True:
                try:
                    msg = q.get(timeout=25)
                    yield msg
                except queue.Empty:
                    yield ": heartbeat\n\n"
        finally:
            with _sse_lock:
                if q in _sse_clients:
                    _sse_clients.remove(q)

    return Response(
        stream_with_context(event_generator()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.route("/api/profile", methods=["GET", "POST"])
def api_profile():
    if request.method == "GET":
        return jsonify({"profile": db.get_profile()})
    body = request.get_json(silent=True) or {}
    saved = db.save_profile(body)
    return jsonify({"profile": saved})


@app.route("/api/notices", methods=["GET"])
def api_get_notices():
    settings = db.get_settings()
    raw_age = request.args.get("max_age_days") or settings.get("max_age_days", "2")
    try:
        max_age_days = max(1, int(raw_age))
    except ValueError:
        max_age_days = 2

    limit = min(int(request.args.get("limit", 150)), 500)
    profile = db.get_profile()
    use_profile_filter = request.args.get("profile_filter", "false").lower() == "true"
    eligibility_filter = request.args.get("eligibility", "All")

    fetch_limit = max(limit, 250) if (use_profile_filter or eligibility_filter != "All") else limit
    notices = db.query_notices(
        search=request.args.get("search", "").strip(),
        platform=request.args.get("platform", "All"),
        job_type=request.args.get("job_type", "All"),
        work_mode=request.args.get("work_mode", "All"),
        experience_level=request.args.get("experience_level", "All"),
        unread_only=request.args.get("unread_only", "false").lower() == "true",
        saved_only=request.args.get("saved_only", "false").lower() == "true",
        max_age_days=max_age_days,
        limit=fetch_limit,
    )

    has_profile_data = any(
        (profile.get(k) or "").strip()
        for k in ("degree", "graduation_year", "marks_value", "skills", "preferred_roles", "preferred_locations")
    ) or (profile.get("preferred_work_mode", "All") != "All")

    enriched = []
    pref_locs = [l.strip().lower() for l in (profile.get("preferred_locations") or "").split(",") if l.strip()]
    pref_roles = [r.strip().lower() for r in (profile.get("preferred_roles") or "").split(",") if r.strip()]
    pref_wm = profile.get("preferred_work_mode", "All")

    for n in notices:
        ev = evaluate_notice_for_profile(n, profile)
        n.update(ev)

        if eligibility_filter != "All" and n["eligibility"] != eligibility_filter:
            continue

        if use_profile_filter and has_profile_data:
            if n["eligibility"] == "Not Eligible":
                continue
            if pref_wm != "All" and n.get("work_mode") not in (pref_wm, "Any"):
                continue
            if pref_locs and n.get("work_mode") != "Remote":
                loc_blob = f"{n.get('location', '')} {n.get('title', '')}".lower()
                if not (
                    "remote" in loc_blob
                    or n.get("location", "").lower() in ("see notice", "career page", "not specified", "telegram update", "telegram group")
                    or any(pl in loc_blob for pl in pref_locs)
                ):
                    continue
            if pref_roles:
                role_blob = f"{n.get('title', '')} {n.get('summary', '')}".lower()
                if not (any(pr in role_blob for pr in pref_roles) or n["matched_skills"]):
                    continue

        enriched.append(n)

    if use_profile_filter and has_profile_data:
        elig_rank = {"Eligible": 0, "Needs Verification": 1, "Not Eligible": 2}
        enriched.sort(
            key=lambda x: (elig_rank.get(x["eligibility"], 1), -x["match_percent"], x.get("published_at", "")),
        )

    return jsonify({"notices": enriched[:limit], "stats": db.get_stats(), "scan_state": _scan_state, "profile": profile})


@app.route("/api/notices/<int:notice_id>", methods=["PATCH"])
def api_update_notice(notice_id: int):
    body = request.get_json(silent=True) or {}
    updated = db.mark_notice(
        notice_id,
        is_read=body.get("is_read"),
        is_saved=body.get("is_saved"),
    )
    if not updated:
        return jsonify({"error": "Notice not found"}), 404
    broadcast_event("stats", db.get_stats())
    return jsonify({"notice": updated, "stats": db.get_stats()})


@app.route("/api/notices/mark-all-read", methods=["POST"])
def api_mark_all_read():
    count = db.mark_all_read()
    stats = db.get_stats()
    broadcast_event("stats", stats)
    return jsonify({"marked": count, "stats": stats})


@app.route("/api/scan", methods=["POST"])
def api_scan_now():
    body = request.get_json(silent=True) or {}
    source_id = body.get("source_id")
    threading.Thread(target=scan_all_sources, args=(source_id,), daemon=True).start()
    return jsonify({"status": "started"})


@app.route("/api/sources", methods=["GET", "POST"])
def api_sources():
    if request.method == "GET":
        return jsonify({"sources": db.list_sources()})

    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    platform = (body.get("platform") or "Company Career").strip()
    source_type = (body.get("source_type") or "career_page").strip()
    url = (body.get("url") or "").strip()
    career_url = (body.get("career_url") or "").strip()
    keywords = (body.get("keywords") or "").strip()

    if not name or not url:
        return jsonify({"error": "Name and URL are required"}), 400

    try:
        src = db.add_source(name, platform, source_type, url, keywords, career_url)
        return jsonify({"source": src}), 201
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


COMPANY_CAREER_DIRECTORY = [
    {"company": "GitLab", "career_url": "https://about.gitlab.com/jobs/", "feed_url": "https://boards-api.greenhouse.io/v1/boards/gitlab/jobs", "source_type": "greenhouse"},
    {"company": "Stripe", "career_url": "https://stripe.com/careers/search", "feed_url": "https://boards-api.greenhouse.io/v1/boards/stripe/jobs", "source_type": "greenhouse"},
    {"company": "Figma", "career_url": "https://www.figma.com/careers/", "feed_url": "https://boards-api.greenhouse.io/v1/boards/figma/jobs", "source_type": "greenhouse"},
    {"company": "Databricks", "career_url": "https://www.databricks.com/company/careers", "feed_url": "https://boards-api.greenhouse.io/v1/boards/databricks/jobs", "source_type": "greenhouse"},
    {"company": "Cloudflare", "career_url": "https://www.cloudflare.com/careers/jobs/", "feed_url": "https://boards-api.greenhouse.io/v1/boards/cloudflare/jobs", "source_type": "greenhouse"},
    {"company": "Anthropic", "career_url": "https://www.anthropic.com/careers", "feed_url": "https://boards-api.greenhouse.io/v1/boards/anthropic/jobs", "source_type": "greenhouse"},
    {"company": "Discord", "career_url": "https://discord.com/careers", "feed_url": "https://boards-api.greenhouse.io/v1/boards/discord/jobs", "source_type": "greenhouse"},
    {"company": "Spotify", "career_url": "https://www.lifeatspotify.com/jobs", "feed_url": "", "source_type": ""},
    {"company": "Google", "career_url": "https://www.google.com/about/careers/applications/jobs/results/", "feed_url": "", "source_type": ""},
    {"company": "Microsoft", "career_url": "https://jobs.careers.microsoft.com/global/en/search", "feed_url": "", "source_type": ""},
    {"company": "Amazon", "career_url": "https://www.amazon.jobs/en/", "feed_url": "", "source_type": ""},
    {"company": "Meta", "career_url": "https://www.metacareers.com/jobs", "feed_url": "", "source_type": ""},
    {"company": "Apple", "career_url": "https://jobs.apple.com/en-in/search", "feed_url": "", "source_type": ""},
    {"company": "Netflix", "career_url": "https://jobs.netflix.com/", "feed_url": "", "source_type": ""},
    {"company": "Atlassian", "career_url": "https://www.atlassian.com/company/careers/all-jobs", "feed_url": "", "source_type": ""},
    {"company": "Adobe", "career_url": "https://careers.adobe.com/us/en/search-results", "feed_url": "", "source_type": ""},
    {"company": "Salesforce", "career_url": "https://www.salesforce.com/company/careers/jobs/", "feed_url": "", "source_type": ""},
    {"company": "Uber", "career_url": "https://www.uber.com/global/en/careers/list/", "feed_url": "", "source_type": ""},
    {"company": "Flipkart", "career_url": "https://www.flipkartcareers.com/#!/joblist", "feed_url": "", "source_type": ""},
    {"company": "Razorpay", "career_url": "https://razorpay.com/careers/", "feed_url": "", "source_type": ""},
    {"company": "Swiggy", "career_url": "https://careers.swiggy.in/", "feed_url": "", "source_type": ""},
    {"company": "Zomato", "career_url": "https://www.eternal.com/careers/", "feed_url": "", "source_type": ""},
    {"company": "TCS", "career_url": "https://www.tcs.com/careers", "feed_url": "", "source_type": ""},
    {"company": "Infosys", "career_url": "https://www.infosys.com/careers/", "feed_url": "", "source_type": ""},
    {"company": "Wipro", "career_url": "https://careers.wipro.com/", "feed_url": "", "source_type": ""},
    {"company": "HCLTech", "career_url": "https://www.hcltech.com/careers", "feed_url": "", "source_type": ""},
    {"company": "Cognizant", "career_url": "https://careers.cognizant.com/global-en/", "feed_url": "", "source_type": ""},
    {"company": "Accenture", "career_url": "https://www.accenture.com/in-en/careers", "feed_url": "", "source_type": ""},
    {"company": "Capgemini", "career_url": "https://www.capgemini.com/in-en/careers/", "feed_url": "", "source_type": ""},
    {"company": "Tech Mahindra", "career_url": "https://careers.techmahindra.com/", "feed_url": "", "source_type": ""},
    {"company": "IBM", "career_url": "https://www.ibm.com/in-en/careers", "feed_url": "", "source_type": ""},
    {"company": "Oracle", "career_url": "https://www.oracle.com/in/careers/", "feed_url": "", "source_type": ""},
    {"company": "SAP", "career_url": "https://jobs.sap.com/", "feed_url": "", "source_type": ""},
    {"company": "Cisco", "career_url": "https://jobs.cisco.com/", "feed_url": "", "source_type": ""},
    {"company": "NVIDIA", "career_url": "https://www.nvidia.com/en-in/about-nvidia/careers/", "feed_url": "", "source_type": ""},
    {"company": "Qualcomm", "career_url": "https://careers.qualcomm.com/", "feed_url": "", "source_type": ""},
    {"company": "Intel", "career_url": "https://jobs.intel.com/", "feed_url": "", "source_type": ""},
    {"company": "Deloitte", "career_url": "https://www2.deloitte.com/in/en/careers/careers.html", "feed_url": "", "source_type": ""},
    {"company": "EY", "career_url": "https://www.ey.com/en_in/careers", "feed_url": "", "source_type": ""},
    {"company": "KPMG", "career_url": "https://kpmg.com/in/en/home/careers.html", "feed_url": "", "source_type": ""},
    {"company": "PwC", "career_url": "https://www.pwc.in/careers.html", "feed_url": "", "source_type": ""},
    {"company": "Goldman Sachs", "career_url": "https://www.goldmansachs.com/careers/", "feed_url": "", "source_type": ""},
    {"company": "JPMorgan Chase", "career_url": "https://careers.jpmorgan.com/in/en/home", "feed_url": "", "source_type": ""},
    {"company": "Zoho", "career_url": "https://www.zoho.com/careers/", "feed_url": "", "source_type": ""},
    {"company": "Freshworks", "career_url": "https://www.freshworks.com/company/careers/", "feed_url": "", "source_type": ""},
    {"company": "PhonePe", "career_url": "https://www.phonepe.com/careers/", "feed_url": "", "source_type": ""},
    {"company": "Paytm", "career_url": "https://paytm.com/careers/", "feed_url": "", "source_type": ""},
    {"company": "Meesho", "career_url": "https://www.meesho.io/jobs", "feed_url": "", "source_type": ""},
    {"company": "CRED", "career_url": "https://careers.cred.club/", "feed_url": "", "source_type": ""},
    {"company": "Myntra", "career_url": "https://careers.myntra.com/", "feed_url": "", "source_type": ""},
    {"company": "Nykaa", "career_url": "https://www.nykaa.com/careers", "feed_url": "", "source_type": ""},
]


@app.route("/api/company-careers", methods=["GET"])
def api_company_careers():
    existing_urls = {s["url"]: s for s in db.list_sources()}
    items = []
    for entry in COMPANY_CAREER_DIRECTORY:
        feed_url = entry["feed_url"]
        src = existing_urls.get(feed_url) if feed_url else None
        items.append(
            {
                **entry,
                "is_watched": bool(src and src.get("enabled")),
                "source_id": src["id"] if src else None,
                "last_status": src["last_status"] if src else "",
            }
        )
    return jsonify({"companies": items})


@app.route("/api/sources/<int:source_id>", methods=["PATCH", "DELETE"])
def api_source_detail(source_id: int):
    if request.method == "DELETE":
        ok = db.delete_source(source_id)
        return jsonify({"deleted": ok}), (200 if ok else 404)

    body = request.get_json(silent=True) or {}
    enabled = bool(body.get("enabled", True))
    src = db.toggle_source(source_id, enabled)
    if not src:
        return jsonify({"error": "Source not found"}), 404
    return jsonify({"source": src})


@app.route("/api/settings", methods=["GET", "POST"])
def api_settings():
    if request.method == "GET":
        return jsonify({"settings": db.get_settings()})
    body = request.get_json(silent=True) or {}
    allowed_keys = {
        "poll_interval_minutes",
        "max_age_days",
        "keywords_filter",
        "work_mode_filter",
        "job_type_filter",
        "webhook_url",
        "sound_enabled",
        "daily_digest_hour",
    }
    updates = {k: v for k, v in body.items() if k in allowed_keys}
    updated = db.update_settings(updates)
    if "max_age_days" in updates:
        try:
            db.purge_old_notices(max(1, int(updates["max_age_days"])))
        except ValueError:
            pass
    return jsonify({"settings": updated})


@app.route("/api/webhook/notice", methods=["POST"])
def api_inbound_webhook():
    """Allows external bridges (e.g. Gmail/email alert forwarders) to push live notices."""
    body = request.get_json(silent=True) or {}
    title = (body.get("title") or "").strip()
    url = (body.get("url") or "").strip()
    if not title or not url:
        return jsonify({"error": "title and url are required"}), 400

    platform = (body.get("platform") or "External Alert").strip()
    company = (body.get("company") or "Unknown").strip()
    summary = (body.get("summary") or "").strip()
    location = (body.get("location") or "Not specified").strip()
    job_type, work_mode = classify_notice(title, summary, location)
    if body.get("job_type"):
        job_type = body["job_type"]
    if body.get("work_mode"):
        work_mode = body["work_mode"]

    item = {
        "fingerprint": make_fingerprint(platform, title, url),
        "title": title,
        "company": company,
        "platform": platform,
        "source_name": body.get("source_name") or f"{platform} Push",
        "job_type": job_type,
        "work_mode": work_mode,
        "location": location,
        "url": url,
        "summary": summary,
        "published_at": db.utc_now_iso(),
    }
    inserted = db.insert_notices([item])
    if inserted:
        broadcast_event("new_notices", {"notices": inserted, "count": len(inserted)})
        broadcast_event("stats", db.get_stats())
    return jsonify({"inserted": len(inserted), "notices": inserted}), 201


@app.route("/api/webhook/telegram", methods=["POST"])
def api_telegram_webhook():
    """Receives Telegram Bot webhook updates for private/group chats."""
    update = request.get_json(silent=True) or {}
    msg = update.get("message") or update.get("channel_post") or {}
    text = (msg.get("text") or msg.get("caption") or "").strip()
    if not text or len(text) < 8:
        return jsonify({"ok": True, "inserted": 0})

    chat = msg.get("chat") or {}
    chat_title = (chat.get("title") or chat.get("username") or "Telegram Group").strip()
    urls = re.findall(r"https?://\S+", text)
    target_url = urls[0] if urls else f"https://t.me/{chat.get('username', '')}".rstrip("/")
    title = text.splitlines()[0][:110].strip()
    job_type, work_mode = classify_notice(title, text)

    item = {
        "fingerprint": make_fingerprint("Telegram", title, target_url),
        "title": title,
        "company": chat_title,
        "platform": "Telegram",
        "source_name": chat_title,
        "job_type": job_type,
        "work_mode": work_mode,
        "experience_level": classify_experience(title, text),
        "location": "Telegram Group",
        "url": target_url,
        "summary": text[:240],
        "published_at": db.utc_now_iso(),
    }
    inserted = db.insert_notices([item])
    if inserted:
        broadcast_event("new_notices", {"notices": inserted, "count": len(inserted)})
        broadcast_event("stats", db.get_stats())
    return jsonify({"ok": True, "inserted": len(inserted)})


_runtime_started = False
_runtime_lock = threading.Lock()


def ensure_runtime_started():
    global _runtime_started
    with _runtime_lock:
        if _runtime_started:
            return
        db.init_db()
        scheduler = threading.Thread(target=background_scheduler, daemon=True)
        scheduler.start()
        _runtime_started = True


ensure_runtime_started()


def start_app():
    ensure_runtime_started()
    port = int(os.environ.get("PORT", "5050"))
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)


if __name__ == "__main__":
    start_app()
