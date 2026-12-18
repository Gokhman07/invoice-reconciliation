import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
MODES = ("simulation", "replay", "live")
load_dotenv(ROOT / ".env")


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Settings:
    mode: str
    model: str
    cache: Path = DATA / "replay"
    provider: str = "openai"

    @property
    def key_name(self):
        return "GEMINI_API_KEY" if self.provider == "gemini" else "OPENAI_API_KEY"

    def __post_init__(self):
        if self.provider not in ("openai", "gemini"):
            raise ValueError("Choose openai or gemini for AI_PROVIDER")
        if self.mode not in MODES or not self.model.strip():
            raise ValueError("Check PROCESSING_MODE and the selected provider model")

    @property
    def db(self):
        if self.mode == "simulation":
            return DATA / "simulation.sqlite3"
        # A different model or prompt must never open another configuration's review state.
        identity = hashlib.sha256(f"{self.provider}/{self.model}".encode())
        for name in ("extraction", "discrepancy"):
            identity.update((ROOT / f"prompts/{name}.txt").read_bytes())
        return DATA / f"{self.mode}-{identity.hexdigest()[:16]}.sqlite3"

    @classmethod
    def load(cls, mode=None):
        provider = os.getenv("AI_PROVIDER", "gemini").strip().lower()
        model = (
            os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
            if provider == "gemini"
            else os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
        )
        return cls(
            mode or os.getenv("PROCESSING_MODE", "replay"),
            model,
            provider=provider,
        )
