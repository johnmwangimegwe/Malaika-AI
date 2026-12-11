"""Official Gemini SDK adapter. Live execution is opt-in and never simulated."""
import json
import os
import time
import random
import numpy as np
from .config import Settings, DIMENSIONS
from .contracts import Intent, Draft
from .prompts import INTENT, DRAFT

class ServiceError(RuntimeError):
    """Sanitised technical error; no key, prompt or provider payload in the UI."""

class GeminiBackend:
    def __init__(self, settings=None, client=None):
        self.settings = settings or Settings.load()
        self._client = client
        self.calls = 0
        self.last_id_present = None

    def client(self):
        if self._client is None:
            if not self.settings.allow_live or not os.getenv('GEMINI_API_KEY'):
                raise ServiceError('Live mode requires explicit opt-in and GEMINI_API_KEY')
            try:
                from google import genai
                from google.genai import types
                self._client = genai.Client(api_key=os.environ['GEMINI_API_KEY'],
                                            http_options=types.HttpOptions(timeout=20000))
            except Exception as exc:
                raise ServiceError('Gemini SDK initialisation failed') from None
        return self._client

    def _request(self, operation, stage="request"):
        """One bounded retry for transient provider failures, not bad credentials."""
        for attempt in range(2):
            try:
                self.calls += 1
                return operation()
            except ServiceError:
                raise
            except Exception as exc:
                code = getattr(exc, 'code', getattr(exc, 'status_code', None))
                try:
                    code = int(code)
                except (ValueError, TypeError):
                    code = None
                transient = (code in (408, 500, 502, 503, 504)
                             or isinstance(exc, TimeoutError)
                             or type(exc).__name__ in {'ReadTimeout','ConnectTimeout','WriteTimeout',
                                                      'PoolTimeout','ConnectError','ReadError','RemoteProtocolError'})
                if attempt == 0 and transient:
                    time.sleep(1.0 + random.uniform(0, 0.5))
                    continue
                raise ServiceError(f'Gemini {stage} failed ({type(exc).__name__}; HTTP {code if code is not None else "unknown"})') from None

    def _structured(self, model, instruction, payload, schema):
        request = instruction + '\nDATA JSON:\n' + json.dumps(payload, ensure_ascii=False)
        result = self._request(lambda: self.client().interactions.create(
            model=model, input=request, store=False,
            response_format={'type':'text','mime_type':'application/json','schema':schema.model_json_schema()}), stage=schema.__name__)
        self.last_id_present = bool(getattr(result, 'id', None))
        try:
            return schema.model_validate_json(result.output_text)
        except Exception:
            raise ServiceError(f'Gemini {schema.__name__} returned invalid structured output') from None

    def assess(self, question, context):
        return self._structured(self.settings.intent_model, INTENT,
            {'question':question, 'previous_topic':context.topic}, Intent)

    def select(self, question, passages, language):
        return self._structured(self.settings.generation_model, DRAFT,
            {'question':question,'language':language,'evidence':[{k:p[k] for k in ('chunk_id','title','en','sw')} for p in passages]}, Draft)

    def embed(self, formatted_text):
        if self.settings.embedding_model != 'gemini-embedding-2':
            raise ServiceError('This prototype supports gemini-embedding-2 only')
        if not formatted_text.startswith(('title: ', 'task: question answering | query: ')):
            raise ValueError('Invalid embedding input format')
        result = self._request(lambda: self.client().models.embed_content(
            model=self.settings.embedding_model, contents=formatted_text,
            config={'output_dimensionality':DIMENSIONS}), stage='embedding')
        try:
            v = np.asarray(result.embeddings[0].values, dtype=np.float32)
            if v.shape != (DIMENSIONS,) or not np.isfinite(v).all() or np.linalg.norm(v) == 0:
                raise ValueError('Invalid vector')
            return v
        except Exception:
            raise ServiceError('Invalid embedding response') from None

    def embed_documents(self, texts):
        """One request for distinct public passages; check the returned count."""
        if self.settings.embedding_model != 'gemini-embedding-2':
            raise ServiceError('This prototype supports gemini-embedding-2 only')
        if not texts or any(not t.startswith('title: ') for t in texts):
            raise ValueError('Invalid document format')
        try:
            from google.genai import types
        except ImportError:
            raise ServiceError('Gemini SDK unavailable') from None
        contents = [types.Content(parts=[types.Part.from_text(text=t)]) for t in texts]
        result = self._request(lambda: self.client().models.embed_content(
            model=self.settings.embedding_model, contents=contents,
            config={'output_dimensionality': DIMENSIONS}), stage='document embeddings')
        try:
            vectors = np.asarray([v.values for v in result.embeddings], dtype=np.float32)
            if vectors.shape != (len(texts), DIMENSIONS) or not np.isfinite(vectors).all():
                raise ValueError('Invalid document embeddings')
            return vectors
        except (ValueError, TypeError, AttributeError):
            raise ServiceError('Invalid document embedding response') from None
