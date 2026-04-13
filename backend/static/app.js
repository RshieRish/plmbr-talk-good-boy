const state = {
  contacts: [],
  threads: [],
  questions: [],
  logs: [],
  settings: null,
  plmbrStatus: null,
};

const $ = (selector) => document.querySelector(selector);

function setStatus(message, tone = "idle") {
  const status = $("#operator-status");
  if (!status) return;
  status.textContent = message;
  status.dataset.tone = tone;
}

async function runAction(button, label, action) {
  button.disabled = true;
  setStatus(`${label}...`, "working");
  try {
    const result = await action();
    const detail = result?.status || result?.reason || "";
    const tone = /blocked|failed|error/i.test(detail) ? "error" : "ok";
    setStatus(detail ? `${label}: ${detail}.` : `${label} done.`, tone);
  } catch (error) {
    setStatus(`${label} failed: ${error.message}`, "error");
  } finally {
    button.disabled = false;
  }
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return response.json();
}

function row(html) {
  const element = document.createElement("article");
  element.className = "row";
  element.innerHTML = html;
  return element;
}

function renderList(target, items, emptyText, renderer) {
  const container = $(target);
  container.innerHTML = "";
  if (!items.length) {
    container.appendChild(row(`<p class="empty">${emptyText}</p>`));
    return;
  }
  items.forEach((item) => container.appendChild(renderer(item)));
}

function render() {
  $("#metric-contacts").textContent = state.contacts.length;
  $("#metric-threads").textContent = state.threads.length;
  $("#metric-questions").textContent = state.questions.filter((q) => q.status === "open").length;
  $("#metric-logs").textContent = state.logs.length;

  renderList("#contacts", state.contacts, "No contacts yet.", (contact) =>
    row(`
      <div class="row-title">
        <span>${contact.full_name}</span>
        <span class="tag ${contact.contact_type}">${contact.contact_type}</span>
      </div>
      <span>${contact.primary_email}</span>
      <div class="actions">
        <button data-followup="${contact.id}">Follow up</button>
        <button class="secondary" data-call="${contact.id}">Call</button>
      </div>
    `)
  );

  renderList("#threads", state.threads, "No active threads yet.", (thread) =>
    row(`
      <div class="row-title">
        <span>${thread.subject || "Untitled thread"}</span>
        <span class="tag ${thread.role_track}">${thread.role_track}</span>
      </div>
      <span>${thread.status} / ${thread.automation_mode}</span>
      <p>${thread.thread_summary || "No summary yet."}</p>
      <div class="actions">
        <button data-pause="${thread.id}">Pause</button>
        <button class="secondary" data-resume="${thread.id}">Resume</button>
        <button class="secondary" data-mode="${thread.id}">Manual mode</button>
      </div>
    `)
  );

  const stale = state.threads.filter((thread) => thread.status !== "paused");
  renderList("#stale-threads", stale, "No stale threads.", (thread) =>
    row(`
      <div class="row-title">
        <span>${thread.subject || "Thread"}</span>
        <span class="tag ${thread.role_track}">${thread.role_track}</span>
      </div>
      <span>Ready for cadence check</span>
    `)
  );

  renderList("#pending-questions", state.questions, "Nothing needs you right now.", (question) =>
    row(`
      <div class="row-title">
        <span>${question.question_type}</span>
        <span class="tag">${question.status}</span>
      </div>
      <p>${question.question_text}</p>
    `)
  );

  renderList("#plmbr-status", state.plmbrStatus ? [state.plmbrStatus] : [], "Ready to import the current provider outreach queue.", (result) =>
    row(`
      <div class="row-title">
        <span>${result.status}</span>
        <span class="tag sales">${result.imported || 0} imported</span>
      </div>
      <span>${result.claimed || 0} claimed / ${result.unclaimed || 0} unclaimed</span>
      ${result.email_sent !== undefined ? `<p>Real call accepted: ${result.call?.inkbox_live_placed ? "yes" : "no"} / email sent: ${result.email_sent ? "yes" : "no"}</p>` : ""}
      ${result.claim_link ? `<p><a href="${result.claim_link}" target="_blank" rel="noreferrer">Claim link</a></p>` : ""}
      ${result.reason ? `<p>${result.reason}</p>` : ""}
    `)
  );

  renderList("#action-logs", state.logs, "No logs yet.", (log) =>
    row(`
      <div class="row-title">
        <span>${log.action_type}</span>
        <span>${log.result_status}</span>
      </div>
      <code>${JSON.stringify(log.action_payload_json)}</code>
    `)
  );

  if (state.settings) {
    const form = $("#settings-form");
    form.email.value = state.settings.email || "";
    form.timezone.value = state.settings.timezone || "";
    form.quiet_hours_enabled.checked = Boolean(state.settings.quiet_hours_enabled);
    form.emergency_stop_enabled.checked = Boolean(state.settings.emergency_stop_enabled);
  }
}

