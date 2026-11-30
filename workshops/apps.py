from django.apps import AppConfig


class WorkshopsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "workshops"
    verbose_name = "Workshops"

    def ready(self):
        # Registers the signal that creates a UserProfile for every new user.
        from . import signals  # noqa: F401
