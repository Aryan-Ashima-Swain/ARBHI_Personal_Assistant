"""Long-term vector memory using Ollama embeddings with keyword fallback."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
import numpy as np

logger = logging.getLogger("arbhi.brain.memory")


class VectorMemory:
    """Stores and retrieves long-term user facts with cosine similarity."""

    def __init__(self, memory_file: Path, embed_model: str = "nomic-embed-text"):
        self.memory_file = Path(memory_file)
        self.embed_model = embed_model

    def _embed(self, text: str) -> list[float]:
        try:
            import ollama

            resp = ollama.embeddings(model=self.embed_model, prompt=text)
            return list(resp["embedding"])
        except Exception as exc:
            logger.debug("Embedding via %s unavailable: %s", self.embed_model, exc)
            return []

    def _load(self) -> list[dict]:
        if not self.memory_file.exists():
            return []
        try:
            return json.loads(self.memory_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed to load memory file: %s", exc)
            return []

    def _save(self, memories: list[dict]) -> None:
        self.memory_file.parent.mkdir(parents=True, exist_ok=True)
        self.memory_file.write_text(json.dumps(memories, ensure_ascii=False, indent=2), encoding="utf-8")

    def memorize_fact(self, fact: str) -> str:
        """Persist a fact or preference to long-term memory."""
        clean = fact.strip()
        if not clean:
            return "Nothing to memorize."

        embedding = self._embed(clean)
        memories = self._load()
        memories.append(
            {
                "fact": clean,
                "embedding": embedding,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        self._save(memories)
        return f"Memorized: '{clean}'."

    def search_memory(self, query: str, limit: int = 3) -> str:
        """Search stored facts semantically (or by word overlap if embeddings are offline)."""
        memories = self._load()
        if not memories:
            return "No long-term memories stored yet."

        limit = max(1, min(int(limit), 10))
        query_vec = self._embed(query)

        scored: list[tuple[float, str]] = []
        if query_vec:
            v1 = np.array(query_vec, dtype=float)
            n1 = np.linalg.norm(v1)
            for item in memories:
                emb = item.get("embedding") or []
                if emb and len(emb) == len(query_vec):
                    v2 = np.array(emb, dtype=float)
                    denom = n1 * np.linalg.norm(v2)
                    sim = float(np.dot(v1, v2) / denom) if denom > 0 else 0.0
                    if sim > 0.55:
                        scored.append((sim, item["fact"]))

        if not scored:
            q_words = set(query.lower().split())
            for item in memories:
                f_words = set(item["fact"].lower().split())
                overlap = len(q_words & f_words)
                if overlap > 0:
                    scored.append((overlap / max(len(q_words), 1), item["fact"]))

        scored.sort(key=lambda x: x[0], reverse=True)
        top = [fact for _, fact in scored[:limit]]
        if not top:
            return "No matching long-term memories found."
        return "Relevant memories:\n" + "\n".join(f"- {f}" for f in top)
