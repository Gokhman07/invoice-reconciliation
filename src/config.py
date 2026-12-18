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

    def __post_init__(self):
        if self.mode not in MODES or not self.model.strip():
            raise ValueError("Check PROCESSING_MODE and OPENAI_MODEL")

    @property
    def db(self):
        if self.mode == "simulation":
            return DATA / "simulation.sqlite3"
        # A different model or prompt must never open another configuration's review state.
        identity = hashlib.sha256(self.model.encode())
        for name in ("extraction", "discrepancy"):
            identity.update((ROOT / f"prompts/{name}.txt").read_bytes())
        return DATA / f"{self.mode}-{identity.hexdigest()[:16]}.sqlite3"

    @classmethod
    def load(cls, mode=None):
        return cls(
            mode or os.getenv("PROCESSING_MODE", "simulation"),
            os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        )
