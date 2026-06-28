const $ = (id) => document.getElementById(id);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

const state = {
  presets: null,
  activeView: "workspace",
  currentUser: null,
  authMode: "login",
  workspaceTab: "overview",
  grammarTask: "tree",
  parserTask: "sets",
  lastWorkspace: null,
};

const viewMeta = {
  workspace: {
    title: "01 主工作台",
  },
  "lab-lexer": {
    title: "02 词法分析",
  },
  "lab-grammar": {
    title: "03 文法分析",
  },
  "lab-parser": {
    title: "04 语法分析",
  },
  "lab-llm-access": {
    title: "05 AI批改",
  },
  "ai-constrained": {
    title: "06 约束生成",
  },
  "ai-diagnosis": {
    title: "07 教学诊断",
  },
  "ai-ast": {
    title: "08 AST评分",
  },
  "ai-semantic": {
    title: "09 语义分析",
  },
};

const PUBLIC_VIEWS = new Set();

const REGULAR_GRAMMAR = "Vn={S};Vt={a,b};P={S->a S|b};S=S";

const SOURCE_CASES = {
  lexerIllegal: "int x;\nx = 1 @ 2;\nreturn x;",
  lexerFloat: "float y;\ny = 1.2.3;\nreturn y;",
  missingSemicolon: "int x\nx = 1 + 2;\nreturn x;",
  missingOperand: "int x;\nx = 1 + ;\nreturn x;",
  missingParen: "int x;\nx = (1 + 2;\nreturn x;",
  semanticRedefinition: "int x;\nint x;\nreturn x;",
  semanticUndeclared: "int x;\ny = 1;\nreturn x;",
  astIdentifierStudent: "int y;\ny = 1 + 2 * 3;\nreturn y;",
  astNumberStudent: "int x;\nx = 1 + 4 * 3;\nreturn x;",
};

