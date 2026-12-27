from apps.core.models import AuditEvent


def record(action, entity, entity_id="", actor=None, **metadata):
    """Write an audit row. Call inside the same transaction as the change it describes.

    Never pass secrets, passwords, full phone numbers or card data in metadata.
    """
    return AuditEvent.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        entity_type=entity,
        entity_id=str(entity_id or ""),
        metadata=metadata,
    )
