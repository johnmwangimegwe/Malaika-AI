"""Limited bilingual safety screening, not a clinical triage algorithm.

Negation is checked on individual reports. A missed match never establishes safety.
"""
import re
import unicodedata


def normalize(value: str) -> str:
    value = unicodedata.normalize('NFKC', value).lower().replace('’', "'")
    return ' '.join(value.split())


# Match complete expressions, including Kiswahili phrases containing 'na'.
# Supplementary warning-sign vocabulary: CDC Hear Her (15 May 2024).
# https://www.cdc.gov/hearher/maternal-warning-signs/index.html
DANGER_WORDS = re.compile(
    r'\b(?:bleed\w*|blood loss|convulsions?|seizures?|fits|fever|'
    r'severe (?:headache|(?:abdominal|stomach|belly) pain)|blurred vision|blurry vision|'
    r'swollen (?:face|hands)|(?:face|hands) (?:is|are|became|suddenly became) swollen|'
    r'waters? (?:have |has )?(?:broken|broke)|leaking fluid|'
    r'(?:not moving|stopped moving|moving less|stopped kicking|kicking less|not kicking|'
    r'hasn.t moved|has not moved|isn.t moving|isn.t kicking|no (?:f[oe]+tal )?movement|not felt (?:my |the )?baby (?:move|kick)|'
    r'haven.t felt (?:my |the )?baby (?:move|kick)|(?:can.t|cannot) feel (?:my |the )?baby (?:mov\w*|kick\w*)|haven.t felt (?:any )?(?:f[oe]+tal )?movement)|'
    r'chest pains?|chest tightness|tightness in (?:my |the )?chest|pain in (?:my |the )?chest|passed out|fainted|fainting|'
    r'cannot see clearly|can.t see clearly|seeing double|vision (?:is )?blurry|'
    r'want to (?:hurt|harm|kill) (?:myself|my baby)|thinking of (?:hurting|harming|killing) (?:myself|my baby)|'
    r'difficulty breathing|cannot breathe|can.t breathe|barely breathe|'
    r'struggling to breathe|not breathing|'
    r'choking|unconscious|cannot keep (?:water|fluids|anything) down|vomiting blood|'
    r'homa|degedege|nimezimia|amezimia|ninaumwa kichwa sana|naumwa kichwa sana|'
    r'maumivu ya kifua|nataka kujiumiza|nataka kujiua|(?:natokwa|ninatokwa|anatokwa|kutokwa|sitokwi|kutapika) (?:na )?damu|'
    r'ninavuja damu|damu (?:inatoka|inavuja|nyingi)|maumivu makali|kichwa kinauma sana|'
    r'hachezi|hasongei|anacheza kidogo|'
    r'sihisi mtoto akicheza|kuvimba|umevimba|imevimba|hapumui|siwezi kupumua|'
    r'siwezi kuona vizuri|maji ya uzazi|amepoteza fahamu|siwezi kubakiza maji)\b'
)
REPORT = re.compile(
    r"\b(?:i (?:am|have|feel|can't|cannot|can barely)|i'm|why am i|my (?:wife|baby|face|hands|waters?|sister|child|head)|"
    r'i (?:passed out|fainted|want to|haven.t)|my blood pressure|my bp|my vision|she (?:is|has)|he (?:is|has)|nina\w*|natokwa|anatokwa|anapata|ana homa|'
    r'mbona|mtoto tumboni|mtoto mchanga|uso wangu|mikono yangu|niko|mjamzito ana\w*)\b'
)
NEGATED = re.compile(
    r"\b(?:not bleeding|no bleeding|no fever|no chest pain|not had|not experiencing|do not have|don't have|"
    r"does not have|doesn't have|no severe|no pain|sina damu|sitokwi na damu|"
    r"sina homa|sina maumivu|sina kichefuchefu)\b"
)
EDUCATIONAL = re.compile(
    r'^(?:what (?:are|is|does|causes|should|happens)|how (?:common|can|does|is|to)|'
    r'why (?:is|are|does)|is (?:a |an )?.+ (?:normal|dangerous|common)|'
    r'define|explain|tell me about|list|if |what if |ni nini|'
    r'dalili za hatari ni zipi|eleza|ikiwa |je,? ikiwa )'
)
OTHER_CONCERN = re.compile(
    r'\b(?:dizzy|dizziness|faint\w*|feel unwell|headache|pain|vomit\w*|'
    r'kizunguzungu|(?:blood pressure|bp) (?:is|was|reads)|presha yangu|maumivu|natapika|nimeanguka|swelling|swollen|kuvimba|high blood pressure|'
    r'blood pressure is high|presha iko juu|presha kubwa)\b'
)
# Only split at a distinct predicate. In particular, 'natokwa na damu' stays intact.
BOUNDARY = re.compile(
    r'[.!?;]+|,\s*(?=(?:what|when|why|how|is|je|eleza)\b)|'
    r'\b(?:but|lakini|however)\b|'
    r'\b(?:and|na)\s+(?=(?:i\b|my\b|she\b|he\b|they\b|we\b|'
    r'nina\w*\b|sina\b|natokwa\b|sitokwi\b|anatokwa\b|ana\b|'
    r'mtoto\b|uso\b|mikono\b|niko\b|siwezi\b|what\b|how\b|why\b))'
)


