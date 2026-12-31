const state = {
  soundEnabled: true,
  notices: [],
  sources: [],
  profile: null,
};

const PROFILE_KEY = "careerpulse_profile_v1";

const CAREER_PROFILES = {
  all: {
    label: "All Roles",
    query: "software engineer developer intern",
    keywords: [],
    slug: "software-developer",
  },
  frontend: {
    label: "Frontend Developer",
    query: "Frontend Developer React JavaScript",
    keywords: ["frontend", "front-end", "react", "angular", "vue", "typescript", "javascript", "ui developer"],
    slug: "frontend-developer",
  },
  backend: {
    label: "Backend Developer",
    query: "Backend Developer Python Java Node.js",
    keywords: ["backend", "back-end", "python", "java", "node", "golang", "go ", "django", "spring", "api"],
    slug: "backend-developer",
  },
  fullstack: {
    label: "Full Stack Developer",
    query: "Full Stack Developer",
    keywords: ["full stack", "fullstack", "full-stack", "mern", "react", "node"],
    slug: "full-stack-developer",
  },
  "software-engineer": {
    label: "Software Engineer (SDE)",
    query: "Software Engineer SDE",
    keywords: ["software engineer", "sde", "software developer", "engineer"],
    slug: "software-engineer",
  },
  mobile: {
    label: "Mobile App Developer",
    query: "Mobile Developer Android iOS Flutter",
    keywords: ["mobile", "android", "ios", "flutter", "react native", "swift", "kotlin"],
    slug: "mobile-developer",
  },
  datascience: {
    label: "Data Scientist / ML Engineer",
    query: "Data Scientist Machine Learning",
    keywords: ["data scientist", "machine learning", "ml ", "deep learning", "nlp", "pytorch", "tensorflow"],
    slug: "data-scientist",
  },
  "ai-engineer": {
    label: "AI / LLM Engineer",
    query: "AI Engineer LLM GenAI",
    keywords: ["ai ", "artificial intelligence", "llm", "genai", "generative ai", "agent", "rag"],
    slug: "ai-engineer",
  },
  "data-analyst": {
    label: "Data Analyst",
    query: "Data Analyst SQL PowerBI",
    keywords: ["data analyst", "analytics", "sql", "tableau", "power bi", "business intelligence"],
    slug: "data-analyst",
  },
  "data-engineer": {
    label: "Data Engineer",
    query: "Data Engineer Spark ETL",
    keywords: ["data engineer", "etl", "spark", "kafka", "airflow", "snowflake", "databricks"],
    slug: "data-engineer",
  },
  devops: {
    label: "DevOps / Cloud Engineer",
    query: "DevOps Cloud Engineer Kubernetes AWS",
    keywords: ["devops", "sre", "site reliability", "cloud", "kubernetes", "docker", "aws", "azure", "terraform"],
    slug: "devops-engineer",
  },
  cybersecurity: {
    label: "Cybersecurity Engineer",
    query: "Cybersecurity Security Engineer",
    keywords: ["security", "cybersecurity", "infosec", "appsec", "soc ", "penetration"],
    slug: "cybersecurity",
  },
  uiux: {
    label: "UI/UX Designer",
    query: "UI UX Product Designer Figma",
    keywords: ["ui/ux", "ux ", "ui ", "product designer", "figma", "design"],
    slug: "ui-ux-designer",
  },
  qa: {
    label: "QA / Automation Tester",
    query: "QA Automation Test Engineer",
    keywords: ["qa ", "quality assurance", "test engineer", "sdet", "automation", "selenium", "playwright"],
    slug: "qa-engineer",
  },
  pm: {
    label: "Product Manager",
    query: "Product Manager APM",
    keywords: ["product manager", "apm", "product management", "product owner"],
    slug: "product-manager",
  },
  ba: {
    label: "Business Analyst",
    query: "Business Analyst",
    keywords: ["business analyst", "requirements", "stakeholder"],
    slug: "business-analyst",
  },
};

const THEME_KEY = "careerpulse_theme_v1";

function applyTheme(theme) {
  const chosen = theme === "light" ? "light" : "ocean";
  document.documentElement.setAttribute("data-theme", chosen);
  const btn = el("themeToggleBtn");
  if (btn) {
    btn.textContent = chosen === "light" ? "🌙 Ocean" : "☀️ Light";
  }
  try {
    localStorage.setItem(THEME_KEY, chosen);
  } catch (_) {}
}

function initTheme() {
  let saved = "ocean";
  try {
    saved = localStorage.getItem(THEME_KEY) || "ocean";
  } catch (_) {}
  applyTheme(saved);
  const btn = el("themeToggleBtn");
  if (btn) {
    btn.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme") || "ocean";
      const next = current === "light" ? "ocean" : "light";
      applyTheme(next);
    });
  }
}

const el = (id) => document.getElementById(id);

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function playBeep() {
  if (!state.soundEnabled) return;
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(740, ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(1040, ctx.currentTime + 0.14);
    gain.gain.setValueAtTime(0.08, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.25);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.25);
  } catch (_) {}
}

function showToast(title, body = "") {
  const box = document.createElement("div");
  box.className = "toast";
  box.innerHTML = `<strong>${escapeHtml(title)}</strong>${body ? `<div>${escapeHtml(body)}</div>` : ""}`;
  el("toastContainer").appendChild(box);
  setTimeout(() => box.remove(), 5000);
}

function sendDesktopNotification(notice) {
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  const notif = new Notification(`[${notice.platform}] ${notice.title}`, {
    body: `${notice.company} • ${notice.job_type} • ${notice.work_mode}`,
  });
  notif.onclick = () => {
    window.open(notice.url, "_blank", "noopener");
  };
}

function updateStats(stats) {
  if (!stats) return;
  el("statUnread").textContent = stats.unread ?? 0;
  el("stat-value-today").textContent = stats.today ?? 0;
  el("statInternships").textContent = stats.internships ?? 0;
  el("statRemoteHybrid").textContent = stats.remote_hybrid ?? 0;
  el("statSaved").textContent = stats.saved ?? 0;
}

function formatTime(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString();
}

