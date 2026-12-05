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


def settle_balances(balances):
    """Match the largest outstanding debt and credit, breaking ties by user ID."""
    if sum(balances.values()) != 0:
        raise ValueError('Balances must sum to zero.')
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
