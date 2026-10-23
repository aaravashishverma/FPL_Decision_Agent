import math

import pytest

from signals import finishing_gaps, gap_probability, league_ratio, poisson_cdf


def player(goals, xg, name="Test", minutes=900):
    """A minimal fake player with only the fields the signal reads."""
    return {"web_name": name, "minutes": minutes, "goals_scored": goals, "expected_goals": xg}


# --- poisson_cdf -------------------------------------------------------------


def test_cdf_of_zero_is_e_to_minus_mean():
    assert poisson_cdf(0, 2.0) == pytest.approx(math.exp(-2.0))


def test_cdf_matches_hand_calculation():
    # P(X <= 2 | mean 1) = e^-1 * (1 + 1 + 1/2)
    assert poisson_cdf(2, 1.0) == pytest.approx(math.exp(-1) * 2.5)


def test_cdf_with_zero_mean_is_certain():
    assert poisson_cdf(0, 0.0) == 1.0


def test_cdf_of_negative_k_is_zero():
    assert poisson_cdf(-1, 3.0) == 0.0


def test_cdf_never_exceeds_one():
    assert poisson_cdf(200, 5.0) <= 1.0


# --- gap_probability ---------------------------------------------------------


def test_scoring_nothing_from_xg_3_is_unlikely():
    direction, probability = gap_probability(0, 3.0)
    assert direction == "below"
    assert probability == pytest.approx(math.exp(-3.0))  # about 0.05


def test_above_uses_at_least_tail():
    # P(X >= 2 | mean 0.5) = 1 - P(X <= 1)
    direction, probability = gap_probability(2, 0.5)
    assert direction == "above"
    assert probability == pytest.approx(1 - math.exp(-0.5) * 1.5)


def test_equal_actual_and_expected_is_not_a_gap():
    assert gap_probability(2, 2.0) == ("none", 1.0)


# --- finishing_gaps ----------------------------------------------------------


def test_reads_xg_sent_as_text():
    flagged, tested, skipped = finishing_gaps([player(0, "3.00")], "goals_scored", "expected_goals")
    assert (tested, skipped) == (1, 0)
    assert flagged[0]["expected"] == 3.0


def test_ordinary_gap_is_not_flagged():
    # 1 goal from 1.4 xG happens about 59% of the time
    flagged, _, _ = finishing_gaps([player(1, "1.40")], "goals_scored", "expected_goals")
    assert flagged == []


def test_missing_or_bad_values_are_skipped_not_crashed():
    players = [
        {"web_name": "No xG", "minutes": 900, "goals_scored": 2},
        {"web_name": "No minutes", "goals_scored": 0, "expected_goals": "3.00"},
        player(1, None),
        player(1, "n/a"),
    ]
    flagged, tested, skipped = finishing_gaps(players, "goals_scored", "expected_goals")
    assert (flagged, tested, skipped) == ([], 0, 4)


def test_players_below_minimum_minutes_are_ignored():
    players = [player(2, "0.10", minutes=269), player(2, "0.10", minutes=270)]
    flagged, tested, skipped = finishing_gaps(players, "goals_scored", "expected_goals")
    assert (len(flagged), tested, skipped) == (1, 1, 0)


def test_players_with_nothing_are_not_counted_as_tested():
    _, tested, skipped = finishing_gaps([player(0, "0.00")], "goals_scored", "expected_goals")
    assert (tested, skipped) == (0, 0)


def test_most_surprising_first():
    players = [player(0, "2.50", "Less surprising"), player(0, "4.00", "More surprising")]
    flagged, _, _ = finishing_gaps(players, "goals_scored", "expected_goals")
    assert [row["player"]["web_name"] for row in flagged] == ["More surprising", "Less surprising"]


def test_threshold_is_inclusive():
    # P(X <= 0 | mean 3) = e^-3; a threshold of exactly that value must still flag it
    flagged, _, _ = finishing_gaps(
        [player(0, "3.00")], "goals_scored", "expected_goals", threshold=math.exp(-3.0)
    )
    assert len(flagged) == 1


# --- league_ratio ------------------------------------------------------------


def test_league_ratio_is_total_over_total():
    players = [player(3, "1.00"), player(0, "1.00")]
    assert league_ratio(players, "goals_scored", "expected_goals") == pytest.approx(1.5)


def test_league_ratio_ignores_bad_rows_and_handles_zero_total():
    assert league_ratio([player(1, "n/a")], "goals_scored", "expected_goals") is None
