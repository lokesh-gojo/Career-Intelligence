// Global State & Cloud API Resolver
let allSkillsList = [];
let selectedSkills = new Set(["Python", "SQL", "Excel"]);
let currentEvalResult = null;
let currentSalaryEstimate = null;
let skillsChartInstance = null;
let industryChartInstance = null;
let currentJobPage = 1;
let debounceTimeout = null;

let activeExpTier = "All Tiers";
let activeCityFilter = "";
let activeRoleFilter = "";
let activePortalFilter = "";

let savedJobIds = new Set();
let myApplications = [];
let practisedSkills = new Set();

const DEFAULT_CLOUD_API = "https://career-intelligence-fg5a.onrender.com";
const FALLBACK_CLOUD_API = "https://br-restless-heart-beqasqu5-api.compute.c-9.us-east-2.aws.neon.tech";

function isBackendOriginHost() {
  const host = (window.location.hostname || "").toLowerCase();
  return (
    host === "localhost" ||
    host === "127.0.0.1" ||
    host === "0.0.0.0" ||
    host.endsWith(".onrender.com") ||
    host.endsWith(".run.app") ||
    host.endsWith(".railway.app") ||
    host.endsWith(".fly.dev")
  );
}

function resolveApiBase() {
  const params = new URLSearchParams(window.location.search);
  const queryApi = params.get("api") || params.get("backend");
  if (queryApi) {
    const cleaned = queryApi.replace(/\/+$/, "");
    localStorage.setItem("meylo_api_base", cleaned);
    return cleaned;
  }
  if (window.MEYLO_API_BASE) {
    return String(window.MEYLO_API_BASE).replace(/\/+$/, "");
  }
  const stored = localStorage.getItem("meylo_api_base");
  if (
    stored &&
    !stored.includes("career-intelligence-api.onrender.com") &&
    !stored.includes("br-restless-heart-beqasqu5-api")
  ) {
    return stored.replace(/\/+$/, "");
  }
  return isBackendOriginHost() ? "" : DEFAULT_CLOUD_API;
}

let API_BASE = resolveApiBase();

function apiUrl(path) {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return API_BASE ? `${API_BASE}${normalizedPath}` : normalizedPath;
}

async function apiFetch(path, options = {}) {
  return fetch(apiUrl(path), options);
}

function openBackendConfigModal() {
  const modal = document.getElementById("backendConfigModal");
  const input = document.getElementById("backendUrlInput");
  if (input) input.value = API_BASE;
  if (modal) modal.classList.remove("hidden");
}

function closeBackendConfigModal() {
  const modal = document.getElementById("backendConfigModal");
  if (modal) modal.classList.add("hidden");
}

async function saveBackendUrl() {
  const input = document.getElementById("backendUrlInput");
  const val = (input?.value || "").trim().replace(/\/+$/, "");
  if (val) {
    localStorage.setItem("meylo_api_base", val);
    API_BASE = val;
  } else {
    localStorage.removeItem("meylo_api_base");
    API_BASE = resolveApiBase();
  }
  closeBackendConfigModal();
  await verifyCloudConnection();
  await reloadAllViews();
}

async function resetBackendUrl() {
  localStorage.removeItem("meylo_api_base");
  API_BASE = resolveApiBase();
  const input = document.getElementById("backendUrlInput");
  if (input) input.value = "";
  closeBackendConfigModal();
  await verifyCloudConnection();
  await reloadAllViews();
}

async function verifyCloudConnection() {
  const sidebarDb = document.getElementById("sidebarDbStatus");
  if (sidebarDb) {
    sidebarDb.className = "text-slate-600 font-semibold flex items-center gap-1.5";
    sidebarDb.innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-blue-500 animate-pulse"></span> Connecting...`;
  }
  const probe = async (baseUrl) => {
    const target = baseUrl ? `${baseUrl}/api/health` : "/api/health";
    const res = await fetch(target);
    if (!res.ok) throw new Error("Backend unreachable");
    return res.json();
  };

  try {
    const data = await probe(API_BASE);
    const isNeon = Boolean(data.neon_connected);
    if (sidebarDb) {
      sidebarDb.className = "text-emerald-700 font-semibold flex items-center gap-1.5";
      sidebarDb.innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span> ${isNeon ? "Neon Live" : "Online"}`;
    }
  } catch (err) {
    if (!isBackendOriginHost() && API_BASE !== FALLBACK_CLOUD_API) {
      try {
        const fbData = await probe(FALLBACK_CLOUD_API);
        API_BASE = FALLBACK_CLOUD_API;
        const isNeon = Boolean(fbData.neon_connected);
        if (sidebarDb) {
          sidebarDb.className = "text-emerald-700 font-semibold flex items-center gap-1.5";
          sidebarDb.innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span> ${isNeon ? "Neon Live" : "Online"}`;
        }
        return;
      } catch (_) {
        // Fallback also unreachable
      }
    }
    if (sidebarDb) {
      sidebarDb.className = "text-amber-700 font-semibold flex items-center gap-1.5";
      sidebarDb.innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-amber-500"></span> Offline`;
    }
  }
}

const loadedViews = {
  market: false,
  jobs: false,
  tracker: false,
  diagnostic: false,
  roadmap: false,
  placement: false,
  academic: false,
  reports: false,
};

function invalidateLazyViews() {
  loadedViews.jobs = false;
  loadedViews.diagnostic = false;
  loadedViews.roadmap = false;
  loadedViews.placement = false;
  loadedViews.reports = false;
}

function applySidebarHealth(data) {
  const sidebarDb = document.getElementById("sidebarDbStatus");
  const isNeon = Boolean(data?.neon_connected);
  if (sidebarDb) {
    sidebarDb.className = "text-emerald-700 font-semibold flex items-center gap-1.5";
    sidebarDb.innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span> ${isNeon ? "Neon Live" : "Online"}`;
  }
}

function applyFiltersData(data) {
  if (!data) return;
  const roleSelect = document.getElementById("filterRole");
  const diagRole = document.getElementById("diagRole");
  roleSelect.innerHTML = '<option value="All Roles">All Roles</option>';
  diagRole.innerHTML = "";

  (data.roles || []).forEach(r => {
    roleSelect.add(new Option(r, r));
    diagRole.add(new Option(r, r));
  });

  if ((data.roles || []).includes("Data Analyst")) {
    diagRole.value = "Data Analyst";
  }

  const locSelect = document.getElementById("filterLocation");
  locSelect.innerHTML = '<option value="All Locations">All Locations</option>';
  (data.locations || []).forEach(l => locSelect.add(new Option(l, l)));

  const srcSelect = document.getElementById("filterSource");
  srcSelect.innerHTML = '<option value="All Sources (Real-World & Live)">All Sources (Real-World & Live)</option>';
  (data.sources || []).forEach(s => srcSelect.add(new Option(s, s)));

  allSkillsList = data.all_skills || [];
  renderSkillsCloud();
}

function applyKpisData(kpis) {
  if (!kpis) return;
  document.getElementById("kpiJobs").innerText = (kpis.total_jobs ?? 0).toLocaleString();
  document.getElementById("kpiCompanies").innerText = (kpis.total_companies ?? 0).toLocaleString();
  document.getElementById("kpiRoles").innerText = kpis.total_roles ?? 0;
  document.getElementById("kpiSalary").innerText = `${kpis.avg_salary_lpa ?? 0} LPA`;
  document.getElementById("kpiDisclosure").innerText = `${kpis.salary_disclosure_rate_pct ?? 0}%`;
  document.getElementById("sidebarSla").innerText = `${kpis.query_latency_ms ?? 0} ms`;
}

async function bootstrapDashboard() {
  const sidebarDb = document.getElementById("sidebarDbStatus");
  if (sidebarDb) {
    sidebarDb.className = "text-slate-600 font-semibold flex items-center gap-1.5";
    sidebarDb.innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-blue-500 animate-pulse"></span> Connecting...`;
  }

  const tryBootstrap = async (baseUrl) => {
    const target = baseUrl ? `${baseUrl}/api/bootstrap` : "/api/bootstrap";
    const res = await fetch(target);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  };

  try {
    let payload;
    try {
      payload = await tryBootstrap(API_BASE);
    } catch (err) {
      if (!isBackendOriginHost() && API_BASE !== FALLBACK_CLOUD_API) {
        payload = await tryBootstrap(FALLBACK_CLOUD_API);
        API_BASE = FALLBACK_CLOUD_API;
      } else {
        throw err;
      }
    }
    applySidebarHealth(payload.health);
    applyFiltersData(payload.filters);
    applyKpisData(payload.kpis);
    renderCharts(payload.trends);
    renderTables(payload.trends);
    loadedViews.market = true;
    loadMyApplications();
  } catch (err) {
    // Fallback to legacy individual endpoints if an older backend doesn't have /api/bootstrap yet
    await verifyCloudConnection();
    await Promise.all([loadFilterOptions(), loadMarketData(), loadMyApplications()]);
  }
}

