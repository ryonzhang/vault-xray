"""Tests for vault-xray's deterministic core.

Run: pytest -q   (or: python tests/test_vault_xray.py)
"""
import json
from pathlib import Path

from vault_xray import analyzer
from vault_xray import report
from vault_xray import registry as reg

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def load(name):
    with open(EXAMPLES / name) as fh:
        return analyzer.VaultArtifact(**json.load(fh))


def test_leveraged_venus_yield_sources():
    r = analyzer.analyze(load("sample_vault.json"))
    cats = {f["category"] for f in r["yield_sources"]}
    # Venus -> lending, Pancake -> trading_fee, borrow() -> leverage
    assert "lending" in cats
    assert "trading_fee" in cats
    assert "leverage" in cats
    # every yield finding cites evidence
    assert all(f["evidence"] for f in r["yield_sources"])


def test_leveraged_venus_risk_surface():
    r = analyzer.analyze(load("sample_vault.json"))
    cats = {f["category"] for f in r["risk_surface"]}
    assert "oracle control" in cats        # setOracle()
    assert "upgradeable" in cats           # upgradeTo()
    assert "oracle dependency" in cats     # Binance Oracle call
    assert "leverage/liquidation" in cats  # borrow()
    assert "short timelock" in cats        # 3600s < 24h
    assert all(f["evidence"] for f in r["risk_surface"])


def test_emissions_only_sustainability_flag():
    r = analyzer.analyze(load("sample_emissions_farm.json"))
    text = report.narrate(r)
    cats = {f["category"] for f in r["yield_sources"]}
    assert "emissions" in cats
    assert not ({"lending", "trading_fee", "staking"} & cats)
    assert "PRIMARILY token emissions" in text  # sustainability warning fires


def test_unverified_proxy_confidence_degrades():
    r = analyzer.analyze(load("sample_unverified_proxy.json"))
    assert r["confidence"] == "LOW"
    assert "UNVERIFIED" in r["confidence_note"]


def test_no_hallucination_every_claim_has_evidence():
    # The narrative must contain an 'evidence:' line for every finding.
    for p in ("sample_vault.json", "sample_emissions_farm.json"):
        r = analyzer.analyze(load(p))
        n_findings = len(r["yield_sources"]) + len(r["risk_surface"])
        text = report.narrate(r)
        assert text.count("evidence:") == n_findings


def test_registry_categories_sane():
    assert reg.lookup("0xfd36e2c2a6789db23113685031d7f16329158384")[1] == reg.LENDING
    assert reg.lookup("0x10ed43c718714eb63d5aa57b78b54704e256024e")[1] == reg.TRADING_FEE
    assert reg.lookup("0xDOESNOTEXIST") is None


if __name__ == "__main__":
    import sys
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS  {t.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL  {t.__name__}: {e}")
    print(f"\n{len(tests)-failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
