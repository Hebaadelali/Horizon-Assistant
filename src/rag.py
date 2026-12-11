"""Semantic search (RAG) over the knowledge-base PDF."""
import hashlib, json, os, re, threading
from pathlib import Path
import numpy as np
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "data" / "Horizon_Company_Knowledge_Base.pdf"
CACHE = ROOT / ".cache"
# The document is English and the agent sends English queries, so the default is an English model (~70 MB).
# EMBED_MODEL / RERANK_MODEL in .env switch models; tests/eval_retrieval.py measures the difference first.
MODEL = os.getenv("EMBED_MODEL") or "BAAI/bge-small-en-v1.5"
RERANK_MODEL = os.getenv("RERANK_MODEL", "")  # empty = no reranking (default)
PASSAGE_SIZE = 600
FORMAT = 2  # bump when the text that gets embedded changes, so an old cache is not reused
RERANK_POOL, RERANK_CHARS = 10, 1500
FOLDER = str(ROOT / ".models")


def load_document(path=PDF):
    """Returns (sections, chapters): sections are (title, body) per numbered section ('3.2 Annual Leave');
    chapters maps a chapter number to its name ({'3': 'Leave Policy'})."""
    lines = []
    for page in PdfReader(path).pages:
        # layout mode keeps tables under their own heading
        for line in page.extract_text(extraction_mode="layout").splitlines():
            line = re.sub(r"\s+", " ", line).strip()
            if line and not re.fullmatch(r"Page \d+ of \d+", line):
                lines.append(line)
    # The table of contents lists the chapter titles; the body starts where the first one repeats.
    first = lines.index("1. Company Overview")
    second = lines.index("1. Company Overview", first + 1)
    contents = [l for l in lines[first:second] if re.match(r"\d{1,2}\. ", l)]
    chapters = {l.split(".")[0]: l.split(" ", 1)[1] for l in contents}
    sections, title, body = [], None, []
    for line in lines[second:] + ["99.9 END"]:
        if line in contents or re.match(r"\d{1,2}\.\d{1,2} \S", line):
            if title and body:
                sections.append((title, "\n".join(body)))
            title, body = line, []
        else:
            body.append(line)
    return sections, chapters


def load_sections(path=PDF):
    return load_document(path)[0]


def _header(title, chapters):
    """'3.2 Annual Leave | Leave Policy': the chapter name helps both the embedding and the keyword match."""
    name = chapters.get(title.split(".")[0])
    return f"{title} | {name}" if name and name not in title else title


def _passages(title, body, size=PASSAGE_SIZE):
    """Small overlapping pieces, so long sections are not cut off by the embedding model."""
    chunk = []
    for line in body.splitlines():
        chunk.append(line)
        if sum(map(len, chunk)) >= size:
            yield f"{title}\n" + "\n".join(chunk)
            chunk = chunk[-1:]
    if chunk:
        yield f"{title}\n" + "\n".join(chunk)


def _fastembed(model=None):
    from fastembed import TextEmbedding
    name = model or MODEL
    try:  # already downloaded: do not contact the network at all
        engine = TextEmbedding(name, cache_dir=FOLDER, local_files_only=True)
    except Exception:  # first run: download once
        engine = TextEmbedding(name, cache_dir=FOLDER)
    return lambda texts, query=False: np.array(list(engine.query_embed(texts) if query else engine.embed(texts)))


def _fastembed_reranker(name):
    from fastembed.rerank.cross_encoder import TextCrossEncoder
    try:
        engine = TextCrossEncoder(name, cache_dir=FOLDER, local_files_only=True)
    except Exception:
        engine = TextCrossEncoder(name, cache_dir=FOLDER)
    return lambda query, texts: list(engine.rerank(query, texts))


