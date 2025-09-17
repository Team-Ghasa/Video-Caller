import json
import asyncio
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from .models import ChatSession, UserPreference, Block
from django.utils import timezone
import uuid
from urllib.parse import parse_qs
from rest_framework.authtoken.models import Token
from django.contrib.auth.models import AnonymousUser

User = get_user_model()


class MatchmakingConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        # Extract token from query string
        query_string = self.scope.get('query_string', b'').decode()
        token_key = parse_qs(query_string).get('token', [None])[0]
        self.user = await self.get_user_from_token(token_key)
        if not self.user or self.user.is_anonymous:
            await self.close()
            return
        
        self.matchmaking_group = "matchmaking"
        await self.channel_layer.group_add(
            self.matchmaking_group,
            self.channel_name
        )
        await self.accept()
        
        # Mark user as online
        await self.update_user_status(True)
        
        # Start matchmaking
        await self.start_matchmaking()

    async def disconnect(self, close_code):
        try:
            if hasattr(self, 'user') and not self.user.is_anonymous:
                # Timeout DB update to 2 seconds
                try:
                    await asyncio.wait_for(self.update_user_status(False), timeout=2)
                except asyncio.TimeoutError:
                    pass  # Optionally log slow DB
                await self.channel_layer.group_discard(
                    self.matchmaking_group,
                    self.channel_name
                )
        except Exception:
            pass  # Optionally log error

    async def receive(self, text_data):
        data = json.loads(text_data)
        message_type = data.get('type')
        
        if message_type == 'start_matchmaking':
            await self.start_matchmaking()
        elif message_type == 'stop_matchmaking':
            await self.stop_matchmaking()
        elif message_type == 'skip_user':
            await self.skip_user(data.get('user_id'))

    async def start_matchmaking(self):
        # Find a suitable match
        match = await self.find_match()
        if match:
            # Create chat session
            session = await self.create_chat_session(match)
            await self.send_match_found(session, match)
        else:
            await self.send_waiting_message()

    async def find_match(self):
        # Get user preferences
        preferences = await self.get_user_preferences()
        
        # Find waiting users with compatible preferences
        waiting_users = await self.get_waiting_users()
        
        for user in waiting_users:
            if await self.is_compatible_match(user, preferences):
                return user
        
        return None

    @database_sync_to_async
    def get_user_preferences(self):
        try:
            return UserPreference.objects.get(user=self.user)
        except UserPreference.DoesNotExist:
            return UserPreference.objects.create(
                user=self.user,
                preferred_gender=None,
                min_age=18,
                max_age=99,
                allow_same_gender=True
            )

    @database_sync_to_async
    def get_waiting_users(self):
        # Get users who are online and not in an active session
        active_sessions = ChatSession.objects.filter(
            status__in=['active', 'waiting']
        ).values_list('user1_id', 'user2_id')
        
        active_user_ids = set()
        for session in active_sessions:
            if session[0]:
                active_user_ids.add(session[0])
            if session[1]:
                active_user_ids.add(session[1])
        
        return User.objects.filter(
            is_online=True,
            gender__in=self.get_preferred_genders()
        ).exclude(
            id__in=active_user_ids
        ).exclude(id=self.user.id)[:10]

    def get_preferred_genders(self):
        # Default to opposite gender matching
        if self.user.gender == 'M':
            return ['F', 'O']
        elif self.user.gender == 'F':
            return ['M', 'O']
        else:
            return ['M', 'F', 'O']

    @database_sync_to_async
    def is_compatible_match(self, other_user, preferences):
        # Check if users have blocked each other
        if Block.objects.filter(
            blocker=self.user,
            blocked_user=other_user
        ).exists() or Block.objects.filter(
            blocker=other_user,
            blocked_user=self.user
        ).exists():
            return False
        
        # Check age preferences
        if other_user.age:
            if other_user.age < preferences.min_age or other_user.age > preferences.max_age:
                return False
        
        # Check gender preferences
        if preferences.preferred_gender and preferences.preferred_gender != other_user.gender:
            if not preferences.allow_same_gender and preferences.preferred_gender == other_user.gender:
                return False
        
        return True

    @database_sync_to_async
    def create_chat_session(self, matched_user):
        # End any existing waiting sessions
        ChatSession.objects.filter(
            user1=self.user,
            status='waiting'
        ).update(status='ended')
        
        session = ChatSession.objects.create(
            user1=self.user,
            user2=matched_user,
            status='active',
            started_at=timezone.now()
        )
        return session

    async def send_match_found(self, session, matched_user):
        await self.send(text_data=json.dumps({
            'type': 'match_found',
            'session_id': str(session.id),
            'matched_user': {
                'id': matched_user.id,
                'username': matched_user.username,
                'gender': matched_user.gender,
                'age': matched_user.age,
                'profile_picture': matched_user.profile_picture,
            }
        }))

    async def send_waiting_message(self):
        await self.send(text_data=json.dumps({
            'type': 'waiting_for_match',
            'message': 'Looking for a match...'
        }))

    @database_sync_to_async
    def update_user_status(self, is_online):
        User.objects.filter(id=self.user.id).update(
            is_online=is_online,
            last_seen=timezone.now()
        )

    @database_sync_to_async
    def get_user_from_token(self, token_key):
        if not token_key:
            return AnonymousUser()
        try:
            return Token.objects.get(key=token_key).user
        except Token.DoesNotExist:
            return AnonymousUser()


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.session_id = self.scope['url_route']['kwargs']['session_id']
        self.user = self.scope["user"]
        
        if self.user.is_anonymous:
            await self.close()
            return
        
        # Verify user is part of this session
        session = await self.get_session()
        if not session or (session.user1 != self.user and session.user2 != self.user):
            await self.close()
            return
        
        self.session_group = f"chat_{self.session_id}"
        await self.channel_layer.group_add(
            self.session_group,
            self.channel_name
        )
        await self.accept()

    async def disconnect(self, close_code):
        try:
            await asyncio.wait_for(
                self.channel_layer.group_discard(
                    self.session_group,
                    self.channel_name
                ), timeout=2
            )
        except asyncio.TimeoutError:
            pass  # Optionally log slow group discard
        except Exception:
            pass  # Optionally log error

    async def receive(self, text_data):
        data = json.loads(text_data)
        message_type = data.get('type')
        
        if message_type == 'chat_message':
            await self.handle_chat_message(data)
        elif message_type == 'webrtc_signal':
            await self.handle_webrtc_signal(data)
        elif message_type == 'end_session':
            await self.handle_end_session()
        elif message_type == 'report_user':
            await self.handle_report_user(data)

    async def handle_chat_message(self, data):
        message = data.get('message', '').strip()
        if not message:
            return
        
        # Save message to database
        await self.save_message(message)
        
        # Send message to group
        await self.channel_layer.group_send(
            self.session_group,
            {
                'type': 'chat_message',
                'message': message,
                'sender': self.user.username,
                'timestamp': timezone.now().isoformat(),
            }
        )

    async def handle_webrtc_signal(self, data):
        # Forward WebRTC signaling to other user
        await self.channel_layer.group_send(
            self.session_group,
            {
                'type': 'webrtc_signal',
                'signal': data.get('signal'),
                'sender': self.user.username,
            }
        )

    async def handle_end_session(self):
        await self.end_session()
        await self.channel_layer.group_send(
            self.session_group,
            {
                'type': 'session_ended',
                'message': 'Session ended by user',
            }
        )

    async def handle_report_user(self, data):
        report_type = data.get('report_type')
        description = data.get('description', '')
        
        await self.create_report(report_type, description)
        
        await self.send(text_data=json.dumps({
            'type': 'report_submitted',
            'message': 'Report submitted successfully'
        }))

    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'chat_message',
            'message': event['message'],
            'sender': event['sender'],
            'timestamp': event['timestamp'],
        }))

    async def webrtc_signal(self, event):
        # Don't send signal back to sender
        if event['sender'] != self.user.username:
            await self.send(text_data=json.dumps({
                'type': 'webrtc_signal',
                'signal': event['signal'],
            }))

    async def session_ended(self, event):
        await self.send(text_data=json.dumps({
            'type': 'session_ended',
            'message': event['message'],
        }))

    @database_sync_to_async
    def get_session(self):
        try:
            return ChatSession.objects.get(id=self.session_id)
        except ChatSession.DoesNotExist:
            return None

    @database_sync_to_async
    def save_message(self, message):
        session = ChatSession.objects.get(id=self.session_id)
        from .models import ChatMessage
        ChatMessage.objects.create(
            session=session,
            sender=self.user,
            message=message
        )

    @database_sync_to_async
    def end_session(self):
        session = ChatSession.objects.get(id=self.session_id)
        session.status = 'ended'
        session.ended_at = timezone.now()
        if session.started_at:
            session.duration = session.ended_at - session.started_at
        session.save()

    @database_sync_to_async
    def create_report(self, report_type, description):
        session = ChatSession.objects.get(id=self.session_id)
        other_user = session.user2 if session.user1 == self.user else session.user1
        
        from .models import Report
        Report.objects.create(
            reporter=self.user,
            reported_user=other_user,
            session=session,
            report_type=report_type,
            description=description
        )