function workModeClass(mode) {
  if (mode === "Remote") return "pill-remote";
  if (mode === "Hybrid") return "pill-hybrid";
  if (mode === "On-site") return "pill-onsite";
  return "pill-platform";
}

const TRACKER_KEY = "careerpulse_tracker_v1";

function loadTracker() {
  try {
    return JSON.parse(localStorage.getItem(TRACKER_KEY) || "{}");
  } catch (_) {
    return {};
  }
}

function saveTracker(map) {
  try {
    localStorage.setItem(TRACKER_KEY, JSON.stringify(map));
  } catch (_) {}
}

window.setAppStatus = (fingerprint, status) => {
  const map = loadTracker();
  if (!status) {
    delete map[fingerprint];
  } else {
    const notice = state.notices.find((n) => n.fingerprint === fingerprint);
    const existing = typeof map[fingerprint] === "object" ? map[fingerprint] : {};
    map[fingerprint] = {
      status,
      title: notice?.title || existing.title || "Role",
      company: notice?.company || existing.company || "Company",
      url: notice?.url || existing.url || "#",
      platform: notice?.platform || existing.platform || "",
      updated_at: new Date().toISOString(),
    };
  }
  saveTracker(map);
  updateAppsBadge();
  if (!el("applicationsModal").classList.contains("hidden")) {
    renderApplicationsModal();
  }
};

function getTrackerStatus(entry) {
  if (!entry) return "";
  return typeof entry === "string" ? entry : entry.status || "";
}

function updateAppsBadge() {
  const map = loadTracker();
  const count = Object.values(map).filter((v) => getTrackerStatus(v)).length;
  const badge = el("appsBadge");
  if (badge) badge.textContent = count;
}

function renderApplicationsModal() {
  const map = loadTracker();
  const entries = Object.entries(map)
    .map(([fp, val]) => {
      const obj = typeof val === "string" ? { status: val, title: "Tracked Role", company: "Company", url: "#", updated_at: "" } : val;
      return { fp, ...obj };
    })
    .filter((e) => e.status)
    .sort((a, b) => (b.updated_at || "").localeCompare(a.updated_at || ""));

  const counts = { Applied: 0, OA: 0, Interview: 0, Offer: 0 };
  entries.forEach((e) => {
    if (counts[e.status] !== undefined) counts[e.status] += 1;
  });

  el("appsSummary").innerHTML = `
    <span class="pill pill-job">Applied: ${counts.Applied}</span>
    <span class="pill pill-hybrid">OA / Test: ${counts.OA}</span>
    <span class="pill pill-intern">Interview: ${counts.Interview}</span>
    <span class="pill pill-remote">Offer: ${counts.Offer}</span>
  `;

  const list = el("appsList");
  if (!entries.length) {
    list.innerHTML = `<div class="empty-state"><h3>No applications tracked yet</h3><p>Use the <strong>Track</strong> dropdown on any job card to mark it as Applied, OA, Interview, or Offer.</p></div>`;
    return;
  }

  list.innerHTML = entries
    .map(
      (e) => `
    <div class="source-item">
      <div class="source-meta">
        <strong>${escapeHtml(e.company)} — <a href="${escapeHtml(e.url)}" target="_blank" rel="noopener" style="color:var(--link-accent); text-decoration:none;">${escapeHtml(e.title)} ↗</a></strong>
        <span class="hint">${e.platform ? `${escapeHtml(e.platform)} • ` : ""}Updated: ${escapeHtml(formatTime(e.updated_at))}</span>
      </div>
      <div class="source-controls">
        <select class="tracker-select" onchange="setAppStatus('${escapeHtml(e.fp)}', this.value); loadNotices();">
          <option value="Applied" ${e.status === "Applied" ? "selected" : ""}>Applied</option>
          <option value="OA" ${e.status === "OA" ? "selected" : ""}>OA / Test</option>
          <option value="Interview" ${e.status === "Interview" ? "selected" : ""}>Interview</option>
          <option value="Offer" ${e.status === "Offer" ? "selected" : ""}>Offer</option>
        </select>
        <button class="btn btn-sm btn-danger" onclick="setAppStatus('${escapeHtml(e.fp)}', ''); loadNotices();">Remove</button>
      </div>
    </div>`
    )
    .join("");
}

window.copyNoticeLink = async (url) => {
  try {
    await navigator.clipboard.writeText(url);
    showToast("Link copied", "Ready to share with friends.");
  } catch (_) {
    showToast("Copy failed", url);
  }
};

