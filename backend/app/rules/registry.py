from dataclasses import asdict, dataclass
from typing import Literal


@dataclass(frozen=True)
class Receipt:
    kind: str
    ref: str
    locator: str
    excerpt: str
    crop_path: str | None = None


@dataclass(frozen=True)
class RuleResult:
    rule: str
    state: Literal["PASS", "FAIL", "UNVERIFIABLE"]
    code: str
    text: str
    evidence: tuple[Receipt, ...]
    next_step: str | None = None

    def __post_init__(self):
        if not self.evidence:
            raise ValueError("Rule results require evidence")
        if self.state == "UNVERIFIABLE" and not self.next_step:
            raise ValueError("An abstention requires a next step")

    def as_dict(self):
        return asdict(self)


RULE_PACKS = {
    "equipment": ("anchor", "perception", "identity", "location", "schedule", "decision_conflict"),
    "delivery": ("anchor", "perception", "identity", "quantity"),
    "whereabouts": ("whereabouts",),
}


def summarize(check_type, results):
    if not results or any(rule.rule not in RULE_PACKS[check_type] for rule in results):
        raise ValueError("Invalid or empty rule pack")
    for state, verdict in (("FAIL", "STOP"), ("UNVERIFIABLE", "UNVERIFIABLE")):
        for rule in results:
            if rule.state == state:
                return verdict, rule
    return "GO", results[-1]
