from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .models import Message
from django.utils import timezone
import json


class ChatConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.room_name = "chatroom"

        await self.channel_layer.group_add(
            self.room_name,
            self.channel_name
        )

        await self.accept()

        # Send chat history to the newly connected user
        messages = await self.get_messages()

        for msg in messages:
            reply_data = None
            if msg.reply_to and not msg.reply_to.is_deleted:
                reply_data = {
                    "id": msg.reply_to.id,
                    "username": msg.reply_to.username,
                    "message": msg.reply_to.message,
                }

            await self.send(
                text_data=json.dumps({
                    "type": "chat_message",
                    "id": msg.id,
                    "username": msg.username,
                    "message": msg.message if not msg.is_deleted else "",
                    "is_deleted": msg.is_deleted,
                    "is_edited": msg.is_edited,
                    "reply_to": reply_data,
                    "timestamp": timezone.localtime(msg.timestamp).strftime("%H:%M")
                })
            )

    async def disconnect(self, close_code):
        await self.channel_layer.group_send(
            self.room_name,
            {
                "type": "chat_message",
                "id": None,
                "username": "System",
                "message": "A user left the chat",
                "is_deleted": False,
                "is_edited": False,
                "reply_to": None,
                "timestamp": timezone.now().strftime("%H:%M"),
            }
        )

        await self.channel_layer.group_discard(
            self.room_name,
            self.channel_name
        )

    async def receive(self, text_data):
        data = json.loads(text_data)
        action = data.get("action", "send")

        if action == "send":
            username = data["username"]
            message = data["message"]
            reply_to_id = data.get("reply_to_id")

            msg = await self.save_message(username, message, reply_to_id)
            reply_data = None

            if reply_to_id:
                reply_msg = await self.get_message_by_id(reply_to_id)
                if reply_msg and not reply_msg.is_deleted:
                    reply_data = {
                        "id": reply_msg.id,
                        "username": reply_msg.username,
                        "message": reply_msg.message,
                    }

            await self.channel_layer.group_send(
                self.room_name,
                {
                    "type": "chat_message",
                    "id": msg.id,
                    "username": username,
                    "message": message,
                    "is_deleted": False,
                    "is_edited": False,
                    "reply_to": reply_data,
                    "timestamp": timezone.localtime(msg.timestamp).strftime("%H:%M")
                }
            )

        elif action == "edit":
            msg_id = data["id"]
            new_message = data["message"]
            requesting_user = data["username"]

            success = await self._edit_message_db(msg_id, new_message, requesting_user)
            if success:
                await self.channel_layer.group_send(
                    self.room_name,
                    {
                        "type": "edit_message",
                        "id": msg_id,
                        "message": new_message,
                    }
                )

        elif action == "delete":
            msg_id = data["id"]
            requesting_user = data["username"]

            success = await self._delete_message_db(msg_id, requesting_user)
            if success:
                await self.channel_layer.group_send(
                    self.room_name,
                    {
                        "type": "delete_message",
                        "id": msg_id,
                    }
                )

    async def chat_message(self, event):
        await self.send(
            text_data=json.dumps({
                "type": "chat_message",
                "id": event["id"],
                "username": event["username"],
                "message": event["message"],
                "is_deleted": event.get("is_deleted", False),
                "is_edited": event.get("is_edited", False),
                "reply_to": event.get("reply_to"),
                "timestamp": event.get("timestamp", ""),
            })
        )

    async def edit_message(self, event):
        await self.send(
            text_data=json.dumps({
                "type": "edit_message",
                "id": event["id"],
                "message": event["message"],
            })
        )

    async def delete_message(self, event):
        await self.send(
            text_data=json.dumps({
                "type": "delete_message",
                "id": event["id"],
            })
        )

    # ── DB helpers ──────────────────────────────────────────────

    @database_sync_to_async
    def save_message(self, username, message, reply_to_id=None):
        return Message.objects.create(
            username=username,
            message=message,
            reply_to_id=reply_to_id,
        )

    @database_sync_to_async
    def get_messages(self):
        return list(
            Message.objects.select_related("reply_to")
            .all()
            .order_by("timestamp")
        )

    @database_sync_to_async
    def get_message_by_id(self, msg_id):
        try:
            return Message.objects.get(id=msg_id)
        except Message.DoesNotExist:
            return None

    @database_sync_to_async
    def _edit_message_db(self, msg_id, new_message, requesting_user):
        try:
            msg = Message.objects.get(id=msg_id, username=requesting_user)
            msg.message = new_message
            msg.is_edited = True
            msg.edited_at = timezone.now()
            msg.save()
            return True
        except Message.DoesNotExist:
            return False

    @database_sync_to_async
    def _delete_message_db(self, msg_id, requesting_user):
        try:
            msg = Message.objects.get(id=msg_id, username=requesting_user)
            msg.is_deleted = True
            msg.save()
            return True
        except Message.DoesNotExist:
            return False