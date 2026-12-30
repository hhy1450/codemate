/* ══════════ CodeMate 前端逻辑（原生 JS，无框架无依赖） ══════════ */
"use strict";
const $ = (s) => document.querySelector(s);
const $$ = (s) => document.querySelectorAll(s);

/* ---------- 迷你 Markdown 渲染（代码块/标题/列表/粗体/行内码，逐行解析） ---------- */
function esc(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
function inline(s) {
  return s.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
          .replace(/`([^`\n]+)`/g, "<code>$1</code>");
}
function md(text) {
  const blocks = [];
  let src = String(text || "").replace(/```(\w*)\n?([\s\S]*?)```/g, (_m, lang, code) => {
    blocks.push("<pre><code>" + esc(code.replace(/\n$/, "")) + "</code></pre>");
    return "\u0000" + (blocks.length - 1) + "\u0000";
  });
  src = esc(src);
  const out = [];
  let inList = false;
  for (const raw of src.split("\n")) {
    const line = raw.trim();
    const li = line.match(/^(?:[-*]|\d+\.)\s+(.+)$/);
    if (li) {
      if (!inList) { out.push("<ul>"); inList = true; }
      out.push("<li>" + inline(li[1]) + "</li>");
      continue;
    }
    if (inList) { out.push("</ul>"); inList = false; }
    const h = line.match(/^(#{1,4})\s+(.*)$/);
    if (h) {
      const tag = h[1].length >= 3 ? "h4" : "h3";
      out.push("<" + tag + ">" + inline(h[2]) + "</" + tag + ">");
      continue;
    }
    out.push(inline(line));
  }
  if (inList) out.push("</ul>");
  return out.join("\n").replace(/\n/g, "<br>")
    .replace(/\u0000(\d+)\u0000/g, (_m, i) => blocks[+i]);
}

/* ---------- 视图切换 ---------- */
const viewLanding = $("#view-landing"), viewApp = $("#view-app");
function enterApp(tab) {
  viewLanding.classList.add("hidden");
  viewApp.classList.remove("hidden");
  if (tab) selectTab(tab);
  window.scrollTo(0, 0);
}
$("#enter-app").addEventListener("click", (e) => { e.preventDefault(); enterApp("generate"); });
$("#back-landing").addEventListener("click", () => {
  viewApp.classList.add("hidden"); viewLanding.classList.remove("hidden");
});
function selectTab(name) {
  $$(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
  $$(".panel").forEach((p) => p.classList.toggle("hidden", p.id !== "panel-" + name));
}
$("#tabs").addEventListener("click", (e) => {
  const t = e.target.closest(".tab");
  if (t) selectTab(t.dataset.tab);
});

/* ---------- 引导页 ---------- */
$("#chips").addEventListener("click", (e) => {
  const c = e.target.closest(".chip");
  if (!c) return;
  $("#ask-input").value = c.dataset.p;
  $("#ask-input").focus();
});
async function askGo() {
  const v = $("#ask-input").value.trim();
  if (!v) return;
  $("#g-desc").value = v;
  $("#g-lang").value = $("#ask-lang").value;
  enterApp("generate");
  runGenerate();
}
$("#ask-go").addEventListener("click", askGo);
$("#ask-input").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) askGo();
});

/* ---------- 状态与历史 ---------- */
async function loadHealth() {
  const dot = $("#status .dot"), txt = $("#status-text");
  try {
    const h = await (await fetch("/api/health")).json();
    if (h.provider === "mock" || !h.has_key) {
      dot.className = "dot mock"; txt.textContent = "Mock 离线模式";
    } else {
      dot.className = "dot ok"; txt.textContent = h.model;
    }
  } catch { dot.className = "dot off"; txt.textContent = "后端未就绪"; }
}
const TASK_LABEL = { generate: "生成", complete: "补全", review: "审查", testgen: "单测", docgen: "文档", fix: "修复", explain: "解释" };
async function loadHistory() {
  try {
    const items = (await (await fetch("/api/history?limit=12")).json()).items;
    $("#history").innerHTML = items.length
      ? items.map((it) => `<li><b>${TASK_LABEL[it.task] || it.task}</b> · ${it.language}<small>${esc((it.input || "").split("\n")[0].slice(0, 46))}</small></li>`).join("")
      : '<li class="placeholder">暂无</li>';
  } catch { /* ignore */ }
}

/* ---------- 通用请求 ---------- */
async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) {
    const e = await r.json().catch(() => ({}));
    throw new Error(e.detail || `HTTP ${r.status}`);
  }
  return r.json();
}
function busy(btn, on) {
  btn.disabled = on;
  if (on) { btn.dataset.t = btn.textContent; btn.textContent = "处理中…"; }
  else if (btn.dataset.t) btn.textContent = btn.dataset.t;
}
function fail(el, e) { el.innerHTML = `<span class="badge bad">失败</span><p class="hint">${esc(String(e.message || e))}</p>`; }

/* ---------- 代码生成（SSE 流式） ---------- */
async function runGenerate() {
  const btn = $("#g-run"), out = $("#g-out");
  const desc = $("#g-desc").value.trim();
  if (!desc) return;
  busy(btn, true); out.innerHTML = '<p class="placeholder">生成中…</p>';
  try {
    const resp = await fetch("/api/generate", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ description: desc, language: $("#g-lang").value, strategy: $("#g-strategy").value, stream: true }),
    });
    if (!resp.ok) throw new Error((await resp.json()).detail || "HTTP " + resp.status);
    const reader = resp.body.getReader(), dec = new TextDecoder();
    let buf = "", acc = "";
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf("\n\n")) >= 0) {
        const line = buf.slice(0, i); buf = buf.slice(i + 2);
        if (!line.startsWith("data: ")) continue;
        const ev = JSON.parse(line.slice(6));
        if (ev.delta) { acc += ev.delta; out.innerHTML = md(acc); }
        else if (ev.error) throw new Error(ev.error);
      }
    }
    out.innerHTML = md(acc || "（空响应）");
    loadHistory();
  } catch (e) { fail(out, e); } finally { busy(btn, false); }
}
$("#g-run").addEventListener("click", runGenerate);

/* ---------- 单测生成 ---------- */
$("#t-run").addEventListener("click", async () => {
  const btn = $("#t-run"), out = $("#t-out"), rounds = $("#t-rounds");
  busy(btn, true); out.innerHTML = '<p class="placeholder">生成并沙箱执行中…</p>'; rounds.innerHTML = "";
  try {
    const d = await post("/api/testgen", { code: $("#t-code").value, language: $("#t-lang").value });
    const execs = (d.rounds || []).filter((r) => r.stage === "executed");
    rounds.innerHTML = execs.map((r) =>
      `<div class="round ${r.ok ? "pass" : "fail"}">第 ${r.round} 轮执行 · ${r.ok ? "通过" : "失败"}</div>`).join("");
    out.innerHTML = (d.passed ? '<span class="badge ok">沙箱验证通过</span>'
      : d.passed === false ? '<span class="badge bad">未通过</span>'
      : '<span class="badge warn">未执行</span>') + md("```" + d.language + "\n" + d.test_code + "\n```")
      + (d.toolchain_note ? `<p class="hint">${esc(d.toolchain_note)}</p>` : "");
    loadHistory();
  } catch (e) { fail(out, e); } finally { busy(btn, false); }
});

/* ---------- 错误修复 ---------- */
$("#f-run").addEventListener("click", async () => {
  const btn = $("#f-run"), out = $("#f-out");
  busy(btn, true); out.innerHTML = '<p class="placeholder">诊断中…</p>';
  try {
    const d = await post("/api/fix", {
      code: $("#f-code").value, error: $("#f-error").value, language: $("#f-lang").value,
    });
    const v = d.verification || {};
    out.innerHTML =
      (v.ran ? (v.passed ? '<span class="badge ok">修复后沙箱运行通过</span>' : '<span class="badge bad">修复后仍有问题</span>') : "")
      + "<h4>修复说明</h4>" + md(d.explanation)
      + "<h4>修复后代码</h4>" + md("```" + d.language + "\n" + d.fixed_code + "\n```")
      + (d.diff ? `<h4>Diff</h4><pre><code>${esc(d.diff)}</code></pre>` : "")
      + (v.output ? `<details><summary>运行输出</summary><pre><code>${esc(v.output)}</code></pre></details>` : "");
    loadHistory();
  } catch (e) { fail(out, e); } finally { busy(btn, false); }
});

/* ---------- 代码审查 ---------- */
$("#r-run").addEventListener("click", async () => {
  const btn = $("#r-run"), out = $("#r-out");
  busy(btn, true); out.innerHTML = '<p class="placeholder">规则引擎 + 大模型审查中…</p>';
  try {
    const d = await post("/api/review", { code: $("#r-code").value, language: $("#r-lang").value });
    const s = d.summary || {};
    const rows = (d.static_findings || []).map((f) =>
      `<tr><td class="sev-${f.severity}">${f.severity}</td><td>L${f.line}</td><td>${esc(f.rule)}</td><td>${esc(f.message)}</td></tr>`).join("");
    out.innerHTML =
      `<div class="metrics"><div class="metric"><b class="sev-high">${s.high || 0}</b><span>高危</span></div>` +
      `<div class="metric"><b class="sev-medium">${s.medium || 0}</b><span>中危</span></div>` +
      `<div class="metric"><b>${s.low || 0}</b><span>低危</span></div></div>` +
      (rows ? `<table><thead><tr><th>级别</th><th>位置</th><th>规则</th><th>说明</th></tr></thead><tbody>${rows}</tbody></table>` : "<p class='hint'>静态检查未发现问题</p>") +
      "<h4>大模型审查意见</h4>" + md(d.ai_review);
    loadHistory();
  } catch (e) { fail(out, e); } finally { busy(btn, false); }
});

/* ---------- API 文档 ---------- */
$("#d-run").addEventListener("click", async () => {
  const btn = $("#d-run"), out = $("#d-out");
  busy(btn, true); out.innerHTML = '<p class="placeholder">解析结构中…</p>';
  try {
    const d = await post("/api/docgen", {
      code: $("#d-code").value, language: $("#d-lang").value, use_llm: $("#d-llm").checked,
    });
    out.innerHTML = md(d.markdown);
    loadHistory();
  } catch (e) { fail(out, e); } finally { busy(btn, false); }
});

/* ---------- 自动评测 ---------- */
async function loadEvalSummary() {
  try {
    const d = await (await fetch("/api/eval/summary")).json();
    $("#e-out").innerHTML = d.markdown ? md(d.markdown) + `<p class="hint">来源：${d.source}</p>`
      : '<p class="placeholder">还没有评测结果，点上方“运行评测”。</p>';
  } catch (e) { fail($("#e-out"), e); }
}
$("#e-run").addEventListener("click", async () => {
  const btn = $("#e-run"), st = $("#e-status");
  busy(btn, true);
  try {
    const r = await post("/api/eval/run", { mode: $("#e-mode").value, limit: +$("#e-limit").value });
    if (!r.started) { st.textContent = r.reason || "已在运行"; busy(btn, false); return; }
    st.textContent = "评测运行中…";
    const timer = setInterval(async () => {
      const s = await (await fetch("/api/eval/status")).json();
      if (!s.running) {
        clearInterval(timer);
        st.textContent = s.log ? "完成（含告警）" : "完成";
        busy(btn, false); loadEvalSummary();
      }
    }, 2500);
  } catch (e) { fail($("#e-out"), e); busy(btn, false); }
});

/* ---------- 示例代码预填 ---------- */
const SAMPLE = "def parse_size(text):\n    # TODO: 还没处理负数\n    units = {\"KB\": 1024, \"MB\": 1024**2, \"GB\": 1024**3}\n    num = int(\"\".join(c for c in text if c.isdigit()))\n    unit = text[-2:].upper()\n    print(\"debug:\", num, unit)\n    result = num * units[unit]\n    return result\n";
$("#t-code").value = SAMPLE; $("#f-code").value = SAMPLE;
$("#r-code").value = SAMPLE; $("#d-code").value = SAMPLE;
$("#f-error").value = "Traceback (most recent call last):\n  File \"app.py\", line 6, in parse_size\n    num = int(\"\".join(c for c in text if c.isdigit()))\nValueError: invalid literal for int() with base 10: ''";

/* ---------- 启动 ---------- */
loadHealth(); loadHistory(); loadEvalSummary();
setInterval(loadHealth, 30000);
