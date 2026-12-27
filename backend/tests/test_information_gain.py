"""Information gain maths.

These tests use made-up numbers on three imaginary conditions. They check
the arithmetic, not anything medical.
"""

import numpy as np
import pytest

from app.core.information_gain import (
    best_question,
    entropy,
    expected_information_gain,
    outcome_matrix,
)


def test_entropy_of_a_certain_outcome_is_zero():
    assert entropy(np.array([1.0, 0.0, 0.0])) == pytest.approx(0.0)


def test_entropy_of_a_uniform_four_way_split_is_two_bits():
    assert entropy(np.array([0.25, 0.25, 0.25, 0.25])) == pytest.approx(2.0)


def test_a_perfectly_separating_question_recovers_all_uncertainty():
    prior = np.array([0.5, 0.5])
    # Present under condition 0 always, never under condition 1.
    answers = outcome_matrix(["q"], np.array([[1.0, 0.0]]))

    assert expected_information_gain(prior, answers) == pytest.approx(1.0)


def test_an_uninformative_question_gains_nothing():
    prior = np.array([0.5, 0.5])
    answers = outcome_matrix(["q"], np.array([[0.3, 0.3]]))

    assert expected_information_gain(prior, answers) == pytest.approx(0.0, abs=1e-9)


def test_gain_is_never_negative():
    rng = np.random.default_rng(0)
    for _ in range(200):
        prior = rng.dirichlet(np.ones(5))
        lik = rng.uniform(0, 1, size=(1, 5))
        assert expected_information_gain(prior, outcome_matrix(["q"], lik)) >= -1e-9


def test_best_question_prefers_the_separating_one():
    prior = np.array([1 / 3, 1 / 3, 1 / 3])
    candidates = {
        "weak": outcome_matrix(["weak"], np.array([[0.5, 0.5, 0.4]])),
        "sharp": outcome_matrix(["sharp"], np.array([[0.95, 0.05, 0.05]])),
    }

    code, gain = best_question(prior, candidates)

    assert code == "sharp"
    assert gain > 0


def test_best_question_returns_none_when_nothing_helps():
    prior = np.array([1.0, 0.0])
    candidates = {"q": outcome_matrix(["q"], np.array([[0.9, 0.1]]))}

    assert best_question(prior, candidates)[0] is None


def test_categorical_outcomes_sum_to_one_per_condition():
    rows = np.array([[0.2, 0.7], [0.3, 0.1]])
    matrix = outcome_matrix(["a", "b"], rows)

    assert np.allclose(matrix.sum(axis=0), 1.0)