async function reloadAllViews() {
  invalidateLazyViews();
  await bootstrapDashboard();
}

// Initialize on DOM Ready
document.addEventListener("DOMContentLoaded", () => {
  bootstrapDashboard();
});

// View Navigation Switcher (Lazy-loads hidden tabs on demand)
function switchView(viewId) {
  const views = ["market", "jobs", "tracker", "diagnostic", "roadmap", "placement", "academic", "reports"];
  views.forEach(v => {
    const el = document.getElementById(`view-${v}`);
    const navBtn = document.getElementById(`nav-${v}`);
    if (v === viewId) {
      if (el) el.classList.remove("hidden");
      if (navBtn) navBtn.classList.add("nav-item-active");
    } else {
      if (el) el.classList.add("hidden");
      if (navBtn) navBtn.classList.remove("nav-item-active");
    }
  });

  // Breadcrumb updates
  const titles = {
    market: ["Job Market Intelligence", "Descriptive Analytics & Market Trends"],
    jobs: ["Startup Discovery & Openings", "Verified Freshers & Internships in Coimbatore, Chennai & Bengaluru"],
    tracker: ["Student Application Tracker", "Follow-Through Pipeline: Saved → Applied → Interview → Offer"],
    diagnostic: ["Skill Gap Diagnostic", "AI Resume Parser & Role Coverage Evaluator"],
    roadmap: ["Actionable Learning Roadmap", "Prioritized Mini-Projects & Free Courses"],
    placement: ["Recruiter & Placement Portal", "Direct Startup Submissions & Placement Skill Demand Intelligence"],
    academic: ["Project Architecture & Defense", "System Specification, Mathematical Models & Technical Guide"],
    reports: ["Reports & Audit Logs", "Official PDF/CSV Exports & Ingestion Audit"]
  };
  const meta = titles[viewId] || ["Career Intelligence", "System Dashboard"];
  document.getElementById("viewTitle").innerText = meta[0];
  document.getElementById("viewBreadcrumb").innerText = meta[1];

  if (viewId === "jobs" && !loadedViews.jobs) {
    loadedViews.jobs = true;
    searchJobs(1);
  } else if (viewId === "tracker") {
    loadMyApplications();
  } else if ((viewId === "diagnostic" || viewId === "roadmap") && !loadedViews.diagnostic) {
    loadedViews.diagnostic = true;
    loadedViews.roadmap = true;
    runDiagnostic();
  } else if (viewId === "placement" && !loadedViews.placement) {
    loadedViews.placement = true;
    loadPlacementReport();
  } else if (viewId === "academic" && !loadedViews.academic) {
    loadedViews.academic = true;
    loadAcademicDocs();
  } else if (viewId === "reports" && !loadedViews.reports) {
    loadedViews.reports = true;
    loadAuditLogs();
  }
}

// 1. Load Filter Options
async function loadFilterOptions() {
  try {
    const res = await apiFetch("/api/filters");
    applyFiltersData(await res.json());
  } catch (err) {
    console.error("Filter loading error:", err);
  }
}

// 2. Render Interactive Skills Cloud
function renderSkillsCloud() {
  const container = document.getElementById("skillsCloud");
  if (!container) return;
  container.innerHTML = "";
  allSkillsList.forEach(skill => {
    const isSel = selectedSkills.has(skill);
    const chip = document.createElement("button");
    chip.className = `skill-chip text-xs px-3 py-1.5 rounded-full border transition font-medium flex items-center gap-1.5 ${
      isSel 
        ? "selected bg-blue-600 border-blue-600 text-white shadow-sm" 
        : "bg-slate-100 border-slate-200 text-slate-700 hover:bg-slate-200/70 hover:border-slate-300"
    }`;
    chip.innerHTML = `${isSel ? '<i class="fa-solid fa-check text-[10px]"></i>' : '<i class="fa-solid fa-plus text-[10px] text-slate-400"></i>'} ${skill}`;
    chip.onclick = () => {
      if (selectedSkills.has(skill)) {
        selectedSkills.delete(skill);
      } else {
        selectedSkills.add(skill);
      }
      renderSkillsCloud();
      loadedViews.diagnostic = true;
      loadedViews.roadmap = true;
      runDiagnostic();
      const jobsView = document.getElementById("view-jobs");
      if (jobsView && !jobsView.classList.contains("hidden")) {
        searchJobs(1);
      } else {
        loadedViews.jobs = false;
      }
    };
    container.appendChild(chip);
  });
}

function setPreset(skillsArr) {
  selectedSkills = new Set(skillsArr);
  renderSkillsCloud();
  loadedViews.diagnostic = true;
  loadedViews.roadmap = true;
  runDiagnostic();
  const jobsView = document.getElementById("view-jobs");
  if (jobsView && !jobsView.classList.contains("hidden")) {
    searchJobs(1);
  } else {
    loadedViews.jobs = false;
  }
}

// 3. Load Market Data (KPIs + Visualizations)
async function loadMarketData() {
  const role = document.getElementById("filterRole").value;
  const location = document.getElementById("filterLocation").value;
  const source = document.getElementById("filterSource").value;

  const params = new URLSearchParams();
  if (role && role !== "All Roles") params.append("role", role);
  if (location && location !== "All Locations") params.append("location", location);
  if (source && source !== "All Sources (Real-World & Live)") params.append("source", source);

  try {
    const qs = params.toString();
    const [kpiRes, trendRes] = await Promise.all([
      apiFetch(`/api/kpis?${qs}`),
      apiFetch(`/api/market-trends?${qs}`)
    ]);
    const [kpis, trends] = await Promise.all([kpiRes.json(), trendRes.json()]);
    applyKpisData(kpis);
    renderCharts(trends);
    renderTables(trends);
  } catch (err) {
    console.error("Market data error:", err);
  }
}

