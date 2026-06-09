"""
report.py — assembles the structured analysis into a human-readable report.

CRITICAL DESIGN POINT (anti-hallucination): the narrative is generated ONLY from
the structured, evidence-cited findings produced by analyzer.py. Every sentence
maps to a finding that carries on-chain evidence. In production the templated
`narrate()` is where an LLM would phrase the facts more fluently — but it is
constrained to the cited findings and may not introduce new claims. The
deterministic core is the source of truth; the LLM is a phrasing layer.

CLI:
    python -m vault_xray.report examples/sample_vault.json
    python -m vault_xray.report examples/sample_vault.json --json
    vault-xray examples/sample_vault.json        # via the console script
"""
from __future__ import annotations

import json
import sys

from . import analyzer


_CAT_LABEL = {
    "lending": "Lending interest",
    "trading_fee": "Trading/LP fees",
    "emissions": "Token emissions (incentives — watch for sustainability)",
    "leverage": "Leverage/borrowing",
    "staking": "Staking yield",
}


def narrate(result: dict) -> str:
    lines = []
    lines.append(f"Vault {result['address']}  —  confidence: {result['confidence']}")
    lines.append(f"  ({result['confidence_note']})")
    lines.append("")

    ys = result["yield_sources"]
    lines.append("WHERE THE YIELD COMES FROM")
    if not ys:
        lines.append("  • Could not attribute a yield source from available evidence.")
    for f in ys:
        label = _CAT_LABEL.get(f["category"], f["category"])
        lines.append(f"  • {label}: {f['detail']}")
        lines.append(f"      evidence: {f['evidence']}")
    # sustainability note
    cats = {f["category"] for f in ys}
    if "emissions" in cats and not ({"lending", "trading_fee", "staking"} & cats):
        lines.append("  ⚠ Yield appears to be PRIMARILY token emissions — likely not sustainable "
                     "once incentives taper.")
    lines.append("")

    rs = result["risk_surface"]
    lines.append("WHAT CAN TAKE IT AWAY (risk surface)")
    if not rs:
        lines.append("  • No notable admin/oracle/leverage powers detected.")
    for f in rs:
        lines.append(f"  • [{f['category']}] {f['detail']}")
        lines.append(f"      evidence: {f['evidence']}")
    lines.append("")
    lines.append("vault-xray tells you how a non-scam vault makes money and how it can lose it —")
    lines.append("the layer above 'is this a scam?'. Every line above cites on-chain evidence.")
    return "\n".join(lines)


def report(art: "analyzer.VaultArtifact", as_json: bool = False) -> str:
    result = analyzer.analyze(art)
    if as_json:
        return json.dumps(result, indent=2)
    return narrate(result)


def _load_artifact(path: str) -> "analyzer.VaultArtifact":
    with open(path) as fh:
        d = json.load(fh)
    return analyzer.VaultArtifact(**d)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point (also the `vault-xray` console script)."""
    # The report contains non-ASCII glyphs (•, ⚠, —); force UTF-8 so it does
    # not crash on a legacy console code page (e.g. Windows cp1252).
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass

    argv = sys.argv[1:] if argv is None else argv
    args = [a for a in argv if not a.startswith("--")]
    as_json = "--json" in argv

    if not args or "--help" in argv or "-h" in argv:
        print(
            "usage: vault-xray <artifact.json> [--json]\n"
            "\n"
            "Explain a BSC vault's yield sources and risk surface, with on-chain\n"
            "evidence cited per finding. Pass --json for machine-readable output."
        )
        return 0 if ("--help" in argv or "-h" in argv) else 2

    path = args[0]
    try:
        art = _load_artifact(path)
    except FileNotFoundError:
        print(f"error: no such artifact file: {path!r}", file=sys.stderr)
        return 2
    print(report(art, as_json=as_json))
    return 0


if __name__ == "__main__":
    sys.exit(main())
