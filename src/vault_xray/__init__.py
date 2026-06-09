"""vault_xray — a contract-level DeFi yield-source & risk-surface explainer for BNB Chain.

Point it at a BSC vault artifact and it produces a structured, on-chain
evidence-cited breakdown of (1) where the yield comes from (lending / trading
fees / emissions / leverage / staking) and (2) the risk surface that can change
or seize that yield (admin / oracle / upgrade / fee / exit powers, timelock
adequacy, leverage/liquidation exposure), with a confidence score that degrades
on unverified proxies.

Positioning: DappBay's Red Alarm tells you *if* a vault is a scam; vault-xray
tells you *how* a non-scam vault makes money and how it can lose it.

Design: the deterministic core (:mod:`vault_xray.analyzer`) is the source of
truth — every finding carries the on-chain evidence that produced it, so the
narration layer can only restate cited facts, never invent claims.
"""

__all__ = ["analyzer", "registry", "report"]

__version__ = "0.1.0"