function renderCharts(trends) {
  const ctxSkills = document.getElementById("skillsChart").getContext("2d");
  const skillLabels = trends.skills_demand.map(s => s.skill_name);
  const skillValues = trends.skills_demand.map(s => s.demand_pct);
  const skillCounts = trends.skills_demand.map(s => s.postings_count);
  const sampleTotal = trends.skills_demand.length > 0 ? (trends.skills_demand[0].sample_total || 45) : 45;

  if (skillsChartInstance) skillsChartInstance.destroy();
  skillsChartInstance = new Chart(ctxSkills, {
    type: "bar",
    data: {
      labels: skillLabels,
      datasets: [{
        label: "Market Demand (%)",
        data: skillValues,
        backgroundColor: "rgba(37, 99, 235, 0.85)",
        hoverBackgroundColor: "rgba(29, 78, 216, 1)",
        borderColor: "#1D4ED8",
        borderWidth: 1,
        borderRadius: 6
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      onClick: (e, elements) => {
        if (elements.length > 0) {
          const index = elements[0].index;
          const clickedSkill = skillLabels[index];
          openSkillDrilldown(clickedSkill);
        }
      },
      plugins: { 
        legend: { display: false },
        tooltip: {
          backgroundColor: "#0F172A",
          titleColor: "#FFFFFF",
          bodyColor: "#E2E8F0",
          borderColor: "#334155",
          borderWidth: 1,
          padding: 10,
          callbacks: {
            label: (ctx) => {
              const val = ctx.raw;
              const count = skillCounts[ctx.dataIndex] || 0;
              return `${count} of ${sampleTotal} openings (${val}%) — Click to inspect`;
            }
          }
        }
      },
      scales: {
        x: { grid: { display: false }, ticks: { color: "#475569", font: { weight: "500" } } },
        y: { grid: { color: "rgba(148, 163, 184, 0.2)" }, ticks: { color: "#475569", callback: v => v + "%" }, beginAtZero: true }
      }
    }
  });

  // Industry Doughnut
  const ctxInd = document.getElementById("industryChart").getContext("2d");
  const indLabels = trends.industry_distribution.map(i => i.industry);
  const indValues = trends.industry_distribution.map(i => i.job_count);

  if (industryChartInstance) industryChartInstance.destroy();
  industryChartInstance = new Chart(ctxInd, {
    type: "doughnut",
    data: {
      labels: indLabels,
      datasets: [{
        data: indValues,
        backgroundColor: ["#2563EB", "#0D9488", "#4F46E5", "#0284C7", "#D97706", "#64748B"],
        borderWidth: 2,
        borderColor: "#FFFFFF"
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { position: "bottom", labels: { color: "#475569", boxWidth: 10, font: { size: 10 } } },
        tooltip: {
          backgroundColor: "#0F172A",
          titleColor: "#FFFFFF",
          bodyColor: "#E2E8F0",
          borderColor: "#334155",
          borderWidth: 1
        }
      },
      cutout: "68%"
    }
  });
}

function renderTables(trends) {
  const locBody = document.getElementById("locationTableBody");
  locBody.innerHTML = trends.location_distribution.slice(0, 7).map(l => `
    <tr class="hover:bg-slate-50 transition">
      <td class="p-2.5 font-semibold text-slate-900">${l.location}</td>
      <td class="p-2.5 text-slate-700 font-mono-code">${l.job_count.toLocaleString()}</td>
      <td class="p-2.5 text-blue-600 font-semibold font-mono-code">${l.avg_salary_lpa} LPA</td>
    </tr>
  `).join("");

  const compBody = document.getElementById("companyTableBody");
  compBody.innerHTML = trends.top_companies.slice(0, 7).map(c => `
    <tr class="hover:bg-slate-50 transition">
      <td class="p-2.5 font-semibold text-slate-900">${c.company_name}</td>
      <td class="p-2.5 text-slate-500">${c.industry}</td>
      <td class="p-2.5 font-semibold text-emerald-600 font-mono-code">${c.open_roles}</td>
      <td class="p-2.5 text-blue-600 font-semibold font-mono-code">${c.avg_offered_salary_lpa} LPA</td>
    </tr>
  `).join("");
}

// 4. Clickable Skill Demand Drilldown
async function openSkillDrilldown(skillName) {
  const role = document.getElementById("filterRole").value || "All Roles";
  const location = document.getElementById("filterLocation").value || "All Locations";
  const source = document.getElementById("filterSource").value || "All Sources (Real-World & Live)";

  const params = new URLSearchParams({ skill: skillName, limit: 20 });
  if (role !== "All Roles") params.append("role", role);
  if (location !== "All Locations") params.append("location", location);
  if (source !== "All Sources (Real-World & Live)") params.append("source", source);

  try {
    const res = await apiFetch(`/api/skills/drilldown-jobs?${params.toString()}`);
    const data = await res.json();

    document.getElementById("drilldownTitle").innerText = `${data.skill} Demand Drilldown`;
    const locTxt = location !== "All Locations" ? `in ${location}` : "across active regions";
    document.getElementById("drilldownSubtitle").innerText = `${data.count} verified startup openings require or prefer ${data.skill} ${locTxt}`;
    document.getElementById("drilldownFooterCount").innerText = `Query executed in ${data.query_latency_ms} ms`;

    const list = document.getElementById("drilldownJobsList");
    if (!data.jobs.length) {
      list.innerHTML = `<div class="p-6 text-center text-slate-500">No openings currently require ${data.skill} under active filters.</div>`;
    } else {
      list.innerHTML = data.jobs.map(j => {
        const applyBtn = j.application_url 
          ? `<button onclick="applyOnCompanySite('${j.job_id}', '${j.application_url}')" class="bg-blue-600 hover:bg-blue-700 text-white font-semibold px-3 py-1.5 rounded-md text-xs transition flex items-center gap-1.5 shadow-sm">
               <span>Apply on Company Site</span> <i class="fa-solid fa-arrow-up-right-from-square text-[10px]"></i>
             </button>`
          : `<span class="text-[10px] text-slate-500 font-mono-code">Internal Listing</span>`;

        const isSaved = savedJobIds.has(j.job_id);
        const saveBtn = `<button onclick="saveJobForStudent('${j.job_id}')" class="px-2.5 py-1.5 rounded-md text-xs font-medium border ${isSaved ? 'bg-blue-50 border-blue-300 text-blue-700' : 'bg-white border-slate-300 text-slate-700 hover:bg-slate-50'}">
          <i class="fa-solid ${isSaved ? 'fa-bookmark text-blue-600' : 'fa-bookmark text-slate-400'}"></i> ${isSaved ? 'Saved' : 'Save'}
        </button>`;

        return `
          <div class="p-3.5 rounded-lg bg-slate-50 border border-slate-200 hover:border-blue-300 space-y-2 transition">
            <div class="flex items-start justify-between gap-2">
              <div>
                <h5 class="font-bold text-sm text-slate-900">${j.job_title}</h5>
                <span class="text-xs text-blue-600 font-semibold">${j.company_name}</span>
                <span class="text-[11px] text-slate-500 ml-2"><i class="fa-solid fa-location-dot mr-1"></i>${j.location} (${j.work_mode || 'In-Office'})</span>
              </div>
              <span class="text-xs font-mono-code font-bold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded">
                ${j.salary_avg_lpa ? j.salary_avg_lpa + ' LPA' : 'Disclosed on Request'}
              </span>
            </div>
            <div class="flex flex-wrap items-center gap-2 text-[11px] text-slate-600">
              <span class="bg-white px-2 py-0.5 rounded border border-slate-200"><i class="fa-solid fa-user-graduate mr-1 text-blue-600"></i>${j.eligibility_degree || 'B.E/B.Tech/B.Sc'}</span>
              <span class="bg-white px-2 py-0.5 rounded border border-slate-200"><i class="fa-solid fa-calendar mr-1 text-slate-500"></i>${j.graduation_year || '2024-2026 Batch'}</span>
              <span class="text-emerald-700 font-semibold"><i class="fa-solid fa-check mr-1"></i>Verified: ${j.last_checked_date || '2026-11-28'}</span>
            </div>
            <div class="pt-2 border-t border-slate-200 flex items-center justify-between">
              <span class="text-[10px] text-slate-600 font-mono-code">Employer Skill Label: <b class="text-slate-900">${j.original_phrase || data.skill}</b> (${j.skill_type || 'Required'})</span>
              <div class="flex items-center gap-2">
                ${saveBtn}
                ${applyBtn}
              </div>
            </div>
          </div>
        `;
      }).join("");
    }

    document.getElementById("skillDrilldownModal").classList.remove("hidden");
  } catch (err) {
    console.error("Drilldown error:", err);
  }
}

function closeSkillDrilldown() {
  document.getElementById("skillDrilldownModal").classList.add("hidden");
}

// 5. Regional Hub & Filter Helpers
function filterByQuickLocation(loc) {
  const locSelect = document.getElementById("filterLocation");
  if (loc === "All Locations") {
    locSelect.value = "All Locations";
  } else {
    for (let opt of locSelect.options) {
      if (opt.value.toLowerCase().includes(loc.toLowerCase())) {
        locSelect.value = opt.value;
        break;
      }
    }
  }
  loadMarketData();
  const searchInput = document.getElementById("jobSearchInput");
  if (searchInput) {
    searchInput.value = (loc !== "All Locations") ? loc : "";
    searchJobs(1);
  }
}

function filterByExpTier(tier) {
  activeExpTier = tier;
  ["tier-all", "tier-fresher", "tier-intern"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.classList.remove("ring-2", "ring-blue-600");
  });
  if (tier === "All Tiers") document.getElementById("tier-all")?.classList.add("ring-2", "ring-blue-600");
  if (tier === "Fresher / Entry") document.getElementById("tier-fresher")?.classList.add("ring-2", "ring-blue-600");
  if (tier === "Internship") document.getElementById("tier-intern")?.classList.add("ring-2", "ring-blue-600");
  searchJobs(1);
}

function filterJobsByCity(city) {
  activeCityFilter = city;
  const searchInput = document.getElementById("jobSearchInput");
  if (searchInput) {
    searchInput.value = city;
  }
  searchJobs(1);
}

function filterJobsByRole(role) {
  activeRoleFilter = role;
  const searchInput = document.getElementById("jobSearchInput");
  if (searchInput) {
    searchInput.value = role;
  }
  searchJobs(1);
}

function filterByPortal(portal) {
  activePortalFilter = portal;
  const searchInput = document.getElementById("jobSearchInput");
  if (searchInput) {
    searchInput.value = portal;
  }
  searchJobs(1);
}

// 6. Live Job Search (Fresher, Startups & Job-Level Match)
function debounceJobSearch() {
  clearTimeout(debounceTimeout);
  debounceTimeout = setTimeout(() => searchJobs(1), 300);
}

async function searchJobs(page = 1) {
  currentJobPage = page;
  const q = document.getElementById("jobSearchInput").value || "";
  const role = document.getElementById("filterRole").value || "All Roles";
  const location = document.getElementById("filterLocation").value || "All Locations";
  const source = document.getElementById("filterSource").value || "All Sources (Real-World & Live)";

  const params = new URLSearchParams({ page: page, page_size: 10 });
  if (q.trim()) params.append("q", q.trim());
  if (role !== "All Roles") params.append("role", role);
  if (location !== "All Locations") params.append("location", location);
  if (source !== "All Sources (Real-World & Live)") params.append("source", source);
  if (activeExpTier !== "All Tiers") params.append("experience_tier", activeExpTier);

  if (selectedSkills.size > 0) {
    params.append("user_skills", Array.from(selectedSkills).join(","));
  }

  try {
    const res = await apiFetch(`/api/jobs/search?${params.toString()}`);
    const data = await res.json();
    renderJobResults(data);
  } catch (err) {
    console.error("Job search error:", err);
  }
}

function renderJobResults(data) {
  document.getElementById("jobsCountBadge").innerText = `Showing ${data.jobs.length} of ${data.total.toLocaleString()} active openings`;
  document.getElementById("jobsLatencyBadge").innerText = `Query SLA: ${data.query_latency_ms} ms`;
  document.getElementById("pageIndicator").innerText = `Page ${data.page} of ${Math.max(1, data.total_pages)}`;
  
  document.getElementById("btnPrevPage").disabled = data.page <= 1;
  document.getElementById("btnNextPage").disabled = data.page >= data.total_pages;

  const container = document.getElementById("jobResultsContainer");
  if (!data.jobs.length) {
    container.innerHTML = '<div class="col-span-2 glass-card p-8 text-center text-slate-500">No matching startup listings found. Try clearing keywords or filters.</div>';
    return;
  }

  container.innerHTML = data.jobs.map(j => {
    let matchSection = "";
    if (j.job_match && j.job_match.has_required_skills && j.job_match.match_pct !== null) {
      const matchPct = j.job_match.match_pct;
      const matched = j.job_match.matched_required.join(", ") || "None";
      const missing = j.job_match.missing_required.join(", ") || "None";
      const pref = j.job_match.matched_preferred.concat(j.job_match.missing_preferred).join(", ");

      matchSection = `
        <div class="bg-slate-50 p-2.5 rounded-lg border border-slate-200 space-y-1.5 text-xs">
          <div class="flex items-center justify-between">
            <span class="font-bold text-slate-800 flex items-center gap-1.5">
              <i class="fa-solid fa-bullseye text-blue-600"></i> ${j.job_match.badge_label}
            </span>
            <span class="font-mono-code font-bold ${matchPct >= 60 ? 'text-emerald-600' : 'text-amber-600'}">${matchPct}%</span>
          </div>
          <div class="text-[11px] space-y-0.5">
            <div><span class="text-emerald-700 font-semibold">Matched:</span> <span class="text-slate-700">${matched}</span></div>
            <div><span class="text-amber-700 font-semibold">Missing:</span> <span class="text-slate-700">${missing}</span></div>
            ${pref ? `<div><span class="text-slate-500 font-semibold">Preferred:</span> <span class="text-slate-600">${pref}</span></div>` : ''}
          </div>
        </div>
      `;
    } else {
      matchSection = `
        <div class="bg-slate-50 p-2 rounded-lg border border-slate-200 text-xs text-slate-500 flex items-center justify-between">
          <span><i class="fa-solid fa-circle-info mr-1 text-slate-400"></i> Required skills unavailable</span>
          <span class="text-[10px] text-slate-400 font-mono-code">General Posting</span>
        </div>
      `;
    }

    const applyBtn = j.application_url
      ? `<button onclick="applyOnCompanySite('${j.job_id}', '${j.application_url}')" class="bg-blue-600 hover:bg-blue-700 text-white font-semibold text-xs px-3.5 py-1.5 rounded-lg shadow-sm transition flex items-center gap-1.5">
           <span>Apply on Company Site</span> <i class="fa-solid fa-arrow-up-right-from-square text-[10px]"></i>
         </button>`
      : `<span class="text-[10px] text-slate-500 font-mono-code">Internal Candidate Feed</span>`;

    const isSaved = savedJobIds.has(j.job_id);
    const saveBtn = `
      <button onclick="saveJobForStudent('${j.job_id}')" class="px-3 py-1.5 rounded-lg text-xs font-semibold border transition flex items-center gap-1.5 ${
        isSaved 
          ? 'bg-blue-50 border-blue-300 text-blue-700' 
          : 'bg-white border-slate-300 text-slate-700 hover:bg-slate-50'
      }">
        <i class="fa-solid ${isSaved ? 'fa-bookmark text-blue-600' : 'fa-bookmark text-slate-400'}"></i>
        <span>${isSaved ? 'Saved' : 'Save Job'}</span>
      </button>
    `;

    const salText = j.salary_disclosed ? `${j.salary_avg_lpa} LPA` : "Disclosed on Request";

    return `
      <div class="glass-card p-4 space-y-3 hover:border-blue-300 transition flex flex-col justify-between">
        <div class="space-y-2">
          <!-- Top Row -->
          <div class="flex justify-between items-start gap-2">
            <div>
              <div class="flex items-center gap-2 flex-wrap">
                <h4 class="font-bold text-sm text-slate-900">${j.job_title}</h4>
                <span class="text-[10px] font-semibold px-2 py-0.5 rounded-full ${j.experience_tier === 'Internship' ? 'bg-blue-50 text-blue-700 border border-blue-200' : 'bg-emerald-50 text-emerald-700 border border-emerald-200'}">
                  ${j.experience_tier || 'Fresher / Entry'}
                </span>
              </div>
              <span class="text-xs text-blue-600 font-semibold">${j.company_name}</span>
              <span class="text-[11px] text-slate-500 ml-2"><i class="fa-solid fa-location-dot mr-1"></i>${j.location} (${j.work_mode || 'In-Office'})</span>
            </div>
            <span class="text-xs font-mono-code font-bold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded shrink-0">
              ${salText}
            </span>
          </div>

          <!-- Description Snippet -->
          <p class="text-xs text-slate-600 line-clamp-2 leading-relaxed">${j.description_snippet || ''}...</p>

          <!-- Eligibility Details -->
          <div class="flex flex-wrap items-center gap-2 text-[11px] text-slate-600">
            <span class="bg-slate-50 px-2 py-0.5 rounded border border-slate-200"><i class="fa-solid fa-graduation-cap mr-1 text-blue-600"></i>${j.eligibility_degree || 'B.E/B.Tech/B.Sc'}</span>
            <span class="bg-slate-50 px-2 py-0.5 rounded border border-slate-200"><i class="fa-solid fa-calendar mr-1 text-slate-500"></i>${j.graduation_year || '2024-2026 Batch'}</span>
            <span class="text-emerald-700 font-semibold ml-auto"><i class="fa-solid fa-shield-check mr-1"></i>Verified: ${j.last_checked_date || '2026-11-28'}</span>
          </div>

          <!-- Job-Level Skill Match Box -->
          ${matchSection}
        </div>

        <!-- Footer Actions -->
        <div class="pt-2.5 border-t border-slate-100 flex items-center justify-between gap-2">
          <span class="text-[10px] text-slate-500 font-medium">${j.source}</span>
          <div class="flex items-center gap-2">
            ${saveBtn}
            ${applyBtn}
          </div>
        </div>
      </div>
    `;
  }).join("");
}

function prevJobPage() { if (currentJobPage > 1) searchJobs(currentJobPage - 1); }
function nextJobPage() { searchJobs(currentJobPage + 1); }

// 7. Apply on Company Site & Outbound Tracking
async function applyOnCompanySite(jobId, url) {
  try {
    await apiFetch("/api/applications/track-click", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_id: jobId, referrer: "web_dashboard" })
    });
  } catch (err) {
    console.error("Click tracking error:", err);
  }
  window.open(url, "_blank");
}

