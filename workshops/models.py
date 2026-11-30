from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone

from .validators import validate_image_extension, validate_image_size


class Workshop(models.Model):
    title = models.CharField(max_length=200)
    speaker_name = models.CharField(max_length=150)
    session_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    venue = models.CharField(max_length=200)
    seat_limit = models.PositiveIntegerField(
        validators=[MinValueValidator(1, message="Seat limit must be at least 1.")]
    )
    description = models.TextField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="workshops",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["session_date", "start_time", "id"]

    def __str__(self):
        return f"{self.title} ({self.session_date:%d %b %Y})"

    def clean(self):
        super().clean()
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "End time must be later than start time."})

    def get_absolute_url(self):
        return reverse("workshops:detail", kwargs={"pk": self.pk})

    @property
    def is_upcoming(self):
        return self.session_date >= timezone.localdate()


class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    profile_image = models.ImageField(
        upload_to="profile_images/",
        blank=True,
        null=True,
        validators=[validate_image_extension, validate_image_size],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Profile of {self.user.get_username()}"

    @property
    def image_url(self):
        """Uploaded photo if there is one, otherwise the default avatar."""
        if self.profile_image:
            try:
                if self.profile_image.storage.exists(self.profile_image.name):
                    return self.profile_image.url
            except (ValueError, OSError):
                pass
        return static("images/default-avatar.svg")

    def save(self, *args, **kwargs):
        # When a user replaces their photo, delete the old file from disk.
        if self.pk:
            previous = UserProfile.objects.filter(pk=self.pk).first()
            if (
                previous
                and previous.profile_image
                and previous.profile_image.name != self.profile_image.name
            ):
                previous.profile_image.delete(save=False)
        super().save(*args, **kwargs)
