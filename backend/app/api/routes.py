"""REST + SSE 接口层。Web 平台与 VS Code 插件共用。"""
from __future__ import annotations

import json
import time
import subprocess
import sys
import threading

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .. import store
from ..config import get_settings
from ..llm import LLMError, get_cached_provider
from ..prompts.registry import LANGS, normalize_lang
from ..rag import index as rag_index
from ..sandbox.runner import toolchain_status
from ..services import complete as complete_svc
from ..services import docgen as docgen_svc
from ..services import fix as fix_svc
from ..services import generate as generate_svc
from ..services import review as review_svc
from ..services import testgen as testgen_svc

router = APIRouter(prefix="/api")


class ExplainReq(BaseModel):
    code: str
    language: str = "python"


def _provider():
    try:
        return get_cached_provider()
    except LLMError as e:
        raise HTTPException(400, str(e)) from e


def _project_index(path: str | None):
    if not path:
        return None
    idx = rag_index.get_or_build(path)
    return idx


# ---------- models ----------

class GenerateReq(BaseModel):
    description: str
    language: str = "python"
    strategy: str = Field("few", pattern="^(zero|few)$")
    stream: bool = True
    project_path: str | None = None


class CompleteReq(BaseModel):
    prefix: str
    suffix: str = ""
    language: str = "python"
    path: str | None = None
    project_path: str | None = None


class CodeReq(BaseModel):
    code: str
    language: str = "python"
    project_path: str | None = None


class TestGenReq(CodeReq):
    rounds: int = Field(3, ge=1, le=5)
    run: bool = True


class DocGenReq(CodeReq):
    use_llm: bool = True


class FixReq(CodeReq):
    error: str
    tests: str | None = None


class IndexReq(BaseModel):
    path: str


# ---------- endpoints ----------

@router.get("/health")
def health():
    s = get_settings()
    return {"status": "ok", "provider": s.provider, "model": s.model,
            "has_key": bool(s.api_key), "languages": sorted(LANGS.keys()),
            "toolchain": toolchain_status(),
            "indexed_projects": {k: len(v.chunks) for k, v in rag_index.PROJECTS.items()}}


@router.post("/generate")
def generate(req: GenerateReq):
    provider = _provider()
    s = get_settings()
    lang = normalize_lang(req.language)
    idx = _project_index(req.project_path)
    context = None
    if idx is not None:
        hits = idx.search(req.description, top_k=3, language=lang)
        if hits:
            context = "\n\n".join(f"# {h['path']}::{h['symbol']}\n{h['snippet']}"
                                  for h in hits)
    common = dict(provider=provider, strategy=req.strategy, context=context,
                  temperature=s.temperature, max_tokens=s.max_tokens)

    if not req.stream:
        text = generate_svc.generate_once(req.description, lang, **common)
        hid = store.add_history("generate", lang, req.description, text,
                                {"strategy": req.strategy, "rag": bool(context)})
        return {"code": text, "history_id": hid}

    def event_gen():
        buf = []
        t0 = time.time()
        yield f"data: {json.dumps({'meta': {'language': lang, 'provider': provider.name}}, ensure_ascii=False)}\n\n"
        try:
            for piece in generate_svc.generate_stream(req.description, lang, **common):
                buf.append(piece)
                yield f"data: {json.dumps({'delta': piece}, ensure_ascii=False)}\n\n"
        except LLMError as e:
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
            return
        text = "".join(buf)
        hid = store.add_history("generate", lang, req.description, text,
                                {"strategy": req.strategy, "rag": bool(context),
                                 "latency": round(time.time() - t0, 2)})
        yield f"data: {json.dumps({'done': True, 'history_id': hid}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.post("/complete")
def complete(req: CompleteReq):
    provider = _provider()
    idx = _project_index(req.project_path)
    try:
        out = complete_svc.complete(req.prefix, req.suffix, req.language,
                                    provider=provider, index=idx, path=req.path)
    except LLMError as e:
        raise HTTPException(400, str(e)) from e
    if out["completion"]:
        store.add_history("complete", out["language"] if "language" in out else
                          normalize_lang(req.language),
                          req.prefix[-400:], out["completion"], out["context_used"])
    return out


