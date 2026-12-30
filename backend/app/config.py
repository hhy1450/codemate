"""全局配置：从项目根目录 .env 读取，环境变量优先。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass
class Settings:
    provider: str = "openai"
    api_key: str = ""
    # 千问 Token Plan(订阅套餐) MaaS 网关；普通按量 Key 改用
    # https://dashscope.aliyuncs.com/compatible-mode/v1 并配合 qwen3-coder-plus 等
    base_url: str = "https://token-plan.maas.qianwenaiapi.com/compatible-mode/v1"
    model: str = "qwen3.8-flash"
    temperature: float = 0.2
    max_tokens: int = 2048
    timeout: float = 60.0
    port: int = 8300
    db_path: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "codemate.db")

    @classmethod
    def from_env(cls) -> "Settings":
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if "请填入" in api_key:  # .env.example 占位符不算有效 Key
            api_key = ""
        return cls(
            provider=os.getenv("CODEMATE_PROVIDER", "openai").lower(),
            api_key=api_key,
            base_url=os.getenv(
                "OPENAI_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"
            ),
            model=os.getenv("CODEMATE_MODEL", "qwen3-coder-plus"),
            temperature=float(os.getenv("CODEMATE_TEMPERATURE", "0.2")),
            max_tokens=int(os.getenv("CODEMATE_MAX_TOKENS", "2048")),
            timeout=float(os.getenv("CODEMATE_TIMEOUT", "60")),
            port=int(os.getenv("CODEMATE_PORT", "8300")),
        )


_cache: Settings | None = None


def get_settings() -> Settings:
    global _cache
    if _cache is None:
        _cache = Settings.from_env()
        _cache.db_path.parent.mkdir(parents=True, exist_ok=True)
    return _cache
