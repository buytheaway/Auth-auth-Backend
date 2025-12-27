from typing import Any

from django.conf import settings
from django.db import IntegrityError
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .mock_data import MOCK_ITEMS, next_mock_id
from .models import AccessRoleRule, BusinessElement, Role, Session, User
from .permissions import check_access, is_admin
from .security import create_access_token, hash_password, verify_password
from .serializers import (
    AccessRoleRuleSerializer,
    BusinessElementSerializer,
    RoleSerializer,
    UserSerializer,
)


def _unauthorized(detail: str = "Unauthorized") -> Response:
    return Response({"detail": detail}, status=status.HTTP_401_UNAUTHORIZED)


def _forbidden(detail: str = "Forbidden") -> Response:
    return Response({"detail": detail}, status=status.HTTP_403_FORBIDDEN)


def require_auth(request) -> Response | None:
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        detail = getattr(request, "auth_error", None) or "Unauthorized"
        return _unauthorized(detail)
    return None


def require_admin(request) -> Response | None:
    response = require_auth(request)
    if response:
        return response
    if not is_admin(request.user):
        return _forbidden()
    return None


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _get_ip(request) -> str | None:
    return request.META.get("REMOTE_ADDR")


def _validate_password(password: str) -> str | None:
    if len(password) < settings.PASSWORD_MIN_LENGTH:
        return f"Password must be at least {settings.PASSWORD_MIN_LENGTH} characters"
    return None