function renderNotices(notices) {
  const feed = el("noticesFeed");
  const tracker = loadTracker();
  el("resultCount").textContent = `Showing ${notices.length} notice(s)`;

  if (!notices.length) {
    feed.innerHTML = `
      <div class="empty-state">
        <h3>No notices match your current filters</h3>
        <p>Click <strong>Scan Now</strong> or adjust your filters / add more sources.</p>
      </div>`;
    return;
  }

  feed.innerHTML = notices
    .map((n) => {
      const typeClass = n.job_type === "Internship" ? "pill-intern" : "pill-job";
      const wmClass = workModeClass(n.work_mode);
      const appStatus = getTrackerStatus(tracker[n.fingerprint]);
      const expBadge =
        n.experience_level === "Fresher"
          ? '<span class="pill pill-remote">Fresher / Entry</span>'
          : "";
      const elig = n.eligibility || "Needs Verification";
      const eligClass =
        elig === "Eligible"
          ? "pill-remote"
          : elig === "Not Eligible"
          ? "pill-onsite"
          : "pill-hybrid";
      const matchPct = n.match_percent ?? 0;
      const matchClass =
        matchPct >= 70 ? "pill-remote" : matchPct >= 40 ? "pill-hybrid" : "pill-platform";
      const reasonsHtml = (n.eligibility_reasons || [])
        .map((r) => `<li>${escapeHtml(r)}</li>`)
        .join("");
      const matchedSkillsTxt = (n.matched_skills || []).length
        ? `Matched: ${n.matched_skills.join(", ")}`
        : "";
      const missingSkillsTxt = (n.missing_skills || []).length
        ? `Missing: ${n.missing_skills.slice(0, 6).join(", ")}`
        : "";
      const waText = encodeURIComponent(`${n.title} @ ${n.company} — ${n.url}`);
      return `
      <article class="notice-card ${n.is_read ? "" : "unread"}" data-id="${n.id}">
        <div class="notice-top">
          <div class="notice-title-wrap">
            <a class="notice-title" href="${escapeHtml(n.url)}" target="_blank" rel="noopener" onclick="markRead(${n.id}, true)">
              ${escapeHtml(n.title)}
            </a>
            <div class="notice-sub">
              <strong>${escapeHtml(n.company)}</strong> • ${escapeHtml(n.location)} • ${escapeHtml(formatTime(n.published_at))}
            </div>
          </div>
          <div class="badges">
            ${n.is_read ? "" : '<span class="pill pill-new">NEW</span>'}
            <span class="pill ${matchClass}" title="Skill & preference match">${matchPct}% Match</span>
            <span class="pill ${eligClass}" title="Eligibility status">${escapeHtml(elig)}</span>
            <span class="pill pill-platform">${escapeHtml(n.platform)}</span>
            <span class="pill ${typeClass}">${escapeHtml(n.job_type)}</span>
            <span class="pill ${wmClass}">${escapeHtml(n.work_mode)}</span>
            ${expBadge}
          </div>
        </div>
        ${n.summary ? `<p class="notice-summary">${escapeHtml(n.summary)}</p>` : ""}
        <details class="elig-details">
          <summary>Eligibility &amp; Match Breakdown (${escapeHtml(elig)} • ${matchPct}% Match)</summary>
          <ul class="elig-reasons">${reasonsHtml}</ul>
          ${matchedSkillsTxt ? `<div class="hint" style="margin-top:4px; color:var(--watched-text);">${escapeHtml(matchedSkillsTxt)}</div>` : ""}
          ${missingSkillsTxt ? `<div class="hint" style="margin-top:2px;">${escapeHtml(missingSkillsTxt)}</div>` : ""}
        </details>
        <div class="notice-actions">
          <div class="notice-actions-left">
            <a class="btn btn-primary btn-sm" href="${escapeHtml(n.url)}" target="_blank" rel="noopener" onclick="markRead(${n.id}, true)">
              Apply / View ↗
            </a>
            ${n.career_url ? `<a class="btn btn-sm" href="${escapeHtml(n.career_url)}" target="_blank" rel="noopener">Career Page ↗</a>` : ""}
            <select class="tracker-select" aria-label="Application status" onchange="setAppStatus('${escapeHtml(n.fingerprint)}', this.value)">
              <option value="" ${appStatus === "" ? "selected" : ""}>Track: None</option>
              <option value="Applied" ${appStatus === "Applied" ? "selected" : ""}>Applied</option>
              <option value="OA" ${appStatus === "OA" ? "selected" : ""}>OA / Test</option>
              <option value="Interview" ${appStatus === "Interview" ? "selected" : ""}>Interview</option>
              <option value="Offer" ${appStatus === "Offer" ? "selected" : ""}>Offer</option>
            </select>
            <button class="btn btn-sm" onclick="openResumeForNotice(${n.id})">Screen Resume</button>
            <button class="btn btn-sm" onclick="markRead(${n.id}, ${!n.is_read})">
              ${n.is_read ? "Mark Unread" : "Mark Read"}
            </button>
            <button class="btn btn-sm" onclick="toggleSave(${n.id}, ${!n.is_saved})">
              ${n.is_saved ? "★ Saved" : "☆ Save"}
            </button>
            <button class="btn btn-sm" onclick="copyNoticeLink('${escapeHtml(n.url)}')" title="Copy job link">Copy</button>
            <a class="btn btn-sm" href="https://wa.me/?text=${waText}" target="_blank" rel="noopener" title="Share on WhatsApp">Share</a>
          </div>
          <div class="notice-actions-right">
            <span class="hint">via ${escapeHtml(n.source_name)}</span>
          </div>
        </div>
      </article>`;
    })
    .join("");
}

function buildPreferenceLinks() {
  const careerKey = el("careerChoiceSelect")?.value || "all";
  const profile = CAREER_PROFILES[careerKey] || CAREER_PROFILES.all;
  const jobType = el("jobTypeFilter")?.value || "All";
  const workMode = el("workModeFilter")?.value || "All";
  const maxAge = parseInt(el("maxAgeFilter")?.value || "2", 10);
  const customSearch = el("searchInput")?.value.trim();

  const parts = [customSearch || profile.query];
  if (jobType !== "All") parts.push(jobType);
  if (workMode !== "All" && workMode !== "Any") parts.push(workMode);
  const fullQuery = parts.join(" ").trim();
  const encodedQuery = encodeURIComponent(fullQuery);

  let slug = profile.slug;
  if (jobType === "Internship") slug += "-internship";
  if (workMode === "Remote") slug = `remote-${slug}`;

  // LinkedIn params: f_TPR=r86400 (24h), r172800 (48h), r604800 (7d)
  const liTime = maxAge <= 1 ? "r86400" : maxAge <= 2 ? "r172800" : "r604800";
  let liParams = `keywords=${encodedQuery}&f_TPR=${liTime}&sortBy=DD`;
  if (workMode === "Remote") liParams += "&f_WT=2";
  else if (workMode === "Hybrid") liParams += "&f_WT=3";
  else if (workMode === "On-site") liParams += "&f_WT=1";
  if (jobType === "Internship") liParams += "&f_E=1";

  const indeedAge = maxAge <= 1 ? 1 : maxAge <= 2 ? 2 : 7;
  const glassdoorAge = maxAge <= 1 ? 1 : maxAge <= 2 ? 3 : 7;

  const links = [
    {
      name: "LinkedIn Live",
      url: `https://www.linkedin.com/jobs/search/?${liParams}`,
    },
    {
      name: "Indeed Live",
      url: `https://in.indeed.com/jobs?q=${encodedQuery}&fromage=${indeedAge}&sort=date`,
    },
    {
      name: "Naukri Live",
      url: `https://www.naukri.com/${slug}-jobs?jobAge=${indeedAge}`,
    },
    {
      name: "Glassdoor Live",
      url: `https://www.glassdoor.co.in/Job/jobs.htm?sc.keyword=${encodedQuery}&fromAge=${glassdoorAge}`,
    },
    {
      name: jobType === "Internship" ? "Internshala Internships" : "Internshala Jobs",
      url:
        jobType === "Internship"
          ? `https://internshala.com/internships/keywords-${encodeURIComponent(profile.label.toLowerCase())}/`
          : `https://internshala.com/jobs/keywords-${encodeURIComponent(profile.label.toLowerCase())}/`,
    },
    {
      name: "Unstop Live",
      url:
        jobType === "Internship"
          ? `https://unstop.com/internships?search=${encodedQuery}`
          : `https://unstop.com/jobs?search=${encodedQuery}`,
    },
    {
      name: "Wellfound",
      url: `https://wellfound.com/jobs`,
    },
  ];

  return { profile, jobType, workMode, maxAge, fullQuery, links };
}

