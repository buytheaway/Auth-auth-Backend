from django.db import migrations
import bcrypt


def _hash_password(password: str) -> str:
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def seed_demo(apps, schema_editor) -> None:
    Role = apps.get_model("core", "Role")
    BusinessElement = apps.get_model("core", "BusinessElement")
    AccessRoleRule = apps.get_model("core", "AccessRoleRule")
    User = apps.get_model("core", "User")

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

    def ensure_user(email: str, role_name: str, first: str, last: str, password: str) -> None:
        User.objects.get_or_create(
            email=email,
            defaults={
                "role": roles[role_name],
                "first_name": first,
                "last_name": last,
                "middle_name": "",
                "password_hash": _hash_password(password),
                "is_active": True,
            },
        )

    ensure_user("admin@example.com", "admin", "Admin", "User", "Admin123!")
    ensure_user("manager@example.com", "manager", "Manager", "User", "Manager123!")
    ensure_user("user@example.com", "user", "Demo", "User", "User123!")


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_demo, migrations.RunPython.noop),
    ]