class RegisterView(APIView):
    def post(self, request) -> Response:
        data = request.data or {}
        first_name = (data.get("first_name") or "").strip()
        last_name = (data.get("last_name") or "").strip()
        middle_name = (data.get("middle_name") or "").strip()
        email = _normalize_email(data.get("email") or "")
        password = data.get("password") or ""
        password_repeat = data.get("password_repeat") or ""

        if not first_name or not last_name or not email or not password:
            return Response(
                {"detail": "first_name, last_name, email, password are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if password != password_repeat:
            return Response(
                {"detail": "passwords_do_not_match"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        password_error = _validate_password(password)
        if password_error:
            return Response({"detail": password_error}, status=status.HTTP_400_BAD_REQUEST)

        if User.objects.filter(email=email).exists():
            return Response(
                {"detail": "email_already_registered"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        role, _ = Role.objects.get_or_create(name="user", defaults={"description": "Default user"})

        user = User.objects.create(
            role=role,
            first_name=first_name,
            last_name=last_name,
            middle_name=middle_name,
            email=email,
            password_hash=hash_password(password),
        )
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    def post(self, request) -> Response:
        data = request.data or {}
        email = _normalize_email(data.get("email") or "")
        password = data.get("password") or ""

        if not email or not password:
            return Response(
                {"detail": "email_and_password_required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return _unauthorized("invalid_credentials")

        if not user.is_active:
            return _unauthorized("inactive_user")

        if not verify_password(password, user.password_hash):
            return _unauthorized("invalid_credentials")

        token, jti, expires_at = create_access_token(user.id)
        Session.objects.create(
            user=user,
            jti=jti,
            expires_at=expires_at,
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:255],
            ip_address=_get_ip(request),
        )
        user.last_login_at = timezone.now()
        user.save(update_fields=["last_login_at"])

        return Response(
            {
                "access_token": token,
                "token_type": "Bearer",
                "expires_at": expires_at,
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    def post(self, request) -> Response:
        response = require_auth(request)
        if response:
            return response

        jti = getattr(request, "auth_jti", None)
        if not jti:
            return _unauthorized("missing_session")

        Session.objects.filter(user=request.user, jti=jti, revoked_at__isnull=True).update(
            revoked_at=timezone.now()
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    def get(self, request) -> Response:
        response = require_auth(request)
        if response:
            return response
        return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)

    def patch(self, request) -> Response:
        response = require_auth(request)
        if response:
            return response

        data = request.data or {}
        user = request.user
        fields_to_update: list[str] = []

        for field in ["first_name", "last_name", "middle_name"]:
            if field in data:
                value = (data.get(field) or "").strip()
                setattr(user, field, value)
                fields_to_update.append(field)

        if "email" in data:
            email = _normalize_email(data.get("email") or "")
            if not email:
                return Response({"detail": "email_required"}, status=status.HTTP_400_BAD_REQUEST)
            if User.objects.filter(email=email).exclude(id=user.id).exists():
                return Response(
                    {"detail": "email_already_registered"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user.email = email
            fields_to_update.append("email")

        if "password" in data:
            password = data.get("password") or ""
            password_repeat = data.get("password_repeat") or ""
            if password != password_repeat:
                return Response(
                    {"detail": "passwords_do_not_match"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            password_error = _validate_password(password)
            if password_error:
                return Response(
                    {"detail": password_error},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user.password_hash = hash_password(password)
            fields_to_update.append("password_hash")

        if fields_to_update:
            user.save(update_fields=fields_to_update)

        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)

    def delete(self, request) -> Response:
        response = require_auth(request)
        if response:
            return response

        user = request.user
        user.is_active = False
        user.deleted_at = timezone.now()
        user.save(update_fields=["is_active", "deleted_at"])

        Session.objects.filter(user=user, revoked_at__isnull=True).update(
            revoked_at=timezone.now()
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class RoleListView(APIView):
    def get(self, request) -> Response:
        response = require_admin(request)
        if response:
            return response
        roles = Role.objects.all().order_by("id")
        return Response(RoleSerializer(roles, many=True).data, status=status.HTTP_200_OK)


class BusinessElementListView(APIView):
    def get(self, request) -> Response:
        response = require_admin(request)
        if response:
            return response
        elements = BusinessElement.objects.all().order_by("id")
        return Response(
            BusinessElementSerializer(elements, many=True).data,
            status=status.HTTP_200_OK,
        )


class AccessRuleListCreateView(APIView):
    def get(self, request) -> Response:
        response = require_admin(request)
        if response:
            return response
        rules = AccessRoleRule.objects.all().select_related("role", "element").order_by("id")
        return Response(AccessRoleRuleSerializer(rules, many=True).data, status=status.HTTP_200_OK)

    def post(self, request) -> Response:
        response = require_admin(request)
        if response:
            return response
        serializer = AccessRoleRuleSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        try:
            rule = serializer.save()
        except IntegrityError:
            return Response(
                {"detail": "rule_already_exists"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(AccessRoleRuleSerializer(rule).data, status=status.HTTP_201_CREATED)


class AccessRuleDetailView(APIView):
    def get(self, request, rule_id: int) -> Response:
        response = require_admin(request)
        if response:
            return response
        try:
            rule = AccessRoleRule.objects.get(id=rule_id)
        except AccessRoleRule.DoesNotExist:
            return Response({"detail": "not_found"}, status=status.HTTP_404_NOT_FOUND)
        return Response(AccessRoleRuleSerializer(rule).data, status=status.HTTP_200_OK)

    def put(self, request, rule_id: int) -> Response:
        response = require_admin(request)
        if response:
            return response
        try:
            rule = AccessRoleRule.objects.get(id=rule_id)
        except AccessRoleRule.DoesNotExist:
            return Response({"detail": "not_found"}, status=status.HTTP_404_NOT_FOUND)
        serializer = AccessRoleRuleSerializer(rule, data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        rule = serializer.save()
        return Response(AccessRoleRuleSerializer(rule).data, status=status.HTTP_200_OK)

    def patch(self, request, rule_id: int) -> Response:
        response = require_admin(request)
        if response:
            return response
        try:
            rule = AccessRoleRule.objects.get(id=rule_id)
        except AccessRoleRule.DoesNotExist:
            return Response({"detail": "not_found"}, status=status.HTTP_404_NOT_FOUND)
        serializer = AccessRoleRuleSerializer(rule, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        rule = serializer.save()
        return Response(AccessRoleRuleSerializer(rule).data, status=status.HTTP_200_OK)

    def delete(self, request, rule_id: int) -> Response:
        response = require_admin(request)
        if response:
            return response
        deleted, _ = AccessRoleRule.objects.filter(id=rule_id).delete()
        if not deleted:
            return Response({"detail": "not_found"}, status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MockItemListView(APIView):
    element_code = "mock_items"

    def get(self, request) -> Response:
        response = require_auth(request)
        if response:
            return response

        can_read_all = check_access(request.user, self.element_code, "read").allowed
        if can_read_all:
            items = MOCK_ITEMS
        else:
            can_read_own = check_access(
                request.user, self.element_code, "read", owner_id=request.user.id
            ).allowed
            if not can_read_own:
                return _forbidden()
            items = [item for item in MOCK_ITEMS if item["owner_id"] == request.user.id]

        return Response(items, status=status.HTTP_200_OK)

    def post(self, request) -> Response:
        response = require_auth(request)
        if response:
            return response

        permission = check_access(request.user, self.element_code, "create")
        if not permission.allowed:
            return _forbidden()

        data = request.data or {}
        name = (data.get("name") or "").strip()
        if not name:
            return Response({"detail": "name_required"}, status=status.HTTP_400_BAD_REQUEST)

        item = {"id": next_mock_id(), "name": name, "owner_id": request.user.id}
        MOCK_ITEMS.append(item)
        return Response(item, status=status.HTTP_201_CREATED)


class MockItemDetailView(APIView):
    element_code = "mock_items"

    def _get_item(self, item_id: int) -> dict[str, Any] | None:
        for item in MOCK_ITEMS:
            if item["id"] == item_id:
                return item
        return None

    def get(self, request, item_id: int) -> Response:
        response = require_auth(request)
        if response:
            return response

        item = self._get_item(item_id)
        if not item:
            return Response({"detail": "not_found"}, status=status.HTTP_404_NOT_FOUND)

        permission = check_access(request.user, self.element_code, "read", owner_id=item["owner_id"])
        if not permission.allowed:
            return _forbidden()
        return Response(item, status=status.HTTP_200_OK)

    def put(self, request, item_id: int) -> Response:
        response = require_auth(request)
        if response:
            return response

        item = self._get_item(item_id)
        if not item:
            return Response({"detail": "not_found"}, status=status.HTTP_404_NOT_FOUND)

        permission = check_access(
            request.user, self.element_code, "update", owner_id=item["owner_id"]
        )
        if not permission.allowed:
            return _forbidden()

        data = request.data or {}
        name = (data.get("name") or "").strip()
        if not name:
            return Response({"detail": "name_required"}, status=status.HTTP_400_BAD_REQUEST)
        item["name"] = name
        return Response(item, status=status.HTTP_200_OK)

    def delete(self, request, item_id: int) -> Response:
        response = require_auth(request)
        if response:
            return response

        item = self._get_item(item_id)
        if not item:
            return Response({"detail": "not_found"}, status=status.HTTP_404_NOT_FOUND)

        permission = check_access(
            request.user, self.element_code, "delete", owner_id=item["owner_id"]
        )
        if not permission.allowed:
            return _forbidden()

        MOCK_ITEMS.remove(item)
        return Response(status=status.HTTP_204_NO_CONTENT)


@require_GET
def root_page(request):
    context = {
        "project_name": "Custom Auth/AuthZ Backend",
        "status": "Online",
        "environment": "Development" if settings.DEBUG else "Production",
    }
    return render(request, "core/index.html", context)
