from ..resolver import normalize
from .equipment import po_receipt
from .registry import Receipt, RuleResult


def delivery_rules(line, slip_line, delivery, received, previous, counts, evidence):
    rules = []
    receipt = po_receipt(line)
    booked = Receipt("po_line", delivery.id, f"{line.po} / line {line.line}",
                     f"Receipt {delivery.id} records {received.qty_recv} units of {line.item}." )
    sources = (receipt, booked, *evidence)
    if normalize(slip_line["model"]) != normalize(line.model):
        rules.append(RuleResult("identity", "FAIL", "MODEL_MISMATCH",
                                f"{delivery.id} lists {slip_line['model']}. {line.po} line {line.line} orders {line.model}.",
                                sources))
    else:
        rules.append(RuleResult("identity", "PASS", "MODEL_MATCH",
                                f"{delivery.id} line {line.line} matches model {line.model}.", sources))
    if counts is None:
        rules.append(RuleResult("quantity", "UNVERIFIABLE", "COUNT_UNVERIFIABLE",
                                f"A reliable count is missing for {delivery.id} line {line.line}.", sources,
                                "Capture a clear unloading frame showing the entire line."))
        return rules
    expected = line.qty - sum(row.qty_recv for row in previous)
    prior = tuple(Receipt("po_line", row.delivery_id, f"{line.po} / line {line.line}",
                          f"Previously received {row.qty_recv} units.") for row in previous)
    delta = counts - expected
    if delta:
        code, label = ("QUANTITY_SHORT", "short") if delta < 0 else ("QUANTITY_OVER", "over")
        rules.append(RuleResult("quantity", "FAIL", code,
                                f"{delivery.id} is {abs(delta)} {label} on {line.po} line {line.line}: "
                                f"{counts} counted, {expected} expected.", sources + prior))
    elif slip_line["shipped_qty"] != counts or received.qty_recv != counts:
        rules.append(RuleResult("quantity", "FAIL", "RECEIPT_MISMATCH",
                                f"{counts} counted, {slip_line['shipped_qty']} declared, and {received.qty_recv} "
                                f"recorded for {delivery.id} line {line.line}.", sources + prior))
    else:
        rules.append(RuleResult("quantity", "PASS", "DELIVERY_MATCH",
                                f"{delivery.id} line {line.line} matches the ordered model and {counts} units.", sources + prior))
    return rules