function renderCareerLinksPanel() {
  const panel = el("careerLinksPanel");
  if (!panel) return;
  const { profile, jobType, workMode, maxAge, links } = buildPreferenceLinks();

  const prefTags = [
    `<span class="pill pill-platform">${escapeHtml(profile.label)}</span>`,
    jobType !== "All" ? `<span class="pill pill-intern">${escapeHtml(jobType)}</span>` : "",
    workMode !== "All" ? `<span class="pill ${workModeClass(workMode)}">${escapeHtml(workMode)}</span>` : "",
    `<span class="pill pill-new">Last ${maxAge === 1 ? "24h" : maxAge === 2 ? "48h" : "7d"}</span>`,
  ]
    .filter(Boolean)
    .join("");

  const linksHtml = links
    .map(
      (l) =>
        `<a class="live-link-btn" href="${escapeHtml(l.url)}" target="_blank" rel="noopener">${escapeHtml(l.name)} ↗</a>`
    )
    .join("");

  panel.innerHTML = `
    <div class="career-links-top">
      <div class="career-links-title">
        <strong>Live Links for Your Choice &amp; Preferences</strong>
        <div class="badges">${prefTags}</div>
      </div>
      <div class="quick-pref-pills">
        <button type="button" class="pref-chip ${jobType === "Internship" ? "active" : ""}" onclick="quickPref('jobTypeFilter', 'Internship')">Internship</button>
        <button type="button" class="pref-chip ${jobType === "Job" ? "active" : ""}" onclick="quickPref('jobTypeFilter', 'Job')">Full-time Job</button>
        <button type="button" class="pref-chip ${workMode === "Remote" ? "active" : ""}" onclick="quickPref('workModeFilter', 'Remote')">Remote</button>
        <button type="button" class="pref-chip ${workMode === "Hybrid" ? "active" : ""}" onclick="quickPref('workModeFilter', 'Hybrid')">Hybrid</button>
        <button type="button" class="pref-chip ${workMode === "On-site" ? "active" : ""}" onclick="quickPref('workModeFilter', 'On-site')">On-site</button>
      </div>
    </div>
    <div class="career-links-row">${linksHtml}</div>
  `;
}

window.quickPref = (selectId, value) => {
  const sel = el(selectId);
  if (!sel) return;
  sel.value = sel.value === value ? "All" : value;
  loadNotices();
};

function filterByCareerChoice(notices) {
  const careerKey = el("careerChoiceSelect")?.value || "all";
  if (careerKey === "all") return notices;
  const profile = CAREER_PROFILES[careerKey];
  if (!profile || !profile.keywords.length) return notices;
  return notices.filter((n) => {
    const blob = `${n.title} ${n.summary || ""} ${n.company || ""}`.toLowerCase();
    return profile.keywords.some((kw) => blob.includes(kw));
  });
}

function filterByAppStatus(notices) {
  const wanted = el("appStatusFilter")?.value || "All";
  if (wanted === "All") return notices;
  const tracker = loadTracker();
  return notices.filter((n) => getTrackerStatus(tracker[n.fingerprint]) === wanted);
}

async function loadNotices() {
  renderCareerLinksPanel();
  updateAppsBadge();
  const params = new URLSearchParams({
    search: el("searchInput").value.trim(),
    platform: el("platformFilter").value,
    job_type: el("jobTypeFilter").value,
    work_mode: el("workModeFilter").value,
    experience_level: el("expFilter").value,
    eligibility: el("eligibilityFilter").value,
    profile_filter: el("profileAutoFilter").checked,
    max_age_days: el("maxAgeFilter").value,
    unread_only: el("unreadOnly").checked,
    saved_only: el("savedOnly").checked,
    limit: "60",
  });
  const res = await fetch(`/api/notices?${params.toString()}`);
  const data = await res.json();
  state.notices = filterByAppStatus(filterByCareerChoice(data.notices || []));
  updateStats(data.stats);
  if (data.scan_state?.last_scan_at) {
    el("lastScanText").textContent = `Last scan: ${formatTime(data.scan_state.last_scan_at)}`;
  }
  renderNotices(state.notices);
}

window.markRead = async (id, isRead) => {
  await fetch(`/api/notices/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ is_read: isRead }),
  });
  await loadNotices();
};

window.toggleSave = async (id, isSaved) => {
  await fetch(`/api/notices/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ is_saved: isSaved }),
  });
  await loadNotices();
};

async function loadSources() {
  const res = await fetch("/api/sources");
  const data = await res.json();
  state.sources = data.sources || [];
  const list = el("sourcesList");
  list.innerHTML = state.sources
    .map(
      (s) => `
    <div class="source-item">
      <div class="source-meta">
        <strong>${escapeHtml(s.name)} <span class="pill pill-platform">${escapeHtml(s.platform)}</span></strong>
        <span class="source-url">${escapeHtml(s.url)}</span>
        ${s.career_url ? `<span class="source-url">Career Page: <a href="${escapeHtml(s.career_url)}" target="_blank" rel="noopener">${escapeHtml(s.career_url)} ↗</a></span>` : ""}
        <span class="hint">Status: ${escapeHtml(s.last_status || "Pending")} ${s.last_error ? `• ${escapeHtml(s.last_error)}` : ""}</span>
      </div>
      <div class="source-controls">
        <button class="btn btn-sm" onclick="scanSingleSource(${s.id})">Scan</button>
        <button class="btn btn-sm" onclick="toggleSource(${s.id}, ${!s.enabled})">
          ${s.enabled ? "Enabled" : "Paused"}
        </button>
        <button class="btn btn-sm btn-danger" onclick="deleteSource(${s.id})">Delete</button>
      </div>
    </div>`
    )
    .join("");
}

