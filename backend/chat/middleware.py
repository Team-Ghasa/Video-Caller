from urllib.parse import parse_qs
from rest_framework.authtoken.models import Token
from django.contrib.auth.models import AnonymousUser
from channels.middleware.base import BaseMiddleware
from channels.db import database_sync_to_async


@database_sync_to_async
def get_user_for_token(token_key):
    if not token_key:
        return AnonymousUser()
    try:
        return Token.objects.get(key=token_key).user
    except Token.DoesNotExist:
        return AnonymousUser()


class TokenAuthMiddleware(BaseMiddleware):
    """Custom middleware that looks for a 'token' query param and sets scope['user'] accordingly.

    This allows ws URLs like: ws://host/ws/chat/<id>/?token=<token>
    """
    async def __call__(self, scope, receive, send):
        query_string = scope.get('query_string', b'').decode()
        token_key = parse_qs(query_string).get('token', [None])[0]
        scope['user'] = await get_user_for_token(token_key)
        return await super().__call__(scope, receive, send)
