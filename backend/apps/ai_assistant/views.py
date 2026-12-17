from django.db.models import Count
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.permissions import IsEmployeeOrAdmin

from .llm import LLMConfigurationError, LLMExecutionError, LLMRateLimitError
from .models import AIUsageLog, Conversation
from .serializers import (
    AIUsageLogSerializer,
    ChatRequestSerializer,
    ConversationDetailSerializer,
    ConversationListSerializer,
    SQLAssistantRequestSerializer,
)
from .services import SUGGESTED_QUESTIONS, handle_chat_message
from .sql_assistant import SQLValidationError, run_sql_assistant


class ConversationListView(generics.ListAPIView):
    permission_classes = [IsEmployeeOrAdmin]
    serializer_class = ConversationListSerializer

    def get_queryset(self):
        return (
            Conversation.objects.filter(user=self.request.user)
            .annotate(message_count=Count("messages"))
            .order_by("-updated_at")
        )


class ConversationDetailView(generics.RetrieveDestroyAPIView):
    permission_classes = [IsEmployeeOrAdmin]
    serializer_class = ConversationDetailSerializer

    def get_queryset(self):
        return Conversation.objects.filter(user=self.request.user).prefetch_related(
            "messages"
        )


class AIChatView(APIView):
    permission_classes = [IsEmployeeOrAdmin]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai_chat"

    def post(self, request):
        serializer = ChatRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            result = handle_chat_message(
                user=request.user,
                message_text=serializer.validated_data["message"],
                conversation_id=serializer.validated_data.get("conversation_id"),
            )
            return Response(result, status=status.HTTP_200_OK)
        except LLMConfigurationError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except LLMRateLimitError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        except LLMExecutionError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )


class SQLAssistantView(APIView):
    permission_classes = [IsEmployeeOrAdmin]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai_chat"

    def post(self, request):
        serializer = SQLAssistantRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            result = run_sql_assistant(
                question=serializer.validated_data["question"],
                user=request.user,
            )
            return Response(result, status=status.HTTP_200_OK)
        except SQLValidationError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except LLMConfigurationError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except LLMRateLimitError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        except LLMExecutionError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )


class AISuggestionsView(APIView):
    permission_classes = [IsEmployeeOrAdmin]

    def get(self, request):
        return Response({"suggestions": SUGGESTED_QUESTIONS})


class AIUsageListView(generics.ListAPIView):
    permission_classes = [IsEmployeeOrAdmin]
    serializer_class = AIUsageLogSerializer

    def get_queryset(self):
        if self.request.user.is_admin_role:
            return AIUsageLog.objects.all()
        return AIUsageLog.objects.filter(user=self.request.user)
