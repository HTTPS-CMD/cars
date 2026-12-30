from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer


class ChatConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        self.conversation_id = self.scope["url_route"]["kwargs"]["conversation_id"]
        if not user or not user.is_authenticated or not await self._is_member(user.id):
            await self.close(code=4403)
            return
        self.group = f"conv-{self.conversation_id}"
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    @database_sync_to_async
    def _is_member(self, user_id):
        from .models import ConversationParticipant

        return ConversationParticipant.objects.filter(conversation_id=self.conversation_id, user_id=user_id).exists()

    async def disconnect(self, code):
        if hasattr(self, "group"):
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        # Messages are sent via REST (validated, persisted); the socket is used for typing indicators.
        if content.get("type") == "typing":
            await self.channel_layer.group_send(self.group, {"type": "chat.typing", "user_id": self.scope["user"].id})

    async def chat_message(self, event):
        await self.send_json({"event": "message", "data": event["payload"]})

    async def chat_typing(self, event):
        if event["user_id"] != self.scope["user"].id:
            await self.send_json({"event": "typing", "data": {"user_id": event["user_id"]}})
