"""Filesystem roots for the API bundle and repository tooling."""

from pathlib import Path


API_ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE_DIR = API_ROOT / "knowledge"
VECTOR_STORE_DIR = API_ROOT / "vector_store"

REPOSITORY_ROOT = API_ROOT.parents[1]
RAG_EVALUATION_DIR = REPOSITORY_ROOT / "evaluation" / "rag"