@router.post("/review")
def review(req: CodeReq):
    try:
        return review_svc.review(req.code, req.language, provider=_provider())
    except LLMError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/testgen")
def testgen(req: TestGenReq):
    try:
        out = testgen_svc.generate_tests(req.code, req.language, provider=_provider(),
                                         rounds=req.rounds, run_tests=req.run)
    except LLMError as e:
        raise HTTPException(400, str(e)) from e
    store.add_history("testgen", out["language"], req.code[:1000], out["test_code"],
                      {"passed": out["passed"], "rounds": len(out["rounds"])})
    return out


@router.post("/docgen")
def docgen(req: DocGenReq):
    try:
        md = docgen_svc.gen_docs(req.code, req.language, provider=_provider(),
                                 use_llm=req.use_llm)
    except LLMError as e:
        raise HTTPException(400, str(e)) from e
    store.add_history("docgen", normalize_lang(req.language), req.code[:1000], md, {})
    return {"markdown": md}


@router.post("/fix")
def fix(req: FixReq):
    try:
        out = fix_svc.fix_code(req.code, req.language, req.error, provider=_provider(),
                               tests=req.tests)
    except LLMError as e:
        raise HTTPException(400, str(e)) from e
    store.add_history("fix", out["language"], req.code[:1000], out["fixed_code"],
                      {"verified": out["verification"]})
    return out


@router.post("/project/index")
def project_index(req: IndexReq):
    idx = rag_index.get_or_build(req.path)
    if idx is None:
        raise HTTPException(404, f"目录不存在或不可读: {req.path}")
    return {"root": idx.root, "chunks": len(idx.chunks)}


# ---------- 自动评测 ----------

class EvalRunReq(BaseModel):
    mode: str = Field("mock", pattern="^(mock|live)$")
    limit: int = Field(18, ge=1, le=100)


_EVAL = {"running": False, "mode": "", "log": ""}


@router.get("/eval/summary")
def eval_summary():
    from ..config import PROJECT_ROOT
    for rel in ("eval/results_live/summary.md", "eval/results/summary.md",
                 "docs/EVAL_RESULTS.md"):
        p = PROJECT_ROOT / rel
        if p.exists():
            return {"source": rel, "markdown": p.read_text(encoding="utf-8")}
    return {"source": None, "markdown": ""}


@router.get("/eval/status")
def eval_status():
    return _EVAL


@router.post("/eval/run")
def eval_run(req: EvalRunReq):
    if _EVAL["running"]:
        return {"started": False, "reason": "评测正在运行中"}
    from ..config import PROJECT_ROOT
    out_dir = "eval/results_live" if req.mode == "live" else "eval/results"

    def worker():
        _EVAL.update(running=True, mode=req.mode, log="")
        args = [sys.executable, "-X", "utf8", "eval/run_eval.py",
                "--provider", req.mode, "--limit", str(req.limit),
                "--out", str(PROJECT_ROOT / out_dir)]
        try:
            p = subprocess.run(args, cwd=str(PROJECT_ROOT), capture_output=True,
                               text=True, encoding="utf-8", errors="replace",
                               timeout=1800)
            log = (p.stdout or "")[-3000:]
            if p.returncode != 0:
                log += "\nSTDERR: " + (p.stderr or "")[-1200:]
            _EVAL["log"] = log
        except Exception as e:  # noqa: BLE001
            _EVAL["log"] = f"评测失败: {e}"
        _EVAL["running"] = False

    threading.Thread(target=worker, daemon=True).start()
    return {"started": True}


@router.get("/history")
def history(limit: int = 50):
    return {"items": store.list_history(limit)}


@router.post("/explain")
def explain(req: ExplainReq):
    from ..prompts.registry import LANGS, build_messages, normalize_lang, user_prompt_for
    from ..config import get_settings as _gs
    lang = normalize_lang(req.language)
    s = _gs()
    try:
        messages = build_messages("explain", lang,
                                  user_prompt_for("explain", code=req.code,
                                                  lang_ext=LANGS[lang].ext))
        answer = _provider().complete(messages, temperature=s.temperature,
                                      max_tokens=s.max_tokens)
    except LLMError as e:
        raise HTTPException(400, str(e)) from e
    store.add_history("explain", lang, req.code[:1000], answer, {})
    return {"answer": answer}
