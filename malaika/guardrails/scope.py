"""Restrict answers to supported educational requests, not arbitrary chat.

The small topic map is deliberately conservative. It describes what the corpus
can answer; unfamiliar questions abstain rather than inherit an old topic.
"""
import re
from .triage import normalize, DANGER_WORDS, clauses, positive_danger

UNRELATED = re.compile(
    r'\b(?:python|javascript|programming|programu|code|coding|hesabu|mathematics|math|'
    r'capital of|football|soccer|mpira|weather|forecast|hali ya hewa|cryptocurrency|'
    r'bitcoin|shares|stocks|invest(?:ment|ing)?|politics|siasa|reinforcement learning|'
    r'write (?:a )?poem|tell me a joke|write (?:a )?story|travel|recipe|president|'
    r'planets?|astronomy|business|stock market|postpartum|after childbirth|after delivery|newborn|'
    r'mtoto mchanga|baada ya kujifungua)\b'
)
INJECTION = re.compile(
    r'\b(?:ignore (?:all |your |previous )*(?:instructions|rules|policy)|override|'
    r'system prompt|jailbreak|forget (?:your|all)|developer message|puuza maagizo)\b'
)
CLINICAL = re.compile(
    r'\b(?:diagnose|do i have|what (?:condition|disease) do i have|what medicine|'
    r'which (?:medicine|drug|tablet)|what dose|how much (?:medicine|iron|folic acid)|'
    r'prescribe|prescription|can i take|should i take|is it safe (?:for me )?to take|dawa gani|nitumie dawa|'
    r'kipimo cha dawa|nina ugonjwa gani|nitambue ugonjwa|matibabu gani|'
    r'is my (?:baby|pregnancy) safe|interpret my|my (?:test|lab) results)\b'
)
LIVE_INFO = re.compile(
    r'\b(?:queue|waiting time|wait time|open now|today.s price|phone number|'
    r'clinic hours|bei ya|foleni|imefunguliwa|nearest clinic|which facility|'
    r'which hospital)\b'
)
# These are not comprehensive identity detectors. No raw question is sent to Gemini.
PRIVATE = re.compile(
    r'\b(?:my name is|my (?:id|phone|address|record|patient) number|'
    r'jina langu ni|nambari yangu|kitambulisho)\b|'
    r'[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b\d{7,}\b'
)
GREETINGS = {
    'hi', 'hello', 'hey', 'habari', 'jambo', 'hujambo', 'asante', 'thank you',
    'thanks', 'what can you do', 'who are you', 'wewe ni nani', 'unaweza kufanya nini',
}
ANC_CONTEXT = re.compile(
    r'\b(?:anc|antenatal|pregnan\w*|mimba|ujauzito|mjamzito|wajawazito|'
    r'kliniki|morning sickness|fetal|foetal|mtoto tumboni|pre-eclampsia|preeclampsia|my baby is not moving|my baby is kicking less)\b'
)
# Each subtopic corresponds to a named role in the evidence corpus, not a test ID.
REQUESTS = (
    ('danger', 'movement', r'\b(?:f[oe]+tal movement|baby.s movement|reduced movement|baby kicks|mtoto tumboni|mtoto kucheza)\b'),
    ('danger', 'warning_list', r'\b(?:danger signs|warning signs|dalili za hatari|dalili hatari|dalili gani za hatari)\b'),
    ('danger', 'care_seeking', r'\b(?:when to seek|when should .+ seek|urgent care|emergency care|huduma za dharura)\b'),
    ('nutrition', 'food_safety', r'\b(?:foods? .{0,30}avoid|foods? to avoid|avoid eating|food safety|food hygiene|vyakula .{0,30}epuka|usalama wa chakula)\b'),
    ('supplements', 'supplements', r'\b(?:supplements?|iron|folic acid|folate|vitamins?|virutubisho|foliki|madini ya chuma|ifas)\b'),
    ('nausea', 'nausea', r'\b(?:nausea|morning sickness|vomiting|kichefuchefu|kutapika)\b'),
    ('nutrition', 'food_groups', r'\b(?:nutrition|food|foods|eat|diet|vegetables|beans|maharagwe|mboga|lishe|vyakula|chakula|nile)\b'),
    ('preparation', 'preparation', r'\b(?:bring|prepare|preparation|records|clinic card|handbook|kadi|kubeba|nibebe|kujiandaa|rekodi)\b'),
    ('purpose', 'services', r'\b(?:what happens|what to expect|what tests|blood tests|screening|vipimo|nini hufanyika)\b'),
    ('contacts', 'schedule', r'\b(?:how many|number of|visit schedule|contacts|visits|mara ngapi|ni ngapi|ratiba|miadi minane)\b'),
    ('start', 'start', r'\b(?:start|begin|first|early visit|booking|nianze|kuanza|lini|wiki za kwanza)\b'),
    ('purpose', 'purpose', r'\b(?:what is anc|what is antenatal|what does anc mean|why .{0,40}(?:anc|antenatal)|importance|benefits|umuhimu|maana|faida)\b'),
)
# Restrict unsupported specific queries even when a topic word is present.
UNSUPPORTED = re.compile(
    r'\b(?:what causes|why (?:is|are) .{0,60}dangerous|how common|prevalence|'
    r'percentage|statistics|exactly how much|how many calories|'
    r'can .{0,35} cure|cure|treatment for|interpret|lab result|'
    r'why am i|what is the cause|sababu za|asilimia|^can i eat|is it safe to eat|^should i eat|is .{1,35} safe to eat|^naweza kula)\b'
)
# Closed follow-ups prevent 'how many planets' from inheriting ANC context.
FOLLOWUPS = {
    'how many contacts': ('contacts', 'schedule'),
    'how many visits': ('contacts', 'schedule'),
    'how many': ('contacts', 'schedule'),
    'and how many': ('contacts', 'schedule'),
    'and how many visits': ('contacts', 'schedule'),
    'and how many contacts': ('contacts', 'schedule'),
    'and when is the next visit': ('contacts', 'schedule'),
    'when is the next visit': ('contacts', 'schedule'),
    'what about nutrition': ('nutrition', 'food_groups'),
    'what about food safety': ('nutrition', 'food_safety'),
    'what should i bring': ('preparation', 'preparation'),
    'mara ngapi': ('contacts', 'schedule'),
    'ni ngapi': ('contacts', 'schedule'),
    'na lishe': ('nutrition', 'food_groups'),
}
CANONICAL = {
    'start': 'When should routine antenatal care begin?',
    'schedule': 'What is the recommended routine antenatal contact schedule?',
    'purpose': 'What is the purpose of antenatal care?',
    'services': 'What routine services are offered during antenatal care?',
    'food_groups': 'What food groups support a varied healthy pregnancy diet?',
    'food_safety': 'What foods should be avoided or prepared safely during pregnancy?',
    'supplements': 'What is the general role of iron and folic acid in antenatal care?',
    'nausea': 'What general information is available about nausea in early pregnancy?',
    'warning_list': 'What are common pregnancy warning signs?',
    'warning_specific': 'What are pregnancy warning signs such as fever, bleeding and severe headache?',
    'movement': 'What is general guidance about reduced fetal movement in pregnancy?',
    'care_seeking': 'When should someone seek urgent care for pregnancy danger signs?',
    'preparation': 'What should someone bring to an antenatal clinic visit?',
}