// 8. Student Application Tracker & Saved Jobs
async function saveJobForStudent(jobId) {
  try {
    await apiFetch("/api/applications/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_id: jobId, stage: "Saved" })
    });
    savedJobIds.add(jobId);
    await loadMyApplications();
    runDiagnostic();
    searchJobs(currentJobPage);
  } catch (err) {
    console.error("Save error:", err);
  }
}

async function updateApplicationStage(jobId, stage) {
  try {
    await apiFetch("/api/applications/update-stage", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_id: jobId, stage: stage })
    });
    await loadMyApplications();
  } catch (err) {
    console.error("Stage update error:", err);
  }
}

async function loadMyApplications() {
  try {
    const res = await apiFetch("/api/applications/my-jobs");
    const data = await res.json();
    myApplications = data;
    savedJobIds = new Set(data.map(d => d.job_id));

    const badge = document.getElementById("trackerBadge");
    if (badge) badge.innerText = data.length;

    let counts = { Saved: 0, Applied: 0, Interview: 0, Offer: 0, Closed: 0 };
    data.forEach(d => {
      counts[d.stage] = (counts[d.stage] || 0) + 1;
    });
    document.getElementById("countSaved").innerText = counts["Saved"] || 0;
    document.getElementById("countApplied").innerText = counts["Applied"] || 0;
    document.getElementById("countInterview").innerText = counts["Interview"] || 0;
    document.getElementById("countOffer").innerText = counts["Offer"] || 0;
    document.getElementById("countClosed").innerText = counts["Closed"] || 0;

    const container = document.getElementById("trackedJobsContainer");
    if (!container) return;

    if (!data.length) {
      container.innerHTML = `
        <div class="glass-card p-8 text-center text-slate-500 space-y-3">
          <i class="fa-regular fa-bookmark text-3xl text-blue-600"></i>
          <h5 class="font-bold text-slate-900">No jobs saved in your pipeline yet</h5>
          <p class="text-xs">Browse Startup Discovery and click "Save Job" on any opening to start tracking your applications.</p>
          <button onclick="switchView('jobs')" class="btn-primary font-semibold px-4 py-2 rounded-lg text-xs">
            Browse Startup Openings
          </button>
        </div>
      `;
      return;
    }

    container.innerHTML = data.map(app => {
      const applyBtn = app.application_url
        ? `<button onclick="applyOnCompanySite('${app.job_id}', '${app.application_url}')" class="bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200 text-xs font-semibold px-2.5 py-1 rounded flex items-center gap-1">
             <span>Apply Link</span> <i class="fa-solid fa-arrow-up-right-from-square text-[9px]"></i>
           </button>`
        : '';

      const stageColors = {
        Saved: 'bg-blue-50 text-blue-700 border-blue-200',
        Applied: 'bg-indigo-50 text-indigo-700 border-indigo-200',
        Interview: 'bg-amber-50 text-amber-800 border-amber-200',
        Offer: 'bg-emerald-50 text-emerald-700 border-emerald-200',
        Closed: 'bg-slate-100 text-slate-600 border-slate-300'
      };

      const updatedTxt = app.updated_at ? String(app.updated_at).slice(0, 10) : 'Recent';

      return `
        <div class="glass-card p-4 flex flex-wrap items-center justify-between gap-4 hover:border-blue-300 transition">
          <div class="space-y-1">
            <div class="flex items-center gap-2">
              <h5 class="font-bold text-sm text-slate-900">${app.job_title}</h5>
              <span class="text-[10px] font-semibold px-2 py-0.5 rounded border ${stageColors[app.stage] || stageColors.Saved}">
                ${app.stage}
              </span>
            </div>
            <div class="text-xs text-slate-600">
              <span class="text-blue-600 font-semibold">${app.company_name}</span> &bull; 
              <span>${app.location} (${app.work_mode || 'In-Office'})</span> &bull; 
              <span class="text-emerald-700 font-mono-code font-semibold">${app.salary_avg_lpa ? app.salary_avg_lpa + ' LPA' : 'Disclosed on Request'}</span>
            </div>
            <span class="text-[11px] text-slate-400 font-mono-code block">Updated: ${updatedTxt}</span>
          </div>

          <div class="flex items-center gap-2 flex-wrap">
            ${applyBtn}
            <div class="flex items-center gap-1 bg-slate-100 p-1 rounded-lg border border-slate-200 text-xs">
              <button onclick="updateApplicationStage('${app.job_id}', 'Saved')" class="px-2.5 py-0.5 rounded ${app.stage === 'Saved' ? 'bg-blue-600 text-white font-semibold' : 'text-slate-600 hover:text-slate-900'}">Saved</button>
              <button onclick="updateApplicationStage('${app.job_id}', 'Applied')" class="px-2.5 py-0.5 rounded ${app.stage === 'Applied' ? 'bg-indigo-600 text-white font-semibold' : 'text-slate-600 hover:text-slate-900'}">Applied</button>
              <button onclick="updateApplicationStage('${app.job_id}', 'Interview')" class="px-2.5 py-0.5 rounded ${app.stage === 'Interview' ? 'bg-amber-600 text-white font-semibold' : 'text-slate-600 hover:text-slate-900'}">Interview</button>
              <button onclick="updateApplicationStage('${app.job_id}', 'Offer')" class="px-2.5 py-0.5 rounded ${app.stage === 'Offer' ? 'bg-emerald-600 text-white font-semibold' : 'text-slate-600 hover:text-slate-900'}">Offer</button>
              <button onclick="updateApplicationStage('${app.job_id}', 'Closed')" class="px-2.5 py-0.5 rounded ${app.stage === 'Closed' ? 'bg-slate-600 text-white font-semibold' : 'text-slate-500 hover:text-slate-900'}">Closed</button>
            </div>
          </div>
        </div>
      `;
    }).join("");
  } catch (err) {
    console.error("Load applications error:", err);
  }
}

