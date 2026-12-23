"""Shared application settings and paths."""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")

POLICY_DIR = Path(os.getenv("POLICY_DIR", "data/policies"))
if not POLICY_DIR.is_absolute():
    POLICY_DIR = PROJECT_ROOT / POLICY_DIR

CHROMA_PATH = Path(os.getenv("CHROMA_PATH", "storage/chroma"))
if not CHROMA_PATH.is_absolute():
    CHROMA_PATH = PROJECT_ROOT / CHROMA_PATH

CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "north_star_policies")
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL", "BAAI/bge-base-en-v1.5")
RERANKER_MODEL_NAME = os.getenv("RERANKER_MODEL", "BAAI/bge-reranker-base")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
TOP_K = int(os.getenv("TOP_K", "5"))