window.scanSingleSource = async (id) => {
  await fetch("/api/scan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source_id: id }),
  });
  showToast("Source scan started", "Checking for new notices...");
};

window.toggleSource = async (id, enabled) => {
  await fetch(`/api/sources/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ enabled }),
  });
  await loadSources();
};

window.deleteSource = async (id) => {
  await fetch(`/api/sources/${id}`, { method: "DELETE" });
  await loadSources();
};

async function loadQuickCareers() {
  try {
    const res = await fetch("/api/company-careers");
    const data = await res.json();
    const companies = data.companies || [];
    const bar = el("quickCareersBar");
    if (!bar) return;
    const linksHtml = companies
      .map(
        (c) =>
          `<a class="career-chip ${c.is_watched ? "watched" : ""}" href="${escapeHtml(c.career_url)}" target="_blank" rel="noopener" title="Open ${escapeHtml(c.company)} official career page">${escapeHtml(c.company)} ↗</a>`
      )
      .join("");
    bar.innerHTML = `<span class="quick-careers-label">Company Career Pages:</span><div class="quick-careers-list">${linksHtml}</div>`;
  } catch (_) {}
}

async function loadCompanyCareers() {
  const res = await fetch("/api/company-careers");
  const data = await res.json();
  const grid = el("companyCareersGrid");
  grid.innerHTML = (data.companies || [])
    .map(
      (c) => `
    <div class="career-card">
      <div class="career-card-top">
        <strong>${escapeHtml(c.company)}</strong>
        ${
          c.is_watched
            ? '<span class="pill pill-remote">Live Feed Active</span>'
            : c.feed_url
            ? '<span class="pill pill-platform">Feed Available</span>'
            : '<span class="pill pill-platform">Direct Portal</span>'
        }
      </div>
      <div class="career-card-actions">
        <a class="btn btn-primary btn-sm" href="${escapeHtml(c.career_url)}" target="_blank" rel="noopener">
          Open Career Page ↗
        </a>
        ${
          c.feed_url && !c.is_watched
            ? `<button class="btn btn-sm" onclick="watchCompanyFeed('${escapeHtml(c.company)}', '${escapeHtml(c.feed_url)}', '${escapeHtml(c.source_type)}', '${escapeHtml(c.career_url)}')">+ Watch Feed</button>`
            : ""
        }
      </div>
    </div>`
    )
    .join("");
}

window.watchCompanyFeed = async (company, feedUrl, sourceType, careerUrl) => {
  const res = await fetch("/api/sources", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: `${company} Careers`,
      platform: "Company Career",
      source_type: sourceType,
      url: feedUrl,
      career_url: careerUrl,
    }),
  });
  if (res.ok) {
    showToast(`${company} added`, "Scanning for latest roles...");
    await loadCompanyCareers();
    await fetch("/api/scan", { method: "POST" });
  } else {
    showToast("Already watched", `${company} is already in your sources.`);
  }
};

function applyProfileToUI(p) {
  if (!p) return;
  state.profile = p;
  el("profDegree").value = p.degree || "";
  el("profGradYear").value = p.graduation_year || "";
  el("profMarksValue").value = p.marks_value || "";
  el("profMarksType").value = p.marks_type || "CGPA";
  el("profExpYears").value = p.experience_years ?? "0";
  el("profSkills").value = p.skills || "";
  el("profRoles").value = p.preferred_roles || "";
  el("profLocations").value = p.preferred_locations || "";
  el("profWorkMode").value = p.preferred_work_mode || "All";
  el("profAutoFilter").checked = Boolean(p.auto_filter);

  const hasData = Boolean(
    p.degree || p.graduation_year || p.marks_value || p.skills || p.preferred_roles || p.preferred_locations
  );
  el("profileAutoFilter").checked = hasData && Boolean(p.auto_filter);

  // Sync Resume Screener fields to reuse existing component
  if (p.degree && el("resBranch")) el("resBranch").value = p.degree;
  if (p.skills && el("resText") && !el("resText").value.trim()) {
    el("resText").value = `Degree: ${p.degree || ""}\nGraduation Year: ${p.graduation_year || ""}\nMarks: ${p.marks_value || ""} ${p.marks_type || ""}\nSkills: ${p.skills}`;
  }
}

async function loadProfile() {
  let localProf = null;
  try {
    localProf = JSON.parse(localStorage.getItem(PROFILE_KEY) || "null");
  } catch (_) {}

  const res = await fetch("/api/profile");
  const data = await res.json();
  let serverProf = data.profile || {};

  const serverEmpty = !(
    serverProf.degree || serverProf.graduation_year || serverProf.marks_value || serverProf.skills || serverProf.preferred_roles
  );
  if (serverEmpty && localProf) {
    const syncRes = await fetch("/api/profile", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(localProf),
    });
    const synced = await syncRes.json();
    serverProf = synced.profile || localProf;
  }
  applyProfileToUI(serverProf);
}

el("profileBtn").addEventListener("click", async () => {
  await loadProfile();
  el("profileModal").classList.remove("hidden");
});

el("profileForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    degree: el("profDegree").value,
    graduation_year: el("profGradYear").value.trim(),
    marks_value: el("profMarksValue").value.trim(),
    marks_type: el("profMarksType").value,
    experience_years: el("profExpYears").value.trim() || "0",
    skills: el("profSkills").value.trim(),
    preferred_roles: el("profRoles").value.trim(),
    preferred_locations: el("profLocations").value.trim(),
    preferred_work_mode: el("profWorkMode").value,
    auto_filter: el("profAutoFilter").checked,
  };
  try {
    localStorage.setItem(PROFILE_KEY, JSON.stringify(payload));
  } catch (_) {}
  const res = await fetch("/api/profile", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  applyProfileToUI(data.profile || payload);
  el("profileModal").classList.add("hidden");
  showToast("Profile saved", "Jobs updated with eligibility & skill match.");
  await loadNotices();
});

async function loadSettings() {
  const res = await fetch("/api/settings");
  const { settings } = await res.json();
  el("setPollInterval").value = settings.poll_interval_minutes || "15";
  el("setMaxAgeDays").value = settings.max_age_days || "7";
  el("setKeywords").value = settings.keywords_filter || "";
  el("setWorkMode").value = settings.work_mode_filter || "All";
  el("setJobType").value = settings.job_type_filter || "All";
  el("setWebhook").value = settings.webhook_url || "";
  state.soundEnabled = settings.sound_enabled !== "false";
  el("soundBtn").textContent = `Sound: ${state.soundEnabled ? "On" : "Off"}`;
}

function connectSSE() {
  const es = new EventSource("/api/stream");
  const badge = el("liveBadge");
  const text = el("liveText");

  es.addEventListener("connected", (e) => {
    badge.className = "live-badge connected";
    text.textContent = "Live • Connected";
    const data = JSON.parse(e.data);
    updateStats(data.stats);
  });

  es.addEventListener("scan_status", (e) => {
    const data = JSON.parse(e.data);
    if (data.scanning) {
      badge.className = "live-badge scanning";
      text.textContent = "Scanning...";
    } else {
      badge.className = "live-badge connected";
      text.textContent = "Live • Connected";
      if (data.last_scan_at) {
        el("lastScanText").textContent = `Last scan: ${formatTime(data.last_scan_at)}`;
      }
      if (!el("sourcesModal").classList.contains("hidden")) {
        loadSources();
      }
    }
  });

  es.addEventListener("new_notices", (e) => {
    const data = JSON.parse(e.data);
    playBeep();
    showToast(`${data.count} New Notice(s)!`, data.notices[0]?.title || "");
    if (data.notices?.[0]) {
      sendDesktopNotification(data.notices[0]);
    }
    loadNotices();
  });

  es.addEventListener("stats", (e) => {
    updateStats(JSON.parse(e.data));
  });

  es.addEventListener("daily_digest", (e) => {
    const data = JSON.parse(e.data);
    showToast("Daily CareerPulse Digest", data.message);
  });

  es.onerror = () => {
    badge.className = "live-badge connecting";
    text.textContent = "Reconnecting...";
  };
}

// Event Listeners
let searchTimer = null;
el("searchInput").addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadNotices, 180);
});
["careerChoiceSelect", "platformFilter", "jobTypeFilter", "workModeFilter", "expFilter", "appStatusFilter", "eligibilityFilter", "profileAutoFilter", "maxAgeFilter", "unreadOnly", "savedOnly"].forEach((id) => {
  el(id).addEventListener("change", loadNotices);
});

el("applicationsBtn").addEventListener("click", () => {
  renderApplicationsModal();
  el("applicationsModal").classList.remove("hidden");
});

el("scanBtn").addEventListener("click", async () => {
  await fetch("/api/scan", { method: "POST" });
  showToast("Scan started", "Fetching latest notices from all enabled platforms...");
});

el("markAllReadBtn").addEventListener("click", async () => {
  await fetch("/api/notices/mark-all-read", { method: "POST" });
  await loadNotices();
});

el("notifyPermBtn").addEventListener("click", async () => {
  if (!("Notification" in window)) {
    showToast("Not supported", "Your browser does not support desktop notifications.");
    return;
  }
  const perm = await Notification.requestPermission();
  showToast("Desktop Notifications", `Permission: ${perm}`);
});

el("soundBtn").addEventListener("click", async () => {
  state.soundEnabled = !state.soundEnabled;
  el("soundBtn").textContent = `Sound: ${state.soundEnabled ? "On" : "Off"}`;
  await fetch("/api/settings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ sound_enabled: String(state.soundEnabled) }),
  });
});

el("careersBtn").addEventListener("click", async () => {
  await loadCompanyCareers();
  el("careersModal").classList.remove("hidden");
});

const BRANCH_GUIDES = {
  btech: {
    name: "B.Tech / B.E",
    mustHave: ["dsa", "git", "sql", "oops", "problem solving", "project", "internship", "api"],
    tips: [
      "Put 2–3 deployed projects with GitHub/live links and measurable impact (e.g., 'Reduced API latency by 35%').",
      "Highlight DSA / LeetCode / Hackathon rank + core CS subjects (OS, DBMS, CN, OOPS) for technical screening.",
      "Keep resume strictly 1 page, single-column ATS format (no tables/icons) with CGPA clearly listed if >= 7.0.",
    ],
    whereApply: "Company Career Portals, Superset / Campus Placement, LinkedIn Referrals, Unstop Hackathons, Naukri, Wellfound.",
  },
  mtech: {
    name: "M.Tech / M.E",
    mustHave: ["research", "architecture", "system design", "python", "sql", "publication", "optimization"],
    tips: [
      "Lead with your M.Tech thesis/capstone project, architecture decisions, and performance benchmarks.",
      "Emphasize specialization depth (AI/ML, VLSI, Cloud, Security) and any teaching/research assistantship.",
      "Tailor summary to show production-readiness alongside research depth.",
    ],
    whereApply: "R&D Wings (NVIDIA, Qualcomm, Intel, Adobe, Microsoft, IBM), Company Career Portals, LinkedIn, Campus Drives.",
  },
  bca: {
    name: "BCA",
    mustHave: ["html", "css", "javascript", "python", "java", "sql", "react", "git", "project"],
    tips: [
      "Compensate for a 3-year degree by showcasing 3 strong live full-stack/software projects and certifications.",
      "List practical skills first (Languages, Frameworks, Databases, Git) before Education.",
      "Highlight internships, freelance work, or open-source contributions to stand out in ATS.",
    ],
    whereApply: "Startups (Wellfound, Internshala), Service Companies (TCS Smart Hiring, Wipro WILP, Infosys, Accenture), Naukri, Telegram Freshers Channels.",
  },
  mca: {
    name: "MCA",
    mustHave: ["java", "python", "sql", "react", "spring", "node", "git", "rest api", "oops"],
    tips: [
      "Position your MCA degree alongside B.Tech equivalents—highlight end-to-end software development projects.",
      "Include database design (SQL/PostgreSQL/MongoDB), REST APIs, and cloud deployment (AWS/Render/Docker).",
      "Quantify internship/academic project outcomes and include GitHub + live demo links.",
    ],
    whereApply: "Product & Service Portals (TCS, Infosys, Cognizant, Capgemini, Zoho, Freshworks), LinkedIn, Naukri, Superset.",
  },
  bba: {
    name: "BBA",
    mustHave: ["excel", "communication", "analysis", "crm", "presentation", "marketing", "operations", "internship"],
    tips: [
      "Highlight business impact with numbers (e.g., 'Grew campus event footfall by 40%', 'Analyzed 5,000+ sales rows in Excel').",
      "Add tools recruiters search for: MS Excel (Pivot/VLOOKUP), PowerPoint, SQL/Power BI basics, Google Analytics, CRM.",
      "Include leadership in college clubs, case competitions, and sales/marketing/ops internships.",
    ],
    whereApply: "Deloitte, EY, KPMG, PwC, Accenture, Zomato, Swiggy, Flipkart, Unstop Case Competitions, Internshala, LinkedIn.",
  },
  mba: {
    name: "MBA / PGDM",
    mustHave: ["strategy", "excel", "sql", "kpi", "stakeholder", "roi", "financial", "analytics", "product"],
    tips: [
      "Use STAR/XYZ bullets with business metrics: revenue, cost savings, conversion %, CAC/LTV, or process TAT reduction.",
      "Match your specialization keywords (Finance: valuation/DCF; Marketing: GTM/SEO/CRM; Analytics: SQL/Tableau/Power BI; PM: PRD/roadmap).",
      "Place summer internship / live consulting projects right under Summary.",
    ],
    whereApply: "Consulting & Finance (Deloitte, EY, KPMG, PwC, Goldman Sachs, JPMorgan), Product/BizOps (Amazon, Flipkart, Razorpay, CRED), LinkedIn, IIM/Campus Portals.",
  },
  bsc: {
    name: "B.Sc / M.Sc",
    mustHave: ["python", "sql", "statistics", "excel", "data", "analysis", "research"],
    tips: [
      "Highlight analytical/quantitative coursework (Statistics, Linear Algebra, Data Analysis) and Python/SQL/R projects.",
      "Build 2–3 portfolio dashboards or notebooks (Power BI, Tableau, Jupyter) with real datasets.",
      "Apply to Data Analyst, QA, Associate Software, and Research roles.",
    ],
    whereApply: "Analytics & IT Portals (TCS, Infosys, Accenture, Deloitte, Tiger Analytics), Naukri, Internshala, LinkedIn.",
  },
  bcom: {
    name: "B.Com / M.Com",
    mustHave: ["accounting", "excel", "tally", "gst", "reconciliation", "audit", "financial", "reporting"],
    tips: [
      "Highlight TallyPrime, Advanced Excel (Pivot Tables, XLOOKUP, Macros), GST/TDS compliance, and financial reporting.",
      "Mention certifications (NISM, CA/CMA/ACCA levels if any) and audit/accounts internships.",
      "Use crisp action verbs: Reconciled, Audited, Prepared, Automated.",
    ],
    whereApply: "Big 4 (Deloitte, EY, KPMG, PwC), Banking/FinTech (Goldman Sachs, JPMorgan, Razorpay, Paytm), Naukri, Indeed, LinkedIn.",
  },
  other: {
    name: "Other Degree / Diploma",
    mustHave: ["communication", "excel", "project", "internship", "problem solving"],
    tips: [
      "Focus on skills, certifications, and hands-on portfolio projects rather than degree title.",
      "Mirror exact keywords from the job description in your Skills and Experience sections.",
      "Apply early (within 24–48 hours of posting) and reach out to hiring managers on LinkedIn.",
    ],
    whereApply: "LinkedIn, Indeed, Naukri, Internshala, Wellfound, and direct Company Career Pages.",
  },
};

const SKILL_DICTIONARY = [
  "python", "java", "javascript", "typescript", "react", "node", "sql", "mysql", "postgresql", "mongodb",
  "html", "css", "git", "docker", "kubernetes", "aws", "azure", "gcp", "linux", "rest api", "graphql",
  "dsa", "oops", "spring", "django", "flask", "fastapi", "machine learning", "deep learning", "nlp",
  "llm", "genai", "pandas", "numpy", "power bi", "tableau", "excel", "vlookup", "pivot", "tally",
  "gst", "accounting", "audit", "financial", "valuation", "crm", "seo", "marketing", "gtm", "product",
  "agile", "scrum", "jira", "figma", "ui/ux", "testing", "selenium", "playwright", "c++", "c#", ".net",
  "flutter", "android", "ios", "spark", "airflow", "snowflake", "cybersecurity", "networking", "communication",
];

window.openResumeForNotice = (noticeId) => {
  const n = state.notices.find((x) => x.id === noticeId);
  if (n) {
    el("resRole").value = `${n.title} @ ${n.company}`;
    el("resJd").value = `${n.title}\nCompany: ${n.company}\nType: ${n.job_type} (${n.work_mode})\nLocation: ${n.location}\n${n.summary || ""}`;
  }
  el("resumeResult").classList.add("hidden");
  el("resumeModal").classList.remove("hidden");
};

el("resumeBtn").addEventListener("click", () => {
  el("resumeModal").classList.remove("hidden");
});

el("analyzeResumeBtn").addEventListener("click", () => {
  const branchKey = el("resBranch").value;
  const branch = BRANCH_GUIDES[branchKey] || BRANCH_GUIDES.other;
  const role = el("resRole").value.trim() || "Target Role";
  const jd = el("resJd").value.trim().toLowerCase();
  const resume = el("resText").value.trim().toLowerCase();

  const targetSkills = new Set(branch.mustHave);
  SKILL_DICTIONARY.forEach((sk) => {
    if (jd.includes(sk) || role.toLowerCase().includes(sk)) {
      targetSkills.add(sk);
    }
  });

  const matched = [];
  const missing = [];
  targetSkills.forEach((sk) => {
    if (resume.includes(sk)) matched.push(sk);
    else missing.push(sk);
  });

  const score = targetSkills.size ? Math.round((matched.length / targetSkills.size) * 100) : 0;
  const scoreClass = score >= 70 ? "pill-remote" : score >= 40 ? "pill-hybrid" : "pill-onsite";

  const out = el("resumeResult");
  out.innerHTML = `
    <div class="resume-score-row">
      <div>
        <strong>ATS Readiness for ${escapeHtml(branch.name)} → ${escapeHtml(role)}</strong>
        <div class="hint">${matched.length} of ${targetSkills.size} expected keywords found in your resume</div>
      </div>
      <span class="pill ${scoreClass}" style="font-size:0.95rem; padding:6px 14px;">${score}% Match</span>
    </div>
    <div class="resume-cols">
      <div class="resume-box">
        <h4>Keywords to Add to Your Resume</h4>
        <div class="badges">${missing.length ? missing.slice(0, 14).map((m) => `<span class="pill pill-onsite">+ ${escapeHtml(m)}</span>`).join("") : '<span class="pill pill-remote">All key skills matched!</span>'}</div>
      </div>
      <div class="resume-box">
        <h4>Matched in Your Resume</h4>
        <div class="badges">${matched.length ? matched.map((m) => `<span class="pill pill-remote">✓ ${escapeHtml(m)}</span>`).join("") : '<span class="hint">Paste your resume text above to check matches.</span>'}</div>
      </div>
    </div>
    <div class="resume-box">
      <h4>What Changes to Make to Get Shortlisted (${escapeHtml(branch.name)})</h4>
      <ul class="resume-tips">${branch.tips.map((t) => `<li>${escapeHtml(t)}</li>`).join("")}</ul>
    </div>
    <div class="resume-box">
      <h4>How &amp; Where to Apply</h4>
      <p class="hint" style="font-size:0.84rem; color:var(--text);">
        <strong>Best Portals:</strong> ${escapeHtml(branch.whereApply)}
      </p>
      <p class="hint" style="margin-top:6px;">
        <strong>How to Apply Smartly:</strong> 1) Update your Skills &amp; Top Project to include the missing keywords above. 2) Apply within 24–48 hours on the company's official career page. 3) Message 2–3 employees/recruiters on LinkedIn from that company with your updated 1-page PDF resume and Job ID.
      </p>
    </div>
  `;
  out.classList.remove("hidden");
});

el("sourcesBtn").addEventListener("click", async () => {
  await loadSources();
  el("sourcesModal").classList.remove("hidden");
});

el("settingsBtn").addEventListener("click", async () => {
  await loadSettings();
  el("settingsModal").classList.remove("hidden");
});

document.querySelectorAll("[data-close]").forEach((btn) => {
  btn.addEventListener("click", () => {
    el(btn.dataset.close).classList.add("hidden");
  });
});

el("addSourceForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const res = await fetch("/api/sources", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: el("srcName").value,
      platform: el("srcPlatform").value,
      source_type: el("srcType").value,
      url: el("srcUrl").value,
      career_url: el("srcCareerUrl").value,
      keywords: el("srcKeywords").value,
    }),
  });
  if (res.ok) {
    el("addSourceForm").reset();
    await loadSources();
    showToast("Source added", "Click Scan to fetch notices immediately.");
  } else {
    const err = await res.json();
    showToast("Could not add source", err.error || "Unknown error");
  }
});

el("settingsForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  await fetch("/api/settings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      poll_interval_minutes: el("setPollInterval").value,
      max_age_days: el("setMaxAgeDays").value,
      keywords_filter: el("setKeywords").value,
      work_mode_filter: el("setWorkMode").value,
      job_type_filter: el("setJobType").value,
      webhook_url: el("setWebhook").value,
    }),
  });
  el("settingsModal").classList.add("hidden");
  showToast("Settings saved", "Filters & schedule updated.");
  await loadNotices();
});

el("resetFiltersBtn").addEventListener("click", () => {
  el("careerChoiceSelect").value = "all";
  el("searchInput").value = "";
  el("platformFilter").value = "All";
  el("jobTypeFilter").value = "All";
  el("workModeFilter").value = "All";
  el("expFilter").value = "All";
  el("appStatusFilter").value = "All";
  el("eligibilityFilter").value = "All";
  el("profileAutoFilter").checked = false;
  el("maxAgeFilter").value = "2";
  el("unreadOnly").checked = false;
  el("savedOnly").checked = false;
  document.querySelectorAll(".stat-card").forEach((c) => c.classList.remove("active-stat"));
  loadNotices();
  showToast("Filters reset", "Showing all live updates from the last 48 hours.");
});

document.querySelectorAll(".stat-card[data-stat-filter]").forEach((card) => {
  card.addEventListener("click", () => {
    const mode = card.dataset.statFilter;
    document.querySelectorAll(".stat-card").forEach((c) => c.classList.remove("active-stat"));
    card.classList.add("active-stat");
    if (mode === "unread") {
      el("unreadOnly").checked = !el("unreadOnly").checked;
    } else if (mode === "today") {
      el("maxAgeFilter").value = "1";
    } else if (mode === "internships") {
      el("jobTypeFilter").value = el("jobTypeFilter").value === "Internship" ? "All" : "Internship";
    } else if (mode === "remote") {
      el("workModeFilter").value = el("workModeFilter").value === "Remote" ? "All" : "Remote";
    } else if (mode === "saved") {
      el("savedOnly").checked = !el("savedOnly").checked;
    }
    loadNotices();
  });
});

el("resBranch").addEventListener("change", () => {
  if (!el("resumeResult").classList.contains("hidden")) {
    el("analyzeResumeBtn").click();
  }
});

// Boot
initTheme();
connectSSE();
loadSettings();
loadQuickCareers();
loadProfile().then(() => loadNotices());
