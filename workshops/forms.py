from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.utils import timezone

from .models import UserProfile, Workshop
from .utils import process_profile_image
from .validators import PROFILE_IMAGE_FORM_VALIDATORS

User = get_user_model()

IMAGE_ACCEPT = ".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"


class BootstrapFormMixin:
    """Applies Bootstrap classes to every widget and marks invalid fields."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                css = "form-check-input"
            elif isinstance(widget, forms.Select):
                css = "form-select"
            else:
                css = "form-control"
            widget.attrs["class"] = f'{widget.attrs.get("class", "")} {css}'.strip()

    def full_clean(self):
        super().full_clean()
        if self.is_bound:
            for name in self.errors:
                if name in self.fields:
                    widget = self.fields[name].widget
                    widget.attrs["class"] = f'{widget.attrs.get("class", "")} is-invalid'.strip()


# --------------------------------------------------------------------------
# Workshops
# --------------------------------------------------------------------------
class WorkshopForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Workshop
        fields = [
            "title",
            "speaker_name",
            "session_date",
            "start_time",
            "end_time",
            "venue",
            "seat_limit",
            "description",
        ]
        labels = {
            "title": "Workshop title",
            "speaker_name": "Speaker name",
            "session_date": "Session date",
            "start_time": "Start time",
            "end_time": "End time",
            "seat_limit": "Seat limit",
        }
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "e.g. Introduction to Docker", "maxlength": 200}),
            "speaker_name": forms.TextInput(attrs={"placeholder": "e.g. Dr. Anita Rao", "maxlength": 150}),
            "session_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "start_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "end_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "venue": forms.TextInput(attrs={"placeholder": "e.g. Seminar Hall B", "maxlength": 200}),
            "seat_limit": forms.NumberInput(attrs={"min": 1, "step": 1, "placeholder": "e.g. 60"}),
            "description": forms.Textarea(
                attrs={"rows": 6, "placeholder": "What will participants learn? What should they bring?"}
            ),
        }
        error_messages = {
            "title": {"required": "Enter a workshop title."},
            "speaker_name": {"required": "Enter the speaker's name."},
            "session_date": {"required": "Choose the session date.", "invalid": "Enter a valid date."},
            "start_time": {"required": "Choose a start time.", "invalid": "Enter a valid time."},
            "end_time": {"required": "Choose an end time.", "invalid": "Enter a valid time."},
            "venue": {"required": "Enter the venue."},
            "seat_limit": {
                "required": "Enter the number of seats.",
                "invalid": "Seat limit must be a whole number.",
            },
            "description": {"required": "Add a description of the workshop."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.is_new = self.instance.pk is None
        if self.is_new:
            # Client-side hint: the browser date picker blocks past dates.
            self.fields["session_date"].widget.attrs["min"] = timezone.localdate().isoformat()
            self.fields["session_date"].widget.attrs["data-no-past"] = "true"

    # ---- field-level validation -------------------------------------------
    def clean_title(self):
        title = " ".join(self.cleaned_data["title"].split())
        if len(title) < 3:
            raise forms.ValidationError("The title must have at least 3 characters.")
        return title

    def clean_speaker_name(self):
        name = " ".join(self.cleaned_data["speaker_name"].split())
        if len(name) < 2:
            raise forms.ValidationError("Enter the speaker's full name.")
        return name

    def clean_venue(self):
        venue = " ".join(self.cleaned_data["venue"].split())
        if not venue:
            raise forms.ValidationError("Enter the venue.")
        return venue

    def clean_session_date(self):
        session_date = self.cleaned_data["session_date"]
        # Only new workshops must be in the future; old ones can still be edited.
        if self.is_new and session_date < timezone.localdate():
            raise forms.ValidationError("The session date cannot be in the past.")
        return session_date

    def clean_seat_limit(self):
        seat_limit = self.cleaned_data.get("seat_limit")
        if seat_limit is None or seat_limit < 1:
            raise forms.ValidationError("Seat limit must be a positive whole number (1 or more).")
        return seat_limit

    def clean_description(self):
        description = self.cleaned_data["description"].strip()
        if not description:
            raise forms.ValidationError("The description cannot be empty.")
        if len(description) < 10:
            raise forms.ValidationError("Write at least 10 characters so participants know what to expect.")
        return description

    # ---- cross-field validation -------------------------------------------
    # End time > start time is enforced in Workshop.clean(), which ModelForm
    # calls automatically, so the admin site gets the same rule.
    def clean(self):
        cleaned = super().clean()
        session_date = cleaned.get("session_date")
        start_time = cleaned.get("start_time")
        if self.is_new and session_date and start_time and session_date == timezone.localdate():
            if start_time < timezone.localtime().time():
                self.add_error("start_time", "That start time has already passed today.")
        return cleaned


# --------------------------------------------------------------------------
# Accounts and profile
# --------------------------------------------------------------------------
class SignupForm(BootstrapFormMixin, UserCreationForm):
    email = forms.EmailField(
        label="Email address",
        required=True,
        error_messages={"required": "Enter your email address.", "invalid": "Enter a valid email address."},
        widget=forms.EmailInput(attrs={"placeholder": "you@university.edu", "autocomplete": "email"}),
    )
    profile_image = forms.ImageField(
        label="Profile photo",
        required=False,
        help_text="Optional. JPG, JPEG, PNG or WEBP, up to 2 MB.",
        validators=PROFILE_IMAGE_FORM_VALIDATORS,
        widget=forms.FileInput(attrs={"accept": IMAGE_ACCEPT, "data-preview": "#avatar-preview"}),
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update({"autofocus": True, "minlength": 3})
        self.fields["password1"].widget.attrs["minlength"] = 8
        self.fields["password2"].widget.attrs["data-match"] = "id_password1"
        self.order_fields(["username", "email", "password1", "password2", "profile_image"])

    def clean_username(self):
        username = super().clean_username()
        if username and len(username) < 3:
            raise forms.ValidationError("The username must have at least 3 characters.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email

    def clean_profile_image(self):
        image = self.cleaned_data.get("profile_image")
        return process_profile_image(image) if image else image

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
            profile, _ = UserProfile.objects.get_or_create(user=user)
            image = self.cleaned_data.get("profile_image")
            if image:
                profile.profile_image = image
                profile.save()
        return user


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    username = forms.CharField(
        label="Username or email",
        widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "username"}),
        error_messages={"required": "Enter your username or email address."},
    )
    error_messages = {
        "invalid_login": "Incorrect username/email or password. Check both and try again.",
        "inactive": "This account is inactive.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password"].error_messages["required"] = "Enter your password."


class ProfileImageForm(BootstrapFormMixin, forms.ModelForm):
    profile_image = forms.ImageField(
        label="Choose a new photo",
        required=True,
        help_text="JPG, JPEG, PNG or WEBP, up to 2 MB. Your current photo is replaced.",
        error_messages={"required": "Choose an image file to upload."},
        validators=PROFILE_IMAGE_FORM_VALIDATORS,
        widget=forms.FileInput(attrs={"accept": IMAGE_ACCEPT, "data-preview": "#avatar-preview"}),
    )

    class Meta:
        model = UserProfile
        fields = ["profile_image"]

    def clean_profile_image(self):
        image = self.cleaned_data.get("profile_image")
        return process_profile_image(image) if image else image
