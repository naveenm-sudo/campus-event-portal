import os
import shutil
import tempfile
from datetime import timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .forms import ProfileImageForm, WorkshopForm
from .models import UserProfile, Workshop
from .permissions import COORDINATOR_GROUP
from .validators import validate_image_extension, validate_image_size

User = get_user_model()


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
class MediaTestCase(TestCase):
    """Writes uploaded files to a throw-away folder instead of /media."""

    @classmethod
    def setUpClass(cls):
        cls._tmp_media = tempfile.mkdtemp()
        cls._settings_override = override_settings(MEDIA_ROOT=cls._tmp_media, SECURE_SSL_REDIRECT=False)
        cls._settings_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._settings_override.disable()
        shutil.rmtree(cls._tmp_media, ignore_errors=True)


def make_image(name="avatar.png", image_format="PNG"):
    buffer = BytesIO()
    Image.new("RGB", (40, 40), "purple").save(buffer, format=image_format)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=f"image/{image_format.lower()}")


def future_date(days=7):
    return timezone.localdate() + timedelta(days=days)


def workshop_data(**overrides):
    data = {
        "title": "Intro to Django",
        "speaker_name": "Dr. Anita Rao",
        "session_date": future_date().isoformat(),
        "start_time": "10:00",
        "end_time": "12:00",
        "venue": "Lab 1",
        "seat_limit": "30",
        "description": "A practical introduction to Django for beginners.",
    }
    data.update(overrides)
    return data


def make_workshop(user, **overrides):
    values = {
        "title": "Sample Workshop",
        "speaker_name": "Dr. Sample",
        "session_date": future_date(),
        "start_time": "10:00",
        "end_time": "12:00",
        "venue": "Lab 1",
        "seat_limit": 30,
        "description": "A sample description for testing.",
        "created_by": user,
    }
    values.update(overrides)
    return Workshop.objects.create(**values)


# --------------------------------------------------------------------------
# Workshop form validation
# --------------------------------------------------------------------------
class WorkshopFormTests(TestCase):
    def test_valid_data_is_accepted(self):
        self.assertTrue(WorkshopForm(data=workshop_data()).is_valid())

    def test_end_time_must_be_after_start_time(self):
        form = WorkshopForm(data=workshop_data(start_time="12:00", end_time="10:00"))
        self.assertFalse(form.is_valid())
        self.assertIn("end_time", form.errors)

    def test_equal_start_and_end_time_rejected(self):
        form = WorkshopForm(data=workshop_data(start_time="10:00", end_time="10:00"))
        self.assertFalse(form.is_valid())
        self.assertIn("end_time", form.errors)

    def test_past_date_rejected_when_creating(self):
        past = (timezone.localdate() - timedelta(days=1)).isoformat()
        form = WorkshopForm(data=workshop_data(session_date=past))
        self.assertFalse(form.is_valid())
        self.assertIn("session_date", form.errors)

    def test_past_date_allowed_when_editing_existing_workshop(self):
        user = User.objects.create_user("owner", "owner@example.com", "Pass#12345")
        past = timezone.localdate() - timedelta(days=3)
        workshop = make_workshop(user, session_date=past)
        form = WorkshopForm(data=workshop_data(session_date=past.isoformat()), instance=workshop)
        self.assertTrue(form.is_valid(), form.errors)

    def test_start_time_already_passed_today_rejected_when_creating(self):
        today = timezone.localdate().isoformat()
        form = WorkshopForm(data=workshop_data(session_date=today, start_time="00:00", end_time="01:00"))
        self.assertFalse(form.is_valid())
        self.assertIn("start_time", form.errors)

    def test_seat_limit_must_be_positive_integer(self):
        for bad_value in ("0", "-5", "abc", ""):
            with self.subTest(seat_limit=bad_value):
                form = WorkshopForm(data=workshop_data(seat_limit=bad_value))
                self.assertFalse(form.is_valid())
                self.assertIn("seat_limit", form.errors)

    def test_required_text_fields(self):
        for field in ("title", "speaker_name", "venue", "description"):
            with self.subTest(field=field):
                form = WorkshopForm(data=workshop_data(**{field: "   "}))
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)


