# Etap 3 — pełne pliki implementacji i testów

## `backend/expenses/services.py`

```python
from collections import defaultdict
from decimal import Decimal
from heapq import heapify, heappop, heappush


def calculate_balances(expenses, members=()):
    """Net paid minus owed from (payer_id, amount, [(user_id, share)]) rows."""
    balances = defaultdict(Decimal, ((member, Decimal(0)) for member in members))
    for payer, amount, splits in expenses:
        balances[payer] += amount
        total = Decimal(0)
        for user, share in splits:
            total += share
            balances[user] -= share
        if total != amount:
            raise ValueError('Expense splits do not match the expense amount.')
    return dict(balances)


def _greedy_transfers(balances):
    """Match the largest outstanding debt and credit, breaking ties by user ID."""
    debts = [(net, user) for user, net in balances.items() if net < 0]
    credits = [(-net, user) for user, net in balances.items() if net > 0]
    heapify(debts)
    heapify(credits)
    transfers = []
    while debts:
        debt, sender = heappop(debts)
        credit, recipient = heappop(credits)
        amount = min(-debt, -credit)
        transfers.append((sender, recipient, amount))
        if debt + amount < 0:
            heappush(debts, (debt + amount, sender))
        if credit + amount < 0:
            heappush(credits, (credit + amount, recipient))
    return transfers


class SettlementLimitExceeded(ValueError):
    pass


def settle_balances(balances):
    """Return a minimum-length settlement, never an approximate result."""
    if sum(balances.values()) != 0:
        raise ValueError('Balances must sum to zero.')
    greedy = _greedy_transfers(balances)
    users = sorted(user for user, net in balances.items() if net)
    creditors = sum(balances[user] > 0 for user in users)
    # Every creditor must receive money and every debtor must send it.
    if len(greedy) == max(creditors, len(users) - creditors):
        return greedy
    if len(users) > 16:
        raise SettlementLimitExceeded('Exact search supports at most 16 nonzero balances when greedy optimality is unknown.')

    # Maximize the number of zero-sum blocks. A connected block of k users
    # needs at least k-1 transfers; greedy settles it in at most k-1.
    size = 1 << len(users)
    totals = [0] * size
    blocks = [0] * size
    last = [0] * size
    for mask in range(1, size):
        bit = mask & -mask
        totals[mask] = totals[mask ^ bit] + balances[users[bit.bit_length() - 1]]
        remaining = mask
        while remaining:
            bit = remaining & -remaining
            if not last[mask] or blocks[mask ^ bit] > blocks[mask]:
                blocks[mask] = blocks[mask ^ bit]
                last[mask] = bit
            remaining ^= bit
        blocks[mask] += totals[mask] == 0

    mask = size - 1
    block = {}
    transfers = []
    while mask:
        bit = last[mask]
        user = users[bit.bit_length() - 1]
        block[user] = balances[user]
        mask ^= bit
        if totals[mask] == 0:
            transfers.extend(_greedy_transfers(block))
            block = {}
    return transfers


def calculate_settlement(expenses, members=()):
    balances = calculate_balances(expenses, members)
    return balances, settle_balances(balances)
```

## `backend/expenses/balance_api.py`

```python
from django.http import JsonResponse
from rest_framework.decorators import api_view

from .models import Group
from .services import SettlementLimitExceeded, calculate_settlement


@api_view(['GET'])
def group_balances(request, group_id):
    group = Group.objects.filter(pk=group_id, members=request.user).first()
    if group is None:
        return JsonResponse({'detail': 'Group not found.'}, status=404)

    expenses = group.expenses.prefetch_related('splits')
    rows = ((expense.payer_id, expense.amount,
             [(split.user_id, split.amount) for split in expense.splits.all()])
            for expense in expenses)
    try:
        balances, transfers = calculate_settlement(rows, group.members.values_list('pk', flat=True))
    except SettlementLimitExceeded as exc:
        return JsonResponse({"detail": str(exc)}, status=422)
    except ValueError as exc:
        return JsonResponse({'detail': str(exc)}, status=409)
    return JsonResponse({
        'balances': [{'user_id': user, 'balance': format(net, '.2f')}
                     for user, net in sorted(balances.items())],
        'settlements': [{'from_user_id': sender, 'to_user_id': recipient,
                         'amount': format(amount, '.2f')}
                        for sender, recipient, amount in transfers],
    })
```

## `backend/expenses/test_services.py`

```python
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
```

## `backend/expenses/test_api.py`

