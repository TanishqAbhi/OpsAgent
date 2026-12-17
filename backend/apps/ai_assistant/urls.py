from django.urls import path

from .views import (
    AIChatView,
    AISuggestionsView,
    AIUsageListView,
    ConversationDetailView,
    ConversationListView,
    SQLAssistantView,
)

urlpatterns = [
    path("chat/", AIChatView.as_view(), name="ai-chat"),
    path("sql-assistant/", SQLAssistantView.as_view(), name="ai-sql-assistant"),
    path("conversations/", ConversationListView.as_view(), name="ai-conversation-list"),
    path(
        "conversations/<int:pk>/",
        ConversationDetailView.as_view(),
        name="ai-conversation-detail",
    ),
    path("suggestions/", AISuggestionsView.as_view(), name="ai-suggestions"),
    path("usage/", AIUsageListView.as_view(), name="ai-usage"),
]
