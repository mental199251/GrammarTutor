const $ = (id) => document.getElementById(id);
const state = { presets: null };

function showToast(message) {
  const toast = $("toast");
  toast.textContent = message;
  toast.hidden = false;
  window.setTimeout(() => { toast.hidden = true; }, 4500);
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

function pretty(value) {
  return JSON.stringify(value, null, 2);
}

function badge(text, kind = "") {
  return `<span class="badge ${kind}">${text}</span>`;
}

function activateTab(name) {
  document.querySelectorAll(".nav button").forEach((button) => button.classList.toggle("active", button.dataset.tab === name));
  document.querySelectorAll(".view").forEach((view) => view.classList.toggle("active", view.id === `view-${name}`));
  window.location.hash = name;
}

document.querySelectorAll(".nav button").forEach((button) => {
  button.addEventListener("click", () => activateTab(button.dataset.tab));
});

async function runWorkspace() {
  try {
    const data = await api("/api/full-analysis", {
      source: $("workspace-source").value,
      grammar: state.presets.mini_c_grammar,
      recover: true,
      use_llm: true,
    });
    const lexOk = data.lexer.error_count === 0;
    const parseOk = data.parser.accepted;
    const semanticOk = data.semantic ? data.semantic.ok : false;
    $("workspace-summary").className = "badges";
    $("workspace-summary").innerHTML =
      badge(`Lexer ${lexOk ? "通过" : "失败"}`, lexOk ? "ok" : "fail") +
      badge(`LL(1) ${data.ll1.is_ll1 ? "无冲突" : "冲突"}`, data.ll1.is_ll1 ? "ok" : "fail") +
      badge(`Parser ${parseOk ? "接受" : "拒绝"}`, parseOk ? "ok" : "fail") +
      badge(`错误恢复 ${data.parser.errors.length}处`, data.parser.errors.length ? "fail" : "ok") +
      badge(`语义 ${semanticOk ? "通过" : "待修正"}`, semanticOk ? "ok" : "fail");
    $("workspace-output").textContent = data.ast_text
      ? `${data.ast_text}\n\n语义分析：\n${pretty(data.semantic || {})}`
      : pretty(data.diagnosis || data.parser.errors);
  } catch (error) { showToast(error.message); }
}

async function runLexer() {
  try {
    const source = $("lexer-source").value;
    const data = await api("/api/dfa_lexer", { expression: source });
    $("lexer-summary").innerHTML =
      badge(`Token ${data.tokens.length}`) +
      badge(`错误 ${data.error_count}`, data.error_count ? "fail" : "ok");
    $("lexer-table").innerHTML = `<thead><tr><th>#</th><th>词素</th><th>类型</th><th>Parser终结符</th><th>行:列</th><th>错误</th></tr></thead><tbody>${
      data.tokens.map((token, index) => `<tr><td>${index + 1}</td><td><code>${escapeHtml(token.lexeme)}</code></td><td>${token.type}</td><td>${escapeHtml(token.terminal)}</td><td>${token.line}:${token.column}</td><td>${escapeHtml(token.message || "—")}</td></tr>`).join("")
    }</tbody>`;
    $("lexer-steps").textContent = data.steps.slice(0, 120).map((step) =>
      `${String(step.index).padStart(3)}  ${step.state} --${JSON.stringify(step.char)}/${step.char_class}--> ${step.next_state}  ${step.action}`
    ).join("\n");
  } catch (error) { showToast(error.message); }
}

async function runGrammar() {
  try {
    const grammar = $("grammar-input").value;
    const sentence = $("grammar-sentence").value;
    const [classification, analysis] = await Promise.all([
      api("/api/classify", { grammar }),
      api("/api/grammar/analyze", { grammar, sentence, max_trees: 6 }),
    ]);
    $("grammar-summary").innerHTML =
      badge(classification.type, "ok") +
      badge(`语法树 ${analysis.parse_tree_count}`) +
      badge(`二义性 ${analysis.is_ambiguous ? "是" : "否"}`, analysis.is_ambiguous ? "fail" : "ok");
    $("grammar-output").textContent = analysis.trees.slice(0, 2).map((tree, index) =>
      `语法树 #${index + 1}\n${tree.tree_indented}\n\n最左推导\n${tree.leftmost.steps.join("  ⇒  ")}\n\n最右推导\n${tree.rightmost.steps.join("  ⇒  ")}`
    ).join("\n\n" + "=".repeat(42) + "\n\n") || "该句子无法由此文法推导。";
  } catch (error) { showToast(error.message); }
}

async function runGrammarForm() {
  try {
    const data = await api("/api/grammar/form", {
      grammar: $("grammar-input").value,
      form: $("grammar-form-input").value,
      max_steps: 14,
    });
    $("grammar-form-output").textContent = pretty(data);
  } catch (error) { showToast(error.message); }
}

async function runGrammarHandle() {
  try {
    const data = await api("/api/handle", {
      grammar: $("grammar-input").value,
      sentence: $("grammar-sentence").value,
      max_trees: 4,
    });
    $("grammar-handle-output").textContent = data.trees.map((tree, index) =>
      `语法树 #${index + 1}\n${tree.tree_indented}\n\n最左推导：\n${tree.leftmost.steps.join(" ⇒ ")}\n\n归约与句柄：\n` +
      tree.reductions.map((item) => `${item.step}. ${item.current_form}  [句柄: ${item.handle}] ⇒ ${item.reduced_form}`).join("\n")
    ).join("\n\n" + "=".repeat(36) + "\n\n") || "未找到可归约语法树。";
  } catch (error) { showToast(error.message); }
}

async function runParser() {
  try {
    const data = await api("/api/parser/analyze", {
      source: $("parser-source").value,
      grammar: $("parser-grammar").value,
      recover: true,
      use_llm: true,
    });
    $("parser-summary").innerHTML =
      badge(`LL(1) ${data.ll1.is_ll1 ? "通过" : "冲突"}`, data.ll1.is_ll1 ? "ok" : "fail") +
      badge(`接受 ${data.parser.accepted ? "是" : "否"}`, data.parser.accepted ? "ok" : "fail") +
      badge(`错误 ${data.parser.errors.length}`, data.parser.errors.length ? "fail" : "ok");
    const diagnosis = data.diagnosis;
    if (data.parser_blocked) {
      $("diagnosis-card").className = "diagnosis";
      $("diagnosis-card").innerHTML = `<h3>${escapeHtml(data.parser_blocked)}</h3><p>请查看下方红色冲突单元格及冲突产生式。</p>`;
    } else if (diagnosis) {
      $("diagnosis-card").className = "diagnosis";
      $("diagnosis-card").innerHTML = `<h3>${escapeHtml(diagnosis.title)}</h3><p><strong>定位：</strong>${escapeHtml(diagnosis.location)}</p><p>${escapeHtml(diagnosis.explanation)}</p><p><strong>建议：</strong>${escapeHtml(diagnosis.suggestion)}</p><p><strong>修正示例：</strong><code>${escapeHtml(diagnosis.example)}</code></p>`;
    } else {
      $("diagnosis-card").className = "diagnosis";
      $("diagnosis-card").innerHTML = "<h3 style='color:var(--green)'>语法分析通过</h3><p>预测分析器未发现语法错误。</p>";
    }
    $("sets-output").textContent = pretty({ FIRST: data.ll1.sets.first, FOLLOW: data.ll1.sets.follow, SELECT: data.ll1.sets.select });
    $("parse-steps").textContent = data.parser.steps.slice(0, 160).map((step) =>
      `${step.index}. [${step.stack.join(" ")}] | [${step.remaining_input.join(" ")}] | ${step.action}`
    ).join("\n");
    renderLl1Table(data.ll1);
  } catch (error) { showToast(error.message); }
}

function renderLl1Table(ll1) {
  const rows = ll1.matrix || [];
  const terminals = rows.length ? Object.keys(rows[0].cells) : [];
  $("ll1-conflicts").innerHTML = ll1.conflicts.length
    ? ll1.conflicts.map((item) => badge(`${item.conflict_type}: M[${item.nonterminal}, ${item.terminal}] → ${item.production_ids.join("/")}`, "fail")).join("")
    : badge("无LL(1)冲突", "ok");
  $("ll1-table").innerHTML = `<thead><tr><th>非终结符</th>${terminals.map((terminal) => `<th>${escapeHtml(terminal)}</th>`).join("")}</tr></thead><tbody>${
    rows.map((row) => `<tr><th>${escapeHtml(row.nonterminal)}</th>${terminals.map((terminal) => {
      const values = row.cells[terminal] || [];
      const cls = values.length > 1 ? "conflict" : "";
      return `<td class="${cls}">${values.map((item) => escapeHtml(item.text)).join("<br>") || "—"}</td>`;
    }).join("")}</tr>`).join("")
  }</tbody>`;
}

async function runConstrained() {
  try {
    const data = await api("/api/llm/constrained", { prompt: $("llm-prompt").value, demonstrate_rejection: true });
    $("constrained-output").textContent =
      `模式：${data.mode}\n最终通过：${data.accepted}\n拒绝候选数：${data.rejected_count}\n\n输出：\n${data.text}\n\n逐Token记录：\n` +
      data.steps.map((step) => `${step.index}. allowed=${step.allowed_tokens.join("|")} candidate=${step.candidate_terminal}:${step.candidate_lexeme} ${step.accepted ? "✓" : `✗ ${step.reason || ""}`}`).join("\n");
  } catch (error) { showToast(error.message); }
}

async function runRepair() {
  try {
    const data = await api("/api/llm/repair", { raw_output: $("repair-input").value });
    $("repair-output").textContent = `修复成功：${data.success}\n\n最终输出：\n${data.text}\n\n修复记录：\n${pretty(data.attempts)}`;
  } catch (error) { showToast(error.message); }
}

async function runEvaluate() {
  try {
    const data = await api("/api/llm/evaluate", { source: $("evaluate-source").value });
    $("evaluate-output").textContent = pretty(data);
    await loadHistory();
  } catch (error) { showToast(error.message); }
}

async function runDiagnosisComparison() {
  try {
    const data = await api("/api/diagnosis/compare", {
      source: $("diagnosis-source").value,
      grammar: state.presets.mini_c_grammar,
    });
    $("diagnosis-compare-output").textContent = pretty(data);
  } catch (error) { showToast(error.message); }
}

async function loadHistory() {
  try {
    const data = await api("/api/history?limit=20");
    const root = $("history-list");
    root.className = "history-list";
    root.innerHTML = data.length ? data.map((item) => `
      <article class="history-item">
        <header><strong>#${item.id} · ${escapeHtml(item.kind)}</strong><span>${escapeHtml(item.created_at)}</span></header>
        <code>${escapeHtml(item.input_text)}</code>
        <details><summary>查看结构化结果</summary><pre>${escapeHtml(pretty(item.result))}</pre></details>
      </article>
    `).join("") : '<div class="empty">暂无记录。</div>';
  } catch (error) { showToast(error.message); }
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
    $("score-card").innerHTML = `<strong>${(data.similarity * 100).toFixed(1)}</strong>相似度评分 · 树编辑距离 ${data.distance}`;
    renderAst($("student-ast"), data.student_ast, new Set(data.student_highlights || []));
    renderAst($("reference-ast"), data.reference_ast, new Set(data.reference_highlights || []));
    $("edit-operations").textContent = pretty(data.operations);
  } catch (error) { showToast(error.message); }
}

