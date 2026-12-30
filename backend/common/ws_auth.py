from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache


@database_sync_to_async
def _user_from_ticket(ticket: str):
    from django.contrib.auth import get_user_model

    key = f"wsticket:{ticket}"
    user_id = cache.get(key)
    # delete() reports whether *this* call removed the key, which makes the ticket strictly single-use even under concurrent connects.
    if not user_id or not cache.delete(key):
        return AnonymousUser()
    user = get_user_model().objects.filter(pk=user_id, is_active=True).first()
    return user or AnonymousUser()


class TicketAuthMiddleware(BaseMiddleware):
    """Authenticates websocket connections with `?ticket=<single-use ticket from POST /auth/ws-ticket/>`.

    Access tokens are deliberately NOT accepted in the query string: URLs end up in logs and browser history.
    """

    async def __call__(self, scope, receive, send):
        params = parse_qs(scope.get("query_string", b"").decode())
        ticket = (params.get("ticket") or [None])[0]
        scope["user"] = await _user_from_ticket(ticket) if ticket else AnonymousUser()
        return await super().__call__(scope, receive, send)
