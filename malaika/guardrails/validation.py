"""Only approved passage text and valid retrieved IDs may be displayed."""
from ..contracts import Draft

def validate_selection(draft: Draft, passages):
    """Return selected passages or None. Reject any invented ID or excessive output."""
    if not draft.evidence_sufficient:
        return None
    ids = draft.source_ids
    allowed = {p['chunk_id']: p for p in passages}
    if not 1 <= len(ids) <= 2 or len(set(ids)) != len(ids) or any(i not in allowed for i in ids):
        return None
    return [allowed[i] for i in ids]