function renderAst(container, root, highlights) {
  container.innerHTML = "";
  const build = (node) => {
    const wrapper = document.createElement("div");
    wrapper.className = "tree-node";
    const label = document.createElement("span");
    label.className = highlights.has(node.id) ? "diff" : "";
    label.textContent = node.value === null || node.value === undefined
      ? node.type
      : `${node.type}(${typeof node.value === "object" ? JSON.stringify(node.value) : node.value})`;
    wrapper.appendChild(label);
    (node.children || []).forEach((child) => wrapper.appendChild(build(child)));
    return wrapper;
  };
  container.appendChild(build(root));
}

function escapeHtml(text) {
  return String(text).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
}

$("workspace-run").addEventListener("click", runWorkspace);
$("workspace-invalid").addEventListener("click", () => { $("workspace-source").value = state.presets.invalid_source; });
$("workspace-semantic").addEventListener("click", () => { $("workspace-source").value = state.presets.semantic_source; });
$("lexer-run").addEventListener("click", runLexer);
$("grammar-run").addEventListener("click", runGrammar);
$("grammar-form-run").addEventListener("click", runGrammarForm);
$("grammar-handle-run").addEventListener("click", runGrammarHandle);
$("grammar-ambiguous").addEventListener("click", () => {
  $("grammar-input").value = state.presets.ambiguous_grammar;
  $("grammar-sentence").value = state.presets.ambiguous_sentence;
});
$("parser-run").addEventListener("click", runParser);
$("parser-grammar-reset").addEventListener("click", () => { $("parser-grammar").value = state.presets.mini_c_grammar; });
$("constrained-run").addEventListener("click", runConstrained);
$("repair-run").addEventListener("click", runRepair);
$("evaluate-run").addEventListener("click", runEvaluate);
$("diagnosis-compare-run").addEventListener("click", runDiagnosisComparison);
$("history-refresh").addEventListener("click", loadHistory);
$("ast-run").addEventListener("click", runAst);

async function initialize() {
  try {
    state.presets = await api("/api/presets");
    $("workspace-source").value = state.presets.sample_source;
    $("lexer-source").value = state.presets.sample_source;
    $("grammar-input").value = state.presets.ambiguous_grammar;
    $("grammar-sentence").value = state.presets.ambiguous_sentence;
    $("grammar-form-input").value = "E + E";
    $("parser-grammar").value = state.presets.mini_c_grammar;
    $("parser-source").value = state.presets.invalid_source;
    $("student-source").value = state.presets.student_source;
    $("reference-source").value = state.presets.reference_source;
    $("llm-mode").innerHTML = badge(`当前模式：${state.presets.llm_mode}`, state.presets.llm_mode === "real-api" ? "ok" : "");
    const tab = window.location.hash.slice(1);
    if (["workspace", "lexer", "grammar", "parser", "llm", "ast"].includes(tab)) activateTab(tab);
  } catch (error) { showToast(error.message); }
}

initialize();
