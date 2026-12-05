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