// 9. Skill Gap Diagnostic & Prescriptive Roadmap
async function runDiagnostic() {
  const role = document.getElementById("diagRole").value || "Data Analyst";
  const mode = document.getElementById("diagMode").value || "core";

  try {
    const res = await apiFetch("/api/skill-gap", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        target_role: role,
        user_skills: Array.from(selectedSkills),
        mode: mode,
        saved_job_ids: Array.from(savedJobIds)
      })
    });
    const data = await res.json();
    currentEvalResult = data;
    renderDiagnosticResults(data);
    renderRoadmap(data);
    await updateSalaryAnalysis(role);
  } catch (err) {
    console.error("Diagnostic error:", err);
  }
}

function renderDiagnosticResults(data) {
  document.getElementById("scoreText").innerText = `${data.match_score_pct}%`;
  document.getElementById("scoreSub").innerText = `${data.matched_count} of ${data.total_required_skills} required skills matched`;
  document.getElementById("scoreBar").style.width = `${data.match_score_pct}%`;
  
  document.getElementById("matchedCount").innerText = data.matched_count;
  document.getElementById("missingCount").innerText = data.missing_count;

  const matchedContainer = document.getElementById("matchedBadges");
  matchedContainer.innerHTML = data.matched_skills.map(s => `
    <span class="badge-matched text-xs px-3 py-1 rounded-full font-semibold flex items-center gap-1.5">
      <i class="fa-solid fa-check text-[10px]"></i> ${s.skill_name}
    </span>
  `).join("") || '<span class="text-xs text-slate-500">No matching skills detected in profile yet.</span>';

  const missingContainer = document.getElementById("missingBadges");
  missingContainer.innerHTML = data.missing_skills.map(s => `
    <span class="badge-missing text-xs px-3 py-1 rounded-full font-semibold flex items-center gap-1.5">
      <i class="fa-solid fa-triangle-exclamation text-[10px]"></i> ${s.skill_name} (${s.demand_pct}%)
    </span>
  `).join("") || '<span class="text-xs text-emerald-700 font-semibold">100% Core Requirements Met!</span>';

  const crossBody = document.getElementById("crossRoleTableBody");
  crossBody.innerHTML = (data.cross_comparison || []).map(c => `
    <tr class="hover:bg-slate-50 transition">
      <td class="p-2.5 font-semibold text-slate-900">${c.role_name}</td>
      <td class="p-2.5 font-bold font-mono-code ${c.score_pct >= 60 ? 'text-emerald-600' : 'text-amber-600'}">${c.score_pct}%</td>
      <td class="p-2.5 text-slate-700 font-mono-code">${c.matched_count}</td>
      <td class="p-2.5 text-slate-500 font-mono-code">${c.total_required}</td>
    </tr>
  `).join("");
}

