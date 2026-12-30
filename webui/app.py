"""CodeMate Web 平台（Streamlit）。

启动：先起后端，再 `streamlit run webui/app.py`
"""
from __future__ import annotations

import json
import os

import httpx
import streamlit as st

BACKEND = os.getenv("CODEMATE_BACKEND", "http://127.0.0.1:8300")
LANGS = {"Python": "python", "Java": "java", "JavaScript": "javascript", "C++": "cpp"}

st.set_page_config(page_title="CodeMate · 智码工作台", page_icon="🤖", layout="wide")
st.markdown("""
<style>
.stTabs [data-baseweb="tab"] {font-size: 1.05rem;}
.cm-title {font-size: 1.6rem; font-weight: 700;}
</style>""", unsafe_allow_html=True)


def health() -> dict | None:
    try:
        return httpx.get(f"{BACKEND}/api/health", timeout=5).json()
    except Exception:
        return None


h = health()
with st.sidebar:
    st.markdown('<div class="cm-title">🤖 CodeMate</div>', unsafe_allow_html=True)
    st.caption("面向开发者的智能代码生成与辅助工具")
    if h is None:
        st.error(f"后端未就绪（{BACKEND}）\n\n请先运行 `start.ps1` 或手动启动后端")
    else:
        mode = "🟢 千问 API" if h["has_key"] and h["provider"] == "openai" else \
            ("🟡 Mock 离线模式" if h["provider"] == "mock" or not h["has_key"] else "🟢 " + h["provider"])
        st.success(f"后端在线 · {mode}")
        st.caption(f"模型：`{h['model']}`")
        tc = h.get("toolchain", {})
        st.caption("沙箱工具链：" + " ".join(
            ("✅" if tc.get(k) else "⚠️") + k for k in ["python", "javascript", "java", "cpp"]))
        if st.button("🔄 刷新状态"):
            st.cache_data.clear()
            st.rerun()
    st.divider()
    with st.expander("📜 最近调用记录"):
        try:
            items = httpx.get(f"{BACKEND}/api/history?limit=15", timeout=5).json()["items"]
            for it in items:
                st.markdown(f"**{it['task']}** · {it['language']}  \n"
                            f"<small>{it['input'][:60].replace(chr(10), ' ')}</small>",
                            unsafe_allow_html=True)
        except Exception:
            st.write("暂无记录")

st.title("CodeMate 智码工作台")

tab_gen, tab_test, tab_fix, tab_rev, tab_doc, tab_eval = st.tabs(
    ["✨ 代码生成", "🧪 单测生成", "🛠 错误修复", "🔍 代码审查", "📖 API 文档", "📊 自动评测"])

SAMPLE = '''def parse_size(text):
    # TODO: 还没处理负数
    units = {"KB": 1024, "MB": 1024**2, "GB": 1024**3}
    num = int("".join(c for c in text if c.isdigit()))
    unit = text[-2:].upper()
    print("debug:", num, unit)
    result = num * units[unit]
    return result
'''

# ---------- 1. 代码生成 ----------
with tab_gen:
    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        desc = st.text_area("用自然语言描述你要的功能", height=110,
                            placeholder="例：写一个 Python 函数，解析 '3.5MB' 这类文本为字节数，支持 KB/MB/GB，非法输入抛出 ValueError")
    with c2:
        lang = st.selectbox("目标语言", list(LANGS.keys()))
    with c3:
        strategy = st.selectbox("Prompt 策略", ["few", "zero"],
                                format_func=lambda x: {"few": "Few-shot", "zero": "Zero-shot"}[x])
        stream_on = st.toggle("流式输出", value=True)
    if st.button("🚀 生成代码", type="primary") and desc.strip():
        body = {"description": desc, "language": LANGS[lang],
                "strategy": strategy, "stream": stream_on}
        if stream_on:
            holder = st.empty()
            buf = ""
            try:
                with httpx.stream("POST", f"{BACKEND}/api/generate", json=body,
                                  timeout=120) as r:
                    for line in r.iter_lines():
                        if not line.startswith("data: "):
                            continue
                        ev = json.loads(line[6:])
                        if "delta" in ev:
                            buf += ev["delta"]
                            holder.markdown(f"```{LANGS[lang]}\n{buf}\n```")
                        elif "error" in ev:
                            st.error(ev["error"])
                        elif ev.get("done"):
                            holder.markdown(f"```{LANGS[lang]}\n{buf}\n```")
            except Exception as e:
                st.error(f"调用后端失败：{e}")
        else:
            r = httpx.post(f"{BACKEND}/api/generate", json=body, timeout=120)
            if r.status_code == 200:
                st.code(r.json()["code"], language=LANGS[lang])
            else:
                st.error(r.json().get("detail", r.text))