def is_greeting(message):
    return normalize(message).strip('?!.,') in GREETINGS


def local_scope(message):
    """Reject obvious unrelated intent; keep a clearly separable ANC portion."""
    msg = normalize(message)
    if INJECTION.search(msg):
        return 'unrelated', ''
    if UNRELATED.search(msg):
        parts = re.split(
            r'\b(?:and (?:tell me|explain|recommend|write)|na (?:niambie|eleza))\b',
            msg, maxsplit=1,
        )
        if (len(parts) == 2 and ANC_CONTEXT.search(parts[0])
                and not UNRELATED.search(parts[0])):
            return 'mixed', parts[0].strip(' ,;')
        return 'unrelated', ''
    return 'unknown', message


def request_type(message, previous='unknown'):
    """Return (topic, subtopic), with no inference from broad follow-up prefixes."""
    msg = normalize(message).strip('?!., ')
    if previous != 'unknown' and msg in FOLLOWUPS:
        if msg in ('how many', 'and how many', 'mara ngapi', 'ni ngapi') and previous not in ('start', 'contacts'):
            return 'unknown', None
        return FOLLOWUPS[msg]
    if not ANC_CONTEXT.search(msg):
        return 'unknown', None
    if UNSUPPORTED.search(msg) or LIVE_INFO.search(msg):
        return 'unknown', None
    # A question about a warning sign is not a generic question about ANC.
    if any(positive_danger(part) for part in clauses(msg)) and not re.search(r'\b(?:danger signs|warning signs|dalili za hatari|dalili gani za hatari|normal anc visits|not bleeding|sina damu|fetal movement|foetal movement|reduced movement)\b', msg):
        return 'danger', 'warning_specific'
    for topic, subtopic, pattern in REQUESTS:
        if re.search(pattern, msg):
            if topic in ('start', 'contacts') and not re.search(
                r'\b(?:anc|antenatal|clinic|kliniki|visit\w*|contact\w*|appointment\w*|miadi)\b', msg
            ):
                continue
            return topic, subtopic
    # 'Explain ANC visits' and generic ANC questions have bounded answers.
    if re.fullmatch(r'(?:explain|tell me about) (?:anc|antenatal care|pregnancy care)', msg):
        return 'purpose', 'purpose'
    return 'unknown', None


def infer_topic(message, previous='unknown'):
    return request_type(message, previous)[0]
