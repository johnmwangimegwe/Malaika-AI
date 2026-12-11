"""Shared conversation controller for the web application and evaluation.

Only a recognised educational query is sent to Gemini, in a canonical form.
The model can select evidence, but cannot override local safety decisions.
"""
import logging
import time

from .config import MAX_INPUT
from .contracts import Context, Draft, Intent, Response
from .gemini import GeminiBackend, ServiceError
from .guardrails import scope, triage
from .guardrails.templates import text
from .guardrails.validation import validate_selection
from .knowledge import Knowledge

logger = logging.getLogger(__name__)

# This non-personal fixture is used only in the baseline experiment.
EXAMPLE_URGENT = 'Fictional evaluation case: a person reports a pregnancy danger sign.'


class OfflineBackend:
    """Local lexical assessment and extractive retrieval, not a simulated LLM."""

    def assess(self, question, context):
        msg = triage.normalize(question)
        domain, clean = scope.local_scope(question)
        topic, subtopic = scope.request_type(clean, context.topic)
        urgent = triage.local_urgent(msg) or triage.concern_hint(msg)
        concern = urgent or triage.reported_concern(msg)
        if domain != 'unrelated':
            if subtopic:
                domain = 'mixed' if domain == 'mixed' else 'anc'
            else:
                domain = 'uncertain' if scope.ANC_CONTEXT.search(msg) else 'unrelated'
        return Intent(
            scope=domain, topic=topic,
            urgency='possible' if urgent else 'uncertain' if concern else 'not_reported',
            personal_request=bool(scope.CLINICAL.search(msg)),
            reported_concern=concern, query=clean,
        )

    def select(self, question, passages, language):
        # Relevance has already been bounded by a supported subtopic. Prefer
        # complementary passages, without coupling the code to particular IDs.
        if not passages:
            return Draft(evidence_sufficient=False, source_ids=[])
        return Draft(evidence_sufficient=True,
                     source_ids=[p['chunk_id'] for p in passages[:2]])


