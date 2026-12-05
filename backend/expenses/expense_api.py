from decimal import Decimal
from functools import cached_property

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, serializers

from .models import Expense, Group, Split


class SplitSerializer(serializers.Serializer):
    user = serializers.IntegerField(source='user_id', min_value=1)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0'))


class ExpenseSerializer(serializers.ModelSerializer):
    payer = serializers.IntegerField(source='payer_id', min_value=1)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'))
    splits = SplitSerializer(many=True, required=False, allow_empty=False)
    split_type = serializers.ChoiceField(choices=('equal', 'custom'), required=False, write_only=True)

    class Meta:
        model = Expense
        fields = ('id', 'group', 'creator', 'payer', 'description', 'date', 'amount', 'split_type', 'splits')
        read_only_fields = ('id', 'group', 'creator')

    def validate(self, attrs):
        group = self.context['view'].group
        members = sorted(group.members.values_list('pk', flat=True))
        if 'payer_id' in attrs and attrs['payer_id'] not in members:
            raise serializers.ValidationError({'payer': 'Select a group member.'})

        mode = attrs.pop('split_type', None)
        rows = attrs.get('splits')
        amount = attrs.get('amount', getattr(self.instance, 'amount', None))
        if mode is None and rows is None and self.instance:
            if amount != self.instance.amount:
                raise serializers.ValidationError({'split_type': 'Specify a new split when changing amount.'})
            return attrs
        mode = mode or ('custom' if rows is not None else 'equal')
        if mode == 'equal':
            if rows is not None:
                raise serializers.ValidationError({'splits': 'Omit splits for an equal split.'})
            cents, extra = divmod(int(amount * 100), len(members))
            attrs['splits'] = [dict(user_id=user, amount=Decimal(cents + (i < extra)).scaleb(-2))
                               for i, user in enumerate(members)]
        else:
            if not rows or any('user_id' not in row or 'amount' not in row for row in rows):
                raise serializers.ValidationError({'splits': 'Supply a user and amount for each share.'})
            users = {row['user_id'] for row in rows}
            if len(users) != len(rows) or not users.issubset(members):
                raise serializers.ValidationError({'splits': 'Each user must be a distinct group member.'})
            if sum(row['amount'] for row in rows) != amount:
                raise serializers.ValidationError({'splits': 'Shares must sum to the expense amount.'})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        rows = validated_data.pop('splits')
        expense = Expense.objects.create(**validated_data)
        self.save_splits(expense, rows)
        return expense

    @staticmethod
    def save_splits(expense, rows):
        Split.objects.bulk_create([Split(expense=expense, **row) for row in rows])

    @transaction.atomic
    def update(self, instance, validated_data):
        rows = validated_data.pop('splits', None)
        instance = super().update(instance, validated_data)
        if rows is not None:
            instance.splits.all().delete()
            self.save_splits(instance, rows)
        return instance


class CreatorWritesOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        return request.method in permissions.SAFE_METHODS or obj.creator_id == request.user.pk


class GroupExpenseMixin(generics.GenericAPIView):
    serializer_class = ExpenseSerializer
    permission_classes = (permissions.IsAuthenticated, CreatorWritesOnly)

    @cached_property
    def group(self):
        return get_object_or_404(Group, pk=self.kwargs['group_pk'], members=self.request.user)

    def get_queryset(self):
        qs = Expense.objects.filter(group=self.group).order_by('-date', '-pk').prefetch_related('splits')
        return qs if self.request.method in permissions.SAFE_METHODS else qs.select_for_update()


class ExpenseListCreateView(GroupExpenseMixin, generics.ListCreateAPIView):
    @transaction.atomic
    def create(self, request, *args, **kwargs):
        _ = self.group  # Resolve membership before validating the payload.
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(group=self.group, creator=self.request.user)


class ExpenseDetailView(GroupExpenseMixin, generics.RetrieveUpdateDestroyAPIView):
    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)
