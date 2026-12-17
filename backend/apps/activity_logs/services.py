from .models import ActivityLog


def log_activity(
    *,
    user=None,
    action,
    actor_type=ActivityLog.ActorType.USER,
    target_type="",
    target_id="",
    status=ActivityLog.Status.SUCCESS,
    details=None,
):
    return ActivityLog.objects.create(
        user=user,
        actor_type=actor_type,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id not in (None, "") else "",
        status=status,
        details=details or {},
    )
