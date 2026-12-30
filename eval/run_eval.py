"""自动评测运行器：pass@1 × (zero / few / few+RAG) × 多语言。

用法（项目根目录）：
  python eval/run_eval.py --provider mock          # 离线演练全管线
  python eval/run_eval.py                          # 真实评测（需 .env 配置 Key）
  python eval/run_eval.py --strategies zero,few --limit 6
结果输出到 eval/results/：raw.json、summary.md、summary.csv
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.codeanalysis.parse import extract_code  # noqa: E402
from app.config import Settings  # noqa: E402
from app.llm import get_provider  # noqa: E402
from app.prompts.registry import build_messages, normalize_lang, user_prompt_for  # noqa: E402
from app.rag.index import ProjectIndex  # noqa: E402
from app.sandbox.runner import run_code, toolchain_status  # noqa: E402

STRATEGIES = ["zero", "few", "few_rag"]


def load_bench(path: Path) -> list[dict]:
    tasks = json.loads(path.read_text(encoding="utf-8"))
    for t in tasks:
        t["language"] = normalize_lang(t["language"])
    return tasks


def solve_once(provider, task: dict, strategy: str, rag_index) -> tuple[str, float]:
    kwargs = {"fewshots": strategy in ("few", "few_rag")}
    if strategy == "few_rag" and rag_index is not None:
        hits = rag_index.search(task["prompt"], top_k=2, language=task["language"])
        if hits:
            kwargs["context"] = "\n\n".join(
                f"# {h['path']}::{h['symbol']}\n{h['snippet']}" for h in hits)
    messages = build_messages("generate", task["language"],
                              user_prompt_for("generate", description=task["prompt"]),
                              **kwargs)
    t0 = time.time()
    reply = provider.complete(messages, temperature=0.2, max_tokens=1024)
    return extract_code(reply, task["language"]), time.time() - t0


def main() -> int:
    ap = argparse.ArgumentParser(description="CodeMate 自动评测")
    ap.add_argument("--bench", default=str(ROOT / "eval" / "bench.json"))
    ap.add_argument("--provider", default="live", choices=["live", "mock", "dry"])
    ap.add_argument("--strategies", default=",".join(STRATEGIES))
    ap.add_argument("--language", default="all", help="python/javascript/java/cpp/all")
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--out", default=str(ROOT / "eval" / "results"))
    args = ap.parse_args()

    strategies = [s for s in args.strategies.split(",") if s in STRATEGIES]
    tasks = load_bench(Path(args.bench))[: args.limit]
    if args.language != "all":
        tasks = [t for t in tasks if t["language"] == normalize_lang(args.language)]

    if args.provider == "dry":
        provider = None
    elif args.provider == "mock":
        provider = get_provider(Settings(provider="mock"))
    else:
        provider = get_provider()

    tc = toolchain_status()
    rag_index = ProjectIndex.build(ROOT / "eval" / "fixture_lib")
    rows, latencies = [], []
    for i, task in enumerate(tasks, 1):
        lang = task["language"]
        for stg in strategies:
            if not tc.get(lang, True):
                rows.append({"task": task["id"], "strategy": stg, "passed": None,
                             "skipped": f"无 {lang} 工具链", "detail": ""})
                continue
            if args.provider == "dry":
                code, dt = task["reference"], 0.0
            else:
                code, dt = solve_once(provider, task, stg, rag_index)
                latencies.append(dt)
            combined = (code.rstrip() + "\n\n"
                        + ("globalThis.assert = require('assert');\n" if lang == "javascript" else "")
                        + task["tests"]
                        if lang in ("python", "javascript") else code)
            res = run_code(lang, combined, timeout=30)
            rows.append({"task": task["id"], "strategy": stg, "passed": res.ok,
                         "skipped": "", "latency": round(dt, 2),
                         "detail": "" if res.ok else res.tail(300)})
            mark = "✅" if res.ok else ("⏭" if res.exit_code == -2 else "❌")
            print(f"[{i}/{len(tasks)}] {task['id']} {stg:>8} {mark} {round(dt, 2)}s")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "raw.json").write_text(
        json.dumps({"rows": rows,
                    "meta": {"provider": args.provider, "model": getattr(provider, "model", args.provider),
                             "tasks": len(tasks), "strategies": strategies,
                             "ts": time.strftime("%Y-%m-%d %H:%M:%S")}},
                   ensure_ascii=False, indent=1), encoding="utf-8")

    lines = ["# CodeMate 评测结果", "",
             f"- 时间：{time.strftime('%Y-%m-%d %H:%M:%S')} ｜ provider：{args.provider} ｜ 题目数：{len(tasks)}", ""]
    lines += ["## pass@1（按策略）", "", "| 策略 | 通过 | 有效题数 | pass@1 |", "|---|---|---|---|"]
    for stg in strategies:
        sub = [r for r in rows if r["strategy"] == stg and r["skipped"] == ""]
        ok = sum(1 for r in sub if r["passed"])
        rate = (ok / len(sub) * 100) if sub else 0
        bar = "█" * round(rate / 5)
        lines.append(f"| {stg} | {ok} | {len(sub)} | **{rate:.1f}%** {bar} |")
    if latencies:
        p95 = sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)]
        lines += ["", f"- 平均调用延迟 {statistics.mean(latencies):.2f}s，P95 {p95:.2f}s（mock/dry 模式无参考意义）"]
    lines += ["", "## 未通过明细（节选前 20 条）", ""]
    fails = [r for r in rows if r["skipped"] == "" and not r["passed"]][:20]
    if not fails:
        lines.append("（无）")
    for r in fails:
        lines.append(f"- `{r['task']}` / {r['strategy']}：{r['detail'][:180]}")
    (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    import csv
    with open(out / "summary.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=["task", "strategy", "passed", "skipped",
                                           "latency", "detail"])
        w.writeheader()
        for r in rows:
            r.setdefault("latency", "")
            w.writerow({k: r.get(k, "") for k in w.fieldnames})
    print(f"\n结果已写入 {out / 'summary.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
