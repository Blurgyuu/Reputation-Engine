/* Frontend controller for ReputaFlow SaaS Dashboard */

const PRESETS = {
  dirty: {
    author: "Emilio B.",
    rating: 3,
    content: "Me gustó el servicio, pero estaba sucio y me sentí incómodo.",
  },
  noise: {
    author: "Isabella N.",
    rating: 3,
    content: "La atención estuvo bien, pero no me gustó la música de espera ni el color de las sillas.",
  },
  praise: {
    author: "Gabriela H.",
    rating: 5,
    content: "¡Súper rápido el ingreso, limpieza facial sin dolor y mi piel quedó espectacular!",
  },
};

let state = {
  settings: null,
  reviews: [],
  overview: null,
  filter: "all",
  selectedId: null,
  isAdmin: sessionStorage.getItem("reputaflow_admin") === "1",
};

const $ = (sel) => document.querySelector(sel);

function showToast(msg) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 2600);
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Error en la solicitud");
  return data;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function stars(n) {
  return "★".repeat(n) + "☆".repeat(5 - n);
}

function badgeFor(cat) {
  if (cat === "actionable") return '<span class="badge badge-actionable">Mejora Real</span>';
  if (cat === "noise") return '<span class="badge badge-noise">Ruido (Gusto)</span>';
  return '<span class="badge badge-praise">Elogio 5★</span>';
}

function switchTab(tabName) {
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
  $("#sidebar").classList.remove("open");
}

function renderAdminVisibility() {
  document.querySelectorAll(".admin-only").forEach((el) => {
    el.classList.toggle("hidden", !state.isAdmin);
  });
  const btn = $("#adminToggleBtn");
  if (btn) btn.textContent = state.isAdmin ? "Salir de Admin" : "Acceso Admin";
  if (!state.isAdmin && $("#tab-settings").classList.contains("active")) {
    switchTab("reviews");
  }
}

function applyBrandTheme() {
  const s = state.settings;
  if (!s) return;
  document.documentElement.style.setProperty("--brand", s.brand_color || "#0f766e");
  $("#clinicTitle").textContent = s.clinic_name;
  $("#sidebarClinic").textContent = s.clinic_name;
  $("#brandMark").textContent = s.clinic_name.charAt(0).toUpperCase();
  $("#qrClinicName").textContent = s.clinic_name;
  $("#qrUrlLabel").textContent = s.review_url;

  $("#autoReplyBadge").textContent = s.auto_reply ? "Auto-Respuesta: ACTIVA" : "Modo Borrador";
  $("#engineBadge").textContent = s.has_gemini_key ? "Motor: Gemini Flash API" : "Motor: IA Local ($0)";
}

function renderKpisAndAnalytics() {
  const o = state.overview;
  if (!o) return;
  $("#kpiRating").textContent = `${o.avg_rating} ★`;
  $("#kpiTotal").textContent = `${o.total_reviews} reseñas totales`;
  $("#kpiResponse").textContent = `${o.response_rate_pct}%`;
  $("#kpiActionable").textContent = o.actionable_count;
  $("#kpiNoise").textContent = `${o.noise_filtered_pct}%`;
  $("#kpiNoiseSub").textContent = `${o.noise_count} quejas subjetivas ocultas`;

  // Rating Distribution Bars (Birdeye style)
  const total = Math.max(state.reviews.length, 1);
  const counts = [5, 4, 3, 2, 1].map((star) => ({
    star,
    count: state.reviews.filter((r) => r.rating === star).length,
  }));
  $("#ratingBars").innerHTML = counts
    .map((c) => {
      const pct = Math.round((c.count / total) * 100);
      return `
        <div class="rbar-row">
          <span>${c.star} ★</span>
          <div class="rbar-track"><div class="rbar-fill" style="width:${pct}%"></div></div>
          <span>${c.count}</span>
        </div>
      `;
    })
    .join("");

  // AI Signal vs Noise Bar
  const pPct = Math.round((o.praise_count / total) * 100);
  const aPct = Math.round((o.actionable_count / total) * 100);
  const nPct = Math.max(0, 100 - pPct - aPct);
  $("#triageBreakdown").innerHTML = `
    <div class="triage-bar">
      <div class="triage-seg-praise" style="width:${pPct}%"></div>
      <div class="triage-seg-action" style="width:${aPct}%"></div>
      <div class="triage-seg-noise" style="width:${nPct}%"></div>
    </div>
    <div class="triage-legend">
      <div class="triage-row"><span><i class="triage-dot" style="background:#10b981"></i>Elogios 5★ (Redes)</span><strong>${o.praise_count}</strong></div>
      <div class="triage-row"><span><i class="triage-dot" style="background:#f59e0b"></i>Mejoras Reales (Atender)</span><strong>${o.actionable_count}</strong></div>
      <div class="triage-row"><span><i class="triage-dot" style="background:#94a3b8"></i>Ruido Filtrado (Ignorar)</span><strong>${o.noise_count}</strong></div>
    </div>
  `;
}

