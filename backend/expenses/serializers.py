from django.contrib.auth import password_validation
from django.contrib.auth.models import User
from rest_framework import serializers

from .models import Group


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta:
        model = User
        fields = ('id', 'username', 'password')

    def validate(self, attrs):
        password_validation.validate_password(attrs['password'], User(username=attrs['username']))
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class MemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username')


class GroupSerializer(serializers.ModelSerializer):
    members = MemberSerializer(many=True, read_only=True)

    class Meta:
        model = Group
        fields = ('id', 'name', 'members', 'created_at')


class AddMemberSerializer(serializers.Serializer):
    username = serializers.SlugRelatedField(slug_field='username', queryset=User.objects.all())
