const API = "";
const TOKEN_KEY = "ragbot_token";
const ACTIVE_SESSION_KEY = "ragbot_active_session";

let token = localStorage.getItem(TOKEN_KEY);
let activeSessionId = localStorage.getItem(ACTIVE_SESSION_KEY);

const $ = (id) => document.getElementById(id);

function authHeaders() {
  return {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  };
}

async function api(path, options = {}) {
  const res = await fetch(`${API}${path}`, {
    ...options,
    headers: { ...authHeaders(), ...(options.headers || {}) },
  });
  if (res.status === 401) {
    logout();
    throw new Error("Session expired. Please sign in again.");
  }
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) {
    throw new Error(data?.detail || data?.message || `Request failed (${res.status})`);
  }
  return data;
}

function showLogin() {
  $("login-screen").classList.remove("hidden");
  $("app").classList.add("hidden");
}

function showApp() {
  $("login-screen").classList.add("hidden");
  $("app").classList.remove("hidden");
}

function logout() {
  token = null;
  activeSessionId = null;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(ACTIVE_SESSION_KEY);
  showLogin();
}

async function login() {
  const username = $("username").value.trim();
  const password = $("password").value;
  $("login-error").classList.add("hidden");

  try {
    const res = await fetch(`${API}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Login failed");
    token = data.access_token;
    localStorage.setItem(TOKEN_KEY, token);
    showApp();
    await loadSessions();
    if (!activeSessionId) await createSession();
    else await selectSession(activeSessionId);
  } catch (err) {
    $("login-error").textContent = err.message;
    $("login-error").classList.remove("hidden");
  }
}

async function loadSessions() {
  const sessions = await api("/sessions");
  const list = $("session-list");
  list.innerHTML = "";

  if (!sessions.length) {
    list.innerHTML = '<li class="empty-state" style="padding:1rem">No chats yet</li>';
    return;
  }

  for (const s of sessions) {
    const li = document.createElement("li");
    li.className = "session-item" + (s.session_id === activeSessionId ? " active" : "");
    li.dataset.id = s.session_id;
    li.innerHTML = `
      <div class="title">${escapeHtml(s.title)}</div>
      <div class="count">${s.message_count} messages</div>
    `;
    li.addEventListener("click", () => selectSession(s.session_id));
    list.appendChild(li);
  }
}

async function createSession() {
  const session = await api("/sessions", { method: "POST", body: "{}" });
  activeSessionId = session.session_id;
  localStorage.setItem(ACTIVE_SESSION_KEY, activeSessionId);
  await loadSessions();
  await selectSession(activeSessionId);
}

async function selectSession(sessionId) {
  activeSessionId = sessionId;
  localStorage.setItem(ACTIVE_SESSION_KEY, sessionId);

  document.querySelectorAll(".session-item").forEach((el) => {
    el.classList.toggle("active", el.dataset.id === sessionId);
  });

  const session = await api(`/sessions/${sessionId}`);
  $("session-title").textContent = session.title;
  $("session-meta").textContent = `${session.messages.length} messages in this session`;

  renderMessages(session.messages);
  $("message-input").disabled = false;
  $("send-btn").disabled = false;
  $("message-input").focus();
}

function renderMessages(messages) {
  const container = $("messages");
  container.innerHTML = "";

  if (!messages.length) {
    container.innerHTML =
      '<p class="empty-state">Send a message to start. Try FAQ, weather, or todo questions.</p>';
    return;
  }

  for (const msg of messages) {
    container.appendChild(buildMessageEl(msg.role, msg.content));
  }
  container.scrollTop = container.scrollHeight;
}

function buildMessageEl(role, content, meta = "") {
  const div = document.createElement("div");
  div.className = `message ${role}`;
  div.innerHTML = escapeHtml(content).replace(/\n/g, "<br>");
  if (meta && role === "assistant") {
    const badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = meta;
    div.appendChild(badge);
  }
  return div;
}

function escapeHtml(text) {
  const d = document.createElement("div");
  d.textContent = text;
  return d.innerHTML;
}

async function sendMessage(event) {
  event.preventDefault();
  if (!activeSessionId) return;

  const input = $("message-input");
  const query = input.value.trim();
  if (!query) return;

  input.value = "";
  input.disabled = true;
  $("send-btn").disabled = true;

  const container = $("messages");
  const empty = container.querySelector(".empty-state");
  if (empty) empty.remove();

  container.appendChild(buildMessageEl("user", query));
  const typing = document.createElement("p");
  typing.className = "typing";
  typing.textContent = "Thinking…";
  container.appendChild(typing);
  container.scrollTop = container.scrollHeight;

  try {
    const result = await api("/chat", {
      method: "POST",
      body: JSON.stringify({ query, session_id: activeSessionId }),
    });

    typing.remove();
    const meta = `Intent: ${result.intent}${result.rephrased_query ? ` · Rephrased: ${result.rephrased_query}` : ""}`;
    container.appendChild(buildMessageEl("assistant", result.answer, meta));

    await loadSessions();
    const session = await api(`/sessions/${activeSessionId}`);
    $("session-title").textContent = session.title;
    $("session-meta").textContent = `${session.messages.length} messages · ${result.intent}`;
  } catch (err) {
    typing.remove();
    container.appendChild(buildMessageEl("assistant", `Error: ${err.message}`));
  } finally {
    input.disabled = false;
    $("send-btn").disabled = false;
    input.focus();
    container.scrollTop = container.scrollHeight;
  }
}

$("login-btn").addEventListener("click", login);
$("password").addEventListener("keydown", (e) => {
  if (e.key === "Enter") login();
});
$("logout-btn").addEventListener("click", logout);
$("new-session-btn").addEventListener("click", createSession);
$("chat-form").addEventListener("submit", sendMessage);

if (token) {
  showApp();
  loadSessions()
    .then(() => {
      if (activeSessionId) return selectSession(activeSessionId);
      return createSession();
    })
    .catch(() => logout());
} else {
  showLogin();
}