```python
import pytest
from rest_framework.test import APIClient


pytestmark = pytest.mark.django_db

GROUPS = '/api/groups/'
PASSWORD = 'Trip-wallet!9427'


def login(client, username):
    response = client.post('/api/auth/login/', {'username': username, 'password': PASSWORD}, format='json')
    assert response.status_code == 200
    tokens = response.json()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return tokens


def test_register_login_and_refresh():
    client = APIClient()
    assert client.get(GROUPS).status_code == 401
    credentials = {'username': 'traveler', 'password': PASSWORD}
    assert client.post('/api/auth/register/', credentials, format='json').status_code == 201
    assert client.post('/api/auth/login/', {**credentials, 'password': 'wrong'}, format='json').status_code == 401
    tokens = login(client, credentials['username'])
    assert client.get(GROUPS).status_code == 200

    fresh = APIClient()
    response = fresh.post('/api/auth/refresh/', {'refresh': tokens['refresh']}, format='json')
    assert response.status_code == 200
    fresh.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
    assert fresh.get(GROUPS).status_code == 200


@pytest.fixture
def account(django_user_model):
    def create(username):
        user = django_user_model.objects.create_user(username=username, password=PASSWORD)
        client = APIClient()
        login(client, username)
        return user, client
    return create


@pytest.fixture
def trip(account):
    owner, creator = account('owner')
    member, guest = account('member')
    response = creator.post(GROUPS, {'name': 'Trip'}, format='json')
    assert response.status_code == 201
    group_id = response.json()['id']
    added = creator.post(f'{GROUPS}{group_id}/members/', {'username': member.username}, format='json')
    assert added.status_code in (200, 201, 204)
    return group_id, owner, creator, member, guest


def expense(payer):
    return {'payer': payer.pk, 'amount': '12.00', 'description': 'Lunch',
            'date': '2026-01-02', 'split_type': 'equal'}


def group_ids(client):
    response = client.get(GROUPS)
    assert response.status_code == 200
    data = response.json()
    return {row['id'] for row in (data['results'] if isinstance(data, dict) else data)}


def test_group_membership_isolation(trip, account):
    group_id, owner, creator, _, member_client = trip
    outsider, other = account('outsider')
    assert group_id in group_ids(member_client)
    assert group_id not in group_ids(other)
    base = f'{GROUPS}{group_id}/'
    expenses = base + 'expenses/'
    payload = expense(owner)
    created = creator.post(expenses, payload, format='json')
    assert created.status_code == 201
    detail = f"{expenses}{created.json()['id']}/"
    assert other.get(expenses).status_code == 404
    assert other.get(detail).status_code == 404
    assert other.post(expenses, payload, format='json').status_code == 404
    assert other.get(base + 'balances/').status_code == 404
    denied = other.post(base + 'members/', {'username': outsider.username}, format='json')
    assert denied.status_code in (403, 404)
    assert group_id not in group_ids(other)


def test_only_expense_creator_can_edit_or_delete(trip):
    group_id, owner, creator, member, payer_client = trip
    url = f'{GROUPS}{group_id}/expenses/'
    created = creator.post(url, expense(member), format='json')
    assert created.status_code == 201
    assert created.json()['creator'] == owner.pk
    detail = f"{url}{created.json()['id']}/"
    assert payer_client.get(detail).status_code == 200
    change = {'description': 'Dinner'}
    assert payer_client.patch(detail, change, format='json').status_code == 403
    assert payer_client.delete(detail).status_code == 403
    assert creator.get(detail).json()['description'] == 'Lunch'
    assert creator.patch(detail, change, format='json').status_code == 200
    assert payer_client.get(detail).json()['description'] == 'Dinner'
    assert creator.delete(detail).status_code == 204
    assert creator.get(detail).status_code == 404


def test_balances_net_equal_and_custom_expenses(trip):
    group_id, owner, creator, member, guest = trip
    base = f'{GROUPS}{group_id}/'
    url = base + 'expenses/'
    assert creator.post(url, expense(owner), format='json').status_code == 201
    reimbursement = {**expense(member), 'amount': '4.25', 'split_type': 'custom',
                     'splits': [{'user': owner.pk, 'amount': '4.25'}]}
    assert guest.post(url, reimbursement, format='json').status_code == 201
    response = guest.get(base + 'balances/')
    assert response.status_code == 200
    data = response.json()
    assert {row['user_id']: row['balance'] for row in data['balances']} == {
        owner.pk: '1.75', member.pk: '-1.75',
    }
    assert data['settlements'] == [
        {'from_user_id': member.pk, 'to_user_id': owner.pk, 'amount': '1.75'},
    ]


def test_equal_split_remainder_reaches_balances(trip, account):
    group_id, owner, client, member, _ = trip
    third, _ = account('third')
    base = f'{GROUPS}{group_id}/'
    assert client.get(base + 'balances/').json()['settlements'] == []
    assert client.post(base + 'members/', {'username': third.username}, format='json').status_code == 200
    response = client.post(base + 'expenses/', {**expense(owner), 'amount': '10.00'}, format='json')
    assert response.status_code == 201
    result = client.get(base + 'balances/').json()
    assert {row['user_id']: row['balance'] for row in result['balances']} == {
        owner.pk: '6.66', member.pk: '-3.33', third.pk: '-3.33',
    }
    assert len(result['settlements']) == 2
```