# --------------------------------------------------------------------------
# Pagination
# --------------------------------------------------------------------------
class PaginationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("owner", "owner@example.com", "Pass#12345")
        for index in range(1, 13):
            make_workshop(cls.user, title=f"Workshop {index:02d}", session_date=future_date(index))

    def titles(self, response):
        return [workshop.title for workshop in response.context["page_obj"]]

    def test_first_page_has_exactly_five_items(self):
        response = self.client.get(reverse("workshops:list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.titles(response), [f"Workshop {i:02d}" for i in range(1, 6)])
        self.assertFalse(response.context["page_obj"].has_previous())
        self.assertContains(response, 'class="page-item disabled"')
        self.assertContains(response, 'class="page-item active"')

    def test_second_page_shows_the_next_five(self):
        response = self.client.get(reverse("workshops:list"), {"page": 2})
        self.assertEqual(self.titles(response), [f"Workshop {i:02d}" for i in range(6, 11)])

    def test_last_page_has_remaining_items_and_no_next(self):
        response = self.client.get(reverse("workshops:list"), {"page": 3})
        self.assertEqual(self.titles(response), ["Workshop 11", "Workshop 12"])
        self.assertFalse(response.context["page_obj"].has_next())

    def test_invalid_page_numbers_are_handled(self):
        response = self.client.get(reverse("workshops:list"), {"page": "abc"})
        self.assertEqual(response.context["page_obj"].number, 1)
        response = self.client.get(reverse("workshops:list"), {"page": "99"})
        self.assertEqual(response.context["page_obj"].number, 3)

    def test_search_filters_and_keeps_query_in_page_links(self):
        response = self.client.get(reverse("workshops:list"), {"q": "Workshop 01"})
        self.assertEqual(self.titles(response), ["Workshop 01"])
        response = self.client.get(reverse("workshops:list"), {"q": "Workshop"})
        self.assertContains(response, "q=Workshop")


class EmptyCatalogTests(TestCase):
    def test_empty_catalog_renders_friendly_message(self):
        response = self.client.get(reverse("workshops:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No workshops found")


# --------------------------------------------------------------------------
# CRUD and permissions
# --------------------------------------------------------------------------
class WorkshopCrudTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", "owner@example.com", "Pass#12345")
        self.other = User.objects.create_user("other", "other@example.com", "Pass#12345")
        self.workshop = make_workshop(self.owner)

    def test_add_requires_login(self):
        url = reverse("workshops:add")
        response = self.client.get(url)
        self.assertRedirects(response, f"{reverse('workshops:login')}?next={url}")

    def test_create_persists_and_sets_owner(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse("workshops:add"), workshop_data(title="Brand New Session"))
        created = Workshop.objects.get(title="Brand New Session")
        self.assertRedirects(response, created.get_absolute_url())
        self.assertEqual(created.created_by, self.owner)

    def test_invalid_create_shows_errors_and_saves_nothing(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse("workshops:add"), workshop_data(seat_limit="0", title=""))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Workshop.objects.count(), 1)
        self.assertTrue(response.context["form"].errors)

    def test_detail_page_and_missing_record(self):
        response = self.client.get(self.workshop.get_absolute_url())
        self.assertContains(response, self.workshop.title)
        self.assertEqual(self.client.get(reverse("workshops:detail", args=[9999])).status_code, 404)

    def test_owner_can_edit(self):
        self.client.force_login(self.owner)
        url = reverse("workshops:edit", args=[self.workshop.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(url, workshop_data(title="Renamed Session", venue="Hall 9"))
        self.workshop.refresh_from_db()
        self.assertEqual(self.workshop.title, "Renamed Session")
        self.assertEqual(self.workshop.venue, "Hall 9")

    def test_other_user_cannot_edit_or_delete(self):
        self.client.force_login(self.other)
        edit_url = reverse("workshops:edit", args=[self.workshop.pk])
        delete_url = reverse("workshops:delete", args=[self.workshop.pk])
        self.assertEqual(self.client.get(edit_url).status_code, 403)
        self.assertEqual(self.client.post(edit_url, workshop_data(title="Hacked")).status_code, 403)
        self.assertEqual(self.client.post(delete_url).status_code, 403)
        self.workshop.refresh_from_db()
        self.assertEqual(self.workshop.title, "Sample Workshop")

    def test_coordinator_can_manage_any_workshop(self):
        group = Group.objects.create(name=COORDINATOR_GROUP)
        self.other.groups.add(group)
        self.client.force_login(self.other)
        edit_url = reverse("workshops:edit", args=[self.workshop.pk])
        self.assertEqual(self.client.get(edit_url).status_code, 200)

    def test_delete_requires_confirmation_then_removes_record(self):
        self.client.force_login(self.owner)
        url = reverse("workshops:delete", args=[self.workshop.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Workshop.objects.filter(pk=self.workshop.pk).exists())
        response = self.client.post(url)
        self.assertRedirects(response, reverse("workshops:dashboard"))
        self.assertFalse(Workshop.objects.filter(pk=self.workshop.pk).exists())

    def test_dashboard_scope(self):
        make_workshop(self.other, title="Other's Workshop")
        self.client.force_login(self.owner)
        response = self.client.get(reverse("workshops:dashboard"))
        self.assertEqual(response.context["total_workshops"], 1)

        group = Group.objects.create(name=COORDINATOR_GROUP)
        self.owner.groups.add(group)
        response = self.client.get(reverse("workshops:dashboard"))
        self.assertEqual(response.context["total_workshops"], 2)

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("workshops:dashboard"))
        self.assertEqual(response.status_code, 302)


# --------------------------------------------------------------------------
# Authentication and profile images
# --------------------------------------------------------------------------
class AuthenticationTests(MediaTestCase):
    signup_url = reverse("workshops:signup")

    def signup_data(self, **overrides):
        data = {
            "username": "newuser",
            "email": "new@example.com",
            "password1": "Str0ng!Pass#2026",
            "password2": "Str0ng!Pass#2026",
        }
        data.update(overrides)
        return data

    def test_signup_with_photo_creates_user_and_profile_image(self):
        response = self.client.post(self.signup_url, self.signup_data(profile_image=make_image()))
        self.assertRedirects(response, reverse("workshops:dashboard"))
        user = User.objects.get(username="newuser")
        self.assertEqual(user.email, "new@example.com")
        self.assertTrue(user.check_password("Str0ng!Pass#2026"))
        self.assertTrue(user.profile.profile_image)
        self.assertTrue(os.path.exists(user.profile.profile_image.path))

    def test_signup_without_photo_uses_default_avatar(self):
        self.client.post(self.signup_url, self.signup_data())
        user = User.objects.get(username="newuser")
        self.assertFalse(user.profile.profile_image)
        self.assertIn("default-avatar.svg", user.profile.image_url)

    def test_signup_rejects_non_image_upload(self):
        fake = SimpleUploadedFile("evil.png", b"this is not an image", content_type="image/png")
        response = self.client.post(self.signup_url, self.signup_data(profile_image=fake))
        self.assertEqual(response.status_code, 200)
        self.assertIn("profile_image", response.context["form"].errors)
        self.assertFalse(User.objects.filter(username="newuser").exists())

    def test_signup_rejects_password_mismatch_and_duplicate_email(self):
        response = self.client.post(self.signup_url, self.signup_data(password2="Different!Pass1"))
        self.assertIn("password2", response.context["form"].errors)

        User.objects.create_user("existing", "new@example.com", "Pass#12345")
        response = self.client.post(self.signup_url, self.signup_data())
        self.assertIn("email", response.context["form"].errors)

    def test_login_with_username_and_with_email(self):
        User.objects.create_user("alice", "alice@example.com", "Pass#12345")
        for identifier in ("alice", "alice@example.com", "ALICE@example.com"):
            with self.subTest(identifier=identifier):
                response = self.client.post(
                    reverse("workshops:login"), {"username": identifier, "password": "Pass#12345"}
                )
                self.assertRedirects(response, reverse("workshops:dashboard"))
                self.client.post(reverse("workshops:logout"))

    def test_login_with_wrong_password_shows_error(self):
        User.objects.create_user("alice", "alice@example.com", "Pass#12345")
        response = self.client.post(reverse("workshops:login"), {"username": "alice", "password": "nope"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Incorrect username/email or password")

    def test_logout_requires_post(self):
        User.objects.create_user("alice", "alice@example.com", "Pass#12345")
        self.client.login(username="alice", password="Pass#12345")
        self.assertEqual(self.client.get(reverse("workshops:logout")).status_code, 405)
        response = self.client.post(reverse("workshops:logout"))
        self.assertRedirects(response, reverse("workshops:home"))
        self.assertEqual(self.client.get(reverse("workshops:dashboard")).status_code, 302)

    def test_profile_requires_login(self):
        self.assertEqual(self.client.get(reverse("workshops:profile")).status_code, 302)

    def test_replacing_profile_photo_deletes_the_old_file(self):
        user = User.objects.create_user("alice", "alice@example.com", "Pass#12345")
        self.client.force_login(user)
        url = reverse("workshops:profile")

        self.client.post(url, {"profile_image": make_image("first.png")})
        first_path = UserProfile.objects.get(user=user).profile_image.path
        self.assertTrue(os.path.exists(first_path))

        self.client.post(url, {"profile_image": make_image("second.png")})
        second_path = UserProfile.objects.get(user=user).profile_image.path
        self.assertTrue(os.path.exists(second_path))
        self.assertFalse(os.path.exists(first_path))
        self.assertNotEqual(first_path, second_path)


class ImageValidationTests(TestCase):
    def test_extension_validator(self):
        for name in ("a.jpg", "a.jpeg", "a.PNG", "a.webp"):
            validate_image_extension(SimpleUploadedFile(name, b"x"))
        for name in ("a.gif", "a.pdf", "a.exe", "a"):
            with self.subTest(name=name), self.assertRaises(ValidationError):
                validate_image_extension(SimpleUploadedFile(name, b"x"))

    def test_size_validator_enforces_two_megabytes(self):
        validate_image_size(SimpleUploadedFile("ok.png", b"0" * (2 * 1024 * 1024)))
        with self.assertRaises(ValidationError):
            validate_image_size(SimpleUploadedFile("big.png", b"0" * (2 * 1024 * 1024 + 1)))

    def test_gif_renamed_to_png_is_rejected(self):
        user = User.objects.create_user("alice", "alice@example.com", "Pass#12345")
        profile = UserProfile.objects.get(user=user)
        gif = make_image("sneaky.png", image_format="GIF")
        form = ProfileImageForm(data={}, files={"profile_image": gif}, instance=profile)
        self.assertFalse(form.is_valid())
        self.assertIn("profile_image", form.errors)


class SignalTests(TestCase):
    def test_profile_is_created_for_every_new_user(self):
        user = User.objects.create_user("bob", "bob@example.com", "Pass#12345")
        self.assertTrue(UserProfile.objects.filter(user=user).exists())
