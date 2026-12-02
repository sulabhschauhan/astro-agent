"""Production cost function (S176). Reads the committed rate card."""
import pytest

from agent.astro import cost


def test_short_tier_priced_from_rate_card():
    # gpt-6-luna short: input 0.10, output 0.50 per 1M tokens (model_rates.json).
    # Stay under the 272k long-context threshold so the short rate applies.
    usd = cost.compute_cost_usd("gpt-6-luna", prompt_tokens=100_000,
                                completion_tokens=0)
    assert usd == pytest.approx(0.01, abs=1e-6)        # 100k * 0.10/1M
    usd2 = cost.compute_cost_usd("gpt-6-luna", prompt_tokens=0,
                                 completion_tokens=100_000)
    assert usd2 == pytest.approx(0.05, abs=1e-6)       # 100k * 0.50/1M


def test_long_context_tier_kicks_in_above_threshold():
    # 1M input tokens > 272k threshold -> the WHOLE request bills at long rate
    # (gpt-6-luna long input = 0.20, double the short rate).
    usd = cost.compute_cost_usd("gpt-6-luna", prompt_tokens=1_000_000,
                                completion_tokens=0)
    assert usd == pytest.approx(0.20, abs=1e-6)


def test_cached_tokens_billed_cheaper():
    full = cost.compute_cost_usd("gpt-6-luna", prompt_tokens=100_000,
                                 completion_tokens=0, cached_tokens=0)
    cached = cost.compute_cost_usd("gpt-6-luna", prompt_tokens=100_000,
                                   completion_tokens=0, cached_tokens=100_000)
    assert cached < full  # cached input costs less than fresh input


def test_unknown_model_raises_never_guesses():
    with pytest.raises(cost.RateError):
        cost.compute_cost_usd("no-such-model", 100, 10)


def test_cost_from_usage_fails_open_to_none():
    assert cost.cost_from_usage(None, "gpt-6-luna") is None
    assert cost.cost_from_usage({"prompt_tokens": 1}, None) is None
    assert cost.cost_from_usage({"prompt_tokens": 1}, "no-such-model") is None


def test_cost_from_usage_prices_a_real_usage_dict():
    usd = cost.cost_from_usage(
        {"prompt_tokens": 100_000, "completion_tokens": 3000, "cached_tokens": 0},
        "gpt-6-luna")
    assert usd is not None and usd > 0
