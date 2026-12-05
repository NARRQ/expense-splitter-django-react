from decimal import Decimal

import pytest

from .services import calculate_balances, settle_balances


def test_net_paid_minus_share_across_expenses():
    balances = calculate_balances([
        (1, Decimal('2.51'), [(1, Decimal('1.25')), (2, Decimal('1.26'))]),
        (2, Decimal('0.25'), [(1, Decimal('0.25'))]),
    ], members=[1, 2, 3])
    assert balances == {1: Decimal('1.01'), 2: Decimal('-1.01'), 3: 0}
    assert settle_balances(balances) == [(2, 1, Decimal('1.01'))]


def test_greedy_reorders_residuals_and_breaks_ties_by_id():
    assert settle_balances({4: 5, 3: 5, 2: -4, 1: -6}) == [
        (1, 3, 5), (2, 4, 4), (1, 4, 1),
    ]


def test_no_expenses():
    balances = calculate_balances([], members=[1])
    assert balances == {1: 0}
    assert settle_balances(balances) == []


def test_inconsistent_totals_are_rejected():
    with pytest.raises(ValueError, match='splits'):
        calculate_balances([(1, Decimal('1.00'), [])])
    with pytest.raises(ValueError, match='sum to zero'):
        settle_balances({1: -1})
