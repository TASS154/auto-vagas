const state = {
  filter: "todas",
  currentJob: null,
};

const els = {
  geminiStatus: document.getElementById("geminiStatus"),
  resumeMeta: document.getElementById("resumeMeta"),
  resumeInput: document.getElementById("resumeInput"),
  drop: document.getElementById("drop"),
  profileBox: document.getElementById("profileBox"),
  searchBtn: document.getElementById("searchBtn"),
  searchMsg: document.getElementById("searchMsg"),
  sources: document.getElementById("sources"),
  counts: document.getElementById("counts"),
  jobs: document.getElementById("jobs"),
  filters: document.getElementById("filters"),
  dialog: document.getElementById("applyDialog"),
  dialogTitle: document.getElementById("dialogTitle"),
  dialogMeta: document.getElementById("dialogMeta"),
  letterBox: document.getElementById("letterBox"),
  copyOpenBtn: document.getElementById("copyOpenBtn"),
  markAppliedBtn: document.getElementById("markAppliedBtn"),
  prefsForm: document.getElementById("prefsForm"),
  prefsMsg: document.getElementById("prefsMsg"),
};

async function api(path, options) {
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (response.status === 401) {
    window.location.href = "/";
    throw new Error("Digite a senha para usar este app.");
  }
  if (!response.ok) throw new Error(data.detail || "Falha na requisição");
  return data;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function safeUrl(value) {
  try {
    const url = new URL(value, window.location.origin);
    if (url.protocol === "http:" || url.protocol === "https:") return url.href;
  } catch (_err) {
    return "#";
  }
  return "#";
}

function renderProfile(profile) {
  if (!profile || !profile.profile || !profile.profile.headline) {
    els.profileBox.hidden = true;
    return;
  }
  const p = profile.profile;
  els.profileBox.hidden = false;
  els.profileBox.innerHTML = `
    <strong>${escapeHtml(p.name || "Perfil")}</strong>
    <div>${escapeHtml(p.headline || "")} · ${escapeHtml(p.location || "")} · ${escapeHtml(p.seniority || "")}</div>
    <div class="muted">${escapeHtml((p.search_queries || []).join(" · "))}</div>
  `;
}

function fillPreferences(prefs) {
  if (!prefs) return;
  document.getElementById("prefLocation").value = prefs.location || "";
  document.getElementById("prefStart").value = prefs.start_time || "09:00";
  document.getElementById("prefEnd").value = prefs.end_time || "18:00";
  document.getElementById("prefHours").value = prefs.hours_per_day || 8;
  document.getElementById("prefSeniority").value = prefs.seniority || "";
  document.getElementById("prefSalary").value = prefs.min_salary || "";
  document.getElementById("prefInclude").value = prefs.include_keywords || "";
  document.getElementById("prefExclude").value = prefs.exclude_keywords || "";
  document.getElementById("prefUnknown").checked = prefs.keep_unknown_schedule !== false;
  document.querySelectorAll("input[name=workplace]").forEach((input) => {
    input.checked = (prefs.workplaces || []).includes(input.value);
  });
  document.querySelectorAll("input[name=contract]").forEach((input) => {
    input.checked = (prefs.contracts || []).includes(input.value);
  });
}

function readPreferences() {
  return {
    location: document.getElementById("prefLocation").value,
    start_time: document.getElementById("prefStart").value,
    end_time: document.getElementById("prefEnd").value,
    hours_per_day: Number(document.getElementById("prefHours").value || 0) || null,
    seniority: document.getElementById("prefSeniority").value,
    min_salary: document.getElementById("prefSalary").value ? Number(document.getElementById("prefSalary").value) : null,
    include_keywords: document.getElementById("prefInclude").value,
    exclude_keywords: document.getElementById("prefExclude").value,
    keep_unknown_schedule: document.getElementById("prefUnknown").checked,
    workplaces: [...document.querySelectorAll("input[name=workplace]:checked")].map((input) => input.value),
    contracts: [...document.querySelectorAll("input[name=contract]:checked")].map((input) => input.value),
  };
}

function renderSources(search) {
  const sources = search?.sources || {};
  els.sources.innerHTML = Object.values(sources)
    .map((item) => `<span class="source ${item.ok ? "ok" : "fail"}">${escapeHtml(item.label)}: ${item.ok ? escapeHtml(item.count) : escapeHtml(item.error || "falhou")}</span>`)
    .join("");
}

function renderJobs(jobs) {
  const visible = jobs.filter((job) => state.filter === "todas" || job.status === state.filter);
  if (!visible.length) {
    els.jobs.innerHTML = `<p class="muted">Nenhuma vaga neste filtro.</p>`;
    return;
  }
  els.jobs.innerHTML = visible
    .map(
      (job) => `
      <article class="job">
        <header>
          <div>
            <strong>${escapeHtml(job.title)}</strong>
            <div class="meta">${escapeHtml(job.company || "Empresa não informada")} · ${escapeHtml(job.location || "Local não informado")} · ${escapeHtml(job.workplace || "modalidade não informada")} · ${escapeHtml(job.source)}</div>
            <div class="meta">${job.schedule_start || job.schedule_end ? `Jornada ${escapeHtml(job.schedule_start || "?")} às ${escapeHtml(job.schedule_end || "?")}` : "Horário não informado"}${job.hours_per_day ? ` · ${escapeHtml(job.hours_per_day)}h/dia` : ""}${job.contract ? ` · ${escapeHtml(job.contract.toUpperCase())}` : ""}</div>
          </div>
          <div class="score">${escapeHtml(job.score ?? "-")}</div>
        </header>
        <div class="reasons">${escapeHtml((job.reasons || []).join(" "))}</div>
        ${job.gaps?.length ? `<div class="meta">Lacunas: ${escapeHtml(job.gaps.join("; "))}</div>` : ""}
        <div class="job-actions">
          <button class="primary" data-prepare="${escapeHtml(job.id)}">Preparar candidatura</button>
          <a class="chip" href="${escapeHtml(safeUrl(job.url))}" target="_blank" rel="noreferrer">Abrir vaga</a>
          <button class="ghost" data-ignore="${escapeHtml(job.id)}">Ignorar</button>
        </div>
      </article>`
    )
    .join("");
}

async function refresh() {
  const data = await api("/api/state");
  els.geminiStatus.textContent = data.gemini ? "Gemini conectado" : "Gemini sem chave";
  els.resumeMeta.textContent = data.profile
    ? `Arquivo atual: ${data.profile.filename}`
    : "Nenhum arquivo enviado ainda.";
  renderProfile(data.profile);
  if (!els.prefsForm.dataset.dirty) fillPreferences(data.preferences);
  els.searchMsg.textContent = data.search?.message || "A busca usa o Gemini para montar os termos e ranquear o resultado.";
  els.searchBtn.disabled = data.running;
  renderSources(data.search);
  els.counts.textContent = `${data.counts.total} vagas · ${data.counts.nova} novas · ${data.counts.pronta} prontas · ${data.counts.candidatado} candidatadas`;
  renderJobs(data.jobs);
  if (data.running) setTimeout(refresh, 1500);
}

async function upload(file) {
  const body = new FormData();
  body.append("file", file);
  await api("/api/resume", { method: "POST", body });
  await refresh();
}

els.resumeInput.addEventListener("change", (event) => {
  const file = event.target.files[0];
  if (file) upload(file).catch((err) => alert(err.message));
});

els.drop.addEventListener("dragover", (event) => event.preventDefault());
els.drop.addEventListener("drop", (event) => {
  event.preventDefault();
  const file = event.dataTransfer.files[0];
  if (file) upload(file).catch((err) => alert(err.message));
});

els.prefsForm.addEventListener("input", () => {
  els.prefsForm.dataset.dirty = "1";
});

els.prefsForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await api("/api/preferences", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(readPreferences()),
    });
    els.prefsForm.dataset.dirty = "";
    els.prefsMsg.textContent = "Preferências salvas.";
    await refresh();
  } catch (err) {
    alert(err.message);
  }
});

