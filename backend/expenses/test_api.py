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
