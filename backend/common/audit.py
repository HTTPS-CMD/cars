from .middleware import get_client_ip, get_current_request


def log_action(actor, action: str, entity=None, changes: dict | None = None, entity_type: str | None = None, entity_id=None, note: str = ""):
    """Write an immutable audit log entry. Never raises into business flow."""
    from apps.audit_logs.models import AuditLog

    request = get_current_request()
    if entity is not None:
        entity_type = entity_type or f"{entity._meta.app_label}.{entity._meta.model_name}"
        entity_id = entity_id or entity.pk
    return AuditLog.objects.create(
        actor=actor if (actor is not None and getattr(actor, "is_authenticated", False)) else None,
        action=action,
        entity_type=entity_type or "",
        entity_id=str(entity_id or ""),
        changes=changes or {},
        ip_address=get_client_ip(request),
        user_agent=(request.META.get("HTTP_USER_AGENT", "")[:255] if request else ""),
        note=note,
    )
