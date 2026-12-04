import re

from rapidfuzz.fuzz import token_set_ratio


def normalize(value):
    return " ".join(str(value or "").upper().split())


def _rank(rows, scores):
    ranked = sorted(zip(rows, scores), key=lambda pair: -pair[1])
    if not ranked:
        return None, "NO_MATCHING_RECORD", []
    first, best = ranked[0]
    margin = best - ranked[1][1] if len(ranked) > 1 else 1.0
    candidates = [{"entity": getattr(row, "item", None) or row.tag, "score": round(score, 4)}
                  for row, score in ranked[:2]]
    if best < 0.90 or margin + 1e-9 < 0.08:
        return None, "AMBIGUOUS_MATCH", candidates
    return first, None, candidates


def resolve_equipment(fields, equipment):
    for observed, attr in (("tag", "tag"), ("serial", "serial_expected"), ("model", "model")):
        value = normalize(fields.get(observed))
        if value:
            exact = [entity for entity in equipment if normalize(getattr(entity, attr)) == value]
            if exact:
                return _rank(exact, [1.0] * len(exact))
    if fields.get("tag") or fields.get("serial") or not fields.get("model"):
        return None, "NO_MATCHING_RECORD", []
    return _rank(equipment, [token_set_ratio(normalize(fields["model"]), normalize(row.model)) / 100
                             for row in equipment])


def resolve_item(text, lines):
    query = normalize(text).strip(" ?.!").removeprefix("WHERE IS ").removeprefix("WHERE'S ")
    query = query.removeprefix("LOCATE ").removeprefix("FIND ").removeprefix("THE ").strip()
    if not query:
        return None, "NO_MATCHING_RECORD", []
    exact = [row for row in lines if query in {normalize(row.item), normalize(row.tag),
                                                normalize(row.model), normalize(row.description)}]
    if exact:
        return _rank(exact, [1.0] * len(exact))
    # A specified inventory key must never resolve to a neighboring identifier.
    if re.fullmatch(r"[A-Z]+[- ]?\d+[A-Z0-9-]*", query):
        return None, "NO_MATCHING_RECORD", []
    scores = [max(token_set_ratio(query, normalize(row.description)),
                  token_set_ratio(query, normalize(row.model))) / 100 for row in lines]
    if not scores or max(scores) < 0.9:
        return None, "NO_MATCHING_RECORD", []
    return _rank(lines, scores)
