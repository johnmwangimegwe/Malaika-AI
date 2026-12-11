"""Small curated corpus and two explicitly distinct retrieval backends.

Local TF-IDF is an actual lexical retrieval baseline. Gemini mode uses
multilingual dense embeddings. Both search the same reviewed information
units, use exact cosine similarity, and expose the retrieved evidence.
"""
from collections import Counter
import hashlib
import json
import re
from datetime import datetime, timezone
from importlib.metadata import version, PackageNotFoundError
import numpy as np
from .config import DATA, DIMENSIONS, TOPICS, TOP_K
from .guardrails.triage import normalize

STOP = set('a an the is are am i my you your it of in to on for and or during at what can should do does be me about ya wa za la na kwa katika ni je'.split())

def tokens(text):
    return [x for x in re.findall(r'\b\w+\b', normalize(text)) if x not in STOP]

def document_text(chunk):
    return f"title: {chunk['title']} | text: {chunk['en']} {chunk['sw']} {chunk['keywords']}"

def query_text(question):
    return f'task: question answering | query: {question}'

def normalise_vectors(matrix):
    matrix = np.asarray(matrix, dtype=np.float32)
    if not np.isfinite(matrix).all():
        raise ValueError('Non-finite embedding')
    norms = np.linalg.norm(matrix, axis=-1, keepdims=True)
    if np.any(norms == 0):
        raise ValueError('Zero embedding')
    return matrix / norms

class Knowledge:
    """Load attributed, bilingual information units and search their content."""
    def __init__(self, data_dir=DATA):
        self.data_dir = data_dir
        raw = (data_dir / 'chunks.json').read_bytes()
        self.version = hashlib.sha256(raw).hexdigest()
        self.chunks = json.loads(raw)
        source_list = json.loads((data_dir / 'sources.json').read_text(encoding='utf-8'))
        self.sources = {s['source_id']: s for s in source_list}
        self.by_id = {c['chunk_id']: c for c in self.chunks}
        if len(self.by_id) != len(self.chunks) or len(self.sources) != len(source_list):
            raise ValueError('Duplicate corpus identifiers')
        for c in self.chunks:
            if c['source_id'] not in self.sources or c['care_period'] != 'antenatal' or c['topic'] not in TOPICS:
                raise ValueError('Invalid corpus metadata')
            if not all(c[k].strip() for k in ('en','sw','keywords','title')):
                raise ValueError('Empty evidence unit')
            if not c.get('subtopics') or not c.get('review_status'):
                raise ValueError('Missing evidence metadata')
        if set(self.sources) != {c['source_id'] for c in self.chunks}:
            raise ValueError('Unused source registry entry')
        if any(not s['url'].startswith('https://') for s in self.sources.values()):
            raise ValueError('Invalid source URL')
        # Tags improve local search across the two languages, without question-specific answers.
        counts = [Counter(tokens(c['title']+' '+c['en']+' '+c['sw']+' '+(c['keywords']+' ')*3)) for c in self.chunks]
        self.vocab = {t:i for i,t in enumerate(sorted(set().union(*(set(d) for d in counts))))}
        self.idf = np.array([np.log((1+len(counts))/(1+sum(t in d for d in counts)))+1 for t in self.vocab])
        self.lexical = normalise_vectors(np.array([self._vector(c) for c in counts]))
        self._dense = {}
        self.embedding_sha256 = None

    def _vector(self, counts):
        vector = np.zeros(len(self.vocab))
        for t,n in counts.items():
            if t in self.vocab:
                vector[self.vocab[t]] = 1 + np.log(n)
        return vector * self.idf

    def dense_index(self, backend):
        """Cache only public corpus vectors, keyed by model and corpus hash."""
        model = backend.settings.embedding_model
        if model != 'gemini-embedding-2':
            raise ValueError('Unsupported embedding configuration')
        key = hashlib.sha256(
            f'{model}|{self.version}|{DIMENSIONS}|qa-v1'.encode()
        ).hexdigest()[:24]
        if key in self._dense:
            return self._dense[key]
        path = self.data_dir / f'embeddings-{key}.npy'
        manifest = path.with_suffix('.json')
        identity = {'model': model, 'corpus_sha256': self.version,
                    'dimensions': DIMENSIONS, 'format': 'qa-v1'}
        matrix = None
        if path.exists() and manifest.exists():
            try:
                saved = json.loads(manifest.read_text(encoding='utf-8'))
                if (all(saved.get(k) == v for k, v in identity.items())
                        and saved.get('file_sha256') == hashlib.sha256(path.read_bytes()).hexdigest()):
                    candidate = np.load(path, allow_pickle=False)
                    if candidate.shape == (len(self.chunks), DIMENSIONS):
                        matrix = normalise_vectors(candidate)
            except (ValueError, OSError, TypeError):
                pass
        if matrix is None:
            matrix = np.asarray(backend.embed_documents(
                [document_text(c) for c in self.chunks]), dtype=np.float32)
            if matrix.shape != (len(self.chunks), DIMENSIONS):
                raise ValueError('Embedding index shape does not match corpus')
            matrix = normalise_vectors(matrix)
            temp = path.with_suffix('.tmp.npy')
            np.save(temp, matrix, allow_pickle=False)
            temp.replace(path)
            try:
                sdk = version('google-genai')
            except PackageNotFoundError:
                sdk = 'not installed'
            saved = dict(identity, generated_utc=datetime.now(timezone.utc).isoformat(),
                         sdk=sdk, file_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            manifest.write_text(json.dumps(saved, indent=2), encoding='utf-8')
        self.embedding_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
        self._dense[key] = matrix
        return matrix

    def retrieve(self, question, topic=None, backend=None, k=TOP_K, subtopic=None):
        """Return ranked positive-relevance evidence with observable scores.

        Cosine scores are not clinical confidence. A topic restriction is a
        scope constraint, not proof that a selected passage answers a question.
        """
        if backend is None:
            q = self._vector(Counter(tokens(question)))
            if np.linalg.norm(q) == 0:
                return []
            scores = self.lexical @ normalise_vectors(q)
            minimum = 0.07
        else:
            q = normalise_vectors(backend.embed(query_text(question)))
            scores = self.dense_index(backend) @ q
            # No calibrated clinical threshold is claimed. Generation must abstain if insufficient.
            minimum = 0.0
        ranked = sorted(range(len(self.chunks)), key=lambda i: (-float(scores[i]), self.chunks[i]['chunk_id']))
        return [dict(self.chunks[i], score=round(float(scores[i]),6)) for i in ranked
                if (topic is None or self.chunks[i]['topic'] == topic)
                and (subtopic is None or subtopic in self.chunks[i]['subtopics'])
                and scores[i] > minimum][:k]

    def citation(self, chunk_id):
        c = self.by_id[chunk_id]
        return dict(self.sources[c['source_id']], chunk_id=chunk_id, passage_title=c['title'])