async function syncLatestEmail() {
  return api("/internal/import-real-gmail-history", {
    method: "POST",
    body: JSON.stringify({ query: "in:anywhere newer_than:30d", max_results: 10, auto_process_inbound: true }),
  });
}

function refreshStatus(syncResult) {
  if (!syncResult) return null;
  if (syncResult.status) return syncResult;
  const imported = syncResult.imported_messages ?? syncResult.imported ?? 0;
  const autoProcessed = syncResult.auto_processed || 0;
  const duplicateCount = syncResult.skipped_duplicates || 0;
  const emailWord = imported === 1 ? "email" : "emails";
  return { status: `synced ${imported} ${emailWord}, replied ${autoProcessed}, skipped ${duplicateCount}` };
}

async function refresh(options = {}) {
  let syncResult = null;
  if (options.syncLatest) {
    try {
      syncResult = await syncLatestEmail();
    } catch (error) {
      syncResult = { status: "sync_failed", reason: error.message };
    }
  }
  const [contacts, threads, questions, logs, settings] = await Promise.all([
    api("/api/contacts"),
    api("/api/threads"),
    api("/api/pending-questions"),
    api("/api/action-logs"),
    api("/api/settings"),
  ]);
  Object.assign(state, { contacts, threads, questions, logs, settings });
  render();
  return refreshStatus(syncResult);
}

document.addEventListener("click", async (event) => {
  const target = event.target instanceof HTMLElement ? event.target.closest("button") : null;
  if (!target) return;
  if (target.id === "refresh") {
    await runAction(target, "Refresh", () => refresh({ syncLatest: true }));
  } else if (target.id === "replicate-plmbr") {
    await runAction(target, "Import PLMBR providers", async () => {
      const result = await api("/internal/plmbr/replicate-provider-outreach", {
        method: "POST",
        body: JSON.stringify({ limit: 50, include_claimed: true, include_unclaimed: true }),
      });
      state.plmbrStatus = result;
      await refresh();
      return result;
    });
  } else if (target.id === "real-demo-call") {
    await runAction(target, "Demo Call", async () => {
      const result = await api("/internal/plmbr/real-demo-call", {
        method: "POST",
        body: JSON.stringify({
          provider_email: "rishabnandi@gmail.com",
          provider_phone: "9788720080",
          business_name: "Rishab Nandi Plumbing",
        }),
      });
      state.plmbrStatus = result;
      await refresh();
      return result;
    });
  } else if (target.dataset.followup) {
    await runAction(target, "Follow up", async () => {
      const result = await api(`/api/contacts/${target.dataset.followup}/send-followup`, { method: "POST" });
      await refresh();
      return result;
    });
  } else if (target.dataset.call) {
    await runAction(target, "Call", async () => {
      const result = await api(`/api/contacts/${target.dataset.call}/place-call`, { method: "POST" });
      await refresh();
      return result;
    });
  } else if (target.dataset.pause) {
    await runAction(target, "Pause", async () => {
      const result = await api(`/api/threads/${target.dataset.pause}/pause`, { method: "POST" });
      await refresh();
      return result;
    });
  } else if (target.dataset.resume) {
    await runAction(target, "Resume", async () => {
      const result = await api(`/api/threads/${target.dataset.resume}/resume`, { method: "POST" });
      await refresh();
      return result;
    });
  } else if (target.dataset.mode) {
    await runAction(target, "Manual mode", async () => {
      const result = await api(`/api/threads/${target.dataset.mode}/set-mode`, {
        method: "POST",
        body: JSON.stringify({ mode: "manual" }),
      });
      await refresh();
      return result;
    });
  }
});

$("#settings-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector("button[type='submit']");
  await runAction(button, "Save settings", async () => {
    const result = await api("/api/settings", {
      method: "POST",
      body: JSON.stringify({
        email: form.email.value,
        timezone: form.timezone.value,
        quiet_hours_enabled: form.quiet_hours_enabled.checked,
        emergency_stop_enabled: form.emergency_stop_enabled.checked,
      }),
    });
    await refresh();
    return result;
  });
});

refresh().catch((error) => {
  setStatus(`Initial sync failed: ${error.message}`, "error");
  $("#threads").appendChild(row(`<p class="empty">${error.message}</p>`));
});
