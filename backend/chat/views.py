from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.db import models
from .models import ChatSession, ChatMessage, Report, Block, UserPreference
from .serializers import (
    UserSerializer, UserRegistrationSerializer, ChatSessionSerializer,
    ChatMessageSerializer, ReportSerializer, BlockSerializer, UserPreferenceSerializer
)

User = get_user_model()


class UserRegistrationView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token, created = Token.objects.get_or_create(user=user)
        return Response({
            'user': UserSerializer(user).data,
            'token': token.key
        }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def login_view(request):
    username = request.data.get('username')
    password = request.data.get('password')
    
    if username and password:
        user = authenticate(username=username, password=password)
        if user:
            token, created = Token.objects.get_or_create(user=user)
            return Response({
                'user': UserSerializer(user).data,
                'token': token.key
            })
    
    return Response({'error': 'Invalid credentials'}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def logout_view(request):
    try:
        request.user.auth_token.delete()
        return Response({'message': 'Successfully logged out'})
    except:
        return Response({'error': 'Error logging out'}, status=status.HTTP_400_BAD_REQUEST)


class UserProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class UserPreferenceView(generics.RetrieveUpdateAPIView):
    serializer_class = UserPreferenceSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        preference, created = UserPreference.objects.get_or_create(user=self.request.user)
        return preference


class ChatSessionListView(generics.ListAPIView):
    serializer_class = ChatSessionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return ChatSession.objects.filter(
            models.Q(user1=user) | models.Q(user2=user)
        ).order_by('-created_at')


class ChatSessionDetailView(generics.RetrieveAPIView):
    serializer_class = ChatSessionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return ChatSession.objects.filter(
            models.Q(user1=user) | models.Q(user2=user)
        )


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def start_matchmaking(request):
    user = request.user
    
    # End any existing waiting sessions
    ChatSession.objects.filter(
        user1=user,
        status='waiting'
    ).update(status='ended')
    
    # Create new waiting session
    session = ChatSession.objects.create(
        user1=user,
        status='waiting'
    )
    
    return Response({
        'session_id': str(session.id),
        'status': 'waiting'
    })


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def end_session(request, session_id):
    try:
        session = ChatSession.objects.get(
            id=session_id,
            user1=request.user
        ) | ChatSession.objects.get(
            id=session_id,
            user2=request.user
        )
        session.status = 'ended'
        session.ended_at = timezone.now()
        if session.started_at:
            session.duration = session.ended_at - session.started_at
        session.save()
        
        return Response({'message': 'Session ended successfully'})
    except ChatSession.DoesNotExist:
        return Response({'error': 'Session not found'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def report_user(request):
    serializer = ReportSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save(reporter=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def block_user(request):
    user_id = request.data.get('user_id')
    if not user_id:
        return Response({'error': 'user_id is required'}, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        user_to_block = User.objects.get(id=user_id)
        if user_to_block == request.user:
            return Response({'error': 'Cannot block yourself'}, status=status.HTTP_400_BAD_REQUEST)
        
        block, created = Block.objects.get_or_create(
            blocker=request.user,
            blocked_user=user_to_block
        )
        
        if created:
            return Response({'message': 'User blocked successfully'})
        else:
            return Response({'message': 'User already blocked'})
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def webrtc_config(request):
    from django.conf import settings
    return Response(settings.WEBRTC_CONFIG)