function renderInbox() {
  const filtered = state.reviews.filter((r) => state.filter === "all" || r.category === state.filter);
  const listEl = $("#inboxList");
  const detailEl = $("#inboxDetail");

  if (!filtered.length) {
    listEl.innerHTML = '<div style="padding:20px" class="muted">No hay reseñas en este filtro.</div>';
    detailEl.innerHTML = '<p class="muted">Selecciona otra categoría para inspeccionar reseñas.</p>';
    return;
  }

  if (!filtered.some((r) => r.id === state.selectedId)) {
    state.selectedId = filtered[0].id;
  }

  listEl.innerHTML = filtered
    .map(
      (r) => `
      <div class="inbox-row ${r.id === state.selectedId ? "selected" : ""}" data-select-id="${r.id}">
        <div class="inbox-row-top">
          <span class="inbox-author"><span class="g-badge">G</span>${escapeHtml(r.author)}</span>
          <span class="stars">${stars(r.rating)}</span>
        </div>
        <div class="inbox-snippet">${escapeHtml(r.content)}</div>
        <div class="inbox-meta">
          <span>${escapeHtml(r.created_at)}</span>
          ${badgeFor(r.category)}
        </div>
      </div>
    `
    )
    .join("");

  const active = filtered.find((r) => r.id === state.selectedId) || filtered[0];
  const noteClass =
    active.category === "noise" ? "is-noise" : active.category === "praise" ? "is-praise" : "";

  detailEl.innerHTML = `
    <div class="review-top" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
      <div>
        <strong style="font-size:18px;">${escapeHtml(active.author)}</strong>
        <span class="stars" style="margin-left:8px;">${stars(active.rating)}</span>
        <span class="muted" style="margin-left:8px;">${escapeHtml(active.created_at)} · Google Maps</span>
      </div>
      <div>${badgeFor(active.category)}</div>
    </div>

    <div class="detail-quote">"${escapeHtml(active.content)}"</div>

    <div class="filter-note ${noteClass}">
      <strong>Diagnóstico IA (${escapeHtml(active.issue_area)}):</strong> ${escapeHtml(active.filter_reason)}
      ${active.suggested_fix ? `<br><br><strong>Solución Sugerida:</strong> ${escapeHtml(active.suggested_fix)}` : ""}
    </div>

    <div class="reply-box">
      <div class="reply-header">
        <span>Respuesta Pública IA (${active.reply_status === "posted" ? "Publicada en Google" : "Borrador — Por aprobar"})</span>
      </div>
      <textarea class="reply-textarea" id="reply-${active.id}">${escapeHtml(active.ai_reply)}</textarea>
      <div class="btn-row">
        <button class="btn btn-primary btn-sm save-reply-btn" data-id="${active.id}">
          ${active.reply_status === "posted" ? "Actualizar Respuesta" : "Aprobar y Publicar"}
        </button>
      </div>
    </div>
  `;
}

function renderOverview() {
  const o = state.overview;
  if (!o) return;

  const impEl = $("#improvementsList");
  if (!o.improvements.length) {
    impEl.innerHTML = '<p class="muted">No se detectaron fallas operativas esta semana.</p>';
  } else {
    impEl.innerHTML = o.improvements
      .map(
        (item) => `
        <div class="insight-item">
          <div class="insight-head">
            <span>${escapeHtml(item.issue_area)}</span>
            <span class="badge badge-actionable">${item.count} reseña${item.count > 1 ? "s" : ""}</span>
          </div>
          <div class="muted">${item.examples.map((e) => `${escapeHtml(e.author)}: ${escapeHtml(e.reason)}`).join(" • ")}</div>
          <div class="fix-pill">Solución Recomendada: ${escapeHtml(item.suggested_fix)}</div>
        </div>
      `
      )
      .join("");
  }

  const noiseEl = $("#noiseList");
  if (!o.filtered_noise.length) {
    noiseEl.innerHTML = '<p class="muted">Aún no se ha filtrado ruido por gusto personal.</p>';
  } else {
    noiseEl.innerHTML = o.filtered_noise
      .map(
        (n) => `
        <div class="insight-item noise-item">
          <div class="insight-head">
            <span>${escapeHtml(n.author)} (${n.rating}★)</span>
            <span class="badge badge-noise">Filtrado</span>
          </div>
          <p class="review-text">"${escapeHtml(n.content)}"</p>
          <div class="muted">Motivo del filtro: ${escapeHtml(n.filter_reason)}</div>
        </div>
      `
      )
      .join("");
  }
}