function escapeHtml(text) {
  return String(text ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function pretty(value) {
  return JSON.stringify(value, null, 2);
}

function showToast(message, type = "error") {
  const toast = $("toast");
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

function badge(text, kind = "info") {
  return `<span class="badge ${kind}">${escapeHtml(text)}</span>`;
}

function metric(label, value, kind = "info", hint = "") {
  return `
    <div class="metric ${kind}">
      <small>${escapeHtml(label)}</small>
      <strong>${escapeHtml(value)}</strong>
      ${hint ? `<small>${escapeHtml(hint)}</small>` : ""}
    </div>
  `;
}

function structuredJson(value) {
  return `<pre>${escapeHtml(pretty(value))}</pre>`;
}

function loadingBlock(title, detail = "真实大模型接口通常需要数秒到几十秒，请等待返回结果。") {
  return `
    <div class="loading-panel">
      <strong>${escapeHtml(title)}</strong>
      <div class="progress-bar" aria-label="正在加载"></div>
      <span>${escapeHtml(detail)}</span>
    </div>
  `;
}

function showLoading(id, title, detail, className = "structured-output") {
  const target = $(id);
  if (!target) return;
  target.className = className;
  target.innerHTML = loadingBlock(title, detail);
}

function setStaticWait(id, message, className) {
  const target = $(id);
  if (!target) return;
  target.className = className;
  target.textContent = message;
}

function setBusy(id, busy) {
  const target = $(id);
  if (!target) return;
  target.disabled = busy;
}

function isAuthenticated() {
  return Boolean(state.currentUser);
}

function userInitial(user) {
  const text = user?.nickname || user?.username || "GT";
  return Array.from(text)[0] || "GT";
}

function renderAuthUi() {
  const widget = $("auth-widget");
  if (widget) {
    if (state.currentUser) {
      widget.innerHTML = `
        <div class="user-pill">
          <span class="user-avatar" style="background:${escapeHtml(state.currentUser.avatar_color || "#2563eb")}">${escapeHtml(userInitial(state.currentUser))}</span>
          <strong>${escapeHtml(state.currentUser.nickname || state.currentUser.username)}</strong>
          <button id="auth-logout" type="button">退出</button>
        </div>
      `;
      $("auth-logout")?.addEventListener("click", logout);
    } else {
      widget.innerHTML = `<button id="top-login" class="secondary compact" type="button">登录 / 注册</button>`;
      $("top-login")?.addEventListener("click", () => {
        window.location.assign("/");
      });
    }
  }

  const authCard = $("home-auth-card");
  const profileCard = $("home-profile-card");
  const loginJump = $("home-login-focus");
  if (authCard) authCard.hidden = Boolean(state.currentUser);
  if (profileCard) profileCard.hidden = !state.currentUser;
  if (loginJump) loginJump.hidden = Boolean(state.currentUser);
  if (state.currentUser) {
    const profileName = $("home-profile-name");
    if (profileName) profileName.textContent = state.currentUser.nickname || state.currentUser.username;
    const avatar = $("home-profile-avatar");
    if (avatar) {
      avatar.textContent = userInitial(state.currentUser);
      avatar.style.background = state.currentUser.avatar_color || "#2563eb";
    }
  }
  setAuthMode(state.authMode);
}

function setAuthMode(mode) {
  state.authMode = mode === "register" ? "register" : "login";
  $$("[data-auth-mode]").forEach((button) => {
    button.classList.toggle("active", button.dataset.authMode === state.authMode);
  });
  $("login-form")?.classList.toggle("active", state.authMode === "login");
  $("register-form")?.classList.toggle("active", state.authMode === "register");
}

function focusLogin() {
  setAuthMode("login");
  $("login-username")?.focus();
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
    renderAuthUi();
    showToast("登录成功。", "success");
    window.location.assign("/app#workspace");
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
    renderAuthUi();
    showToast("注册成功，已登录。", "success");
    window.location.assign("/app#workspace");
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
  window.location.assign("/");
}

function activateView(name) {
  if (!viewMeta[name]) name = "workspace";
  if (!PUBLIC_VIEWS.has(name) && !isAuthenticated()) {
    window.location.assign("/?login_required=1");
    return;
  }
  state.activeView = name;
  $$(".nav-link").forEach((button) => {
    button.classList.toggle("active", button.dataset.view === name);
  });
  $$(".view").forEach((view) => {
    view.classList.toggle("active", view.id === `view-${name}`);
  });
  $("page-title").textContent = viewMeta[name].title;
  if ($("page-subtitle")) $("page-subtitle").textContent = viewMeta[name].subtitle;
  window.location.hash = name;
}

function setGrammarTask(name) {
  state.grammarTask = name;
  $$("[data-grammar-task]").forEach((button) => {
    button.classList.toggle("active", button.dataset.grammarTask === name);
  });
  $$("[data-grammar-task-panel]").forEach((panel) => {
    panel.classList.toggle("active", panel.dataset.grammarTaskPanel === name);
  });
}

function setParserTask(name) {
  state.parserTask = name;
  $$("[data-parser-task]").forEach((button) => {
    button.classList.toggle("active", button.dataset.parserTask === name);
  });
  $$("[data-parser-task-panel]").forEach((panel) => {
    panel.classList.toggle("active", panel.dataset.parserTaskPanel === name);
  });
}

function setCaseValue(id, value, label) {
  if ($(id)) $(id).value = value;
  if (label) showToast(`已载入：${label}`, "success");
}

function loadWorkspaceCase(kind) {
  const cases = {
    sample: [state.presets.sample_source, "主工作台正确案例"],
    invalid: [state.presets.invalid_source, "主工作台语法错误案例"],
    semantic: [state.presets.semantic_source, "主工作台语义错误案例"],
  };
  const [source, label] = cases[kind];
  setCaseValue("workspace-source", source, label);
  if ($("workspace-reference-source")) $("workspace-reference-source").value = state.presets.reference_source || state.presets.sample_source;
}

function loadLexerCase(kind) {
  const cases = {
    sample: [state.presets.sample_source, "词法正确代码"],
    illegal: [SOURCE_CASES.lexerIllegal, "词法非法字符"],
    float: [SOURCE_CASES.lexerFloat, "词法浮点错误"],
  };
  const [source, label] = cases[kind];
  setCaseValue("lexer-source", source, label);
}

function loadGrammarCase(kind) {
  if (kind === "ambiguous") {
    $("grammar-input").value = state.presets.ambiguous_grammar;
    $("grammar-sentence").value = state.presets.ambiguous_sentence;
    $("grammar-handle-sentence").value = state.presets.ambiguous_sentence;
    $("grammar-form-input").value = "E + E";
    showToast("已载入：二义性表达式文法", "success");
    return;
  }
  $("grammar-input").value = REGULAR_GRAMMAR;
  $("grammar-sentence").value = kind === "regular" ? "a a b" : "b b";
  $("grammar-handle-sentence").value = $("grammar-sentence").value;
  $("grammar-form-input").value = kind === "regular" ? "a S" : "a b b";
  showToast(kind === "regular" ? "已载入：简单正规文法" : "已载入：不可推导句子", "success");
}

function loadParserCase(kind) {
  if (kind === "conflict") {
    $("parser-grammar").value = state.presets.ambiguous_grammar;
    $("parser-source").value = state.presets.ambiguous_sentence;
    showToast("已载入：LL(1)冲突文法", "success");
    return;
  }
  $("parser-grammar").value = state.presets.mini_c_grammar;
  const cases = {
    valid: [state.presets.sample_source, "Parser正确 Mini-C"],
    semicolon: [SOURCE_CASES.missingSemicolon, "Parser缺少分号"],
    operand: [SOURCE_CASES.missingOperand, "Parser缺少操作数"],
  };
  const [source, label] = cases[kind];
  setCaseValue("parser-source", source, label);
}

function loadLlmAccessCase(kind) {
  const cases = {
    sample: [state.presets.sample_source, "LLM接入层正确代码"],
    syntax: [SOURCE_CASES.missingSemicolon, "LLM接入层语法错误代码"],
    semantic: [SOURCE_CASES.semanticUndeclared, "LLM接入层语义风险代码"],
  };
  const [source, label] = cases[kind];
  setCaseValue("llm-access-source", source, label);
}

function loadPromptCase(kind) {
  const cases = {
    review: [state.presets.sample_source, "约束生成正确代码"],
    syntax: [SOURCE_CASES.missingSemicolon, "约束生成语法错误代码"],
    boundary: [SOURCE_CASES.semanticUndeclared, "约束生成语义风险代码"],
  };
  const [source, label] = cases[kind];
  setCaseValue("llm-prompt", source, label);
}

function buildFeedbackPrompt(source) {
  return [
    "请对下面 Mini-C 学生代码生成符合 FEEDBACK 文法的结构化批改结果。",
    "要求包含 SCORE、LEVEL、COMMENT 和 ERRORS；不要输出 Markdown 或解释性前后缀。",
    "代码：",
    source,
  ].join("\n");
}

function loadDiagnosisCase(kind) {
  const cases = {
    semicolon: [SOURCE_CASES.missingSemicolon, "诊断缺少分号"],
    operand: [SOURCE_CASES.missingOperand, "诊断缺少操作数"],
    paren: [SOURCE_CASES.missingParen, "诊断括号不匹配"],
  };
  const [source, label] = cases[kind];
  setCaseValue("diagnosis-source", source, label);
}

function loadAstCase(kind) {
  $("normalize-identifiers").checked = false;
  $("normalize-numbers").checked = false;
  const reference = state.presets.reference_source;
  const cases = {
    identical: [reference, reference, "AST完全一致"],
    expression: [state.presets.student_source, reference, "AST表达式差异"],
    identifiers: [SOURCE_CASES.astIdentifierStudent, reference, "AST变量名差异"],
    numbers: [SOURCE_CASES.astNumberStudent, reference, "AST常量差异"],
  };
  const [student, expected, label] = cases[kind];
  $("student-source").value = student;
  $("reference-source").value = expected;
  showToast(`已载入：${label}`, "success");
}

function loadSemanticCase(kind) {
  const cases = {
    valid: [state.presets.sample_source, "语义正确"],
    redefinition: [SOURCE_CASES.semanticRedefinition, "变量重定义"],
    undeclared: [SOURCE_CASES.semanticUndeclared, "未声明引用"],
    mixed: [state.presets.semantic_source, "语义混合错误"],
  };
  const [source, label] = cases[kind];
  setCaseValue("semantic-source", source, label);
}

function renderPipeline(data) {
  if (!data) {
    $$("#workspace-pipeline .stage, #workspace-ai-pipeline .stage").forEach((stage) => {
      stage.classList.remove("ok", "fail", "warn");
      stage.classList.add("pending");
    });
    return;
  }
  const lexerOk = data?.lexer?.error_count === 0;
  const ll1Ok = Boolean(data?.ll1?.is_ll1);
  const parserOk = Boolean(data?.parser?.accepted);
  const astOk = Boolean(data?.ast);
  const semanticOk = Boolean(data?.semantic?.ok);
  const llmOk = Boolean(data?.diagnosis || data?.llm_feedback?.repair?.success || data?.constrained_feedback?.accepted);
  const status = {
    lexer: lexerOk ? "ok" : "fail",
    ll1: ll1Ok ? "ok" : "fail",
    parser: parserOk ? "ok" : data?.parser?.errors?.length ? "warn" : "fail",
    ast: astOk ? "ok" : parserOk ? "warn" : "pending",
    semantic: semanticOk ? "ok" : data?.semantic ? "warn" : "pending",
    llm: llmOk ? "ok" : "pending",
  };
  $$("#workspace-pipeline .stage").forEach((stage) => {
    stage.classList.remove("ok", "fail", "warn", "pending");
    stage.classList.add(status[stage.dataset.stage] || "pending");
  });
  const branchStatus = {
    diagnosis: data?.diagnosis ? "ok" : data?.parser?.errors?.length ? "warn" : "pending",
    llm_feedback: branchClass(data?.llm_feedback, (item) => item?.repair?.success),
    constrained: branchClass(data?.constrained_feedback, (item) => item?.accepted),
    ast_score: branchClass(data?.ast_score, (item) => !item?.skipped && typeof item?.similarity === "number"),
  };
  $$("#workspace-ai-pipeline .stage").forEach((stage) => {
    stage.classList.remove("ok", "fail", "warn", "pending");
    stage.classList.add(branchStatus[stage.dataset.stage] || "pending");
  });
}

function branchClass(result, isOk) {
  if (!result || result.skipped) return "pending";
  if (result.error) return "fail";
  return isOk(result) ? "ok" : "warn";
}

function renderWorkspaceMetrics(data) {
  const tokenCount = data.lexer?.tokens?.length ?? 0;
  const parseErrors = data.parser?.errors?.length ?? 0;
  const semanticErrors = data.semantic?.errors?.length ?? 0;
  const ll1Conflicts = data.ll1?.conflicts?.length ?? 0;
  const llmReady = data.llm_feedback?.repair?.success ? "已解析" : data.llm_feedback?.error ? "失败" : "待确认";
  const score = typeof data.ast_score?.similarity === "number" ? `${(data.ast_score.similarity * 100).toFixed(1)}` : "未评分";
  return `
    <div class="workspace-overview-metrics">
      ${[
    metric("Token 数", tokenCount, data.lexer?.error_count ? "fail" : "info", `词法错误 ${data.lexer?.error_count ?? 0}`),
    metric("LL(1) 冲突", ll1Conflicts, ll1Conflicts ? "fail" : "ok", data.ll1?.is_ll1 ? "可确定预测分析" : "需查看冲突单元格"),
    metric("Parser 错误", parseErrors, parseErrors ? "warn" : "ok", data.parser?.accepted ? "输入被接受" : "触发错误恢复/拒绝"),
    metric("语义错误", semanticErrors, semanticErrors ? "warn" : "ok", data.semantic?.ok ? "符号检查通过" : "需要修正"),
    metric("LLM批改", llmReady, data.llm_feedback?.repair?.success ? "ok" : data.llm_feedback?.error ? "fail" : "warn", "FEEDBACK Parser 解析"),
    metric("AST评分", score, typeof data.ast_score?.similarity === "number" ? "ai" : "warn", data.ast_score?.skipped ? "未提供参考答案" : "结构相似度"),
  ].join("")}
    </div>
  `;
}

function renderWorkspaceTutor(data) {
  const target = $("workspace-tutor");
  if (data.parser_blocked) {
    target.innerHTML = `<strong>文法层阻塞：</strong>${escapeHtml(data.parser_blocked)}。先修复 LL(1) 冲突，Parser 才能给出确定性分析过程。`;
    return;
  }
  if (data.diagnosis) {
    target.innerHTML = `
      <strong>${escapeHtml(data.diagnosis.title || "语法错误诊断")}</strong>
      <p>定位：${escapeHtml(data.diagnosis.location || "未知")}</p>
      <p>${escapeHtml(data.diagnosis.explanation || "")}</p>
      <p><b>建议：</b>${escapeHtml(data.diagnosis.suggestion || "")}</p>
    `;
    return;
  }
  if (data.semantic && !data.semantic.ok) {
    const first = data.semantic.errors[0];
    target.innerHTML = `
      <strong>语法结构已通过，但语义检查发现问题。</strong>
      <p>${escapeHtml(first?.message || "存在语义错误")}</p>
      <p><b>建议：</b>先检查变量声明是否唯一，再检查变量使用前是否已经声明。</p>
    `;
    return;
  }
  const parsed = data.llm_feedback?.repair?.data;
  if (parsed) {
    target.innerHTML = `
      <strong>分析通过，已生成结构化批改反馈。</strong>
      <p>${escapeHtml(parsed.comment?.text || "代码已完成基础编译分析。")}</p>
      <p><b>建议：</b>${escapeHtml(parsed.comment?.suggestion || "可继续查看 LLM批改、约束生成与 AST评分结果。")}</p>
    `;
    return;
  }
  target.innerHTML = "<strong>分析通过。</strong><p>这份代码完成了词法、LL(1)语法、AST构建和语义检查，可继续查看 LLM批改、约束生成或 AST评分结果。</p>";
}

function setWorkspaceTab(tab) {
  state.workspaceTab = tab;
  $$("#workspace-result-tabs button").forEach((button) => {
    button.classList.toggle("active", button.dataset.resultTab === tab);
  });
  renderWorkspaceResult();
}

function renderWorkspaceResult() {
  const data = state.lastWorkspace;
  const root = $("workspace-result");
  if (!data) {
    root.className = "result-body empty";
    root.textContent = "点击“运行完整流水线”后显示结构化结果。";
    return;
  }
  root.className = "result-body";
  if (state.workspaceTab === "overview") {
    root.innerHTML = renderWorkspaceMetrics(data);
    return;
  }
  if (state.workspaceTab === "tokens") {
    root.innerHTML = `<div class="token-stream">${renderTokenChips(data.lexer?.tokens || [])}</div>${renderTokenTable(data.lexer?.tokens || [])}`;
    return;
  }
  if (state.workspaceTab === "parser") {
    root.innerHTML = renderParseTrace(data.parser?.steps || []);
    return;
  }
  if (state.workspaceTab === "ast") {
    root.innerHTML = data.ast ? `<div class="ast-tree">${renderAstHtml(data.ast, new Set())}</div>` : `<div class="empty">${escapeHtml(data.ast_error || "未生成 AST。")}</div>`;
    return;
  }
  if (state.workspaceTab === "semantic") {
    root.innerHTML = renderSemanticErrors(data.semantic) + renderSymbolTableFromAst(data.ast);
    return;
  }
  if (state.workspaceTab === "llm") {
    root.innerHTML = renderWorkspaceBranch(data.llm_feedback, "LLM批改未返回。", renderLlmAccessResult);
    return;
  }
  if (state.workspaceTab === "constrained") {
    root.innerHTML = renderWorkspaceBranch(data.constrained_feedback, "约束生成未返回。", renderConstrainedResult);
    return;
  }
  if (state.workspaceTab === "score") {
    root.innerHTML = renderAstScoreResult(data.ast_score);
    return;
  }
  state.workspaceTab = "overview";
  root.innerHTML = renderWorkspaceMetrics(data);
}

function renderWorkspaceBranch(result, emptyText, renderer) {
  if (!result) return `<div class="empty">${escapeHtml(emptyText)}</div>`;
  if (result.error) return `<div class="empty">分支执行失败：${escapeHtml(result.error)}</div>`;
  if (result.skipped) return `<div class="empty">${escapeHtml(result.reason || emptyText)}</div>`;
  return `<div class="llm-access-result">${renderer(result)}</div>`;
}

function renderAstScoreResult(result) {
  if (!result) return `<div class="empty">AST评分未返回。</div>`;
  if (result.error) return `<div class="empty">AST评分失败：${escapeHtml(result.error)}</div>`;
  if (result.skipped) return `<div class="empty">${escapeHtml(result.reason || "未执行 AST评分。")}</div>`;
  return `
    <div class="score-card workspace-score-card">
      <strong>${(result.similarity * 100).toFixed(1)}</strong>
      <span>相似度评分 / 100<br>树编辑距离：${escapeHtml(result.distance)}；差异节点：学生 ${result.student_highlights?.length || 0} 个，参考 ${result.reference_highlights?.length || 0} 个。</span>
    </div>
    <div class="grid two workspace-score-asts">
      <article><h4>学生AST</h4><div class="ast-tree ast-compare-tree">${renderAstHtml(result.student_ast, new Set(result.student_highlights || []))}</div></article>
      <article><h4>参考AST</h4><div class="ast-tree ast-compare-tree">${renderAstHtml(result.reference_ast, new Set(result.reference_highlights || []))}</div></article>
    </div>
  `;
}

async function runWorkspace() {
  setBusy("workspace-run", true);
  try {
    renderPipeline(null);
    $("workspace-tutor").innerHTML = loadingBlock(
      "正在分析代码",
      "系统正在运行词法、LL(1)、Parser、AST和语义检查；如发现语法错误，会继续等待 LLM 生成教学解释。"
    );
    $("workspace-result").className = "result-body";
    $("workspace-result").innerHTML = loadingBlock("流水线执行中", "请等待后端返回完整结构化分析结果。");
    const data = await api("/api/full-analysis", {
      source: $("workspace-source").value,
      reference_source: $("workspace-reference-source")?.value || "",
      normalize_identifiers: Boolean($("workspace-normalize-identifiers")?.checked),
      normalize_numbers: Boolean($("workspace-normalize-numbers")?.checked),
      grammar: state.presets.mini_c_grammar,
      recover: true,
      use_llm: true,
    });
    state.lastWorkspace = data;
    renderPipeline(data);
    renderWorkspaceTutor(data);
    renderWorkspaceResult();
  } catch (error) {
    showToast(error.message);
  } finally {
    setBusy("workspace-run", false);
  }
}

function renderTokenChips(tokens) {
  if (!tokens.length) return `<div class="empty">没有 Token。</div>`;
  return tokens.map((token) => `
    <span class="token ${token.valid ? "" : "invalid"}">
      <strong>${escapeHtml(token.terminal || token.type)}</strong>
      <span>${escapeHtml(token.lexeme)}</span>
    </span>
  `).join("");
}

function renderTokenTable(tokens) {
  if (!tokens.length) return `<div class="empty">没有 Token。</div>`;
  return `
    <div class="table-wrap">
      <table>
        <thead><tr><th>#</th><th>词素</th><th>类型</th><th>Parser终结符</th><th>行:列</th><th>说明</th></tr></thead>
        <tbody>
          ${tokens.map((token, index) => `
            <tr>
              <td>${index + 1}</td>
              <td><code>${escapeHtml(token.lexeme)}</code></td>
              <td>${escapeHtml(token.type)}</td>
              <td><code>${escapeHtml(token.terminal)}</code></td>
              <td>${escapeHtml(token.line)}:${escapeHtml(token.column)}</td>
              <td>${escapeHtml(token.message || "—")}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function renderLexerSteps(steps) {
  if (!steps.length) return `<div class="empty">没有 DFA 步骤。</div>`;
  return steps.slice(0, 160).map((step) => `
    <div class="trace-row">
      <b>${step.index}</b>
      <code>${escapeHtml(step.state)} -- ${escapeHtml(JSON.stringify(step.char))}/${escapeHtml(step.char_class)} → ${escapeHtml(step.next_state)} · ${escapeHtml(step.action)}</code>
    </div>
  `).join("");
}

async function runLexer() {
  try {
    const data = await api("/api/dfa_lexer", { expression: $("lexer-source").value });
    $("lexer-summary").className = "status-strip";
    $("lexer-summary").innerHTML =
      badge(`Token ${data.tokens.length}`, "info") +
      badge(`非法字符 ${data.error_count}`, data.error_count ? "fail" : "ok") +
      badge(`状态步数 ${data.steps.length}`, "ai");
    $("token-stream").className = "token-stream";
    $("token-stream").innerHTML = renderTokenChips(data.tokens);
    $("lexer-table").outerHTML = renderTokenTable(data.tokens).match(/<table[\s\S]*<\/table>/)?.[0] || "<table id=\"lexer-table\"></table>";
    const table = document.querySelector("#view-lab-lexer table");
    if (table) table.id = "lexer-table";
    $("lexer-steps").className = "trace-list";
    $("lexer-steps").innerHTML = renderLexerSteps(data.steps);
  } catch (error) {
    showToast(error.message);
  }
}

function renderGrammarTrees(analysis) {
  if (!analysis.trees?.length) return `<div class="empty">该句子无法由此文法推导。</div>`;
  return analysis.trees.slice(0, 3).map((tree, index) => `
    <article class="tree-card">
      <h4>语法树 #${index + 1}</h4>
      ${renderGrammarTreeVisual(tree.tree)}
      <div class="derivation-lines">
        <p><b>最左推导：</b>${escapeHtml(tree.leftmost?.steps?.join("  ⇒  ") || "—")}</p>
        <p><b>最右推导：</b>${escapeHtml(tree.rightmost?.steps?.join("  ⇒  ") || "—")}</p>
      </div>
    </article>
  `).join("");
}

function renderGrammarTreeVisual(node) {
  if (!node) return `<div class="empty">未生成语法树。</div>`;
  return `<div class="parse-tree-panel"><div class="parse-tree"><ul class="parse-tree-root">${renderGrammarTreeNode(node)}</ul></div></div>`;
}

function renderGrammarTreeNode(node) {
  const children = node.children || [];
  const terminal = children.length === 0;
  const label = node.token && node.token !== node.symbol
    ? `${node.symbol}(${node.token})`
    : node.symbol;
  return `
    <li>
      <span class="parse-tree-node ${terminal ? "terminal" : "nonterminal"}">${escapeHtml(label)}</span>
      ${children.length ? `<ul>${children.map(renderGrammarTreeNode).join("")}</ul>` : ""}
    </li>
  `;
}

async function runGrammar() {
  setGrammarTask("tree");
  try {
    const grammar = $("grammar-input").value;
    const sentence = $("grammar-sentence").value;
    const [classification, analysis] = await Promise.all([
      api("/api/classify", { grammar }),
      api("/api/grammar/analyze", { grammar, sentence, max_trees: 6 }),
    ]);
    $("grammar-summary").className = "status-strip";
    $("grammar-summary").innerHTML =
      badge(`类型 ${classification.type}`, "ok") +
      badge(`语法树 ${analysis.parse_tree_count}`, analysis.parse_tree_count ? "info" : "warn") +
      badge(`二义性 ${analysis.is_ambiguous ? "是" : "否"}`, analysis.is_ambiguous ? "fail" : "ok");
    $("grammar-trees").className = "tree-gallery";
    $("grammar-trees").innerHTML = renderGrammarTrees(analysis);
  } catch (error) {
    showToast(error.message);
  }
}

async function runGrammarForm() {
  setGrammarTask("form");
  try {
    const data = await api("/api/grammar/form", {
      grammar: $("grammar-input").value,
      form: $("grammar-form-input").value,
      max_steps: 14,
    });
    const isSententialForm = data.is_sentential_form ?? Boolean(data.accepted);
    const isSentence = data.is_sentence ?? (data.accepted && data.kind === "sentence");
    $("grammar-form-output").className = "structured-output";
    $("grammar-form-output").innerHTML = `
      <div class="status-strip">
        ${badge(`句型 ${isSententialForm ? "是" : "否"}`, isSententialForm ? "ok" : "warn")}
        ${badge(`句子 ${isSentence ? "是" : "否"}`, isSentence ? "ok" : "warn")}
      </div>
      ${structuredJson(data)}
    `;
  } catch (error) {
    showToast(error.message);
  }
}

async function runGrammarHandle() {
  setGrammarTask("handle");
  try {
    const data = await api("/api/handle", {
      grammar: $("grammar-input").value,
      sentence: $("grammar-handle-sentence").value || $("grammar-sentence").value,
      max_trees: 4,
    });
    $("grammar-handle-output").className = "structured-output";
    $("grammar-handle-output").innerHTML = data.trees?.length
      ? data.trees.map((tree, index) => `
          <article class="tree-card">
            <h4>归约序列 #${index + 1}</h4>
            <pre>${escapeHtml(tree.reductions.map((item) =>
              `${item.step}. ${item.current_form}  [句柄: ${item.handle}] ⇒ ${item.reduced_form}`
            ).join("\n"))}</pre>
          </article>
        `).join("")
      : `<div class="empty">未找到可归约语法树。</div>`;
  } catch (error) {
    showToast(error.message);
  }
}

function renderSetCards(ll1) {
  const first = ll1?.sets?.first || {};
  const follow = ll1?.sets?.follow || {};
  const select = ll1?.sets?.select || {};
  const cards = [];
  Object.entries(first).forEach(([key, value]) => cards.push(`<div class="set-card"><b>FIRST(${escapeHtml(key)})</b><code>{ ${escapeHtml(value.join(", "))} }</code></div>`));
  Object.entries(follow).forEach(([key, value]) => cards.push(`<div class="set-card"><b>FOLLOW(${escapeHtml(key)})</b><code>{ ${escapeHtml(value.join(", "))} }</code></div>`));
  Object.entries(select).slice(0, 8).forEach(([key, value]) => cards.push(`<div class="set-card"><b>SELECT ${escapeHtml(key)}</b><code>{ ${escapeHtml(value.join(", "))} }</code></div>`));
  return cards.join("") || `<div class="empty">没有集合结果。</div>`;
}

function renderParseTrace(steps) {
  if (!steps.length) return `<div class="empty">没有预测分析步骤。</div>`;
  return steps.slice(0, 170).map((step) => `
    <div class="step-row">
      <b>${escapeHtml(step.index)}</b>
      <code>[${escapeHtml((step.stack || []).join(" "))}] · [${escapeHtml((step.remaining_input || []).join(" "))}] · ${escapeHtml(step.action)}</code>
    </div>
  `).join("");
}

function renderLl1Table(ll1) {
  const rows = ll1?.matrix || [];
  const terminals = rows.length ? Object.keys(rows[0].cells || {}) : [];
  $("ll1-conflicts").className = "status-strip";
  $("ll1-conflicts").innerHTML = ll1?.conflicts?.length
    ? ll1.conflicts.map((item) => badge(`${item.conflict_type}: M[${item.nonterminal}, ${item.terminal}] → ${item.production_ids.join("/")}`, "fail")).join("")
    : badge("无LL(1)冲突", "ok");
  $("ll1-table").innerHTML = rows.length
    ? `<thead><tr><th>非终结符</th>${terminals.map((terminal) => `<th><code>${escapeHtml(terminal)}</code></th>`).join("")}</tr></thead><tbody>${
        rows.map((row) => `<tr><th><code>${escapeHtml(row.nonterminal)}</code></th>${terminals.map((terminal) => {
          const values = row.cells[terminal] || [];
          const cls = values.length > 1 ? "conflict" : "";
          return `<td class="${cls}">${values.map((item) => escapeHtml(item.text)).join("<br>") || "—"}</td>`;
        }).join("")}</tr>`).join("")
      }</tbody>`
    : "";
}

function renderParserDiagnosis(data) {
  if (data.parser_blocked) {
    return `<h4>LL(1)冲突阻塞</h4><p>${escapeHtml(data.parser_blocked)}</p><p>请先查看预测分析表中的红色冲突单元格。</p>`;
  }
  if (data.diagnosis) {
    return `
      <h4>${escapeHtml(data.diagnosis.title || "语法错误诊断")}</h4>
      <p><b>定位：</b>${escapeHtml(data.diagnosis.location || "未知")}</p>
      <p><b>原因：</b>${escapeHtml(data.diagnosis.explanation || "")}</p>
      <p><b>建议：</b>${escapeHtml(data.diagnosis.suggestion || "")}</p>
      <p><b>示例：</b><code>${escapeHtml(data.diagnosis.example || "")}</code></p>
    `;
  }
  return `<h4 style="color:var(--green)">语法分析通过</h4><p>预测分析器未发现语法错误。</p>`;
}

function countAstNodes(node) {
  if (!node) return 0;
  return 1 + (node.children || []).reduce((total, child) => total + countAstNodes(child), 0);
}

function renderParserAst(data) {
  const summary = $("parser-ast-summary");
  const output = $("parser-ast-output");
  if (data.ast) {
    summary.className = "status-strip";
    summary.innerHTML =
      badge("AST生成成功", "ok") +
      badge(`根节点 ${data.ast.type || "Program"}`, "info") +
      badge(`节点数 ${countAstNodes(data.ast)}`, "ai");
    output.className = "ast-tree";
    output.innerHTML = renderAstHtml(data.ast, new Set());
    return;
  }

  summary.className = "status-strip";
  output.className = "ast-tree empty";
  if (data.parser_blocked) {
    summary.innerHTML = badge("未生成 AST", "warn") + badge("LL(1)冲突", "fail");
    output.textContent = "当前文法存在 LL(1) 冲突，确定性预测分析已停止，因此未进入递归下降 AST 构建阶段。";
    return;
  }
  if (!data.parser?.accepted) {
    summary.innerHTML = badge("未生成 AST", "warn") + badge("语法分析未通过", "fail");
    output.textContent = "语法分析未通过，递归下降 Parser 不会对错误程序构建 AST。请先根据上方诊断信息修正语法错误。";
    return;
  }
  summary.innerHTML = badge("未生成 AST", "warn");
  output.textContent = data.ast_error || "当前输入未返回 AST 结果。";
}

async function runParser() {
  setBusy("parser-run", true);
  try {
    $("parser-summary").className = "status-strip";
    $("parser-summary").innerHTML = badge("Parser运行中", "info") + badge("LLM诊断待返回", "ai");
    showLoading(
      "diagnosis-card",
      "正在生成教学型诊断",
      "Parser会先定位错误，再把结构化错误信息交给大模型生成自然语言讲解。",
      "diagnosis-card"
    );
    setStaticWait("sets-output", "正在等待语法分析结果...", "set-grid empty");
    setStaticWait("parse-steps", "正在执行预测分析...", "trace-list empty");
    $("ll1-conflicts").className = "status-strip muted";
    $("ll1-conflicts").textContent = "正在构造 LL(1) 预测分析表...";
    $("ll1-table").innerHTML = "";
    $("parser-ast-summary").className = "status-strip";
    $("parser-ast-summary").innerHTML = badge("AST等待生成", "info");
    setStaticWait("parser-ast-output", "等待语法分析通过后生成 AST...", "ast-tree empty");
    const data = await api("/api/parser/analyze", {
      source: $("parser-source").value,
      grammar: $("parser-grammar").value,
      recover: true,
      use_llm: true,
    });
    $("parser-summary").className = "status-strip";
    $("parser-summary").innerHTML =
      badge(`LL(1) ${data.ll1?.is_ll1 ? "通过" : "冲突"}`, data.ll1?.is_ll1 ? "ok" : "fail") +
      badge(`Parser ${data.parser?.accepted ? "接受" : "拒绝/恢复"}`, data.parser?.accepted ? "ok" : "warn") +
      badge(`错误 ${data.parser?.errors?.length || 0}`, data.parser?.errors?.length ? "fail" : "ok");
    $("diagnosis-card").className = "diagnosis-card";
    $("diagnosis-card").innerHTML = renderParserDiagnosis(data);
    renderParserAst(data);
    $("sets-output").className = "set-grid";
    $("sets-output").innerHTML = renderSetCards(data.ll1);
    $("parse-steps").className = "trace-list";
    $("parse-steps").innerHTML = renderParseTrace(data.parser?.steps || []);
    renderLl1Table(data.ll1);
  } catch (error) {
    showToast(error.message);
  } finally {
    setBusy("parser-run", false);
  }
}

function renderLlmAccessResult(data) {
  const repair = data?.repair || {};
  const parsed = repair.data;
  if (!parsed) {
    return `
      <div class="status-strip">
        ${badge("API状态：已调用", "ai")}
        ${badge("Parser状态：解析失败", "fail")}
        ${badge(data?.run_id ? `入库编号：#${data.run_id}` : "入库编号：—", data?.run_id ? "info" : "warn")}
      </div>
      <div class="empty">
        Parser 未得到合法 FEEDBACK 结构。系统已保存本次调用记录，可重新调用或检查模型输出。
      </div>
      <details class="tech-details">
        <summary>技术详情</summary>
        <p><b>大模型原始输出</b></p>
        <pre>${escapeHtml(data?.raw_output || "")}</pre>
        <p><b>格式修复记录</b></p>
        ${structuredJson(repair.attempts || [])}
      </details>
    `;
  }
  const comment = parsed.comment || {};
  const errors = parsed.errors || [];
  return `
    <div class="status-strip">
      ${badge(`API状态：已调用 ${state.presets?.llm_model || "大模型"}`, "ai")}
      ${badge("Parser状态：解析通过", "ok")}
      ${badge(data.run_id ? `入库编号：#${data.run_id}` : "入库编号：—", data.run_id ? "info" : "warn")}
    </div>
    <div class="feedback-summary">
      <div><small>分数</small><strong>${escapeHtml(parsed.score ?? "—")}</strong></div>
      <div><small>难度</small><strong>${escapeHtml(parsed.level ?? "—")}</strong></div>
    </div>
    <div class="feedback-section">
      <h4>总体评价</h4>
      <p>${escapeHtml(comment.text || "—")}</p>
    </div>
    <div class="feedback-section">
      <h4>修改建议</h4>
      <p>${escapeHtml(comment.suggestion || "—")}</p>
    </div>
    <div class="feedback-section">
      <h4>错误列表</h4>
      ${
        errors.length
          ? `<ul>${errors.map((error) => `<li>第 ${escapeHtml(error.line)} 行 · ${escapeHtml(error.type)}：${escapeHtml(error.msg)}</li>`).join("")}</ul>`
          : `<p>未报告错误。</p>`
      }
    </div>
    <details class="tech-details">
      <summary>技术详情</summary>
      <p><b>大模型原始输出</b></p>
      <pre>${escapeHtml(data.raw_output || "")}</pre>
      <p><b>最终 FEEDBACK 文本</b></p>
      <pre>${escapeHtml(repair.text || "")}</pre>
    </details>
  `;
}

async function loadLlmAccessHistory() {
  try {
    const root = $("llm-access-history");
    if (!root) return;
    const data = await api("/api/history?limit=30");
    const items = data
      .filter((item) => ["llm-evaluate", "llm-repair", "llm-constrained"].includes(item.kind))
      .slice(0, 3);
    root.className = "history-list";
    root.innerHTML = items.length
      ? items.map((item) => `
          <article class="history-item">
            <header><strong>#${item.id} · ${renderHistorySummary(item)}</strong><span>${escapeHtml(item.created_at)}</span></header>
            <code>${escapeHtml(item.input_text)}</code>
            <details><summary>查看详情</summary>${structuredJson(item.result)}</details>
          </article>
        `).join("")
      : `<div class="empty">暂无 LLM 接入层记录。</div>`;
  } catch (error) {
    showToast(error.message);
  }
}

function renderHistorySummary(item) {
  const repair = item.result?.repair || {};
  const data = repair.data || item.result?.parsed || {};
  const score = data.score ?? "—";
  const level = data.level ?? "—";
  return `${escapeHtml(item.kind)} · score=${escapeHtml(score)} · level=${escapeHtml(level)}`;
}

async function runLlmAccess() {
  setBusy("llm-access-run", true);
  try {
    showLoading(
      "llm-access-result",
      "正在调用大模型 API",
      "返回后会按 FEEDBACK 文法解析，并保存结构化批改结果。",
      "llm-access-result"
    );
    const data = await api("/api/llm/evaluate", { source: $("llm-access-source").value });
    $("llm-access-result").className = "llm-access-result";
    $("llm-access-result").innerHTML = renderLlmAccessResult(data);
    await loadLlmAccessHistory();
  } catch (error) {
    showToast(error.message);
  } finally {
    setBusy("llm-access-run", false);
  }
}

function renderConstrainedResult(data) {
  return `
    <div class="status-strip">
      ${badge(data.accepted ? "Parser状态：解析通过" : "Parser状态：解析失败", data.accepted ? "ok" : "fail")}
      ${badge(`拒绝候选：${data.rejected_count ?? 0}`, data.rejected_count ? "warn" : "ok")}
    </div>
    <div class="feedback-section">
      <h4>最终 FEEDBACK 文本</h4>
      <pre>${escapeHtml(data.text || "")}</pre>
    </div>
    <div class="feedback-section">
      <h4>Parser 解析后的结构化对象</h4>
      ${data.parsed ? structuredJson(data.parsed) : `<p>未生成可解析反馈。</p>`}
    </div>
  `;
}

async function runConstrained() {
  setBusy("constrained-run", true);
  try {
    const source = $("llm-prompt").value;
    const prompt = buildFeedbackPrompt(source);
    showLoading(
      "constrained-output",
      "正在执行 FEEDBACK 文法约束生成",
      "系统会逐 Token 检查候选是否合法，非法候选会被拒绝并重新采样。",
      "llm-access-result"
    );
    showLoading("constrained-steps", "正在记录约束解码过程", "返回后会展示 allowed tokens、候选 token 与拒绝原因。", "trace-list");
    const data = await api("/api/llm/constrained", {
      prompt,
      demonstrate_rejection: true,
    });
    $("constrained-output").className = "llm-access-result";
    $("constrained-output").innerHTML = renderConstrainedResult(data);
    $("constrained-steps").className = "trace-list";
    $("constrained-steps").innerHTML = (data.steps || []).map((step) => `
      <div class="step-row">
        <b>${escapeHtml(step.index)}</b>
        <code>
          allowed={${escapeHtml((step.allowed_tokens || []).join(", "))}}
          candidate=${escapeHtml(step.candidate_terminal)}:${escapeHtml(step.candidate_lexeme)}
          ${step.accepted ? "✓" : `✗ ${escapeHtml(step.reason || "")}`}
        </code>
      </div>
    `).join("");
  } catch (error) {
    showToast(error.message);
  } finally {
    setBusy("constrained-run", false);
  }
}

async function runRepair() {
  setBusy("repair-run", true);
  try {
    showLoading(
      "repair-output",
      "正在修复 LLM 输出格式",
      "如果原始输出不符合 FEEDBACK 文法，系统会请求大模型重新输出合法结构。"
    );
    const data = await api("/api/llm/repair", { raw_output: $("repair-input").value });
    $("repair-output").className = "structured-output";
    $("repair-output").innerHTML = `
      <div class="status-strip">${badge(`修复 ${data.success ? "成功" : "失败"}`, data.success ? "ok" : "fail")}</div>
      <pre>${escapeHtml(data.text || "")}</pre>
      ${structuredJson(data.attempts || [])}
    `;
    await loadHistory();
  } catch (error) {
    showToast(error.message);
  } finally {
    setBusy("repair-run", false);
  }
}

async function runEvaluate() {
  setBusy("evaluate-run", true);
  try {
    showLoading(
      "evaluate-output",
      "正在调用大模型批改代码",
      "返回后会立即交给 Parser 校验格式，并展示修复/解析结果。"
    );
    const data = await api("/api/llm/evaluate", { source: $("evaluate-source").value });
    $("evaluate-output").className = "structured-output";
    $("evaluate-output").innerHTML = structuredJson(data);
    await loadHistory();
  } catch (error) {
    showToast(error.message);
  } finally {
    setBusy("evaluate-run", false);
  }
}

async function loadHistory() {
  try {
    const data = await api("/api/history?limit=12");
    const root = $("history-list");
    root.className = "history-list";
    root.innerHTML = data.length
      ? data.map((item) => `
          <article class="history-item">
            <header><strong>#${item.id} · ${escapeHtml(item.kind)}</strong><span>${escapeHtml(item.created_at)}</span></header>
            <code>${escapeHtml(item.input_text)}</code>
            <details><summary>查看结构化结果</summary>${structuredJson(item.result)}</details>
          </article>
        `).join("")
      : `<div class="empty">暂无记录。</div>`;
  } catch (error) {
    showToast(error.message);
  }
}

async function runDiagnosisComparison() {
  setBusy("diagnosis-compare-run", true);
  try {
    showLoading(
      "diagnosis-parser-facts",
      "正在运行 Parser 错误定位",
      "先提取错误位置、期望 Token 和恢复信息。"
    );
    showLoading(
      "diagnosis-direct",
      "正在等待原文直送 LLM 响应",
      "这是对照组，直接把源代码交给大模型。"
    );
    showLoading(
      "diagnosis-structured",
      "正在等待结构化诊断响应",
      "这是实验组，会把 Parser 事实注入大模型，通常定位更稳定。"
    );
    const data = await api("/api/diagnosis/compare", {
      source: $("diagnosis-source").value,
      grammar: state.presets.mini_c_grammar,
    });
    if (!data.has_error) {
      $("diagnosis-parser-facts").className = "structured-output";
      $("diagnosis-parser-facts").innerHTML = `<div class="empty">${escapeHtml(data.message)}</div>`;
      $("diagnosis-direct").innerHTML = `<div class="empty">没有错误，无需对照。</div>`;
      $("diagnosis-structured").innerHTML = `<div class="empty">没有错误，无需诊断。</div>`;
      return;
    }
    $("diagnosis-parser-facts").className = "parser-facts-panel";
    $("diagnosis-parser-facts").innerHTML = renderParserFacts(data.parser_error);
    $("diagnosis-direct").className = "structured-output diagnosis-direct-output";
    $("diagnosis-direct").innerHTML = `<p>${escapeHtml(data.direct_llm)}</p>`;
    const diagnosis = data.structured_diagnosis || {};
    $("diagnosis-structured").className = "structured-output diagnosis-result";
    $("diagnosis-structured").innerHTML = renderStructuredDiagnosis(diagnosis);
  } catch (error) {
    showToast(error.message);
  } finally {
    setBusy("diagnosis-compare-run", false);
  }
}

function renderFactRow(label, value) {
  return `
    <div class="fact-row">
      <span>${escapeHtml(label)}</span>
      <strong>${escapeHtml(value || "—")}</strong>
    </div>
  `;
}

function renderParserFacts(error = {}) {
  const expected = Array.isArray(error.expected_tokens)
    ? error.expected_tokens.join(" / ")
    : "";
  const skipped = Array.isArray(error.skipped_tokens) && error.skipped_tokens.length
    ? error.skipped_tokens.join(" / ")
    : "无";
  return `
    <div class="fact-summary">
      ${renderFactRow("位置", `第${error.line || "?"}行，第${error.column || "?"}列`)}
      ${renderFactRow("实际 Token", error.actual_lexeme ? `${error.actual_token || ""}（${error.actual_lexeme}）` : error.actual_token)}
      ${renderFactRow("期望 Token", expected)}
      ${renderFactRow("语法上下文", error.parser_context)}
      ${renderFactRow("恢复动作", error.recovery_action)}
      ${renderFactRow("同步符号", error.sync_symbol)}
      ${renderFactRow("跳过 Token", skipped)}
    </div>
    <details class="fact-details">
      <summary>查看原始 Parser 事实</summary>
      ${structuredJson(error)}
    </details>
  `;
}

function renderDiagnosisLine(label, value, isCode = false) {
  return `
    <div class="diagnosis-line">
      <span>${escapeHtml(label)}</span>
      ${isCode ? `<code>${escapeHtml(value || "—")}</code>` : `<p>${escapeHtml(value || "—")}</p>`}
    </div>
  `;
}

function renderStructuredDiagnosis(diagnosis = {}) {
  return `
    <div class="status-strip compact">${badge("Parser 定位已注入", "ok")}${badge("修正建议已生成", "ai")}</div>
    <h4>${escapeHtml(diagnosis.title || "结构化诊断")}</h4>
    <div class="diagnosis-lines">
      ${renderDiagnosisLine("位置", diagnosis.location || "未知")}
      ${renderDiagnosisLine("解释", diagnosis.explanation)}
      ${renderDiagnosisLine("可能原因", diagnosis.possible_cause)}
      ${renderDiagnosisLine("建议", diagnosis.suggestion)}
      ${renderDiagnosisLine("修正示例", diagnosis.example, true)}
    </div>
  `;
}

function renderAstHtml(root, highlights) {
  if (!root) return `<div class="empty">没有 AST。</div>`;
  const stats = astTreeStats(root);
  const fitClass = astFitClass(stats);
  const renderNode = (node) => {
    const value = formatAstNodeValue(node);
    const children = node.children || [];
    const category = astNodeCategory(node.type);
    return `
      <li class="ast-item">
        <div class="ast-node ast-${category} ${highlights.has(node.id) ? "diff" : ""}">
          <span class="ast-node-type">${escapeHtml(node.type)}</span>
          ${value ? `<span class="ast-node-value">${escapeHtml(value)}</span>` : ""}
        </div>
        ${children.length ? `<ul class="ast-list">${children.map(renderNode).join("")}</ul>` : ""}
      </li>
    `;
  };
  return `<div class="ast-fit ${fitClass}"><ul class="ast-list ast-root">${renderNode(root)}</ul></div>`;
}

function astTreeStats(root) {
  const walk = (node, depth) => {
    const children = node?.children || [];
    const childStats = children.map((child) => walk(child, depth + 1));
    return {
      count: 1 + childStats.reduce((total, item) => total + item.count, 0),
      depth: Math.max(depth, ...childStats.map((item) => item.depth)),
      leaves: children.length ? childStats.reduce((total, item) => total + item.leaves, 0) : 1,
    };
  };
  return walk(root, 1);
}

function astFitClass(stats) {
  if (stats.count >= 16 || stats.leaves >= 7 || stats.depth >= 6) return "ast-fit-dense";
  if (stats.count >= 10 || stats.leaves >= 5 || stats.depth >= 5) return "ast-fit-medium";
  return "ast-fit-normal";
}

function astNodeCategory(type) {
  if (["Program", "Block"].includes(type)) return "structure";
  if (type === "Declaration") return "declaration";
  if (["Assignment", "ReturnStatement", "IfStatement", "WhileStatement"].includes(type)) return "statement";
  if (type === "BinaryExpression") return "expression";
  if (["Identifier", "NumberLiteral"].includes(type)) return "leaf";
  return "generic";
}

function formatAstNodeValue(node) {
  const value = node.value;
  if (value === null || value === undefined || value === "") return "";
  if (node.type === "Declaration" && typeof value === "object") {
    return [value.type, value.name].filter(Boolean).join(" ");
  }
  if (typeof value === "object") {
    return Object.entries(value)
      .map(([key, item]) => `${key}=${item}`)
      .join(", ");
  }
  return String(value);
}

async function runAst() {
  try {
    const data = await api("/api/ast/compare", {
      student_source: $("student-source").value,
      reference_source: $("reference-source").value,
      normalize_identifiers: $("normalize-identifiers").checked,
      normalize_numbers: $("normalize-numbers").checked,
    });
    $("score-card").className = "score-card";
    $("score-card").innerHTML = `
      <strong>${(data.similarity * 100).toFixed(1)}</strong>
      <span>相似度评分 / 100<br>树编辑距离：${escapeHtml(data.distance)}；差异节点：学生 ${data.student_highlights?.length || 0} 个，参考 ${data.reference_highlights?.length || 0} 个。</span>
    `;
    $("ast-ops-summary").className = "status-strip";
    $("ast-ops-summary").innerHTML =
      badge(`编辑操作 ${data.operations?.length || 0}`, data.operations?.length ? "warn" : "ok") +
      badge(`忽略变量名 ${$("normalize-identifiers").checked ? "开" : "关"}`, "info") +
      badge(`忽略数字值 ${$("normalize-numbers").checked ? "开" : "关"}`, "info");
    $("student-ast").className = "ast-tree ast-compare-tree";
    $("student-ast").innerHTML = renderAstHtml(data.student_ast, new Set(data.student_highlights || []));
    $("reference-ast").className = "ast-tree ast-compare-tree";
    $("reference-ast").innerHTML = renderAstHtml(data.reference_ast, new Set(data.reference_highlights || []));
    $("edit-operations").className = "trace-list";
    $("edit-operations").innerHTML = data.operations?.length
      ? data.operations.map((operation, index) => `
          <div class="step-row">
            <b>${index + 1}</b>
            <code>${escapeHtml(operation.operation)} · ${escapeHtml(operation.detail)} · cost=${escapeHtml(operation.cost)}</code>
          </div>
        `).join("")
      : `<div class="empty">两棵 AST 在当前归一化配置下无差异。</div>`;
  } catch (error) {
    showToast(error.message);
  }
}

function collectDeclarations(ast) {
  const rows = [];
  const walk = (node, scope = "global") => {
    if (!node) return;
    if (node.type === "Declaration" && node.value) {
      rows.push({
        name: node.value.name,
        type: node.value.type,
        line: node.line,
        column: node.column,
        scope,
      });
    }
    (node.children || []).forEach((child) => walk(child, node.type === "Block" ? "block" : scope));
  };
  walk(ast);
  return rows;
}

function renderSymbolTableFromAst(ast) {
  const rows = collectDeclarations(ast);
  if (!rows.length) return `<div class="empty">未收集到声明符号。</div>`;
  return `
    <div class="status-strip semantic-panel-status">${badge(`声明符号 ${rows.length} 个`, "info")}</div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>名称</th><th>类型</th><th>作用域</th><th>位置</th></tr></thead>
        <tbody>${rows.map((row) => `
          <tr><td><code>${escapeHtml(row.name)}</code></td><td>${escapeHtml(row.type)}</td><td>${escapeHtml(row.scope)}</td><td>${escapeHtml(row.line)}:${escapeHtml(row.column)}</td></tr>
        `).join("")}</tbody>
      </table>
    </div>
  `;
}

function renderSemanticErrors(semantic) {
  if (!semantic) return `<div class="empty">语义分析未执行。</div>`;
  if (semantic.ok) return `<div class="status-strip">${badge("语义检查通过", "ok")}</div>`;
  return `
    <div class="status-strip semantic-panel-status">${badge(`语义错误 ${semantic.errors.length} 项`, "fail")}</div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>类型</th><th>变量</th><th>位置</th><th>说明</th></tr></thead>
        <tbody>${semantic.errors.map((error) => `
          <tr>
            <td><code>${escapeHtml(error.error_type)}</code></td>
            <td><code>${escapeHtml(error.name)}</code></td>
            <td>${escapeHtml(error.line)}:${escapeHtml(error.column)}</td>
            <td>${escapeHtml(error.message)}</td>
          </tr>
        `).join("")}</tbody>
      </table>
    </div>
  `;
}

async function runSemantic() {
  try {
    const data = await api("/api/semantic/analyze", { source: $("semantic-source").value });
    const declarationCount = collectDeclarations(data.ast).length;
    $("semantic-summary").className = "semantic-summary-grid";
    $("semantic-summary").innerHTML =
      semanticMetric("检查状态", data.semantic.ok ? "通过" : "存在错误", data.semantic.ok ? "ok" : "fail") +
      semanticMetric("语义错误", `${data.semantic.errors.length} 项`, data.semantic.errors.length ? "fail" : "ok") +
      semanticMetric("声明符号", `${declarationCount} 个`, "info");
    $("semantic-symbols").className = "structured-output semantic-output-panel";
    $("semantic-symbols").innerHTML = renderSymbolTableFromAst(data.ast);
    $("semantic-errors").className = "structured-output semantic-output-panel";
    $("semantic-errors").innerHTML = renderSemanticErrors(data.semantic);
    $("semantic-ast").className = "ast-tree";
    $("semantic-ast").innerHTML = renderAstHtml(data.ast, new Set());
  } catch (error) {
    showToast(error.message);
  }
}

function semanticMetric(label, value, kind = "info") {
  return `
    <div class="semantic-metric ${kind}">
      <small>${escapeHtml(label)}</small>
      <strong>${escapeHtml(value)}</strong>
    </div>
  `;
}

function bindEvents() {
  $$(".nav-link").forEach((button) => {
    button.addEventListener("click", () => activateView(button.dataset.view));
  });
  $("home-enter-workspace")?.addEventListener("click", () => activateView("workspace"));
  $("home-login-focus")?.addEventListener("click", focusLogin);
  $("home-profile-enter")?.addEventListener("click", () => activateView("workspace"));
  $("home-profile-logout")?.addEventListener("click", logout);
  $$("[data-auth-mode]").forEach((button) => {
    button.addEventListener("click", () => setAuthMode(button.dataset.authMode));
  });
  $("login-form")?.addEventListener("submit", login);
  $("register-form")?.addEventListener("submit", register);
  $("workspace-run").addEventListener("click", runWorkspace);
  $("workspace-sample").addEventListener("click", () => loadWorkspaceCase("sample"));
  $("workspace-invalid").addEventListener("click", () => loadWorkspaceCase("invalid"));
  $("workspace-semantic").addEventListener("click", () => loadWorkspaceCase("semantic"));
  $("lexer-run").addEventListener("click", runLexer);
  $("lexer-sample").addEventListener("click", () => loadLexerCase("sample"));
  $("lexer-illegal").addEventListener("click", () => loadLexerCase("illegal"));
  $("lexer-float").addEventListener("click", () => loadLexerCase("float"));
  $("grammar-run").addEventListener("click", runGrammar);
  $("grammar-form-run").addEventListener("click", runGrammarForm);
  $("grammar-handle-run").addEventListener("click", runGrammarHandle);
  $$("[data-grammar-task]").forEach((button) => {
    button.addEventListener("click", () => setGrammarTask(button.dataset.grammarTask));
  });
  $("grammar-ambiguous").addEventListener("click", () => loadGrammarCase("ambiguous"));
  $("grammar-regular").addEventListener("click", () => loadGrammarCase("regular"));
  $("grammar-no-derivation").addEventListener("click", () => loadGrammarCase("no-derivation"));
  $("parser-run").addEventListener("click", runParser);
  $("parser-valid").addEventListener("click", () => loadParserCase("valid"));
  $("parser-missing-semicolon").addEventListener("click", () => loadParserCase("semicolon"));
  $("parser-missing-operand").addEventListener("click", () => loadParserCase("operand"));
  $("parser-conflict").addEventListener("click", () => loadParserCase("conflict"));
  $$("[data-parser-task]").forEach((button) => {
    button.addEventListener("click", () => setParserTask(button.dataset.parserTask));
  });
  $("llm-access-run").addEventListener("click", runLlmAccess);
  $("llm-access-sample").addEventListener("click", () => loadLlmAccessCase("sample"));
  $("llm-access-syntax").addEventListener("click", () => loadLlmAccessCase("syntax"));
  $("llm-access-semantic").addEventListener("click", () => loadLlmAccessCase("semantic"));
  $("llm-access-refresh").addEventListener("click", loadLlmAccessHistory);
  $("constrained-run").addEventListener("click", runConstrained);
  $("prompt-review").addEventListener("click", () => loadPromptCase("review"));
  $("prompt-syntax").addEventListener("click", () => loadPromptCase("syntax"));
  $("prompt-boundary").addEventListener("click", () => loadPromptCase("boundary"));
  $("diagnosis-compare-run").addEventListener("click", runDiagnosisComparison);
  $("diagnosis-semicolon").addEventListener("click", () => loadDiagnosisCase("semicolon"));
  $("diagnosis-operand").addEventListener("click", () => loadDiagnosisCase("operand"));
  $("diagnosis-paren").addEventListener("click", () => loadDiagnosisCase("paren"));
  $("ast-run").addEventListener("click", runAst);
  $("ast-identical").addEventListener("click", () => loadAstCase("identical"));
  $("ast-expression").addEventListener("click", () => loadAstCase("expression"));
  $("ast-identifiers").addEventListener("click", () => loadAstCase("identifiers"));
  $("ast-numbers").addEventListener("click", () => loadAstCase("numbers"));
  $("semantic-run").addEventListener("click", runSemantic);
  $("semantic-valid").addEventListener("click", () => loadSemanticCase("valid"));
  $("semantic-redefinition").addEventListener("click", () => loadSemanticCase("redefinition"));
  $("semantic-undeclared").addEventListener("click", () => loadSemanticCase("undeclared"));
  $("semantic-mixed").addEventListener("click", () => loadSemanticCase("mixed"));
  $$("#workspace-result-tabs button").forEach((button) => {
    button.addEventListener("click", () => setWorkspaceTab(button.dataset.resultTab));
  });
}

async function initialize() {
  bindEvents();
  try {
    state.presets = await api("/api/presets");
    $("mode-badge").textContent = state.presets.llm_status_label || (
      state.presets.llm_mode === "real-api"
        ? `${state.presets.llm_model || "大模型"}已接入`
        : "离线Mock已接入"
    );
    $("mode-badge").classList.toggle("real", state.presets.llm_mode === "real-api");
    const auth = await api("/api/auth/me");
    state.currentUser = auth.user || null;
    renderAuthUi();
    $("workspace-source").value = state.presets.sample_source;
    $("workspace-reference-source").value = state.presets.reference_source;
    $("lexer-source").value = state.presets.sample_source;
    $("grammar-input").value = state.presets.ambiguous_grammar;
    $("grammar-sentence").value = state.presets.ambiguous_sentence;
    $("grammar-handle-sentence").value = state.presets.ambiguous_sentence;
    $("grammar-form-input").value = "E + E";
    $("parser-grammar").value = state.presets.mini_c_grammar;
    $("parser-source").value = SOURCE_CASES.missingSemicolon;
    $("llm-access-source").value = state.presets.student_source;
    $("llm-prompt").value = state.presets.student_source;
    $("diagnosis-source").value = SOURCE_CASES.missingSemicolon;
    $("semantic-source").value = state.presets.semantic_source;
    $("student-source").value = state.presets.student_source;
    $("reference-source").value = state.presets.reference_source;
    setParserTask("sets");
    const hash = window.location.hash.slice(1);
    activateView(viewMeta[hash] ? hash : "workspace");
  } catch (error) {
    showToast(error.message);
  }
}

initialize();
