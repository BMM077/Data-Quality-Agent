"""
ChromaDB Client — Stores rules as embeddings for semantic retrieval.
Falls back to a JSON file store when ChromaDB is unavailable.
"""

from __future__ import annotations
import json
import os
from typing import List, Dict, Any, Optional
from loguru import logger

try:
    import chromadb
    from chromadb.utils import embedding_functions as ef
    _CHROMA_OK = True
except Exception:
    _CHROMA_OK = False


class ChromaClient:
    COLLECTION = "logidq_rules"
    FALLBACK = "./rules_store.json"

    def __init__(self):
        self._col = None
        self._fallback = not _CHROMA_OK

    # ── Init ──────────────────────────────────────────────────────────

    async def initialize(self):
        if self._fallback:
            logger.warning("ChromaDB unavailable — using JSON fallback store")
            return
        persist = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
        os.makedirs(persist, exist_ok=True)
        try:
            client = chromadb.PersistentClient(path=persist)
            emb = ef.SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
            self._col = client.get_or_create_collection(
                name=self.COLLECTION,
                embedding_function=emb,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info(f"ChromaDB ready — {self._col.count()} rules stored")
        except Exception as exc:
            logger.error(f"ChromaDB init error: {exc} — switching to fallback")
            self._fallback = True

    async def _col_lazy(self):
        """Lazy-init collection if needed."""
        if self._col is None and not self._fallback:
            await self.initialize()
        return self._col

    # ── Fallback helpers ──────────────────────────────────────────────

    def _fb_load(self) -> List[Dict]:
        if os.path.exists(self.FALLBACK):
            with open(self.FALLBACK) as f:
                return json.load(f)
        return []

    def _fb_save(self, rules: List[Dict]):
        with open(self.FALLBACK, "w") as f:
            json.dump(rules, f, indent=2, default=str)

    # ── CRUD ──────────────────────────────────────────────────────────

    async def upsert_rule(self, rule: Dict[str, Any]):
        if self._fallback:
            rules = self._fb_load()
            rules = [r for r in rules if r["id"] != rule["id"]]
            rules.append(rule)
            self._fb_save(rules)
            return
        col = await self._col_lazy()
        doc = (
            f"{rule['name']}. {rule['description']}. "
            f"{rule.get('logic_description', '')}. "
            f"Keywords: {', '.join(rule.get('keywords', []))}"
        )
        meta = {k: (json.dumps(v) if isinstance(v, list) else str(v))
                for k, v in rule.items() if k != "id"}
        col.upsert(ids=[rule["id"]], documents=[doc], metadatas=[meta])

    async def get_rule(self, rule_id: str) -> Optional[Dict]:
        if self._fallback:
            for r in self._fb_load():
                if r["id"] == rule_id:
                    return r
            return None
        col = await self._col_lazy()
        res = col.get(ids=[rule_id], include=["metadatas"])
        if res["ids"]:
            m = res["metadatas"][0]
            m["id"] = rule_id
            return self._deserialize(m)
        return None

    async def list_rules(self) -> List[Dict]:
        if self._fallback:
            return self._fb_load()
        col = await self._col_lazy()
        if col.count() == 0:
            return []
        res = col.get(include=["metadatas"])
        rules = []
        for i, rid in enumerate(res["ids"]):
            m = res["metadatas"][i]
            m["id"] = rid
            rules.append(self._deserialize(m))
        return rules

    async def delete_rule(self, rule_id: str):
        if self._fallback:
            self._fb_save([r for r in self._fb_load() if r["id"] != rule_id])
            return
        col = await self._col_lazy()
        col.delete(ids=[rule_id])

    async def semantic_search(self, query: str, n: int = 27) -> List[Dict]:
        """Return active rules ranked by semantic similarity to query."""
        all_rules = await self.list_rules()
        active_ids = {r["id"] for r in all_rules
                      if str(r.get("is_active", "true")).lower() == "true"}

        if self._fallback:
            active = [r for r in all_rules if r["id"] in active_ids]
            ql = query.lower()
            def _score(r):
                return sum(1 for kw in r.get("keywords", []) if kw.lower() in ql)
            return sorted(active, key=_score, reverse=True)

        col = await self._col_lazy()
        if col.count() == 0:
            return [r for r in all_rules if r["id"] in active_ids]

        # Over-fetch to compensate for inactive rules filtered out below.
        total_count = col.count()
        n_fetch = min(total_count, max(n * 2, total_count))
        if n_fetch == 0:
            return []
        res = col.query(
            query_texts=[query],
            n_results=n_fetch,
            include=["metadatas", "distances"],
        )
        out = []
        for i, rid in enumerate(res["ids"][0]):
            if rid not in active_ids:
                continue
            m = res["metadatas"][0][i]
            m["id"] = rid
            m["_score"] = round(1 - res["distances"][0][i], 4)
            out.append(self._deserialize(m))
            if len(out) >= n:
                break
        return out

    # ── Helpers ───────────────────────────────────────────────────────

    def _deserialize(self, m: Dict) -> Dict:
        if "keywords" in m and isinstance(m["keywords"], str):
            try:
                m["keywords"] = json.loads(m["keywords"])
            except Exception:
                m["keywords"] = [k.strip() for k in m["keywords"].split(",")]
        if "is_active" in m:
            m["is_active"] = str(m["is_active"]).lower() not in {"false", "0"}
        return m
