from decimal import Decimal

import pytest

from .services import SettlementLimitExceeded, calculate_balances, calculate_settlement, settle_balances


def test_net_paid_minus_share_across_expenses():
    balances = calculate_balances([
        (1, Decimal('2.51'), [(1, Decimal('1.25')), (2, Decimal('1.26'))]),
        (2, Decimal('0.25'), [(1, Decimal('0.25'))]),
    ], members=[1, 2, 3])
    assert balances == {1: Decimal('1.01'), 2: Decimal('-1.01'), 3: 0}
    assert settle_balances(balances) == [(2, 1, Decimal('1.01'))]


def test_no_expenses():
    balances = calculate_balances([], members=[1])
    assert balances == {1: 0}
    assert settle_balances(balances) == []


def test_inconsistent_totals_are_rejected():
    with pytest.raises(ValueError, match='splits'):
        calculate_balances([(1, Decimal('1.00'), [])])
    with pytest.raises(ValueError, match='sum to zero'):
        settle_balances({1: -1})


def test_exact_minimum_beats_largest_first():
    # Largest-first uses five transfers; 8 = 4+4 and 6 = 3+3 need only four.
    balances = {1: 8, 2: 6, 3: -4, 4: -4, 5: -3, 6: -3}
    transfers = settle_balances(balances)
    assert len(transfers) == 4
    for sender, recipient, amount in transfers:
        assert balances[sender] < 0 < balances[recipient] and amount > 0
        balances[sender] += amount
        balances[recipient] -= amount
    assert not any(balances.values())


def test_group_without_members_or_expenses():
    assert calculate_settlement([]) == ({}, [])


def test_one_payer_and_uneven_cents():
    rows = [(1, Decimal('10.00'), [(1, Decimal('3.34')), (2, Decimal('3.33')), (3, Decimal('3.33'))])]
    balances, transfers = calculate_settlement(rows)
    assert balances == {1: Decimal('6.66'), 2: Decimal('-3.33'), 3: Decimal('-3.33')}
    assert transfers == [(2, 1, Decimal('3.33')), (3, 1, Decimal('3.33'))]


def test_hard_large_group_does_not_return_an_unproven_minimum():
    balances = dict(enumerate([8, 6, -4, -4, -3, -3] + [100, -100] * 6))
    with pytest.raises(SettlementLimitExceeded):
        settle_balances(balances)