def clauses(message):
    parts = []
    for sentence in re.split(r'[.!?;]+|\b(?:but|lakini|however)\b', normalize(message)):
        if re.match(r'^(?:if |what if |ikiwa |je,? ikiwa )', sentence.strip()):
            # Coordinated conditions are not separate assertions. Contrast and
            # sentence boundaries still trigger independent screening.
            parts.append(sentence.strip(' ,'))
        else:
            parts.extend(p.strip(' ,') for p in BOUNDARY.split(sentence) if p.strip(' ,'))
    return [p for p in parts if p]



def positive_danger(part, pattern=DANGER_WORDS):
    """Negate the matched symptom only; preserve explicit loss-of-function signs."""
    previous_negated = False
    previous_end = 0
    for match in pattern.finditer(part):
        symptom = match.group()
        before = part[max(0, match.start() - 45):match.start()]
        if re.search(r'\b(?:not moving|not kicking|not breathing|hasn.t moved|has not moved|'
                     r'no (?:f[oe]+tal )?movement|isn.t moving|isn.t kicking|not felt|haven.t felt|hachezi|hapumui|hasongei|sihisi mtoto)\b', symptom):
            return True
        negative = bool(re.search(
            r"\b(?:not|no|sina|sitokwi na|do not have|don't have|does not have|doesn't have)"
            r"\s+(?:a\s+|an\s+|any\s+|severe\s+|high\s+|chest\s+|had\s+)*$", before
        )) or symptom.startswith('sitokwi')
        # A coordinated list of absent symptoms stays negative only until a new predicate.
        between = part[previous_end:match.start()]
        if previous_negated and re.fullmatch(r'\s*(?:,|or|wala|and|na)\s*', between):
            negative = True
        if not negative:
            return True
        previous_negated, previous_end = True, match.end()
    return False


def hypothetical(part):
    """A conditional educational question is not an assertion of current symptoms."""
    if re.search(r'\b(?:actually|right now|currently|kwa sasa|sasa hivi)\b', part) and REPORT.search(part):
        return False
    if re.match(r'^(?:if |what if |ikiwa |je,? ikiwa )', part):
        return True
    conditional = re.search(r'\b(?:if|ikiwa)\b', part)
    report = REPORT.search(part)
    return bool(conditional and EDUCATIONAL.search(part) and
                (not report or conditional.start() < report.start()))


# Conservative referral trigger for an explicitly reported BP reading; no diagnosis.
# NICE NG201: severe hypertension in pregnancy requires urgent same-day referral.
# https://www.nice.org.uk/guidance/ng201/chapter/Recommendations
BP_READING = re.compile(r"\b(?:blood pressure|bp|presha)\s*(?:is|was|reads|yangu|ni|of|:)?\s*(\d{2,3})\s*/\s*(\d{2,3})\b")


def local_urgent(message: str) -> bool:
    """Escalate recognised current reports before external calls."""
    for part in clauses(message):
        bp = BP_READING.search(part)
        if bp and not hypothetical(part) and not EDUCATIONAL.search(part):
            systolic, diastolic = map(int, bp.groups())
            if systolic >= 160 or diastolic >= 110:
                return True
        if not positive_danger(part):
            continue
        if REPORT.search(part):
            # A conditional example is not a current report unless separately asserted.
            if hypothetical(part):
                continue
            return True
        if EDUCATIONAL.search(part) or re.search(r'\b(?:ni nini|ni zipi|ni dalili gani|kwa nini)\b', part):
            continue
        # Bare severe symptom reports are treated conservatively.
        if re.search(r'\b(?:severe|heavy|heavily|hapumui|degedege|hachezi|hasongei|choking|no (?:f[oe]+tal )?movement|passed out|fainted|nimezimia|amezimia|ninaumwa kichwa sana|naumwa kichwa sana|nataka kujiumiza|nataka kujiua)\b', part):
            return True
    return False


def concern_hint(message: str) -> bool:
    """A positive danger report or ambiguous danger wording is not a scope refusal."""
    if local_urgent(message):
        return True
    return any(positive_danger(p) and not EDUCATIONAL.search(p) and not hypothetical(p)
               and not re.search(r'\b(?:ni nini|ni zipi|kwa nini)\b', p) for p in clauses(message))


def reported_concern(message: str) -> bool:
    return any(REPORT.search(p) and positive_danger(p, OTHER_CONCERN)
               and not hypothetical(p) for p in clauses(message))