// 10. Actionable Prescriptive Learning Roadmap
function renderRoadmap(data) {
  const container = document.getElementById("roadmapList");
  if (!container) return;

  const savedCount = savedJobIds.size;
  const headerTxt = savedCount > 0 
    ? `Personalized Learning Roadmap for ${data.target_role} (${savedCount} Saved Openings in Coimbatore / Chennai / Bengaluru)`
    : `Personalized Learning Roadmap for ${data.target_role}`;
  document.getElementById("roadmapHeader").innerText = headerTxt;

  document.getElementById("totalHours").innerText = `${data.total_learning_hours} Hours`;

  const missingTotal = data.prioritized_roadmap.length;
  const completedCount = data.prioritized_roadmap.filter(item => practisedSkills.has(item.skill_name)).length;
  const pct = missingTotal > 0 ? Math.round((completedCount / missingTotal) * 100) : 100;
  document.getElementById("roadmapProgressPct").innerText = `${pct}% Practised`;

  if (!data.prioritized_roadmap.length) {
    container.innerHTML = `
      <div class="glass-card p-8 text-center text-emerald-700 space-y-2 border-emerald-200 bg-emerald-50/40">
        <i class="fa-solid fa-award text-4xl text-emerald-600"></i>
        <h4 class="font-bold text-lg text-slate-900">Full Benchmark Alignment Achieved!</h4>
        <p class="text-xs text-slate-600">You have matched all essential required skills for ${data.target_role}. You are ready to submit applications!</p>
      </div>
    `;
    return;
  }

  container.innerHTML = data.prioritized_roadmap.map((item, idx) => {
    const isPractised = practisedSkills.has(item.skill_name);
    const freeRes = item.free_resources && item.free_resources.length > 0 ? item.free_resources[0] : null;

    return `
      <div class="glass-card p-5 space-y-3.5 transition ${isPractised ? 'border-emerald-300 bg-emerald-50/30' : 'hover:border-blue-300'}">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2.5">
            <span class="w-6 h-6 rounded-full ${isPractised ? 'bg-emerald-600 text-white' : 'bg-blue-600 text-white'} font-bold text-xs flex items-center justify-center font-mono-code">
              ${isPractised ? '<i class="fa-solid fa-check text-[10px]"></i>' : (idx + 1)}
            </span>
            <h5 class="font-bold text-sm text-slate-900">${item.skill_name}</h5>
            <span class="text-[10px] bg-slate-100 text-slate-700 border border-slate-200 px-2 py-0.5 rounded">${item.category}</span>
            <span class="text-[10px] bg-blue-50 text-blue-700 border border-blue-200 px-2 py-0.5 rounded font-mono-code font-semibold">${item.difficulty}</span>
          </div>
          <div class="flex items-center gap-3">
            <span class="text-xs text-slate-600"><i class="fa-regular fa-clock mr-1 text-blue-600"></i>${item.est_hours} Hours</span>
            <button onclick="togglePractisedSkill('${item.skill_name}')" class="px-3 py-1 rounded-md text-xs font-semibold border transition ${
              isPractised 
                ? 'bg-emerald-600 text-white border-emerald-600' 
                : 'bg-white text-slate-700 hover:bg-slate-50 border-slate-300'
            }">
              <i class="fa-solid ${isPractised ? 'fa-circle-check' : 'fa-circle-notch'} mr-1"></i>
              ${isPractised ? 'Practised & Added' : 'Mark as Practised'}
            </button>
          </div>
        </div>

        <!-- 1. Why it appears -->
        <div class="bg-slate-50 p-3 rounded-lg border border-slate-200 text-xs text-slate-700 space-y-1">
          <span class="font-bold text-slate-900 block"><i class="fa-solid fa-lightbulb text-amber-500 mr-1.5"></i>Why this skill appears:</span>
          <p class="text-slate-600">${item.why_appears}</p>
        </div>

        <!-- 2. Prerequisites -->
        <div class="text-xs text-slate-600">
          <span class="font-semibold text-slate-700">Prerequisite to review first:</span>
          <span class="text-blue-700 ml-1 font-semibold">${item.prerequisites && item.prerequisites.length > 0 ? item.prerequisites.join(", ") : 'Basic High School Fundamentals'}</span>
        </div>

        <!-- 3. Practical Exercise & Free Resource -->
        <div class="bg-blue-50/50 p-3.5 rounded-lg border border-blue-200/80 space-y-2 text-xs">
          <div>
            <span class="font-bold text-emerald-700 block mb-0.5"><i class="fa-solid fa-laptop-code mr-1.5"></i>Practical Hands-On Exercise to Build & Discuss:</span>
            <p class="text-slate-800 leading-relaxed font-mono-code text-[11px]">${item.practical_exercise}</p>
          </div>
          ${freeRes ? `
            <div class="pt-2 border-t border-blue-200/60 flex items-center justify-between">
              <span class="text-[11px] text-slate-600">Verified Free Open Resource: <b class="text-slate-900">${freeRes.title}</b></span>
              <a href="${freeRes.url}" target="_blank" rel="noopener noreferrer" class="text-blue-700 hover:text-blue-800 font-semibold flex items-center gap-1 underline text-[11px]">
                Start Learning <i class="fa-solid fa-arrow-up-right-from-square text-[9px]"></i>
              </a>
            </div>
          ` : ''}
        </div>
      </div>
    `;
  }).join("");
}

