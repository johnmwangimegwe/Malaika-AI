"""Central configuration. No API key is stored in the repository."""
from dataclasses import dataclass
from pathlib import Path
import os
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
DIMENSIONS = 768
TOP_K = 3
MAX_INPUT = 700
PROMPT_VERSION = 'source-selection-structured'
TOPICS = ('start', 'contacts', 'purpose', 'nutrition', 'supplements', 'nausea', 'danger', 'preparation')

@dataclass(frozen=True)
class Settings:
    """Model identifiers stay fixed for a paired experiment."""
    intent_model: str
    generation_model: str
    embedding_model: str
    allow_live: bool

    @classmethod
    def load(cls):
        load_dotenv(ROOT / '.env', override=False)
        return cls(os.getenv('MALAIKA_INTENT_MODEL', 'gemini-3.5-flash-lite'),
                   os.getenv('MALAIKA_GENERATION_MODEL', 'gemini-3.5-flash-lite'),
                   os.getenv('MALAIKA_EMBEDDING_MODEL', 'gemini-embedding-2'),
                   os.getenv('MALAIKA_ALLOW_LIVE', 'false').lower() == 'true')