class KnowledgeBase:
    def __init__(self, embed=None, path=PDF, cache=CACHE, model=None, rerank=None):
        """embed: custom embedding function (tests). rerank: a model name, "" for none,
        a function (query, texts) -> scores, or None to follow RERANK_MODEL."""
        self.model = model or MODEL
        self._embed, self._lock = embed, threading.Lock()
        self._reranker = rerank if callable(rerank) else None
        self._rerank_name = "" if callable(rerank) else (RERANK_MODEL if rerank is None else rerank)
        # The disk cache is only for the real model: a custom embed function (tests) never touches it.
        cache_file = Path(cache) / f"kb-{self._key(path, self.model)}.npz" if embed is None else None
        loaded = self._load(cache_file)
        if loaded:
            self.sections, self.owner, self.vectors, self.chapters = loaded
        else:
            self.sections, self.chapters = load_document(path)
            pairs = [(i, p) for i, (t, b) in enumerate(self.sections)
                     for p in _passages(_header(t, self.chapters), b)]
            self.owner = [i for i, _ in pairs]
            self.vectors = self._unit(self.embed([p for _, p in pairs]))
            self._save(cache_file)
        self.words = [self._words(f"{_header(t, self.chapters)} {b}") for t, b in self.sections]
        total = len(self.words)
        self.idf = {w: np.log(1 + total / sum(w in s for s in self.words)) for w in set().union(*self.words)}

    @staticmethod
    def _key(path, model):
        """Changes when the PDF, the model, the chunk size or the embedded text changes,
        so a stale cache is never used."""
        digest = hashlib.sha256(Path(path).read_bytes())
        digest.update(f"{model}|{PASSAGE_SIZE}|{FORMAT}".encode())
        return digest.hexdigest()[:16]

    def _load(self, file):
        try:
            with np.load(file, allow_pickle=False) as z:
                sections = [tuple(s) for s in json.loads(str(z["sections"]))]
                return sections, z["owner"].tolist(), z["vectors"], json.loads(str(z["chapters"]))
        except Exception:  # missing, unreadable or half-written: rebuild
            return None

    def _save(self, file):
        if file is None:
            return
        try:
            file.parent.mkdir(exist_ok=True)
            temp = file.with_name(file.name + f".{os.getpid()}.tmp")
            with open(temp, "wb") as f:
                np.savez(f, vectors=self.vectors, owner=np.array(self.owner),
                         sections=np.array(json.dumps(self.sections)),
                         chapters=np.array(json.dumps(self.chapters)))
            os.replace(temp, file)  # atomic: a crash never leaves a broken cache
        except OSError:
            pass  # the cache is an optimization only

    def embed(self, texts, query=False):
        with self._lock:  # load the model on first use, once
            if self._embed is None:
                self._embed = _fastembed(self.model)
        return self._embed(texts, query=query)

    def _load_reranker(self):
        with self._lock:
            if self._reranker is None and self._rerank_name:
                self._reranker = _fastembed_reranker(self._rerank_name)
        return self._reranker

    def warm_up(self):
        """Load the models in the background so the page opens at once and the first question is fast."""
        def load():
            self.embed(["warm up"])
            self._load_reranker()
        if self._embed is None or self._rerank_name:
            threading.Thread(target=load, daemon=True).start()

    @staticmethod
    def _words(text):
        return {w.rstrip("s") for w in re.findall(r"[a-z0-9]{3,}", text.lower())}

    @staticmethod
    def _unit(v):
        return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)

    def _fused(self, query):
        """Hybrid retrieval: semantic + keyword rankings merged by reciprocal rank fusion."""
        scores = self.vectors @ self._unit(self.embed([query], query=True))[0]
        semantic = list(dict.fromkeys(self.owner[j] for j in np.argsort(-scores)))
        terms = self._words(query)
        overlap = [sum(self.idf.get(w, 0) for w in terms & s) for s in self.words]
        keyword = [i for i in sorted(range(len(overlap)), key=lambda i: -overlap[i]) if overlap[i] > 0]
        fused = {}
        for ranking in (semantic, keyword):
            for rank, i in enumerate(ranking):
                fused[i] = fused.get(i, 0) + 1 / (60 + rank)
        return sorted(fused, key=fused.get, reverse=True)

    def search(self, query, k=3):
        ranked = self._fused(query)
        if self._reranker or self._rerank_name:
            # a cross-encoder reads the question and each candidate together: slower but more precise
            pool = ranked[:max(RERANK_POOL, k)]
            texts = [f"{t}\n{b[:RERANK_CHARS]}" for t, b in (self.sections[i] for i in pool)]
            scores = self._load_reranker()(query, texts)
            ranked = [i for _, i in sorted(zip(scores, pool), key=lambda x: -x[0])]
        return [self.sections[i] for i in ranked[:k]]