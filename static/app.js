/* Frontend controller for ReputaFlow Clinic Dashboard */

const PRESETS = {
  wait: {
    author: "Carlos T.",
    rating: 2,
    content: "Love the doctor, but I waited 50 minutes past my scheduled slot and nobody told me there was a delay.",
  },
  noise: {
    author: "Isabella N.",
    rating: 3,
    content: "Service was fine, just wasn't a fan of the lobby playlist and the chairs felt too firm for my taste.",
  },
  praise: {
    author: "Gabriela H.",
    rating: 5,
    content: "Fastest check-in ever, painless laser facial, and my skin looks incredible three days later!",
  },
};

let state = {
  settings: null,
  reviews: [],
  overview: null,
  filter: "all",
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
  if (!res.ok) throw new Error(data.error || "Request failed");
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
  if (cat === "actionable") return '<span class="badge badge-actionable">Actionable Issue</span>';
  if (cat === "noise") return '<span class="badge badge-noise">Noise Filtered (Taste)</span>';
  return '<span class="badge badge-praise">5-Star Praise</span>';
}

function applyBrandTheme() {
  const s = state.settings;
  if (!s) return;
  document.documentElement.style.setProperty("--brand", s.brand_color || "#0f766e");
  $("#clinicTitle").textContent = s.clinic_name;
  $("#brandMark").textContent = s.clinic_name.charAt(0).toUpperCase();
  $("#qrClinicName").textContent = s.clinic_name;
  $("#qrUrlLabel").textContent = s.review_url;

  const autoBadge = $("#autoReplyBadge");
  autoBadge.textContent = s.auto_reply ? "Auto-Reply: ON" : "Auto-Reply: Draft Mode";
  autoBadge.classList.toggle("active", s.auto_reply);

  const engBadge = $("#engineBadge");
  engBadge.textContent = s.has_gemini_key ? "Engine: Gemini Flash API" : "Engine: $0 Local AI";
  engBadge.classList.toggle("active", s.has_gemini_key);
}

function renderKpis() {
  const o = state.overview;
  if (!o) return;
  $("#kpiRating").textContent = `${o.avg_rating} ★`;
  $("#kpiTotal").textContent = `${o.total_reviews} total reviews`;
  $("#kpiResponse").textContent = `${o.response_rate_pct}%`;
  $("#kpiActionable").textContent = o.actionable_count;
  $("#kpiNoise").textContent = `${o.noise_filtered_pct}%`;
  $("#kpiNoiseSub").textContent = `${o.noise_count} low/mid rants filtered`;
}

function renderReviews() {
  const list = $("#reviewsList");
  const filtered = state.reviews.filter((r) => state.filter === "all" || r.category === state.filter);
  if (!filtered.length) {
    list.innerHTML = '<div class="panel-card muted">No reviews in this filter yet.</div>';
    return;
  }

  list.innerHTML = filtered
    .map(
      (r) => `
      <article class="review-card" data-id="${r.id}">
        <div class="review-top">
          <div>
            <span class="review-author">${escapeHtml(r.author)}</span>
            <span class="stars">${stars(r.rating)}</span>
            <span class="review-date">${escapeHtml(r.created_at)}</span>
          </div>
          <div>${badgeFor(r.category)}</div>
        </div>
        <p class="review-text">"${escapeHtml(r.content)}"</p>
        <div class="filter-note">
          <strong>AI Classification (${escapeHtml(r.issue_area)}):</strong> ${escapeHtml(r.filter_reason)}
          ${r.suggested_fix ? `<br><strong>Suggested Fix:</strong> ${escapeHtml(r.suggested_fix)}` : ""}
        </div>
        <div class="reply-box">
          <div class="reply-header">
            <span>AI Public Reply (${r.reply_status === "posted" ? "Posted to Google" : "Draft — Needs Approval"})</span>
          </div>
          <textarea class="reply-textarea" id="reply-${r.id}">${escapeHtml(r.ai_reply)}</textarea>
          <div class="btn-row">
            <button class="btn btn-primary btn-sm save-reply-btn" data-id="${r.id}" data-status="posted">
              ${r.reply_status === "posted" ? "Update Posted Reply" : "Approve &amp; Post Reply"}
            </button>
          </div>
        </div>
      </article>
    `
    )
    .join("");
}

