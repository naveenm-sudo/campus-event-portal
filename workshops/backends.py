from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q


class EmailOrUsernameBackend(ModelBackend):
    """Authenticate with a username OR an email address (case-insensitive)."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        user_model = get_user_model()
        if username is None:
            username = kwargs.get(user_model.USERNAME_FIELD)
        if username is None or password is None:
            return None

        candidates = user_model._default_manager.filter(
            Q(username__iexact=username) | Q(email__iexact=username)
        ).order_by("id")

        for user in candidates:
            if user.check_password(password) and self.user_can_authenticate(user):
                return user

        # Run the hasher anyway so response time does not reveal valid usernames.
        user_model().set_password(password)
        return None
