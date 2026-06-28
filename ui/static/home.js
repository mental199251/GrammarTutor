const $ = (id) => document.getElementById(id);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

const state = {
  currentUser: null,
  authMode: "login",
};

const APP_VIEWS = new Set([
  "workspace",
  "lab-lexer",
  "lab-grammar",
  "lab-parser",
  "lab-llm-access",
  "ai-constrained",
  "ai-diagnosis",
  "ai-ast",
  "ai-semantic",
]);

function escapeHtml(text) {
  return String(text ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function showToast(message, type = "error") {
  const toast = $("toast");
  if (!toast) return;
  toast.textContent = message;
  toast.className = `toast ${type}`;
  toast.hidden = false;
  window.setTimeout(() => { toast.hidden = true; }, 4600);
}

async function api(path, body) {
  const response = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "请求失败");
  return data;
}

function setBusy(id, busy) {
  const target = $(id);
  if (!target) return;
  target.disabled = busy;
}

function userInitial(user) {
  const text = user?.nickname || user?.username || "GT";
  return Array.from(text)[0] || "GT";
}

function setAuthMode(mode) {
  state.authMode = mode === "register" ? "register" : "login";
  $$("[data-auth-mode]").forEach((button) => {
    button.classList.toggle("active", button.dataset.authMode === state.authMode);
  });
  $("login-form")?.classList.toggle("active", state.authMode === "login");
  $("register-form")?.classList.toggle("active", state.authMode === "register");
}

function renderAuthUi() {
  const authCard = $("home-auth-card");
  const profileCard = $("home-profile-card");
  if (authCard) authCard.hidden = Boolean(state.currentUser);
  if (profileCard) profileCard.hidden = !state.currentUser;

  if (state.currentUser) {
    $("home-profile-name").textContent = state.currentUser.nickname || state.currentUser.username;
    const avatar = $("home-profile-avatar");
    avatar.textContent = userInitial(state.currentUser);
    avatar.style.background = state.currentUser.avatar_color || "#2563eb";
  }
  setAuthMode(state.authMode);
}

function enterWorkspace() {
  window.location.assign("/app#workspace");
}

async function login(event) {
  event.preventDefault();
  setBusy("login-submit", true);
  try {
    const data = await api("/api/auth/login", {
      username: $("login-username").value,
      password: $("login-password").value,
    });
    state.currentUser = data.user;
    enterWorkspace();
  } catch (error) {
    showToast(error.message);
  } finally {
    setBusy("login-submit", false);
  }
}

async function register(event) {
  event.preventDefault();
  setBusy("register-submit", true);
  try {
    const data = await api("/api/auth/register", {
      username: $("register-username").value,
      nickname: $("register-nickname").value,
      password: $("register-password").value,
    });
    state.currentUser = data.user;
    enterWorkspace();
  } catch (error) {
    showToast(error.message);
  } finally {
    setBusy("register-submit", false);
  }
}

async function logout() {
  try {
    await api("/api/auth/logout", {});
  } catch (error) {
    showToast(error.message);
  }
  state.currentUser = null;
  renderAuthUi();
  showToast("已退出登录。", "success");
}

function bindEvents() {
  $$("[data-auth-mode]").forEach((button) => {
    button.addEventListener("click", () => setAuthMode(button.dataset.authMode));
  });
  $("login-form")?.addEventListener("submit", login);
  $("register-form")?.addEventListener("submit", register);
  $("home-profile-enter")?.addEventListener("click", enterWorkspace);
  $("home-profile-logout")?.addEventListener("click", logout);
}

async function initialize() {
  const legacyHash = window.location.hash.slice(1);
  if (APP_VIEWS.has(legacyHash)) {
    window.location.replace(`/app#${legacyHash}`);
    return;
  }
  bindEvents();
  try {
    const presets = await api("/api/presets");
    const modeBadge = $("mode-badge");
    if (modeBadge) {
      modeBadge.textContent = presets.llm_status_label || (
        presets.llm_mode === "real-api"
          ? `${presets.llm_model || "大模型"}已接入`
          : "离线Mock已接入"
      );
      modeBadge.classList.toggle("real", presets.llm_mode === "real-api");
    }
    const auth = await api("/api/auth/me");
    state.currentUser = auth.user || null;
    renderAuthUi();
    const params = new URLSearchParams(window.location.search);
    if (params.get("login_required") === "1") {
      showToast("请先登录后再进入功能模块。");
      window.history.replaceState(null, "", "/");
    }
  } catch (error) {
    showToast(error.message);
  }
}

initialize();
