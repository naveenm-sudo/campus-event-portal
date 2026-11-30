"""Role helpers shared by views, templates and the admin."""

COORDINATOR_GROUP = "Coordinators"


def is_coordinator(user):
    """Superusers and members of the 'Coordinators' group manage every workshop."""
    if not user.is_authenticated:
        return False
    return user.is_superuser or user.groups.filter(name=COORDINATOR_GROUP).exists()


def can_manage_workshop(user, workshop):
    """A workshop can be edited or deleted by its creator or by a coordinator."""
    if not user.is_authenticated:
        return False
    return workshop.created_by_id == user.id or is_coordinator(user)
