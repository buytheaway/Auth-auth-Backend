from __future__ import annotations

from dataclasses import dataclass

from .models import AccessRoleRule, BusinessElement, Role, User


@dataclass(frozen=True)
class PermissionCheck:
    allowed: bool
    reason: str | None = None


def is_admin(user: User) -> bool:
    return bool(user and user.is_authenticated and user.role and user.role.name == "admin")


def _get_rule(role: Role, element_code: str) -> AccessRoleRule | None:
    try:
        element = BusinessElement.objects.get(code=element_code)
        return AccessRoleRule.objects.get(role=role, element=element)
    except (BusinessElement.DoesNotExist, AccessRoleRule.DoesNotExist):
        return None


def check_access(
    user: User | None,
    element_code: str,
    action: str,
    owner_id: int | None = None,
) -> PermissionCheck:
    if not user or not getattr(user, "is_authenticated", False):
        return PermissionCheck(False, "unauthenticated")

    rule = _get_rule(user.role, element_code)
    if not rule:
        return PermissionCheck(False, "no_rule")

    if action == "create":
        return PermissionCheck(rule.create_permission, None if rule.create_permission else "denied")

    if action == "read":
        if rule.read_all_permission:
            return PermissionCheck(True)
        if rule.read_permission and owner_id is not None and owner_id == user.id:
            return PermissionCheck(True)
        return PermissionCheck(False, "denied")

    if action == "update":
        if rule.update_all_permission:
            return PermissionCheck(True)
        if rule.update_permission and owner_id is not None and owner_id == user.id:
            return PermissionCheck(True)
        return PermissionCheck(False, "denied")

    if action == "delete":
        if rule.delete_all_permission:
            return PermissionCheck(True)
        if rule.delete_permission and owner_id is not None and owner_id == user.id:
            return PermissionCheck(True)
        return PermissionCheck(False, "denied")

    return PermissionCheck(False, "unknown_action")
