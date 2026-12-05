from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Group
from .serializers import (
    AddMemberSerializer,
    GroupSerializer,
    MemberSerializer,
    RegistrationSerializer,
)


class RegisterView(generics.CreateAPIView):
    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    serializer_class = RegistrationSerializer


class GroupListCreateView(generics.ListCreateAPIView):
    serializer_class = GroupSerializer

    def get_queryset(self):
        return Group.objects.filter(members=self.request.user).prefetch_related('members').order_by('pk')

    @transaction.atomic
    def perform_create(self, serializer):
        serializer.save().members.add(self.request.user)


class AddMemberView(APIView):
    def post(self, request, group_pk):
        group = get_object_or_404(Group, pk=group_pk, members=request.user)
        serializer = AddMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member = serializer.validated_data['username']
        group.members.add(member)
        return Response(MemberSerializer(member).data)