function renderOverview() {
  const o = state.overview;
  if (!o) return;

  const impEl = $("#improvementsList");
  if (!o.improvements.length) {
    impEl.innerHTML = '<p class="muted">No operational issues flagged this week.</p>';
  } else {
    impEl.innerHTML = o.improvements
      .map(
        (item) => `
        <div class="insight-item">
          <div class="insight-head">
            <span>${escapeHtml(item.issue_area)}</span>
            <span class="badge badge-actionable">${item.count} review${item.count > 1 ? "s" : ""}</span>
          </div>
          <div class="muted">${item.examples.map((e) => `${escapeHtml(e.author)}: ${escapeHtml(e.reason)}`).join(" • ")}</div>
          <div class="fix-pill">Recommended Fix: ${escapeHtml(item.suggested_fix)}</div>
        </div>
      `
      )
      .join("");
  }

  const noiseEl = $("#noiseList");
  if (!o.filtered_noise.length) {
    noiseEl.innerHTML = '<p class="muted">No personal-taste noise filtered yet.</p>';
  } else {
    noiseEl.innerHTML = o.filtered_noise
      .map(
        (n) => `
        <div class="insight-item noise-item">
          <div class="insight-head">
            <span>${escapeHtml(n.author)} (${n.rating}★)</span>
            <span class="badge badge-noise">Filtered Out</span>
          </div>
          <p class="review-text">"${escapeHtml(n.content)}"</p>
          <div class="muted">Why ignored: ${escapeHtml(n.filter_reason)}</div>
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

  // Background gradient
  const grad = ctx.createLinearGradient(0, 0, W, H);
  grad.addColorStop(0, brand);
  grad.addColorStop(1, "#0f172a");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  // Inner white card
  ctx.fillStyle = "#ffffff";
  ctx.beginPath();
  ctx.roundRect(56, 72, W - 112, H - 144, 28);
  ctx.fill();

  // Top stars
  ctx.fillStyle = "#f59e0b";
  ctx.font = "bold 42px -apple-system, BlinkMacSystemFont, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText("★ ★ ★ ★ ★", W / 2, 162);

  // Quote text wrapped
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

  // Author & clinic footer
  ctx.fillStyle = brand;
  ctx.font = "bold 24px -apple-system, BlinkMacSystemFont, sans-serif";
  ctx.fillText(`— ${review.author}, Verified Patient`, W / 2, H - 165);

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

  if (praiseReviews.length) {
    drawSocialCard(praiseReviews[0]);
  }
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
  $("#keyStatus").textContent = s.has_gemini_key ? `(Saved: ${s.gemini_api_key_masked})` : "(Using $0 local mode)";
}

function renderAdminVisibility() {
  document.querySelectorAll(".admin-only").forEach((el) => {
    el.classList.toggle("hidden", !state.isAdmin);
  });
  const btn = $("#adminToggleBtn");
  if (btn) btn.textContent = state.isAdmin ? "Exit Admin" : "Admin Login";
  if (!state.isAdmin && $("#tab-settings").classList.contains("active")) {
    document.querySelector('.tab[data-tab="reviews"]').click();
  }
}

function renderAll() {
  renderAdminVisibility();
  applyBrandTheme();
  renderKpis();
  renderReviews();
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

// Event Wiring
document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    $(`#tab-${btn.dataset.tab}`).classList.add("active");
  });
});

document.querySelectorAll(".filter-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    document.querySelectorAll(".filter-pill").forEach((p) => p.classList.remove("active"));
    pill.classList.add("active");
    state.filter = pill.dataset.filter;
    renderReviews();
  });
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
  submitBtn.textContent = "Analyzing...";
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
    $("#simForm").reset();
    renderAll();
    showToast(`Analyzed via ${res.engine_used}: ${res.review.category.toUpperCase()}`);
  } catch (err) {
    showToast(err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Analyze & Draft Reply";
  }
});

$("#reviewsList").addEventListener("click", async (e) => {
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
    showToast("Reply saved and marked posted!");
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
  link.download = "5-star-review-card.png";
  link.href = $("#socialCanvas").toDataURL("image/png");
  link.click();
  showToast("Downloaded 5-star social graphic!");
});

$("#copyCaptionBtn").addEventListener("click", async () => {
  const rev = state.reviews.find((r) => r.id === Number($("#praiseSelect").value));
  if (!rev) return;
  const caption = `"${rev.content}" — ${rev.author} ⭐⭐⭐⭐⭐\n\nThank you for trusting ${state.settings.clinic_name}! Book your next visit via the link in bio. ${state.settings.clinic_handle}`;
  await navigator.clipboard.writeText(caption);
  showToast("Copied Instagram/Facebook caption!");
});

$("#downloadQrBtn").addEventListener("click", () => {
  const link = document.createElement("a");
  link.download = "google-review-qr.png";
  link.href = $("#qrCanvas").toDataURL("image/png");
  link.click();
  showToast("Downloaded Google Review QR code!");
});

$("#copyDigestBtn").addEventListener("click", async () => {
  const o = state.overview;
  const lines = [
    `${state.settings.clinic_name} — Weekly Reputation Overview`,
    `Avg Rating: ${o.avg_rating}★ | Auto-Response: ${o.response_rate_pct}% | Noise Filtered: ${o.noise_filtered_pct}%`,
    "",
    "WHAT'S WORTH FIXING:",
    ...o.improvements.map((i) => `- ${i.issue_area} (${i.count}x): ${i.suggested_fix}`),
  ];
  await navigator.clipboard.writeText(lines.join("\n"));
  showToast("Copied weekly owner digest!");
});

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
    showToast("Settings saved!");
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
  showToast("API key cleared — using $0 local AI engine.");
});

$("#adminToggleBtn").addEventListener("click", async () => {
  if (state.isAdmin) {
    state.isAdmin = false;
    sessionStorage.removeItem("reputaflow_admin");
    renderAdminVisibility();
    showToast("Client view active (Settings hidden).");
    return;
  }
  const pin = window.prompt("Enter Admin PIN (default: 1234):");
  if (!pin) return;
  try {
    await api("/api/admin/verify", { method: "POST", body: JSON.stringify({ pin }) });
    state.isAdmin = true;
    sessionStorage.setItem("reputaflow_admin", "1");
    renderAdminVisibility();
    showToast("Admin mode unlocked.");
  } catch (err) {
    showToast(err.message);
  }
});

loadDashboard().catch((err) => showToast(err.message));
