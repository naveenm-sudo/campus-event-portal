from django.templatetags.static import static

from .models import UserProfile
from .permissions import is_coordinator


def portal(request):
    """Adds the navbar avatar and the coordinator flag to every template."""
    context = {
        "nav_avatar": static("images/default-avatar.svg"),
        "user_is_coordinator": False,
    }
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        profile = UserProfile.objects.filter(user=user).first()
        if profile is not None:
            context["nav_avatar"] = profile.image_url
        context["user_is_coordinator"] = is_coordinator(user)
    return context