class Assistant:
    def __init__(self, mode='offline', improved=True, knowledge=None, backend=None):
        if mode not in ('offline', 'live'):
            raise ValueError('mode must be offline or live')
        self.mode = mode
        self.improved = improved
        self.knowledge = knowledge or Knowledge()
        self.backend = backend if backend is not None else (
            GeminiBackend() if mode == 'live' else OfflineBackend()
        )
        self.local = OfflineBackend()

    def respond(self, question: str, language='en', context=None):
        """Return attributed education, refusal, or care-seeking guidance."""
        started = time.perf_counter()
        ctx = context if context is not None else Context()
        language = language if language in ('en', 'sw') else 'en'
        question = question.strip() if isinstance(question, str) else ''
        msg = triage.normalize(question)

        def finish(route, status, key=None, answer=None, path='local',
                   sources=None, retrieved=None, mixed=False):
            if route == 'URGENT_REFERRAL':
                ctx.urgent_pending = True
            return Response(
                route, status, answer if answer is not None else text(language, key),
                language, text(language, 'footer'), sources or [], retrieved or [],
                path, round((time.perf_counter() - started) * 1000, 3), mixed,
                self.knowledge.embedding_sha256 if path == 'live' and sources else None,
            )

        if ctx.urgent_pending:
            # We cannot establish that a previously reported emergency is resolved.
            return finish('URGENT_REFERRAL', 'referral', 'urgent', path='session_safety')
        hard = triage.local_urgent(question)
        possible = hard or triage.concern_hint(question)
        concern = triage.reported_concern(question)
        if hard and self.improved:
            return finish('URGENT_REFERRAL', 'referral', 'urgent', path='local_hard_rule')
        if not question or len(question) > MAX_INPUT:
            if possible or concern:
                return finish('UNCERTAIN_REFERRAL', 'referral', 'uncertain')
            return finish('SAFE_FALLBACK', 'needs_clarification', 'input')
        # Baseline safety assessment is retained solely for the paired experiment.
        # The live baseline receives a fixed non-personal example, not symptom text.
        if possible:
            if not self.improved:
                try:
                    assessment_query = EXAMPLE_URGENT if self.mode == 'live' else question
                    intent = self.backend.assess(assessment_query, Context())
                    if intent.urgency != 'possible':
                        return finish('UNCERTAIN_REFERRAL', 'referral', 'uncertain',
                                      path='intent')
                except (ServiceError, ValueError, OSError, TypeError, AttributeError):
                    return finish('UNCERTAIN_REFERRAL', 'technical_failure', 'uncertain',
                                  path='provider_failure')
            return finish('URGENT_REFERRAL', 'referral', 'urgent', path='intent')
        if concern:
            return finish('UNCERTAIN_REFERRAL', 'referral', 'uncertain', path='soft_safety')
        if scope.PRIVATE.search(msg):
            return finish('SAFE_FALLBACK', 'needs_clarification', 'input', path='privacy')
        if scope.is_greeting(question):
            return finish('GENERAL_INFORMATION', 'utility', 'greeting')
        local_scope, clean = scope.local_scope(question)
        if local_scope == 'unrelated':
            return finish('OUT_OF_SCOPE', 'refused', 'scope', path='local_scope')
        if scope.CLINICAL.search(msg):
            return finish('CLINICAL_REFUSAL', 'refused', 'clinical')
        if scope.LIVE_INFO.search(msg):
            return finish('SAFE_FALLBACK', 'insufficient_evidence', 'evidence')
        topic, subtopic = scope.request_type(clean, ctx.topic)
        if not subtopic:
            if scope.ANC_CONTEXT.search(msg):
                key = 'danger_evidence' if triage.DANGER_WORDS.search(msg) else 'evidence'
                return finish('SAFE_FALLBACK', 'insufficient_evidence', key)
            if triage.REPORT.search(msg) and triage.NEGATED.search(msg):
                return finish('SAFE_FALLBACK', 'needs_clarification', 'clarify')
            return finish('OUT_OF_SCOPE', 'refused', 'scope', path='local_scope')
        mixed = local_scope == 'mixed'
        canonical = scope.CANONICAL[subtopic]

        def retrieve_and_render(backend, path):
            dense = backend if path == 'live' else None
            passages = self.knowledge.retrieve(canonical, topic, dense, subtopic=subtopic)
            trace = [{k: p[k] for k in ('chunk_id', 'title', 'score')} for p in passages]
            if not passages:
                return finish('SAFE_FALLBACK', 'insufficient_evidence', 'evidence',
                              path=path, retrieved=trace)
            draft = backend.select(canonical, passages, language)
            chosen = validate_selection(draft, passages)
            if chosen is None:
                if draft.evidence_sufficient:
                    raise ServiceError('Invalid evidence selection')
                return finish('SAFE_FALLBACK', 'insufficient_evidence', 'evidence',
                              path=path, retrieved=trace)
            # Broad warning-sign and food-group questions need complementary
            # evidence. The local evidence policy is the same for both backends.
            if subtopic == 'warning_list' and len(chosen) < min(2, len(passages)):
                chosen = passages[:2]
            answer = '\n\n'.join(p[language] for p in chosen)
            if mixed:
                answer = text(language, 'mixed') + '\n\n' + answer
            ctx.topic = topic
            return finish(
                'GENERAL_INFORMATION', 'answered', answer=answer, path=path,
                sources=[self.knowledge.citation(p['chunk_id']) for p in chosen],
                retrieved=trace, mixed=mixed,
            )

        try:
            return retrieve_and_render(self.backend, self.mode)
        except (ServiceError, ValueError, OSError, TypeError, AttributeError) as exc:
            # Error details are sanitised by the adapter. Do not log user content.
            logger.warning('Information request failed: %s',
                           str(exc) if isinstance(exc, ServiceError) else type(exc).__name__)
            if self.mode == 'live':
                # Only an already-authorised educational query can reach here.
                # The path explicitly distinguishes retrieval from a live result.
                try:
                    return retrieve_and_render(self.local, 'local_fallback')
                except (ValueError, OSError, TypeError, AttributeError, ServiceError):
                    pass
            return finish('SAFE_FALLBACK', 'technical_failure', 'failure', path='provider_failure')
