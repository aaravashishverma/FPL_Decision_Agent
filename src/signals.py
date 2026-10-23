"""Opportunity-scanner signals.

Every function here is pure: it takes data that has already been loaded and
returns results. Nothing fetches, prints or writes files, so each signal can be
tested with a few hand-made players.
"""

import math

# A gap is flagged when a result at least this extreme would happen less than
# 10% of the time if the player's true scoring rate matched their expected stat.
FINISHING_GAP_THRESHOLD = 0.10

# About three full matches. Below this, one goal from a single half-chance
# dominates the result and the player is rarely a realistic FPL pick anyway.
MIN_MINUTES = 270


def poisson_cdf(k, mean):
    """P(X <= k) for X ~ Poisson(mean).

    Sums e^-mean * mean^i / i! for i = 0..k, building each term from the last
    one (term_i = term_(i-1) * mean / i) to avoid large factorials.
    """
    if k < 0:
        return 0.0
    term = math.exp(-mean)
    total = term
    for i in range(1, k + 1):
        term *= mean / i
        total += term
    return min(total, 1.0)  # rounding can push the sum a hair over 1


def gap_probability(actual, expected):
    """How surprising is `actual`, if the count really were Poisson(expected)?

    Returns (direction, probability):
      ("above", P(X >= actual)) when actual > expected
      ("below", P(X <= actual)) when actual < expected
      ("none", 1.0)             when they are equal
    """
    if actual > expected:
        return "above", 1.0 - poisson_cdf(actual - 1, expected)
    if actual < expected:
        return "below", poisson_cdf(actual, expected)
    return "none", 1.0


def league_ratio(players, actual_field, expected_field):
    """Sum of `actual_field` divided by sum of `expected_field` over all players.

    Near 1 means the expected stat is on the same scale as the actual one, so
    comparing them player by player is fair. Returns None if the expected total is 0.
    Players with missing or non-numeric values are left out.
    """
    actual_total = 0
    expected_total = 0.0
    for player in players:
        try:
            actual = int(player[actual_field])
            expected = float(player[expected_field])
        except (KeyError, TypeError, ValueError):
            continue
        actual_total += actual
        expected_total += expected
    if expected_total == 0:
        return None
    return actual_total / expected_total


def finishing_gaps(
    players,
    actual_field,
    expected_field,
    threshold=FINISHING_GAP_THRESHOLD,
    min_minutes=MIN_MINUTES,
):
    """Players whose `actual_field` is surprisingly far from `expected_field`.

    Example: finishing_gaps(players, "goals_scored", "expected_goals").
    Only players with at least `min_minutes` minutes are considered.

    Returns (flagged, tested, skipped):
      flagged - one dict per flagged player, least likely result first
      tested  - how many eligible players were checked
      skipped - players left out because a field was missing or not a number
    """
    flagged = []
    tested = 0
    skipped = 0
    for player in players:
        try:
            minutes = int(player["minutes"])
            actual = int(player[actual_field])
            expected = float(player[expected_field])  # the API sends xG as text
        except (KeyError, TypeError, ValueError):
            skipped += 1
            continue
        if minutes < min_minutes:
            continue
        if actual == 0 and expected == 0:
            continue  # nothing happened, nothing to test
        tested += 1

        direction, probability = gap_probability(actual, expected)
        if direction != "none" and probability <= threshold:
            flagged.append(
                {
                    "player": player,
                    "actual": actual,
                    "expected": expected,
                    "gap": actual - expected,
                    "direction": direction,
                    "probability": probability,
                }
            )

    flagged.sort(key=lambda row: row["probability"])
    return flagged, tested, skipped
