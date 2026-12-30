# CareerPulse — Live Job & Internship Notifier

**CareerPulse** is a lightweight, **zero-LLM-token** live web application that monitors job and internship notices across **LinkedIn, Indeed, Naukri, Glassdoor, Superset**, public job boards, and **Company Career Pages** (Greenhouse, Lever, or any direct career URL).

## Features
- **Live Website with Real-Time Updates**: Uses Server-Sent Events (SSE) so new notices appear immediately in your browser with desktop notifications and optional sound alerts.
- **Zero-Token Architecture**: Deterministic RSS, public JSON API, and HTML career-page scraping + keyword classification—no paid LLM API tokens used.
- **Jobs & Internships**: Automatically classifies notices as **Internship** or **Job**.
- **Remote, Hybrid, On-site, or Any**: Automatically tags work mode and lets you filter by **Remote**, **Hybrid**, **On-site**, or **All**.
- **Everyday & Periodic Updates**: Built-in background scheduler (default every 15 minutes + daily digest event).
- **Custom Company Career Pages**: Add any company's career URL, Greenhouse board, Lever board, or RSS feed right from the UI.
- **Webhook Support**:
  - Outbound: Optional Discord/Slack webhook alerts.
  - Inbound: `POST /api/webhook/notice` so you can forward email alerts from LinkedIn, Naukri, Indeed, Glassdoor, or Superset.

## Quick Start
1. Double-click `start.bat` or run:
   ```powershell
   python app.py
   ```
2. Open **http://localhost:5050** in your browser.
