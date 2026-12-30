"""项目级索引：walk 目录 → 按语言分块 → BM25。用于补全/生成的上下文增强。"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..codeanalysis.parse import chunk_file
from .bm25 import BM25, tokenize

LANG_BY_EXT = {".py": "python", ".java": "java", ".js": "javascript",
               ".jsx": "javascript", ".ts": "javascript", ".mjs": "javascript",
               ".cjs": "javascript", ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp",
               ".h": "cpp", ".hpp": "cpp"}

IGNORE_DIRS = {".git", ".idea", ".vscode", "node_modules", "__pycache__", ".venv",
               "venv", "dist", "build", "target", "out", ".pytest_cache", "data"}

MAX_FILES = 1500
MAX_FILE_BYTES = 300_000


@dataclass
class Chunk:
    path: str
    symbol: str
    start_line: int
    language: str
    text: str


@dataclass
class ProjectIndex:
    root: str
    chunks: list[Chunk] = field(default_factory=list)
    _bm25: BM25 | None = None

    @property
    def bm25(self) -> BM25:
        if self._bm25 is None:
            self._bm25 = BM25([tokenize(c.symbol + "\n" + c.text) for c in self.chunks])
        return self._bm25

    @classmethod
    def build(cls, root: str | Path) -> "ProjectIndex":
        root = Path(root)
        idx = cls(str(root))
        files = 0
        for path in sorted(root.rglob("*")):
            if files >= MAX_FILES:
                break
            if any(part in IGNORE_DIRS for part in path.parts) or path.is_dir():
                continue
            lang = LANG_BY_EXT.get(path.suffix.lower())
            if not lang:
                continue
            try:
                if path.stat().st_size > MAX_FILE_BYTES:
                    continue
                src = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            files += 1
            rel = str(path.relative_to(root))
            for symbol, line, text in chunk_file(src, lang):
                idx.chunks.append(Chunk(rel, symbol, line, lang, text))
        idx._bm25 = None
        return idx

    def search(self, query: str, top_k: int = 3,
               language: str | None = None) -> list[dict]:
        pool = [(i, c) for i, c in enumerate(self.chunks)
                if language is None or c.language == language]
        if not pool:
            return []
        sub = BM25([tokenize(c.symbol + "\n" + c.text) for _, c in pool])
        results = []
        for pos, score in sub.search(query, top_k=top_k * 2):
            c = pool[pos][1]
            snippet = c.text if len(c.text) <= 1500 else c.text[:1500] + "\n..."
            results.append({"path": c.path, "symbol": c.symbol, "line": c.start_line,
                            "score": round(score, 2), "snippet": snippet})
            if len(results) >= top_k:
                break
        return results


PROJECTS: dict[str, ProjectIndex] = {}


def get_or_build(root: str) -> ProjectIndex | None:
    p = Path(root)
    if not p.is_dir():
        return None
    key = str(p.resolve())
    if key not in PROJECTS:
        PROJECTS[key] = ProjectIndex.build(key)
    return PROJECTS[key]
