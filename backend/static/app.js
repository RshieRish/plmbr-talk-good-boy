const state = {
  contacts: [],
  threads: [],
  questions: [],
  logs: [],
  settings: null,
  plmbrStatus: null,
};

const $ = (selector) => document.querySelector(selector);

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

async function refresh() {
  const [contacts, threads, questions, logs, settings] = await Promise.all([
    api("/api/contacts"),
    api("/api/threads"),
    api("/api/pending-questions"),
    api("/api/action-logs"),
    api("/api/settings"),
  ]);
  Object.assign(state, { contacts, threads, questions, logs, settings });
  render();
}

document.addEventListener("click", async (event) => {
  const target = event.target;
  if (!(target instanceof HTMLElement)) return;
  if (target.id === "refresh") await refresh();
  if (target.id === "replicate-plmbr") {
    state.plmbrStatus = await api("/internal/plmbr/replicate-provider-outreach", {
      method: "POST",
      body: JSON.stringify({ limit: 50, include_claimed: true, include_unclaimed: true }),
    });
    await refresh();
  }
  if (target.dataset.followup) {
    await api(`/api/contacts/${target.dataset.followup}/send-followup`, { method: "POST" });
    await refresh();
  }
  if (target.dataset.call) {
    await api(`/api/contacts/${target.dataset.call}/place-call`, { method: "POST" });
    await refresh();
  }
  if (target.dataset.pause) {
    await api(`/api/threads/${target.dataset.pause}/pause`, { method: "POST" });
    await refresh();
  }
  if (target.dataset.resume) {
    await api(`/api/threads/${target.dataset.resume}/resume`, { method: "POST" });
    await refresh();
  }
  if (target.dataset.mode) {
    await api(`/api/threads/${target.dataset.mode}/set-mode`, {
      method: "POST",
      body: JSON.stringify({ mode: "manual" }),
    });
    await refresh();
  }
});

$("#settings-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  await api("/api/settings", {
    method: "POST",
    body: JSON.stringify({
      email: form.email.value,
      timezone: form.timezone.value,
      quiet_hours_enabled: form.quiet_hours_enabled.checked,
      emergency_stop_enabled: form.emergency_stop_enabled.checked,
    }),
  });
  await refresh();
});

refresh().catch((error) => {
  $("#threads").appendChild(row(`<p class="empty">${error.message}</p>`));
});