function drawSocialCard(review) {
  const canvas = $("#socialCanvas");
  const ctx = canvas.getContext("2d");
  const s = state.settings;
  const brand = s?.brand_color || "#0f766e";
  const W = canvas.width;
  const H = canvas.height;

  const grad = ctx.createLinearGradient(0, 0, W, H);
  grad.addColorStop(0, brand);
  grad.addColorStop(1, "#0f172a");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  ctx.fillStyle = "#ffffff";
  ctx.beginPath();
  ctx.roundRect(56, 72, W - 112, H - 144, 28);
  ctx.fill();

  ctx.fillStyle = "#f59e0b";
  ctx.font = "bold 42px -apple-system, BlinkMacSystemFont, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText("★ ★ ★ ★ ★", W / 2, 162);

  ctx.fillStyle = "#0f172a";
  ctx.font = "600 30px -apple-system, BlinkMacSystemFont, sans-serif";
  const words = `"${review.content}"`.split(" ");
  const lines = [];
  let line = "";
  for (const w of words) {
    const test = line ? `${line} ${w}` : w;
    if (ctx.measureText(test).width > W - 200) {
      lines.push(line);
      line = w;
    } else {
      line = test;
    }
  }
  if (line) lines.push(line);

  const startY = 260 - Math.min(lines.length, 6) * 8;
  lines.slice(0, 7).forEach((l, idx) => {
    ctx.fillText(l, W / 2, startY + idx * 44);
  });

  ctx.fillStyle = brand;
  ctx.font = "bold 24px -apple-system, BlinkMacSystemFont, sans-serif";
  ctx.fillText(`— ${review.author}, Paciente Verificado`, W / 2, H - 165);

  ctx.fillStyle = "#64748b";
  ctx.font = "600 20px -apple-system, BlinkMacSystemFont, sans-serif";
  ctx.fillText(`${s?.clinic_name || ""}  •  ${s?.clinic_handle || ""}`, W / 2, H - 115);
}

function renderGrowthTab() {
  const praiseReviews = state.reviews.filter((r) => r.rating >= 4);
  const select = $("#praiseSelect");
  select.innerHTML = praiseReviews
    .map((r) => `<option value="${r.id}">${escapeHtml(r.author)} (${r.rating}★) — ${escapeHtml(r.content.slice(0, 48))}...</option>`)
    .join("");

  if (praiseReviews.length) drawSocialCard(praiseReviews[0]);
  if (state.settings && typeof window.renderQrToCanvas === "function") {
    window.renderQrToCanvas($("#qrCanvas"), state.settings.review_url, "#0f172a");
  }
}

function renderSettingsForm() {
  const s = state.settings;
  if (!s) return;
  $("#setClinicName").value = s.clinic_name;
  $("#setHandle").value = s.clinic_handle;
  $("#setTone").value = s.tone;
  $("#setColor").value = s.brand_color;
  $("#setReviewUrl").value = s.review_url;
  $("#setAutoReply").checked = s.auto_reply;
  $("#keyStatus").textContent = s.has_gemini_key ? `(Guardada: ${s.gemini_api_key_masked})` : "(Usando motor local $0)";
}

function renderAll() {
  renderAdminVisibility();
  applyBrandTheme();
  renderKpisAndAnalytics();
  renderInbox();
  renderOverview();
  renderGrowthTab();
  renderSettingsForm();
}

async function loadDashboard() {
  const data = await api("/api/dashboard");
  state.settings = data.settings;
  state.reviews = data.reviews;
  state.overview = data.overview;
  renderAll();
}

// Navigation & Events
document.querySelectorAll(".nav-item").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

$("#menuToggle").addEventListener("click", () => {
  $("#sidebar").classList.toggle("open");
});

$("#quickGoGrowthBtn").addEventListener("click", () => switchTab("growth"));

document.querySelectorAll(".filter-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    document.querySelectorAll(".filter-pill").forEach((p) => p.classList.remove("active"));
    pill.classList.add("active");
    state.filter = pill.dataset.filter;
    renderInbox();
  });
});

$("#inboxList").addEventListener("click", (e) => {
  const row = e.target.closest("[data-select-id]");
  if (!row) return;
  state.selectedId = Number(row.dataset.selectId);
  renderInbox();
});

document.querySelectorAll("[data-preset]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const p = PRESETS[btn.dataset.preset];
    $("#simAuthor").value = p.author;
    $("#simRating").value = String(p.rating);
    $("#simContent").value = p.content;
  });
});

$("#simForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const submitBtn = $("#simSubmit");
  submitBtn.disabled = true;
  submitBtn.textContent = "Analizando...";
  try {
    const res = await api("/api/reviews", {
      method: "POST",
      body: JSON.stringify({
        author: $("#simAuthor").value,
        rating: Number($("#simRating").value),
        content: $("#simContent").value,
      }),
    });
    state.reviews.unshift(res.review);
    state.overview = res.overview;
    state.selectedId = res.review.id;
    $("#simForm").reset();
    renderAll();
    showToast(`Analizado (${res.engine_used}): ${res.review.issue_area}`);
  } catch (err) {
    showToast(err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Analizar y Responder";
  }
});

