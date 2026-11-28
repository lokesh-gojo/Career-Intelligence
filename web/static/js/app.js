// Global State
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

// Initialize on DOM Ready
document.addEventListener("DOMContentLoaded", async () => {
  await loadFilterOptions();
  await loadMarketData();
  await loadMyApplications();
  await runDiagnostic();
  await searchJobs(1);
  await loadPlacementReport();
  await loadAcademicDocs();
  await loadAuditLogs();
});

// View Navigation Switcher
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
    academic: ["Academic Viva & Defense", "Project Thesis, Mathematical Models & Oral Questions"],
    reports: ["Reports & Audit Logs", "Official PDF/CSV Exports & Ingestion Audit"]
  };
  const meta = titles[viewId] || ["Career Intelligence", "System Dashboard"];
  document.getElementById("viewTitle").innerText = meta[0];
  document.getElementById("viewBreadcrumb").innerText = meta[1];

  if (viewId === "tracker") {
    loadMyApplications();
  } else if (viewId === "placement") {
    loadPlacementReport();
  }
}

// 1. Load Filter Options
async function loadFilterOptions() {
  try {
    const res = await fetch("/api/filters");
    const data = await res.json();
    
    const roleSelect = document.getElementById("filterRole");
    const diagRole = document.getElementById("diagRole");
    roleSelect.innerHTML = '<option value="All Roles">All Roles</option>';
    diagRole.innerHTML = '';
    
    data.roles.forEach(r => {
      roleSelect.add(new Option(r, r));
      diagRole.add(new Option(r, r));
    });

    // Default diag role to Data Analyst
    if (data.roles.includes("Data Analyst")) {
      diagRole.value = "Data Analyst";
    }

    const locSelect = document.getElementById("filterLocation");
    locSelect.innerHTML = '<option value="All Locations">All Locations</option>';
    data.locations.forEach(l => locSelect.add(new Option(l, l)));

    const srcSelect = document.getElementById("filterSource");
    srcSelect.innerHTML = '<option value="All Sources (Real-World & Live)">All Sources (Real-World & Live)</option>';
    data.sources.forEach(s => srcSelect.add(new Option(s, s)));

    allSkillsList = data.all_skills;
    renderSkillsCloud();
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
        ? "selected bg-cyan-600 border-cyan-400 text-white shadow-sm" 
        : "bg-slate-800/80 border-slate-700 text-slate-300 hover:border-slate-500"
    }`;
    chip.innerHTML = `${isSel ? '<i class="fa-solid fa-check text-[10px]"></i>' : '<i class="fa-solid fa-plus text-[10px] text-slate-500"></i>'} ${skill}`;
    chip.onclick = () => {
      if (selectedSkills.has(skill)) {
        selectedSkills.delete(skill);
      } else {
        selectedSkills.add(skill);
      }
      renderSkillsCloud();
      runDiagnostic();
      searchJobs(1);
    };
    container.appendChild(chip);
  });
}

function setPreset(skillsArr) {
  selectedSkills = new Set(skillsArr);
  renderSkillsCloud();
  runDiagnostic();
  searchJobs(1);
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
    const kpiRes = await fetch(`/api/kpis?${params.toString()}`);
    const kpis = await kpiRes.json();
    document.getElementById("kpiJobs").innerText = kpis.total_jobs.toLocaleString();
    document.getElementById("kpiCompanies").innerText = kpis.total_companies.toLocaleString();
    document.getElementById("kpiRoles").innerText = kpis.total_roles;
    document.getElementById("kpiSalary").innerText = `${kpis.avg_salary_lpa} LPA`;
    document.getElementById("kpiDisclosure").innerText = `${kpis.salary_disclosure_rate_pct}%`;
    document.getElementById("sidebarSla").innerText = `${kpis.query_latency_ms} ms`;

    const trendRes = await fetch(`/api/market-trends?${params.toString()}`);
    const trends = await trendRes.json();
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
        backgroundColor: "rgba(6, 182, 212, 0.8)",
        hoverBackgroundColor: "rgba(0, 242, 254, 0.95)",
        borderColor: "#00F2FE",
        borderWidth: 1.5,
        borderRadius: 5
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
          backgroundColor: "rgba(7, 11, 18, 0.95)",
          titleColor: "#00F2FE",
          bodyColor: "#F1F5F9",
          borderColor: "rgba(6, 182, 212, 0.4)",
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
        x: { grid: { color: "rgba(6, 182, 212, 0.06)" }, ticks: { color: "#94A3B8" } },
        y: { grid: { color: "rgba(6, 182, 212, 0.06)" }, ticks: { color: "#94A3B8", callback: v => v + "%" }, beginAtZero: true }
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
        backgroundColor: ["#06B6D4", "#10B981", "#14B8A6", "#8B5CF6", "#F59E0B", "#38BDF8"],
        borderWidth: 3,
        borderColor: "#070B12"
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { position: "bottom", labels: { color: "#94A3B8", boxWidth: 10, font: { size: 10 } } },
        tooltip: {
          backgroundColor: "rgba(7, 11, 18, 0.95)",
          borderColor: "rgba(6, 182, 212, 0.4)",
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
    <tr class="hover:bg-slate-800/40">
      <td class="p-2.5 font-medium text-white">${l.location}</td>
      <td class="p-2.5">${l.job_count.toLocaleString()}</td>
      <td class="p-2.5 text-cyan-400 font-semibold">${l.avg_salary_lpa} LPA</td>
    </tr>
  `).join("");

  const compBody = document.getElementById("companyTableBody");
  compBody.innerHTML = trends.top_companies.slice(0, 7).map(c => `
    <tr class="hover:bg-slate-800/40">
      <td class="p-2.5 font-medium text-white">${c.company_name}</td>
      <td class="p-2.5 text-slate-400">${c.industry}</td>
      <td class="p-2.5 font-semibold text-emerald-400">${c.open_roles}</td>
      <td class="p-2.5 text-cyan-400">${c.avg_offered_salary_lpa} LPA</td>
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
    const res = await fetch(`/api/skills/drilldown-jobs?${params.toString()}`);
    const data = await res.json();

    document.getElementById("drilldownTitle").innerText = `${data.skill} Demand Drilldown`;
    const locTxt = location !== "All Locations" ? `in ${location}` : "across active regions";
    document.getElementById("drilldownSubtitle").innerText = `${data.count} verified startup openings require or prefer ${data.skill} ${locTxt}`;
    document.getElementById("drilldownFooterCount").innerText = `Query executed in ${data.query_latency_ms} ms`;

    const list = document.getElementById("drilldownJobsList");
    if (!data.jobs.length) {
      list.innerHTML = `<div class="p-6 text-center text-slate-400">No openings currently require ${data.skill} under active filters.</div>`;
    } else {
      list.innerHTML = data.jobs.map(j => {
        const applyBtn = j.application_url 
          ? `<button onclick="applyOnCompanySite('${j.job_id}', '${j.application_url}')" class="bg-gradient-to-r from-cyan-500 to-emerald-500 hover:from-cyan-400 hover:to-emerald-400 text-slate-950 font-bold px-3 py-1 rounded text-xs transition flex items-center gap-1.5 shadow-sm">
               <span>Apply on Company Site</span> <i class="fa-solid fa-arrow-up-right-from-square text-[10px]"></i>
             </button>`
          : `<span class="text-[10px] text-slate-500 font-mono-code">Internal Listing</span>`;

        const isSaved = savedJobIds.has(j.job_id);
        const saveBtn = `<button onclick="saveJobForStudent('${j.job_id}')" class="px-2.5 py-1 rounded text-xs border ${isSaved ? 'bg-cyan-950/60 border-cyan-500 text-cyan-300' : 'bg-slate-900 border-slate-700 text-slate-400 hover:text-white'}">
          <i class="fa-solid ${isSaved ? 'fa-bookmark text-cyan-400' : 'fa-bookmark'}"></i> ${isSaved ? 'Saved' : 'Save'}
        </button>`;

        return `
          <div class="p-3.5 rounded-lg bg-slate-900/90 border border-slate-800 hover:border-cyan-500/40 space-y-2 transition">
            <div class="flex items-start justify-between gap-2">
              <div>
                <h5 class="font-bold text-sm text-white">${j.job_title}</h5>
                <span class="text-xs text-cyan-400 font-semibold">${j.company_name}</span>
                <span class="text-[11px] text-slate-400 ml-2"><i class="fa-solid fa-location-dot mr-1"></i>${j.location} (${j.work_mode || 'In-Office'})</span>
              </div>
              <span class="text-xs font-mono-code font-bold text-emerald-400 bg-emerald-950/40 border border-emerald-800 px-2 py-0.5 rounded">
                ${j.salary_avg_lpa ? j.salary_avg_lpa + ' LPA' : 'Disclosed on Request'}
              </span>
            </div>
            <div class="flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
              <span class="bg-slate-950 px-2 py-0.5 rounded border border-slate-800"><i class="fa-solid fa-user-graduate mr-1"></i>${j.eligibility_degree || 'B.E/B.Tech/B.Sc'}</span>
              <span class="bg-slate-950 px-2 py-0.5 rounded border border-slate-800"><i class="fa-solid fa-calendar mr-1"></i>${j.graduation_year || '2024-2026 Batch'}</span>
              <span class="text-emerald-400 font-semibold"><i class="fa-solid fa-check mr-1"></i>Verified: ${j.last_checked_date || '2026-11-28'}</span>
            </div>
            <div class="pt-2 border-t border-slate-800 flex items-center justify-between">
              <span class="text-[10px] text-cyan-300 font-mono-code">Employer Skill Label: <b>${j.original_phrase || data.skill}</b> (${j.skill_type || 'Required'})</span>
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
    if (el) el.classList.remove("border-cyan-400", "ring-1", "ring-cyan-400");
  });
  if (tier === "All Tiers") document.getElementById("tier-all")?.classList.add("border-cyan-400", "ring-1", "ring-cyan-400");
  if (tier === "Fresher / Entry") document.getElementById("tier-fresher")?.classList.add("border-cyan-400", "ring-1", "ring-cyan-400");
  if (tier === "Internship") document.getElementById("tier-intern")?.classList.add("border-cyan-400", "ring-1", "ring-cyan-400");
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

  // Attach user skills for job-level skill match
  if (selectedSkills.size > 0) {
    params.append("user_skills", Array.from(selectedSkills).join(","));
  }

  try {
    const res = await fetch(`/api/jobs/search?${params.toString()}`);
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
    container.innerHTML = '<div class="col-span-2 glass-card p-8 text-center text-slate-400">No matching startup listings found. Try clearing keywords or filters.</div>';
    return;
  }

  container.innerHTML = data.jobs.map(j => {
    // 1. Skill Match Badge & Reasons Breakdown
    let matchSection = "";
    if (j.job_match && j.job_match.has_required_skills && j.job_match.match_pct !== null) {
      const matchPct = j.job_match.match_pct;
      const matched = j.job_match.matched_required.join(", ") || "None";
      const missing = j.job_match.missing_required.join(", ") || "None";
      const pref = j.job_match.matched_preferred.concat(j.job_match.missing_preferred).join(", ");

      matchSection = `
        <div class="bg-slate-950/90 p-2.5 rounded-lg border border-cyan-900/40 space-y-1.5 text-xs">
          <div class="flex items-center justify-between">
            <span class="font-bold text-cyan-300 flex items-center gap-1.5">
              <i class="fa-solid fa-bullseye text-cyan-400"></i> ${j.job_match.badge_label}
            </span>
            <span class="font-mono-code font-bold ${matchPct >= 60 ? 'text-emerald-400' : 'text-amber-400'}">${matchPct}%</span>
          </div>
          <div class="text-[11px] space-y-0.5">
            <div><span class="text-emerald-400 font-bold">Matched:</span> <span class="text-slate-300">${matched}</span></div>
            <div><span class="text-amber-400 font-bold">Missing:</span> <span class="text-slate-300">${missing}</span></div>
            ${pref ? `<div><span class="text-slate-400 font-bold">Preferred:</span> <span class="text-slate-400">${pref}</span></div>` : ''}
          </div>
        </div>
      `;
    } else {
      matchSection = `
        <div class="bg-slate-950/60 p-2 rounded-lg border border-slate-800 text-xs text-slate-400 flex items-center justify-between">
          <span><i class="fa-solid fa-circle-info mr-1 text-slate-500"></i> Required skills unavailable</span>
          <span class="text-[10px] text-slate-500 font-mono-code">General Posting</span>
        </div>
      `;
    }

    // 2. Action Buttons: Apply on Company Site & Save Job
    const applyBtn = j.application_url
      ? `<button onclick="applyOnCompanySite('${j.job_id}', '${j.application_url}')" class="bg-gradient-to-r from-cyan-500 to-emerald-500 hover:from-cyan-400 hover:to-emerald-400 text-slate-950 font-bold text-xs px-3.5 py-1.5 rounded-lg shadow transition flex items-center gap-1.5">
           <span>Apply on Company Site</span> <i class="fa-solid fa-arrow-up-right-from-square text-[10px]"></i>
         </button>`
      : `<span class="text-[10px] text-slate-500 font-mono-code">Internal Candidate Feed</span>`;

    const isSaved = savedJobIds.has(j.job_id);
    const saveBtn = `
      <button onclick="saveJobForStudent('${j.job_id}')" class="px-3 py-1.5 rounded-lg text-xs font-semibold border transition flex items-center gap-1.5 ${
        isSaved 
          ? 'bg-cyan-950/60 border-cyan-500 text-cyan-300' 
          : 'bg-slate-900 border-slate-700 text-slate-400 hover:text-white'
      }">
        <i class="fa-solid ${isSaved ? 'fa-bookmark text-cyan-400' : 'fa-bookmark'}"></i>
        <span>${isSaved ? 'Saved' : 'Save Job'}</span>
      </button>
    `;

    const salText = j.salary_disclosed ? `${j.salary_avg_lpa} LPA` : "Disclosed on Request";

    return `
      <div class="glass-card p-4 space-y-3 hover:border-cyan-500/50 transition flex flex-col justify-between">
        <div class="space-y-2">
          <!-- Top Row -->
          <div class="flex justify-between items-start gap-2">
            <div>
              <div class="flex items-center gap-2">
                <h4 class="font-bold text-sm text-white">${j.job_title}</h4>
                <span class="text-[10px] font-bold px-2 py-0.5 rounded-full ${j.experience_tier === 'Internship' ? 'bg-blue-950/60 text-blue-300 border border-blue-800' : 'bg-emerald-950/60 text-emerald-300 border border-emerald-800'}">
                  ${j.experience_tier || 'Fresher / Entry'}
                </span>
              </div>
              <span class="text-xs text-cyan-400 font-semibold">${j.company_name}</span>
              <span class="text-[11px] text-slate-400 ml-2"><i class="fa-solid fa-location-dot mr-1"></i>${j.location} (${j.work_mode || 'In-Office'})</span>
            </div>
            <span class="text-xs font-mono-code font-bold text-emerald-400 bg-emerald-950/40 border border-emerald-800 px-2 py-0.5 rounded shrink-0">
              ${salText}
            </span>
          </div>

          <!-- Description Snippet -->
          <p class="text-xs text-slate-300 line-clamp-2 leading-relaxed">${j.description_snippet}...</p>

          <!-- Eligibility Details -->
          <div class="flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
            <span class="bg-slate-950 px-2 py-0.5 rounded border border-slate-800"><i class="fa-solid fa-graduation-cap mr-1 text-cyan-400"></i>${j.eligibility_degree || 'B.E/B.Tech/B.Sc'}</span>
            <span class="bg-slate-950 px-2 py-0.5 rounded border border-slate-800"><i class="fa-solid fa-calendar mr-1 text-emerald-400"></i>${j.graduation_year || '2024-2026 Batch'}</span>
            <span class="text-emerald-400 font-semibold ml-auto"><i class="fa-solid fa-shield-check mr-1"></i>Verified: ${j.last_checked_date || '2026-11-28'}</span>
          </div>

          <!-- Job-Level Skill Match Box -->
          ${matchSection}
        </div>

        <!-- Footer Actions -->
        <div class="pt-2 border-t border-slate-800/80 flex items-center justify-between gap-2">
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
    await fetch("/api/applications/track-click", {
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
    const res = await fetch("/api/applications/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_id: jobId, stage: "Saved" })
    });
    const data = await res.json();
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
    await fetch("/api/applications/update-stage", {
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
    const res = await fetch("/api/applications/my-jobs");
    const data = await res.json();
    myApplications = data;
    savedJobIds = new Set(data.map(d => d.job_id));

    // Update sidebar badge
    const badge = document.getElementById("trackerBadge");
    if (badge) badge.innerText = data.length;

    // Update stage counters
    let counts = { Saved: 0, Applied: 0, Interview: 0, Offer: 0, Closed: 0 };
    data.forEach(d => {
      counts[d.stage] = (counts[d.stage] || 0) + 1;
    });
    document.getElementById("countSaved").innerText = counts["Saved"] || 0;
    document.getElementById("countApplied").innerText = counts["Applied"] || 0;
    document.getElementById("countInterview").innerText = counts["Interview"] || 0;
    document.getElementById("countOffer").innerText = counts["Offer"] || 0;
    document.getElementById("countClosed").innerText = counts["Closed"] || 0;

    // Render tracker cards
    const container = document.getElementById("trackedJobsContainer");
    if (!container) return;

    if (!data.length) {
      container.innerHTML = `
        <div class="glass-card p-8 text-center text-slate-400 space-y-3">
          <i class="fa-regular fa-bookmark text-3xl text-cyan-500"></i>
          <h5 class="font-bold text-white">No jobs saved in your pipeline yet</h5>
          <p class="text-xs">Browse Startup Discovery and click "Save Job" on any opening to start tracking your applications.</p>
          <button onclick="switchView('jobs')" class="bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold px-4 py-2 rounded-lg text-xs">
            Browse Startup Openings
          </button>
        </div>
      `;
      return;
    }

    container.innerHTML = data.map(app => {
      const applyBtn = app.application_url
        ? `<button onclick="applyOnCompanySite('${app.job_id}', '${app.application_url}')" class="bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-300 border border-cyan-500/40 text-xs font-semibold px-2.5 py-1 rounded flex items-center gap-1">
             <span>Apply Link</span> <i class="fa-solid fa-arrow-up-right-from-square text-[9px]"></i>
           </button>`
        : '';

      const stageColors = {
        Saved: 'bg-cyan-950/60 text-cyan-300 border-cyan-700',
        Applied: 'bg-blue-950/60 text-blue-300 border-blue-700',
        Interview: 'bg-amber-950/60 text-amber-300 border-amber-700',
        Offer: 'bg-emerald-950/60 text-emerald-300 border-emerald-700',
        Closed: 'bg-slate-950 text-slate-400 border-slate-700'
      };

      return `
        <div class="glass-card p-4 flex flex-wrap items-center justify-between gap-4 border-slate-800 hover:border-cyan-500/40 transition">
          <div class="space-y-1">
            <div class="flex items-center gap-2">
              <h5 class="font-bold text-sm text-white">${app.job_title}</h5>
              <span class="text-[10px] font-bold px-2 py-0.5 rounded border ${stageColors[app.stage] || stageColors.Saved}">
                ${app.stage}
              </span>
            </div>
            <div class="text-xs text-slate-400">
              <span class="text-cyan-400 font-semibold">${app.company_name}</span> &bull; 
              <span>${app.location} (${app.work_mode || 'In-Office'})</span> &bull; 
              <span class="text-emerald-400 font-mono-code">${app.salary_avg_lpa ? app.salary_avg_lpa + ' LPA' : 'Disclosed on Request'}</span>
            </div>
            <span class="text-[11px] text-slate-500 font-mono-code block">Updated: ${app.updated_at ? app.updated_at.slice(0, 10) : 'Recent'}</span>
          </div>

          <!-- Stage Transition Controls -->
          <div class="flex items-center gap-2">
            ${applyBtn}
            <div class="flex items-center gap-1 bg-slate-950 p-1 rounded-lg border border-slate-800 text-xs">
              <button onclick="updateApplicationStage('${app.job_id}', 'Saved')" class="px-2 py-0.5 rounded ${app.stage === 'Saved' ? 'bg-cyan-600 text-white font-bold' : 'text-slate-400 hover:text-white'}">Saved</button>
              <button onclick="updateApplicationStage('${app.job_id}', 'Applied')" class="px-2 py-0.5 rounded ${app.stage === 'Applied' ? 'bg-blue-600 text-white font-bold' : 'text-slate-400 hover:text-white'}">Applied</button>
              <button onclick="updateApplicationStage('${app.job_id}', 'Interview')" class="px-2 py-0.5 rounded ${app.stage === 'Interview' ? 'bg-amber-600 text-white font-bold' : 'text-slate-400 hover:text-white'}">Interview</button>
              <button onclick="updateApplicationStage('${app.job_id}', 'Offer')" class="px-2 py-0.5 rounded ${app.stage === 'Offer' ? 'bg-emerald-600 text-white font-bold' : 'text-slate-400 hover:text-white'}">Offer</button>
              <button onclick="updateApplicationStage('${app.job_id}', 'Closed')" class="px-2 py-0.5 rounded ${app.stage === 'Closed' ? 'bg-slate-700 text-white' : 'text-slate-500 hover:text-white'}">Closed</button>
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
    const res = await fetch("/api/skill-gap", {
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
    <span class="badge-matched text-xs px-3 py-1 rounded-full font-semibold flex items-center gap-1.5 shadow-sm">
      <i class="fa-solid fa-check text-[10px]"></i> ${s.skill_name}
    </span>
  `).join("") || '<span class="text-xs text-slate-500">No matching skills detected in profile yet.</span>';

  const missingContainer = document.getElementById("missingBadges");
  missingContainer.innerHTML = data.missing_skills.map(s => `
    <span class="badge-missing text-xs px-3 py-1 rounded-full font-semibold flex items-center gap-1.5 shadow-sm">
      <i class="fa-solid fa-triangle-exclamation text-[10px]"></i> ${s.skill_name} (${s.demand_pct}%)
    </span>
  `).join("") || '<span class="text-xs text-emerald-400 font-semibold">100% Core Requirements Met!</span>';

  // Render cross-role comparison
  const crossBody = document.getElementById("crossRoleTableBody");
  crossBody.innerHTML = (data.cross_comparison || []).map(c => `
    <tr class="hover:bg-slate-800/40">
      <td class="p-2.5 font-medium text-white">${c.role_name}</td>
      <td class="p-2.5 font-bold ${c.score_pct >= 60 ? 'text-emerald-400' : 'text-amber-400'}">${c.score_pct}%</td>
      <td class="p-2.5 text-slate-300">${c.matched_count}</td>
      <td class="p-2.5 text-slate-400">${c.total_required}</td>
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

  // Calculate roadmap progress
  const missingTotal = data.prioritized_roadmap.length;
  const completedCount = data.prioritized_roadmap.filter(item => practisedSkills.has(item.skill_name)).length;
  const pct = missingTotal > 0 ? Math.round((completedCount / missingTotal) * 100) : 100;
  document.getElementById("roadmapProgressPct").innerText = `${pct}% Practised`;

  if (!data.prioritized_roadmap.length) {
    container.innerHTML = `
      <div class="glass-card p-8 text-center text-emerald-400 space-y-2 border-emerald-500/40">
        <i class="fa-solid fa-award text-4xl"></i>
        <h4 class="font-bold text-lg text-white">Full Benchmark Alignment Achieved!</h4>
        <p class="text-xs text-slate-300">You have matched all essential required skills for ${data.target_role}. You are ready to submit applications!</p>
      </div>
    `;
    return;
  }

  container.innerHTML = data.prioritized_roadmap.map((item, idx) => {
    const isPractised = practisedSkills.has(item.skill_name);
    const freeRes = item.free_resources && item.free_resources.length > 0 ? item.free_resources[0] : null;

    return `
      <div class="glass-card p-5 space-y-3.5 border transition ${isPractised ? 'border-emerald-500/50 bg-emerald-950/10' : 'border-slate-800 hover:border-cyan-500/40'}">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2.5">
            <span class="w-6 h-6 rounded-full ${isPractised ? 'bg-emerald-500 text-slate-950' : 'bg-cyan-500 text-slate-950'} font-bold text-xs flex items-center justify-center font-mono-code">
              ${isPractised ? '<i class="fa-solid fa-check text-[10px]"></i>' : (idx + 1)}
            </span>
            <h5 class="font-extrabold text-sm text-white">${item.skill_name}</h5>
            <span class="text-[10px] bg-slate-950 text-slate-300 border border-slate-800 px-2 py-0.5 rounded">${item.category}</span>
            <span class="text-[10px] bg-cyan-950/60 text-cyan-300 border border-cyan-800 px-2 py-0.5 rounded font-mono-code font-bold">${item.difficulty}</span>
          </div>
          <div class="flex items-center gap-3">
            <span class="text-xs text-slate-400"><i class="fa-regular fa-clock mr-1 text-cyan-400"></i>${item.est_hours} Hours</span>
            <button onclick="togglePractisedSkill('${item.skill_name}')" class="px-3 py-1 rounded text-xs font-bold border transition ${
              isPractised 
                ? 'bg-emerald-600 text-white border-emerald-400' 
                : 'bg-slate-900 text-slate-300 hover:text-white border-slate-700'
            }">
              <i class="fa-solid ${isPractised ? 'fa-circle-check' : 'fa-circle-notch'} mr-1"></i>
              ${isPractised ? 'Practised & Added' : 'Mark as Practised'}
            </button>
          </div>
        </div>

        <!-- 1. Why it appears -->
        <div class="bg-slate-950/80 p-3 rounded-lg border border-slate-800/80 text-xs text-slate-300 space-y-1">
          <span class="font-bold text-cyan-300 block"><i class="fa-solid fa-lightbulb text-amber-400 mr-1.5"></i>Why this skill appears:</span>
          <p class="text-slate-300">${item.why_appears}</p>
        </div>

        <!-- 2. What to learn first (Prerequisites) -->
        <div class="text-xs text-slate-300">
          <span class="font-bold text-slate-400">Prerequisite to review first:</span>
          <span class="text-cyan-300 ml-1 font-semibold">${item.prerequisites && item.prerequisites.length > 0 ? item.prerequisites.join(", ") : 'Basic High School Fundamentals'}</span>
        </div>

        <!-- 3. Where to Practise & Practical Hands-on Exercise -->
        <div class="bg-gradient-to-r from-cyan-950/30 to-emerald-950/20 p-3.5 rounded-lg border border-cyan-500/30 space-y-2 text-xs">
          <div>
            <span class="font-bold text-emerald-400 block mb-0.5"><i class="fa-solid fa-laptop-code mr-1.5"></i>Practical Hands-On Exercise to Build & Discuss:</span>
            <p class="text-slate-200 leading-relaxed font-mono-code text-[11px]">${item.practical_exercise}</p>
          </div>
          ${freeRes ? `
            <div class="pt-2 border-t border-cyan-950/60 flex items-center justify-between">
              <span class="text-[11px] text-slate-400">Verified Free Open Resource: <b>${freeRes.title}</b></span>
              <a href="${freeRes.url}" target="_blank" rel="noopener noreferrer" class="text-cyan-300 hover:text-cyan-200 font-bold flex items-center gap-1 underline text-[11px]">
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
    const res = await fetch("/api/employer/submit-job", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    alert(`Success! Vacancy published for ${payload.company_name}. Students can now see this opening with real-time skill matching.`);
    document.getElementById("employerJobForm").reset();
    switchView("jobs");
    searchJobs(1);
  } catch (err) {
    alert("Error submitting vacancy. Please check required fields.");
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
    const res = await fetch(`/api/placement/report?${params.toString()}`);
    const data = await res.json();

    document.getElementById("placeOpeningsCount").innerText = data.total_active_openings;
    document.getElementById("placeEmployerCount").innerText = data.total_employers;

    const table = document.getElementById("placementSkillsTable");
    if (table) {
      table.innerHTML = data.skill_demand.map(s => `
        <tr class="hover:bg-slate-800/40">
          <td class="p-2 font-bold text-white">${s.skill_name}</td>
          <td class="p-2 text-cyan-300 font-mono-code">${s.postings_count} openings</td>
          <td class="p-2 font-bold text-emerald-400 font-mono-code">${s.demand_pct}%</td>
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
  window.location.href = `/api/placement/export-csv?${params.toString()}`;
}

// 13. Salary Analysis Estimator
async function updateSalaryAnalysis(role) {
  try {
    const skillsParam = Array.from(selectedSkills).join(",");
    const res = await fetch(`/api/salary-estimator?role=${encodeURIComponent(role)}&skills=${encodeURIComponent(skillsParam)}`);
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

// 14. Academic Documentation & Viva Defense Guide
async function loadAcademicDocs() {
  try {
    const res = await fetch("/api/academic-documentation");
    const data = await res.json();

    document.getElementById("academicAbstract").innerText = data.problem_statement;

    const mathContainer = document.getElementById("mathFormulasContainer");
    mathContainer.innerHTML = data.mathematical_models.map(m => `
      <div class="bg-slate-950/80 p-4 rounded-lg border border-cyan-900/40 space-y-2">
        <span class="text-xs font-bold text-cyan-300 block">${m.name}</span>
        <code class="text-[11px] font-mono-code text-emerald-400 block bg-slate-900 p-2 rounded">${m.formula}</code>
        <p class="text-[11px] text-slate-400">${m.description}</p>
      </div>
    `).join("");

    const vivaContainer = document.getElementById("vivaQuestionsContainer");
    vivaContainer.innerHTML = data.viva_questions.map((v, i) => `
      <div class="bg-slate-950/80 p-4 rounded-lg border border-slate-800 space-y-1.5">
        <h5 class="text-xs font-bold text-amber-300">Q${i+1}: ${v.q}</h5>
        <p class="text-xs text-slate-300 leading-relaxed"><b class="text-cyan-400">Model Answer:</b> ${v.a}</p>
      </div>
    `).join("");
  } catch (err) {
    console.error("Academic docs error:", err);
  }
}

// 15. Audit Logs
async function loadAuditLogs() {
  try {
    const res = await fetch("/api/audit-logs");
    const logs = await res.json();
    const tableBody = document.getElementById("auditTableBody");
    if (!tableBody) return;
    tableBody.innerHTML = logs.map(l => `
      <tr class="hover:bg-slate-800/40">
        <td class="p-2.5 font-mono-code text-cyan-300">${l.batch_id}</td>
        <td class="p-2.5 text-slate-400">${l.timestamp}</td>
        <td class="p-2.5 font-semibold text-white">${l.total_rows_read.toLocaleString()}</td>
        <td class="p-2.5 font-semibold text-emerald-400">${l.valid_rows_imported.toLocaleString()}</td>
        <td class="p-2.5 text-amber-400">${l.duplicates_dropped.toLocaleString()}</td>
        <td class="p-2.5"><span class="bg-emerald-950/60 text-emerald-400 border border-emerald-800 px-2 py-0.5 rounded text-[10px] font-bold">${l.status}</span></td>
        <td class="p-2.5 text-slate-400 text-[11px]">${l.details}</td>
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
    const res = await fetch("/api/parse-resume", {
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

  const res = await fetch("/api/export-pdf", {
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

  const res = await fetch("/api/export-csv", {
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
async function syncInternshalaJobs() {
  const btn = document.getElementById("syncInternshalaBtn");
  const icon = document.getElementById("syncInternshalaIcon");
  btn.disabled = true;
  icon.classList.add("fa-spin");
  try {
    const res = await fetch("/api/portals/sync-internshala", { method: "POST" });
    const data = await res.json();
    alert(data.message || "Internshala startup sync completed!");
    await loadMarketData();
    searchJobs(1);
  } catch (err) {
    console.error(err);
  } finally {
    btn.disabled = false;
    icon.classList.remove("fa-spin");
  }
}

async function syncNaukriJobs() {
  const btn = document.getElementById("syncNaukriBtn");
  const icon = document.getElementById("syncNaukriIcon");
  btn.disabled = true;
  icon.classList.add("fa-spin");
  try {
    const res = await fetch("/api/portals/sync-naukri", { method: "POST" });
    const data = await res.json();
    alert(data.message || "Naukri enterprise sync completed!");
    await loadMarketData();
    searchJobs(1);
  } catch (err) {
    console.error(err);
  } finally {
    btn.disabled = false;
    icon.classList.remove("fa-spin");
  }
}

async function syncLiveJobs() {
  const btn = document.getElementById("syncBtn");
  const icon = document.getElementById("syncIcon");
  btn.disabled = true;
  icon.classList.add("fa-spin");
  try {
    const res = await fetch("/api/sync-realtime", { method: "POST" });
    const data = await res.json();
    alert(data.message || "Consolidated real-time sync completed!");
    await loadMarketData();
    searchJobs(1);
  } catch (err) {
    console.error(err);
  } finally {
    btn.disabled = false;
    icon.classList.remove("fa-spin");
  }
}