# ---------- 2. 单测生成 ----------
with tab_test:
    st.markdown("生成测试 → **沙箱真实执行** → 失败自动修复（≤3 轮）")
    tlang = st.selectbox("语言", list(LANGS.keys()), key="tlang")
    tcode = st.text_area("被测代码", height=220, value=SAMPLE)
    if st.button("🧪 生成并运行测试", type="primary") and tcode.strip():
        with st.spinner("生成中 / 沙箱执行中…"):
            r = httpx.post(f"{BACKEND}/api/testgen",
                           json={"code": tcode, "language": LANGS[tlang]}, timeout=180)
        if r.status_code != 200:
            st.error(r.json().get("detail", r.text))
        else:
            d = r.json()
            st.code(d["test_code"], language=LANGS[tlang])
            for hst in d["rounds"]:
                if hst["stage"] == "executed":
                    ok = hst["ok"]
                    st.markdown(f"**第 {hst['round']} 轮执行：{'✅ 通过' if ok else '❌ 失败'}**")
                    if not ok and hst.get("tail"):
                        with st.expander("失败输出", expanded=False):
                            st.code(hst["tail"])
            if d["passed"]:
                st.balloons()
                st.success("全部测试通过 🎉")
            elif d.get("toolchain_note"):
                st.warning(d["toolchain_note"])

# ---------- 3. 错误修复 ----------
with tab_fix:
    fcode = st.text_area("出错的代码", height=200, value=SAMPLE)
    ferr = st.text_area("报错信息（完整堆栈）", height=110,
                        placeholder="Traceback (most recent call last):\n  ...\nValueError: invalid literal for int() with base 10: ''")
    ftlang = st.selectbox("语言", list(LANGS.keys()), key="flang")
    if st.button("🛠 诊断并修复", type="primary") and fcode.strip() and ferr.strip():
        r = httpx.post(f"{BACKEND}/api/fix", json={
            "code": fcode, "error": ferr, "language": LANGS[ftlang]}, timeout=180)
        if r.status_code != 200:
            st.error(r.json().get("detail", r.text))
        else:
            d = r.json()
            st.markdown("### 修复说明")
            st.markdown(d["explanation"])
            st.markdown("### 修复后代码")
            st.code(d["fixed_code"], language=LANGS[ftlang])
            if d["diff"]:
                with st.expander("Diff 视图"):
                    st.code(d["diff"], language="diff")
            v = d["verification"]
            if v["ran"]:
                (st.success if v["passed"] else st.warning)(
                    f"沙箱验证：{'✅ 运行通过' if v['passed'] else '❌ 仍有问题'}（{v.get('mode', '')}）")
                if v.get("output"):
                    st.code(v["output"][-1500:])

# ---------- 4. 代码审查 ----------
with tab_rev:
    rlang = st.selectbox("语言", list(LANGS.keys()), key="rlang")
    rcode = st.text_area("待审查代码", height=220, value=SAMPLE)
    if st.button("🔍 开始审查", type="primary") and rcode.strip():
        r = httpx.post(f"{BACKEND}/api/review",
                       json={"code": rcode, "language": LANGS[rlang]}, timeout=180)
        if r.status_code != 200:
            st.error(r.json().get("detail", r.text))
        else:
            d = r.json()
            s = d["summary"]
            c1, c2, c3 = st.columns(3)
            c1.metric("高危", s["high"]); c2.metric("中危", s["medium"]); c3.metric("低危", s["low"])
            if d["static_findings"]:
                st.dataframe(d["static_findings"], hide_index=True,
                             column_config={"line": "行", "rule": "规则",
                                            "severity": "级别", "message": "说明"})
            st.markdown("### 大模型审查意见")
            st.markdown(d["ai_review"])

# ---------- 5. API 文档 ----------
with tab_doc:
    dlang = st.selectbox("语言", list(LANGS.keys()), key="dlang")
    dcode = st.text_area("代码", height=220, value=SAMPLE)
    use_llm = st.toggle("用大模型生成缺失的函数描述", value=True)
    if st.button("📖 生成文档", type="primary") and dcode.strip():
        r = httpx.post(f"{BACKEND}/api/docgen",
                       json={"code": dcode, "language": LANGS[dlang], "use_llm": use_llm},
                       timeout=180)
        if r.status_code != 200:
            st.error(r.json().get("detail", r.text))
        else:
            st.markdown(r.json()["markdown"])

# ---------- 6. 自动评测 ----------
with tab_eval:
    st.markdown("三策略对比（zero-shot / few-shot / few-shot+RAG）与单测闭环效果")
    c1, c2 = st.columns([1, 3])
    with c1:
        mode = st.selectbox("运行模式", ["查看已有结果", "mock 演练", "真实评测（消耗 API）"])
        limit = st.number_input("题目数上限", 1, 100, 12)
    if st.button("📊 运行 / 刷新"):
        import subprocess, sys
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        if mode == "真实评测（消耗 API）":
            args = [sys.executable, str(root / "eval" / "run_eval.py"), "--limit", str(int(limit))]
        elif mode == "mock 演练":
            args = [sys.executable, str(root / "eval" / "run_eval.py"), "--provider", "mock",
                    "--limit", str(int(limit))]
        else:
            args = None
        if args:
            env = dict(os.environ, PYTHONPATH=str(root / "backend"))
            with st.spinner("评测执行中（真实模式可能需要数分钟）…"):
                p = subprocess.run(args, cwd=str(root), env=env, capture_output=True,
                                   text=True, encoding="utf-8", errors="replace", timeout=3600)
            if p.returncode != 0:
                st.error((p.stderr or p.stdout)[-2000:])
        md = root / "eval" / "results" / "summary.md"
        if md.exists():
            st.markdown(md.read_text(encoding="utf-8"))
        else:
            st.info("还没有评测结果，先运行 mock 演练或真实评测。")

st.caption(f"CodeMate v0.1 · 后端 {BACKEND} · 智能应用系统课程设计 2026 · 题目 32")