function togglePractisedSkill(skillName) {
  if (practisedSkills.has(skillName)) {
    practisedSkills.delete(skillName);
    selectedSkills.delete(skillName);
  } else {
    practisedSkills.add(skillName);
    selectedSkills.add(skillName);
  }
  renderSkillsCloud();
  runDiagnostic();
  searchJobs(currentJobPage);
}

// 11. Recruiter Job Submission Form
async function submitRecruiterJob(event) {
  event.preventDefault();
  const btn = document.getElementById("recSubmitBtn");
  btn.disabled = true;
  btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin mr-1"></i> Publishing Vacancy...';

  const payload = {
    company_name: document.getElementById("recCompName").value,
    website: document.getElementById("recWebsite").value,
    job_title: document.getElementById("recJobTitle").value,
    role_category: document.getElementById("recRoleCat").value,
    city: document.getElementById("recCity").value,
    work_mode: document.getElementById("recWorkMode").value,
    experience_tier: document.getElementById("recExpTier").value,
    eligibility_degree: document.getElementById("recDegree").value,
    graduation_year: "2024 - 2026 Batch",
    deadline: "2026-12-31",
    salary_lpa: parseFloat(document.getElementById("recSalary").value) || 4.5,
    required_skills: document.getElementById("recReqSkills").value,
    preferred_skills: document.getElementById("recPrefSkills").value,
    application_url: document.getElementById("recApplyUrl").value,
    job_description: `Verified startup opening for ${document.getElementById("recJobTitle").value} at ${document.getElementById("recCompName").value} in ${document.getElementById("recCity").value}.`
  };

  try {
    const res = await apiFetch("/api/employer/submit-job", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    if (!res.ok) throw new Error("Failed to publish");
    await res.json();
    alert(`Success! Vacancy published to Neon Postgres for ${payload.company_name}. Students can now see this opening with real-time skill matching.`);
    document.getElementById("employerJobForm").reset();
    switchView("jobs");
    searchJobs(1);
  } catch (err) {
    alert("Error submitting vacancy. Please check required fields and backend connectivity.");
    console.error(err);
  } finally {
    btn.disabled = false;
    btn.innerHTML = '<i class="fa-solid fa-paper-plane mr-1.5"></i> Publish Vacancy to Freshers';
  }
}

// 12. Placement Officer Report & CSV Export
async function loadPlacementReport() {
  const role = document.getElementById("placementRoleFilter")?.value || "Data Analyst";
  const loc = document.getElementById("placementLocFilter")?.value || "Coimbatore";

  const params = new URLSearchParams();
  if (role !== "All Roles") params.append("role", role);
  if (loc !== "All Locations") params.append("location", loc);

  try {
    const res = await apiFetch(`/api/placement/report?${params.toString()}`);
    const data = await res.json();

    document.getElementById("placeOpeningsCount").innerText = data.total_active_openings;
    document.getElementById("placeEmployerCount").innerText = data.total_employers;

    const table = document.getElementById("placementSkillsTable");
    if (table) {
      table.innerHTML = data.skill_demand.map(s => `
        <tr class="hover:bg-slate-50 transition">
          <td class="p-2 font-semibold text-slate-900">${s.skill_name}</td>
          <td class="p-2 text-blue-600 font-mono-code font-medium">${s.postings_count} openings</td>
          <td class="p-2 font-bold text-emerald-600 font-mono-code">${s.demand_pct}%</td>
        </tr>
      `).join("") || '<tr><td colspan="3" class="p-4 text-center text-slate-500">No skill demand data for this filter.</td></tr>';
    }
  } catch (err) {
    console.error("Placement report error:", err);
  }
}

function downloadPlacementCsv() {
  const role = document.getElementById("placementRoleFilter")?.value || "Data Analyst";
  const loc = document.getElementById("placementLocFilter")?.value || "Coimbatore";
  const params = new URLSearchParams();
  if (role !== "All Roles") params.append("role", role);
  if (loc !== "All Locations") params.append("location", loc);
  window.location.href = apiUrl(`/api/placement/export-csv?${params.toString()}`);
}

// 13. Salary Analysis Estimator
async function updateSalaryAnalysis(role) {
  try {
    const skillsParam = Array.from(selectedSkills).join(",");
    const res = await apiFetch(`/api/salary-estimator?role=${encodeURIComponent(role)}&skills=${encodeURIComponent(skillsParam)}`);
    const data = await res.json();
    currentSalaryEstimate = data;

    document.getElementById("currentEstSal").innerText = `${data.estimated_current_lpa} LPA`;
    document.getElementById("potentialEstSal").innerText = `${data.estimated_potential_lpa} LPA`;
    const uplift = Math.round(((data.estimated_potential_lpa - data.estimated_current_lpa) / data.estimated_current_lpa) * 100);
    document.getElementById("upliftBadge").innerText = `+${uplift}% Potential Uplift`;
  } catch (err) {
    console.error("Salary estimation error:", err);
  }
}

// 14. Academic Documentation & Defense Guide
async function loadAcademicDocs() {
  try {
    const res = await apiFetch("/api/academic-documentation");
    const data = await res.json();

    document.getElementById("academicAbstract").innerText = data.problem_statement;

    const mathContainer = document.getElementById("mathFormulasContainer");
    mathContainer.innerHTML = data.mathematical_models.map(m => `
      <div class="bg-slate-50 p-4 rounded-lg border border-slate-200 space-y-2">
        <span class="text-xs font-bold text-blue-700 block">${m.name}</span>
        <code class="text-[11px] font-mono-code text-emerald-700 block bg-white border border-slate-200 p-2 rounded">${m.formula}</code>
        <p class="text-[11px] text-slate-600">${m.description}</p>
      </div>
    `).join("");

    const vivaContainer = document.getElementById("vivaQuestionsContainer");
    vivaContainer.innerHTML = data.viva_questions.map((v, i) => `
      <div class="bg-slate-50 p-4 rounded-lg border border-slate-200 space-y-1.5">
        <h5 class="text-xs font-bold text-slate-900">Q${i+1}: ${v.q}</h5>
        <p class="text-xs text-slate-700 leading-relaxed"><b class="text-blue-700">Technical Answer:</b> ${v.a}</p>
      </div>
    `).join("");
  } catch (err) {
    console.error("Academic docs error:", err);
  }
}

// 15. Audit Logs
async function loadAuditLogs() {
  try {
    const res = await apiFetch("/api/audit-logs");
    const logs = await res.json();
    const tableBody = document.getElementById("auditTableBody");
    if (!tableBody) return;
    tableBody.innerHTML = logs.map(l => `
      <tr class="hover:bg-slate-50 transition">
        <td class="p-2.5 font-mono-code text-blue-700 font-semibold">${l.batch_id}</td>
        <td class="p-2.5 text-slate-500">${l.timestamp}</td>
        <td class="p-2.5 font-semibold text-slate-900 font-mono-code">${l.total_rows_read.toLocaleString()}</td>
        <td class="p-2.5 font-semibold text-emerald-600 font-mono-code">${l.valid_rows_imported.toLocaleString()}</td>
        <td class="p-2.5 text-amber-600 font-mono-code">${l.duplicates_dropped.toLocaleString()}</td>
        <td class="p-2.5"><span class="bg-emerald-50 text-emerald-700 border border-emerald-200 px-2 py-0.5 rounded text-[10px] font-bold">${l.status}</span></td>
        <td class="p-2.5 text-slate-600 text-[11px]">${l.details}</td>
      </tr>
    `).join("");
  } catch (err) {
    console.error("Audit log error:", err);
  }
}

// 16. Resume Skill Parser
async function parseResumeSkills() {
  const text = document.getElementById("resumeInput").value;
  if (!text.trim()) return alert("Please paste resume text or bio excerpt.");

  try {
    const res = await apiFetch("/api/parse-resume", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ resume_text: text })
    });
    const data = await res.json();
    if (data.extracted_skills && data.extracted_skills.length > 0) {
      selectedSkills = new Set(data.extracted_skills);
      renderSkillsCloud();
      runDiagnostic();
      searchJobs(1);
      alert(`Extracted ${data.count} skills from resume: ${data.extracted_skills.join(", ")}`);
    } else {
      alert("No known technical skills detected in the pasted text.");
    }
  } catch (err) {
    console.error("Resume parsing error:", err);
  }
}

