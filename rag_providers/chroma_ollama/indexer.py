from pathlib import Path
from typing import Iterable, Dict, List
import os, hashlib
from sentence_transformers import SentenceTransformer
import chromadb
from chromadb.utils import embedding_functions

def iter_text_files(root: Path) -> Iterable[Path]:
    TEXT_EXTS = {".txt",".md",".csv",".json",".py",".js",".ts",".log",".ini",".yaml",".yml",".html",".css"}
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in TEXT_EXTS and not p.name.startswith("."):
            yield p

def chunk_text(text: str, max_tokens: int = 512) -> List[str]:
    # naive: spezza a ~512 parole
    words = text.split()
    out = []
    step = max_tokens
    for i in range(0, len(words), step):
        out.append(" ".join(words[i:i+step]))
    return out

class ChromaIndexer:
    def __init__(self, chroma_dir: str, embed_model: str):
        self.client = chromadb.PersistentClient(path=chroma_dir)
        self.embedder = SentenceTransformer(embed_model)

    def _collection_name(self, project_id: int) -> str:
        return f"project_{project_id}"

    def index_folder(self, project_id: int, folder_path: str):
        root = Path(folder_path).expanduser().resolve()
        col = self.client.get_or_create_collection(self._collection_name(project_id))
        docs, ids, metas = [], [], []
        for f in iter_text_files(root):
            text = f.read_text(encoding="utf-8", errors="ignore")
            chunks = chunk_text(text)
            for j, ch in enumerate(chunks):
                doc_id = hashlib.md5(f"{f}:{j}".encode()).hexdigest()
                docs.append(ch)
                ids.append(doc_id)
                metas.append({"file": str(f), "chunk": j})
        if not docs:
            return 0
        embs = self.embedder.encode(docs, normalize_embeddings=True).tolist()
        col.upsert(documents=docs, embeddings=embs, ids=ids, metadatas=metas)
        return len(docs)

    def retrieve(self, project_id: int, query: str, top_k: int = 4):
        col = self.client.get_or_create_collection(self._collection_name(project_id))
        q_emb = self.embedder.encode([query], normalize_embeddings=True).tolist()
        res = col.query(query_embeddings=q_emb, n_results=top_k)
        hits = []
        for i in range(len(res["ids"][0])):
            hits.append({
                "id": res["ids"][0][i],
                "text": res["documents"][0][i],
                "meta": res["metadatas"][0][i],
                "distance": res["distances"][0][i] if "distances" in res else None
            })
        return hits
