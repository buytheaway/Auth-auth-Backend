from django.utils import timezone
from django.utils.deprecation import MiddlewareMixin

from .models import Session, User
from .security import AuthError, decode_access_token


class AnonymousUser:
    is_authenticated = False
    id = None
    role = None


class AuthMiddleware(MiddlewareMixin):
    def process_request(self, request) -> None:
        request.user = AnonymousUser()
        request.auth_error = None
        request.auth_jti = None

        header = request.META.get("HTTP_AUTHORIZATION", "")
        if not header:
            return
        if not header.startswith("Bearer "):
            request.auth_error = "invalid_header"
            return

        token = header.split(" ", 1)[1].strip()
        if not token:
            request.auth_error = "invalid_header"
            return

        try:
            payload = decode_access_token(token)
        except AuthError as exc:
            request.auth_error = exc.code
            return

        user_id = payload.get("sub")
        jti = payload.get("jti")
        if not user_id or not jti:
            request.auth_error = "invalid_token"
            return

        try:
            user = User.objects.get(id=int(user_id), is_active=True)
        except (ValueError, User.DoesNotExist):
            request.auth_error = "user_not_found"
            return

        session_exists = Session.objects.filter(
            user=user,
            jti=jti,
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).exists()
        if not session_exists:
            request.auth_error = "session_revoked"
            return

        request.user = user
        request.auth_jti = jti
