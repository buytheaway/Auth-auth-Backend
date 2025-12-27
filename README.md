# Custom Auth/AuthZ Backend

This project implements a custom authentication and authorization system on top of Django REST Framework.
It avoids Django's built-in auth/permission stack and uses custom tables, middleware, and JWT handling.

## Data Model (Access Control Schema)

Tables and responsibilities:

- `roles`
  - Describes user roles (admin, manager, user, guest).
- `business_elements`
  - Describes application resources (users, mock_items, access_rules, etc.).
- `access_role_rules`
  - Access matrix for a role against a business element.
  - Columns: `read_permission`, `read_all_permission`, `create_permission`,
    `update_permission`, `update_all_permission`, `delete_permission`, `delete_all_permission`.
  - `_permission` means "can act on own objects"; `_all_permission` means "can act on all objects".
- `users`
  - Custom user table with `email`, `password_hash`, `role`, `is_active`, timestamps.
- `sessions`
  - JWT session registry to support logout/revocation: `jti`, `expires_at`, `revoked_at`.

## Authentication Flow

- Passwords are hashed with `bcrypt`.
- Login returns JWT token.
- The token is provided via `Authorization: Bearer <token>`.
- `core.middleware.AuthMiddleware` attaches `request.user` or returns 401 when invalid.
- Logout revokes the current session (token `jti`) in the `sessions` table.

## Authorization Flow

Authorization decisions are made by `core.permissions.check_access`.
For every resource (business element), permissions are checked based on the user's role and ownership.

Rules:
- If a request is unauthenticated: return 401.
- If authenticated but action is not allowed: return 403.

## Demo Seed Data

Seed data is applied automatically during migrations and also available via the command below.
It creates roles, business elements, access rules, and demo users:

```bash
python manage.py migrate
python manage.py seed_demo
```

Demo users (passwords shown for testing):
- admin@example.com / Admin123!
- manager@example.com / Manager123!
- user@example.com / User123!

## API Endpoints

Auth:
- `POST /api/auth/register` (first_name, last_name, middle_name, email, password, password_repeat)
- `POST /api/auth/login` (email, password)
- `POST /api/auth/logout`
- `GET /api/auth/me`
- `PATCH /api/auth/me`
- `DELETE /api/auth/me`

Access rules (admin only):
- `GET /api/access/roles`
- `GET /api/access/elements`
- `GET /api/access/rules`
- `POST /api/access/rules`
- `GET /api/access/rules/{id}`
- `PUT /api/access/rules/{id}`
- `PATCH /api/access/rules/{id}`
- `DELETE /api/access/rules/{id}`

Mock business resource:
- `GET /api/mock/items`
- `POST /api/mock/items`
- `GET /api/mock/items/{id}`
- `PUT /api/mock/items/{id}`
- `DELETE /api/mock/items/{id}`

Root page:
- `GET /` (HTML overview)

API docs:
- `GET /api/docs` (Swagger UI)
- `GET /api/redoc` (Redoc)
- `GET /api/schema` (OpenAPI schema)

## Configuration

Environment variables:
- `SECRET_KEY`
- `JWT_SECRET` (defaults to `SECRET_KEY`)
- `JWT_EXPIRES_MINUTES` (default 60)
- `PASSWORD_MIN_LENGTH` (default 8)
- `DEBUG` (default 1)
- `ALLOWED_HOSTS` (default "*")
- `DB_ENGINE` (set to `postgres` to use Postgres instead of SQLite)
- `POSTGRES_DB`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_HOST`
- `POSTGRES_PORT`

Database defaults to SQLite for local demo (`db.sqlite3`). Switch to Postgres
by setting `DB_ENGINE=postgres` and providing Postgres variables above.
