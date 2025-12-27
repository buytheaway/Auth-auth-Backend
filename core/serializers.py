from rest_framework import serializers

from .models import AccessRoleRule, BusinessElement, Role, User


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["id", "name", "description"]


class BusinessElementSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessElement
        fields = ["id", "code", "name", "description"]


class AccessRoleRuleSerializer(serializers.ModelSerializer):
    role_name = serializers.CharField(source="role.name", read_only=True)
    element_code = serializers.CharField(source="element.code", read_only=True)

    class Meta:
        model = AccessRoleRule
        fields = [
            "id",
            "role",
            "role_name",
            "element",
            "element_code",
            "read_permission",
            "read_all_permission",
            "create_permission",
            "update_permission",
            "update_all_permission",
            "delete_permission",
            "delete_all_permission",
        ]


class UserSerializer(serializers.ModelSerializer):
    role_name = serializers.CharField(source="role.name", read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "first_name",
            "last_name",
            "middle_name",
            "email",
            "role",
            "role_name",
            "is_active",
            "created_at",
            "updated_at",
            "deleted_at",
            "last_login_at",
        ]
