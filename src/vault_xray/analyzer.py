"""
analyzer.py — the deterministic core of vault-xray.

Given a vault "artifact" (proxy info, ABI, the external addresses it calls, and
the events it emits), this produces a STRUCTURED, EVIDENCE-CITED analysis of:
  1. yield sources  — where the APY comes from (lending / trading fees / emissions / leverage / staking)
  2. risk surface   — admin/upgrade/oracle/leverage/exit powers that can change or seize that yield
  3. confidence     — degraded + flagged when the implementation is unverified

Every finding carries the on-chain evidence (function name, address, or event)
that produced it, so the downstream LLM narrative cannot invent claims — it may
only restate cited facts. This is what keeps it from being a thin LLM wrapper.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import registry as reg


# --- admin / centralization power heuristics (by function name) -------------
ADMIN_POWER_PATTERNS = {
    "setOracle": ("oracle control", "Operator can change the price feed the vault trusts."),
    "setStrategy": ("strategy swap", "Operator can replace the yield strategy wholesale."),
    "setFee": ("fee control", "Operator can change fees taken from depositors."),
    "upgradeTo": ("upgradeable", "Logic can be replaced; today's audited code is not guaranteed tomorrow."),
    "upgradeToAndCall": ("upgradeable", "Logic can be replaced and called atomically."),
    "pause": ("pausable", "Operator can halt deposits/withdrawals."),
    "setWithdrawalDelay": ("exit control", "Operator can change how long withdrawals are locked."),
    "grantRole": ("role admin", "Operator can grant privileged roles to arbitrary accounts."),
    "setComptroller": ("dependency swap", "Operator can repoint the lending market used."),
    "sweep": ("token sweep", "Operator can move tokens out of the contract."),
}

UPGRADE_FNS = {"upgradeTo", "upgradeToAndCall"}
PAUSE_FNS = {"pause", "unpause"}


@dataclass
class Finding:
    kind: str          # "yield" | "risk"
    category: str
    detail: str
    evidence: str      # the on-chain fact that produced this finding

    def as_dict(self):
        return {"kind": self.kind, "category": self.category,
                "detail": self.detail, "evidence": self.evidence}


@dataclass
class VaultArtifact:
    address: str
    is_proxy: bool
    impl_verified: bool
    abi_functions: list[dict]      # [{"name":, "stateMutability":, "onlyOwner": bool}]
    external_calls: list[str]      # addresses this contract calls
    events: list[str] = field(default_factory=list)
    timelock_seconds: int | None = None   # None = no timelock detected


def _fn_names(art: VaultArtifact) -> set[str]:
    return {f["name"] for f in art.abi_functions}


def analyze_yield_sources(art: VaultArtifact) -> list[Finding]:
    found: list[Finding] = []
    seen = set()
    # 1. known external dependencies -> category
    for addr in art.external_calls:
        hit = reg.lookup(addr)
        if hit:
            proto, cat = hit
            if cat in (reg.ORACLE,):
                continue  # oracle is a risk, handled elsewhere
            key = (cat, proto)
            if key in seen:
                continue
            seen.add(key)
            found.append(Finding("yield", cat,
                                  f"Yield/exposure via {proto}.",
                                  f"external call to {addr} ({proto})"))
    # 2. function-name heuristics for emissions/leverage signals
    for name in _fn_names(art):
        cat = reg.CATEGORY_BY_FUNCNAME.get(name)
        if cat in (reg.EMISSIONS, reg.LEVERAGE) and cat not in {f.category for f in found}:
            found.append(Finding("yield", cat,
                                  f"{cat.replace('_',' ').title()} activity implied by function `{name}()`.",
                                  f"ABI function {name}()"))
    return found


def analyze_risk_surface(art: VaultArtifact) -> list[Finding]:
    risks: list[Finding] = []
    names = _fn_names(art)

    # admin powers
    for fn, (cat, detail) in ADMIN_POWER_PATTERNS.items():
        if fn in names:
            owner_gated = any(f["name"] == fn and f.get("onlyOwner") for f in art.abi_functions)
            gate = "owner-gated" if owner_gated else "access unclear"
            risks.append(Finding("risk", cat, detail,
                                  f"ABI function {fn}() [{gate}]"))

    # upgradeability + timelock interaction
    if names & UPGRADE_FNS:
        if art.timelock_seconds is None:
            risks.append(Finding("risk", "no timelock",
                                  "Upgrade/admin actions take effect immediately — no delay for users to exit.",
                                  "no timelock detected on privileged functions"))
        elif art.timelock_seconds < 24 * 3600:
            risks.append(Finding("risk", "short timelock",
                                  f"Timelock is only {art.timelock_seconds//3600}h — thin exit window.",
                                  f"timelock={art.timelock_seconds}s"))

    # oracle dependency
    for addr in art.external_calls:
        hit = reg.lookup(addr)
        if hit and hit[1] == reg.ORACLE:
            risks.append(Finding("risk", "oracle dependency",
                                  f"Vault valuation depends on {hit[0]}; manipulation/lag risk.",
                                  f"external call to {addr} ({hit[0]})"))

    # leverage / liquidation exposure
    if {"borrow", "repayBorrow"} & names:
        risks.append(Finding("risk", "leverage/liquidation",
                              "Vault borrows — positions can be liquidated in a drawdown.",
                              "ABI functions borrow()/repayBorrow()"))

    # exit constraints
    if "setWithdrawalDelay" in names or "withdrawalDelay" in names:
        risks.append(Finding("risk", "exit constraint",
                              "Withdrawals may be time-locked; not always instantly redeemable.",
                              "ABI withdrawalDelay control"))
    return risks


def confidence(art: VaultArtifact) -> tuple[str, str]:
    if art.is_proxy and not art.impl_verified:
        return ("LOW", "Proxy implementation is UNVERIFIED — analysis limited to the proxy "
                       "and known dependencies; strategy internals are opaque.")
    if not art.impl_verified:
        return ("LOW", "Contract source is unverified; analysis is bytecode-level and approximate.")
    return ("HIGH", "Implementation verified; analysis based on source ABI and resolved dependencies.")


def analyze(art: VaultArtifact) -> dict:
    conf, conf_note = confidence(art)
    return {
        "address": art.address,
        "is_proxy": art.is_proxy,
        "impl_verified": art.impl_verified,
        "confidence": conf,
        "confidence_note": conf_note,
        "yield_sources": [f.as_dict() for f in analyze_yield_sources(art)],
        "risk_surface": [f.as_dict() for f in analyze_risk_surface(art)],
    }
