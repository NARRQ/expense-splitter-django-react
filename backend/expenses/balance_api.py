from django.http import JsonResponse
from rest_framework.decorators import api_view

from .models import Expense, Group
from .services import SettlementLimitExceeded, calculate_settlement


@api_view(['GET'])
def group_balances(request, group_id):
    group = Group.objects.filter(pk=group_id, members=request.user).first()
    if group is None:
        return JsonResponse({'detail': 'Group not found.'}, status=404)

    expenses = Expense.objects.filter(group=group).prefetch_related('splits')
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
