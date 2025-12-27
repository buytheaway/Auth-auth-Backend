from django.core.management.base import BaseCommand

from core.models import AccessRoleRule, BusinessElement, Role, User
from core.security import hash_password


class Command(BaseCommand):
    help = "Seed demo roles, access rules, business elements, and users."

    def handle(self, *args, **options) -> None:
        roles_data = {
            "admin": "Full access to manage rules and resources.",
            "manager": "Can read all items and manage their own.",
            "user": "Can manage only their own items.",
            "guest": "No access.",
        }
        roles = {}
        for name, description in roles_data.items():
            role, _ = Role.objects.get_or_create(name=name, defaults={"description": description})
            roles[name] = role

        elements_data = [
            ("mock_items", "Mock items", "In-memory demo objects."),
            ("access_rules", "Access rules", "Rules for authorization."),
            ("roles", "Roles", "System roles list."),
            ("elements", "Business elements", "System elements list."),
        ]
        elements = {}
        for code, name, description in elements_data:
            element, _ = BusinessElement.objects.get_or_create(
                code=code,
                defaults={"name": name, "description": description},
            )
            elements[code] = element

        def upsert_rule(role_name: str, element_code: str, **perms) -> None:
            AccessRoleRule.objects.update_or_create(
                role=roles[role_name],
                element=elements[element_code],
                defaults=perms,
            )

        full_access = {
            "read_permission": True,
            "read_all_permission": True,
            "create_permission": True,
            "update_permission": True,
            "update_all_permission": True,
            "delete_permission": True,
            "delete_all_permission": True,
        }
        own_access = {
            "read_permission": True,
            "read_all_permission": False,
            "create_permission": True,
            "update_permission": True,
            "update_all_permission": False,
            "delete_permission": True,
            "delete_all_permission": False,
        }
        manager_access = {
            "read_permission": True,
            "read_all_permission": True,
            "create_permission": True,
            "update_permission": True,
            "update_all_permission": False,
            "delete_permission": True,
            "delete_all_permission": False,
        }
        no_access = {
            "read_permission": False,
            "read_all_permission": False,
            "create_permission": False,
            "update_permission": False,
            "update_all_permission": False,
            "delete_permission": False,
            "delete_all_permission": False,
        }

        upsert_rule("admin", "mock_items", **full_access)
        upsert_rule("manager", "mock_items", **manager_access)
        upsert_rule("user", "mock_items", **own_access)
        upsert_rule("guest", "mock_items", **no_access)

        for element_code in ["access_rules", "roles", "elements"]:
            upsert_rule("admin", element_code, **full_access)
            upsert_rule("manager", element_code, **no_access)
            upsert_rule("user", element_code, **no_access)
            upsert_rule("guest", element_code, **no_access)

        admin_defaults = {
            "role": roles["admin"],
            "first_name": "Admin",
            "last_name": "User",
            "middle_name": "",
            "password_hash": hash_password("Admin123!"),
        }
        User.objects.get_or_create(
            email="admin@example.com",
            defaults=admin_defaults,
        )

        manager_defaults = {
            "role": roles["manager"],
            "first_name": "Manager",
            "last_name": "User",
            "middle_name": "",
            "password_hash": hash_password("Manager123!"),
        }
        User.objects.get_or_create(
            email="manager@example.com",
            defaults=manager_defaults,
        )

        user_defaults = {
            "role": roles["user"],
            "first_name": "Demo",
            "last_name": "User",
            "middle_name": "",
            "password_hash": hash_password("User123!"),
        }
        User.objects.get_or_create(
            email="user@example.com",
            defaults=user_defaults,
        )

        self.stdout.write(self.style.SUCCESS("Demo data seeded."))
