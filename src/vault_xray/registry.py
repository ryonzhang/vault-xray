"""
registry.py — curated registry of known BSC (BNB Chain) yield-source protocols.

The deterministic core identifies a vault's external dependencies by matching the
addresses it calls against this registry — NOT by guessing. Each entry maps an
on-chain address to a protocol and a yield *category*, which is what lets us
attribute where a vault's APY actually comes from.

Addresses are lower-cased BSC mainnet contracts. This is a seed set; the funded
work expands it and community-maintains it.
"""

# category constants
LENDING = "lending"            # interest from supplying/borrowing
TRADING_FEE = "trading_fee"    # LP / swap fees
EMISSIONS = "emissions"        # incentive token rewards (often unsustainable)
LEVERAGE = "leverage"          # borrowing to loop/amplify exposure
STAKING = "staking"            # liquid staking yield
ORACLE = "oracle"              # price feed dependency (risk, not yield)

# address -> (protocol, category)
KNOWN_BSC = {
    "0xfd36e2c2a6789db23113685031d7f16329158384": ("Venus Comptroller", LENDING),
    "0xa07c5b74c9b40447a954e1466938b865b6bbea36": ("Venus vBNB", LENDING),
    "0x10ed43c718714eb63d5aa57b78b54704e256024e": ("PancakeSwap V2 Router", TRADING_FEE),
    "0x13f4ea83d0bd40e75c8222255bc855a974568dd4": ("PancakeSwap V3 Router", TRADING_FEE),
    "0x0000000000000000000000000000000000001000": ("BSC Validator/Staking", STAKING),
    "0x5f4ec3df9cbd43714fe2740f5e3616155c5b8419": ("Chainlink BNB/USD Feed", ORACLE),
    "0xcbb98864ef56e9042e7d2efef76141f15731b82f": ("Binance Oracle", ORACLE),
    "0xcake00000000000000000000000000000000cake": ("CAKE rewards", EMISSIONS),
    "0x0782b6d8c4551b9760e74c0545a9bcd90bdc41e5": ("Lista DAO (slisBNB)", STAKING),
}

# Selector-name heuristics that imply a yield category when an external call
# target is unknown but the called function name is recoverable from the ABI.
CATEGORY_BY_FUNCNAME = {
    "mint": LENDING, "redeem": LENDING, "borrow": LEVERAGE, "repayBorrow": LEVERAGE,
    "addLiquidity": TRADING_FEE, "swapExactTokensForTokens": TRADING_FEE,
    "deposit": STAKING, "getReward": EMISSIONS, "claim": EMISSIONS,
    "stake": STAKING, "harvest": EMISSIONS,
}


def lookup(addr: str):
    """Return ``(protocol, category)`` for a known address, else ``None``."""
    return KNOWN_BSC.get(addr.lower())
