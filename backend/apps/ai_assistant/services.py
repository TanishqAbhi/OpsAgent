from django.conf import settings
from django.shortcuts import get_object_or_404

from apps.activity_logs.models import ActivityLog
from apps.activity_logs.services import log_activity

from .agent import run_business_agent
from .llm import LLMConfigurationError, LLMExecutionError
from .models import AIUsageLog, ChatMessage, Conversation


SUGGESTED_QUESTIONS = [
    "Show me this month's total sales.",
    "Which product generated the highest revenue?",
    "Show customers with pending payments.",
    "Identify customers who have not purchased in the last 60 days.",
    "Generate a monthly sales report.",
    "Create a follow-up task for customer Rahul regarding the pending payment.",
    "Show the performance of each employee.",
    "Summarize the company's business performance.",
]


def handle_chat_message(user, message_text, conversation_id=None):
    if conversation_id:
        conversation = get_object_or_404(Conversation, pk=conversation_id, user=user)
    else:
        conversation = Conversation.objects.create(
            user=user,
            title=message_text.strip()[:80] or "New Conversation",
        )

    recent_history = list(
        conversation.messages.order_by("-created_at")[:12]
    )
    recent_history.reverse()

    try:
        agent_result = run_business_agent(
            user=user,
            user_message=message_text,
            history_messages=recent_history,
        )
    except (LLMConfigurationError, LLMExecutionError) as exc:
        provider = getattr(settings, "AI_PROVIDER", "gemini")
        model_name = (
            getattr(settings, "GEMINI_MODEL", "gemini-3.5-flash-lite")
            if provider == "gemini"
            else getattr(settings, "OPENAI_MODEL", "gpt-4o-mini")
        )
        AIUsageLog.objects.create(
            user=user,
            conversation=conversation,
            provider=provider,
            model_name=model_name,
            endpoint="chat",
            status=AIUsageLog.Status.FAILED,
            error_message=str(exc),
        )
        log_activity(
            user=user,
            actor_type=ActivityLog.ActorType.AI_AGENT,
            action="ai_chat_failed",
            target_type="conversation",
            target_id=conversation.id,
            status=ActivityLog.Status.FAILED,
            details={"error": str(exc)},
        )
        raise

    user_msg = ChatMessage.objects.create(
        conversation=conversation,
        role=ChatMessage.Role.USER,
        content=message_text,
    )
    assistant_msg = ChatMessage.objects.create(
        conversation=conversation,
        role=ChatMessage.Role.ASSISTANT,
        content=agent_result["reply"],
        tools_used=agent_result["tools_used"],
        structured_data=agent_result["structured_data"],
    )
    conversation.save(update_fields=["updated_at"])

    usage = agent_result["token_usage"]
    AIUsageLog.objects.create(
        user=user,
        conversation=conversation,
        provider=agent_result["provider"],
        model_name=agent_result["model_name"],
        endpoint="chat",
        prompt_tokens=usage["prompt_tokens"],
        completion_tokens=usage["completion_tokens"],
        total_tokens=usage["total_tokens"],
        status=AIUsageLog.Status.SUCCESS,
    )

    log_activity(
        user=user,
        actor_type=ActivityLog.ActorType.AI_AGENT,
        action="ai_chat_completed",
        target_type="conversation",
        target_id=conversation.id,
        status=ActivityLog.Status.SUCCESS,
        details={
            "tools_used": [t["tool"] for t in agent_result["tools_used"]],
            "total_tokens": usage["total_tokens"],
        },
    )

    return {
        "conversation_id": conversation.id,
        "conversation_title": conversation.title,
        "user_message_id": user_msg.id,
        "assistant_message_id": assistant_msg.id,
        "reply": agent_result["reply"],
        "tools_used": agent_result["tools_used"],
        "structured_data": agent_result["structured_data"],
        "token_usage": usage,
    }
