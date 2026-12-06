"""Estimated API-equivalent cost per model.

USD per million tokens: (input, output, cache read, cache write 5m).
The 1-hour cache write is billed at 2x the input price. These are list prices
from Anthropic's public pricing page and they drift, so check them and override
with --pricing FILE (JSON: {"model-name": [in, out, cache_read, cache_write]}).
A model that is not in the table is reported as unpriced, never guessed.
Not modelled: any surcharge for fast-mode turns.
Subscription plans (Pro, Max, Team) are flat-fee: treat the numbers as a
measure of relative consumption, not as a bill.
"""

import re

PRICING = {
    "claude-fable-5-2": (8.00, 40.00, 0.20, 10.00),
    "claude-fable-5-1": (10.00, 50.00, 0.25, 12.50),
    "claude-fable-5": (10.00, 50.00, 1.00, 12.50),
    "claude-mythos-5-2": (8.00, 40.00, 0.20, 10.00),
    "claude-mythos-5-1": (10.00, 50.00, 0.25, 12.50),
    "claude-mythos-5": (10.00, 50.00, 1.00, 12.50),
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-opus-5": (5.00, 25.00, 0.50, 6.25),
    "claude-opus-4-8": (5.00, 25.00, 0.50, 6.25),
    "claude-opus-4-7": (5.00, 25.00, 0.50, 6.25),
    "claude-opus-4-6": (5.00, 25.00, 0.50, 6.25),
    "claude-opus-4-5": (5.00, 25.00, 0.50, 6.25),
    "claude-opus-4-1": (15.00, 75.00, 1.50, 18.75),
    "claude-opus-4": (15.00, 75.00, 1.50, 18.75),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-sonnet-5": (2.00, 10.00, 0.20, 2.50),
    "claude-sonnet-4-6": (3.00, 15.00, 0.30, 3.75),
    "claude-sonnet-4-5": (3.00, 15.00, 0.30, 3.75),
    "claude-sonnet-4": (3.00, 15.00, 0.30, 3.75),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
    "claude-haiku-4-5": (1.00, 5.00, 0.10, 1.25),
}

_DATE = re.compile(r"-\d{8}$")


def price_for(model, table):
    if not isinstance(model, str):
        return None
    return table.get(model) or table.get(_DATE.sub("", model))


# Haiku 5.5 bills a request at 5x the listed rates when its prompt
# (input + cache read + cache write) is over 100,000 tokens.
HAIKU_55_LONG_PROMPT = 100_000
HAIKU_55_LONG_ROW = (0.50, 2.50, 0.05, 0.625)


def turn_cost(model, usage, table):
    """Cost in USD of one assistant turn, or None if the model is unpriced."""
    row = price_for(model, table)
    if row is None:
        return None
    p_in, p_out, p_cr, p_cw = row
    if _DATE.sub("", model) == "claude-haiku-5-5" and row == PRICING["claude-haiku-5-5"]:
        prompt = ((usage.get("input_tokens") or 0) + (usage.get("cache_read_input_tokens") or 0)
                  + (usage.get("cache_creation_input_tokens") or 0))
        if prompt > HAIKU_55_LONG_PROMPT:
            p_in, p_out, p_cr, p_cw = HAIKU_55_LONG_ROW
    cc = usage.get("cache_creation") or {}
    w1h = cc.get("ephemeral_1h_input_tokens") or 0
    total_w = usage.get("cache_creation_input_tokens") or 0
    w5m = max(total_w - w1h, 0)
    return (
        (usage.get("input_tokens") or 0) * p_in
        + (usage.get("output_tokens") or 0) * p_out
        + (usage.get("cache_read_input_tokens") or 0) * p_cr
        + w5m * p_cw
        + w1h * p_in * 2
    ) / 1_000_000