$("#inboxDetail").addEventListener("click", async (e) => {
  const btn = e.target.closest(".save-reply-btn");
  if (!btn) return;
  const id = Number(btn.dataset.id);
  const text = $(`#reply-${id}`).value;
  try {
    const res = await api(`/api/reviews/${id}/reply`, {
      method: "POST",
      body: JSON.stringify({ ai_reply: text, reply_status: "posted" }),
    });
    state.reviews = state.reviews.map((r) => (r.id === id ? res.review : r));
    state.overview = res.overview;
    renderAll();
    showToast("¡Respuesta guardada y marcada como publicada!");
  } catch (err) {
    showToast(err.message);
  }
});

$("#praiseSelect").addEventListener("change", (e) => {
  const rev = state.reviews.find((r) => r.id === Number(e.target.value));
  if (rev) drawSocialCard(rev);
});

$("#downloadCardBtn").addEventListener("click", () => {
  const link = document.createElement("a");
  link.download = "resena-5-estrellas.png";
  link.href = $("#socialCanvas").toDataURL("image/png");
  link.click();
  showToast("¡Imagen 5★ descargada!");
});

$("#copyCaptionBtn").addEventListener("click", async () => {
  const rev = state.reviews.find((r) => r.id === Number($("#praiseSelect").value));
  if (!rev) return;
  const caption = `"${rev.content}" — ${rev.author} ⭐⭐⭐⭐⭐\n\n¡Gracias por confiar en ${state.settings.clinic_name}! Agenda tu cita por el enlace en nuestra bio. ${state.settings.clinic_handle}`;
  await navigator.clipboard.writeText(caption);
  showToast("¡Texto copiado para Instagram/Facebook!");
});

$("#downloadQrBtn").addEventListener("click", () => {
  const link = document.createElement("a");
  link.download = "codigo-qr-resenas.png";
  link.href = $("#qrCanvas").toDataURL("image/png");
  link.click();
  showToast("¡Código QR descargado!");
});

async function copyDigest() {
  const o = state.overview;
  const lines = [
    `${state.settings.clinic_name} — Resumen Semanal de Reputación`,
    `Promedio: ${o.avg_rating}★ | Respuesta Auto: ${o.response_rate_pct}% | Ruido Filtrado: ${o.noise_filtered_pct}%`,
    "",
    "QUÉ VALE LA PENA CORREGIR:",
    ...o.improvements.map((i) => `- ${i.issue_area} (${i.count}x): ${i.suggested_fix}`),
  ];
  await navigator.clipboard.writeText(lines.join("\n"));
  showToast("¡Resumen semanal copiado!");
}

$("#copyDigestBtn").addEventListener("click", copyDigest);
$("#quickCopyDigestBtn").addEventListener("click", copyDigest);

$("#settingsForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const payload = {
      clinic_name: $("#setClinicName").value,
      clinic_handle: $("#setHandle").value,
      tone: $("#setTone").value,
      brand_color: $("#setColor").value,
      review_url: $("#setReviewUrl").value,
      auto_reply: $("#setAutoReply").checked,
    };
    const keyVal = $("#setGeminiKey").value.trim();
    if (keyVal) payload.gemini_api_key = keyVal;

    const res = await api("/api/settings", { method: "POST", body: JSON.stringify(payload) });
    state.settings = res.settings;
    $("#setGeminiKey").value = "";
    renderAll();
    showToast("¡Configuración guardada!");
  } catch (err) {
    showToast(err.message);
  }
});

$("#clearKeyBtn").addEventListener("click", async () => {
  const res = await api("/api/settings", {
    method: "POST",
    body: JSON.stringify({ gemini_api_key: "__CLEAR__" }),
  });
  state.settings = res.settings;
  renderAll();
  showToast("Clave API borrada — usando motor local gratis ($0).");
});

$("#adminToggleBtn").addEventListener("click", async () => {
  if (state.isAdmin) {
    state.isAdmin = false;
    sessionStorage.removeItem("reputaflow_admin");
    renderAdminVisibility();
    showToast("Vista de cliente activa (Ajustes ocultos).");
    return;
  }
  const pin = window.prompt("Ingresa el PIN de Admin (por defecto: 1234):");
  if (!pin) return;
  try {
    await api("/api/admin/verify", { method: "POST", body: JSON.stringify({ pin }) });
    state.isAdmin = true;
    sessionStorage.setItem("reputaflow_admin", "1");
    renderAdminVisibility();
    showToast("Modo Admin activado.");
  } catch (err) {
    showToast(err.message);
  }
});

loadDashboard().catch((err) => showToast(err.message));