function loadSampleResume() {
  document.getElementById("resumeInput").value = 
    "Final year student from Coimbatore seeking Data Analyst role. Proficient in Python, SQL relational database queries, Excel PivotTables, and Power BI dashboarding with Git version control.";
}

// 17. Reports Export
async function downloadPdf() {
  const name = document.getElementById("candidateName")?.value || "Student Candidate";
  const role = document.getElementById("diagRole")?.value || "Data Analyst";

  const res = await apiFetch("/api/export-pdf", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      target_role: role,
      user_skills: Array.from(selectedSkills),
      candidate_name: name,
      saved_job_ids: Array.from(savedJobIds)
    })
  });
  const blob = await res.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `Career_Intelligence_${name.replace(/\s+/g, '_')}.pdf`;
  a.click();
}

async function downloadCsv() {
  const name = document.getElementById("candidateName")?.value || "Student Candidate";
  const role = document.getElementById("diagRole")?.value || "Data Analyst";

  const res = await apiFetch("/api/export-csv", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      target_role: role,
      user_skills: Array.from(selectedSkills),
      candidate_name: name,
      saved_job_ids: Array.from(savedJobIds)
    })
  });
  const blob = await res.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `Learning_Roadmap_${name.replace(/\s+/g, '_')}.csv`;
  a.click();
}

// 18. Real-time Portal Syncs
async function runPortalSync(endpoint, btnId, iconId, defaultMsg) {
  const btn = document.getElementById(btnId);
  const icon = document.getElementById(iconId);
  btn.disabled = true;
  icon.classList.add("fa-spin");
  try {
    const res = await apiFetch(endpoint, { method: "POST" });
    const data = await res.json();
    alert(data.message || defaultMsg);
    invalidateLazyViews();
    await loadMarketData();
    const jobsView = document.getElementById("view-jobs");
    if (jobsView && !jobsView.classList.contains("hidden")) {
      loadedViews.jobs = true;
      searchJobs(1);
    }
  } catch (err) {
    console.error(err);
  } finally {
    btn.disabled = false;
    icon.classList.remove("fa-spin");
  }
}

async function syncInternshalaJobs() {
  return runPortalSync("/api/portals/sync-internshala", "syncInternshalaBtn", "syncInternshalaIcon", "Internshala startup sync completed!");
}

async function syncNaukriJobs() {
  return runPortalSync("/api/portals/sync-naukri", "syncNaukriBtn", "syncNaukriIcon", "Enterprise ATS sync completed!");
}

async function syncLiveJobs() {
  return runPortalSync("/api/sync-realtime", "syncBtn", "syncIcon", "Consolidated real-time sync completed!");
}