els.searchBtn.addEventListener("click", async () => {
  try {
    await api("/api/preferences", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(readPreferences()),
    });
    els.prefsForm.dataset.dirty = "";
    await api("/api/search", { method: "POST" });
    await refresh();
  } catch (err) {
    alert(err.message);
  }
});

els.filters.addEventListener("click", (event) => {
  const button = event.target.closest("[data-filter]");
  if (!button) return;
  state.filter = button.dataset.filter;
  document.querySelectorAll(".chip[data-filter]").forEach((chip) => chip.classList.toggle("active", chip === button));
  refresh();
});

els.jobs.addEventListener("click", async (event) => {
  const prepareId = event.target.dataset.prepare;
  const ignoreId = event.target.dataset.ignore;
  try {
    if (prepareId) {
      const data = await api(`/api/jobs/${prepareId}/prepare`, { method: "POST" });
      const job = (await api("/api/state")).jobs.find((item) => String(item.id) === String(prepareId));
      state.currentJob = job;
      els.dialogTitle.textContent = job.title;
      els.dialogMeta.textContent = `${job.company || ""} · ${safeUrl(job.url)}`;
      els.letterBox.value = data.cover_letter;
      els.dialog.showModal();
    }
    if (ignoreId) {
      await api(`/api/jobs/${ignoreId}/ignore`, { method: "POST" });
      await refresh();
    }
  } catch (err) {
    alert(err.message);
  }
});

els.copyOpenBtn.addEventListener("click", async () => {
  await navigator.clipboard.writeText(els.letterBox.value);
  if (state.currentJob) window.open(safeUrl(state.currentJob.url), "_blank", "noopener");
});

els.markAppliedBtn.addEventListener("click", async () => {
  if (!state.currentJob) return;
  await api(`/api/jobs/${state.currentJob.id}/applied`, { method: "POST" });
  els.dialog.close();
  await refresh();
});

refresh().catch((err) => {
  els.searchMsg.textContent = err.message;
});
