"""Tests for resident authentication, Profile signals, and Pillow avatar validation."""

import io
import os
import tempfile

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import Profile
from accounts.validators import validate_avatar_image
from books.models import Book

User = get_user_model()


def make_image_bytes(fmt: str = "PNG", size=(120, 120), color=(27, 67, 50)) -> bytes:
    """Generate real in-memory image bytes using Pillow."""
    buf = io.BytesIO()
    mode = "RGB" if fmt.upper() == "JPEG" else "RGBA"
    img = Image.new(mode, size, color=color)
    img.save(buf, format=fmt)
    return buf.getvalue()


class ProfileSignalAndAuthTests(TestCase):
    """Verify automatic Profile creation, POST logout, and public profile listings."""

    def test_profile_auto_created_via_signal_with_default_avatar(self):
        user = User.objects.create_user(
            username="newresident",
            email="new@gradhall.edu",
            password="Password123!",
        )
        self.assertTrue(Profile.objects.filter(user=user).exists())
        self.assertIn("default-avatar.svg", user.profile.avatar_url)

    def test_logout_requires_post(self):
        User.objects.create_user(
            username="member", email="member@gradhall.edu", password="Password123!"
        )
        self.client.login(username="member", password="Password123!")

        get_resp = self.client.get(reverse("accounts:logout"))
        self.assertEqual(get_resp.status_code, 405)

        post_resp = self.client.post(reverse("accounts:logout"))
        self.assertEqual(post_resp.status_code, 302)

    def test_public_profile_shows_users_listings(self):
        user = User.objects.create_user(
            username="scholar",
            email="scholar@gradhall.edu",
            password="Password123!",
            first_name="Elena",
            last_name="Vance",
        )
        Book.objects.create(
            title="Principles of Mathematical Analysis",
            author="Walter Rudin",
            isbn="978-0-07-054235-8",
            edition=3,
            category=Book.Category.MATHEMATICS,
            copies=1,
            owner=user,
        )

        resp = self.client.get(
            reverse("accounts:public_profile", kwargs={"username": "scholar"})
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Principles of Mathematical Analysis")
        self.assertContains(resp, "Elena Vance")


class AvatarValidationAndCleanupTests(TestCase):
    """Verify avatar format, size, Pillow authenticity, and old-file deletion on replace."""

    def setUp(self):
        self.tmp_media = tempfile.TemporaryDirectory()
        self.override = override_settings(MEDIA_ROOT=self.tmp_media.name)
        self.override.enable()
        self.user = User.objects.create_user(
            username="avataruser",
            email="avatar@gradhall.edu",
            password="Password123!",
        )

    def tearDown(self):
        self.override.disable()
        self.tmp_media.cleanup()

    def test_accepts_valid_jpg_png_webp(self):
        for ext, fmt, mime in [
            (".jpg", "JPEG", "image/jpeg"),
            (".png", "PNG", "image/png"),
            (".webp", "WEBP", "image/webp"),
        ]:
            with self.subTest(fmt=fmt):
                upload = SimpleUploadedFile(
                    f"photo{ext}", make_image_bytes(fmt), content_type=mime
                )
                validate_avatar_image(upload)

    def test_rejects_disallowed_extension(self):
        upload = SimpleUploadedFile(
            "anim.gif", make_image_bytes("GIF"), content_type="image/gif"
        )
        with self.assertRaises(ValidationError):
            validate_avatar_image(upload)

    def test_rejects_fake_image_bytes_with_jpg_extension(self):
        fake = SimpleUploadedFile(
            "not_an_image.jpg",
            b"<html>This is not actually a JPEG file</html>",
            content_type="image/jpeg",
        )
        with self.assertRaises(ValidationError):
            validate_avatar_image(fake)

    def test_rejects_image_over_2mb(self):
        # Pad a valid PNG past 2 MB
        oversized_bytes = make_image_bytes("PNG") + (b"\x00" * (2 * 1024 * 1024 + 100))
        oversized = SimpleUploadedFile(
            "huge.png", oversized_bytes, content_type="image/png"
        )
        with self.assertRaises(ValidationError):
            validate_avatar_image(oversized)

    def test_replacing_avatar_deletes_old_file_from_storage(self):
        self.client.login(username="avataruser", password="Password123!")
        edit_url = reverse("accounts:edit_profile")

        # Upload first avatar
        first_file = SimpleUploadedFile(
            "first.png", make_image_bytes("PNG", color=(20, 80, 50)), content_type="image/png"
        )
        resp1 = self.client.post(
            edit_url,
            data={
                "first_name": "Ava",
                "last_name": "Tar",
                "email": "avatar@gradhall.edu",
                "department": "CS",
                "building": "Oak 101",
                "bio": "First avatar upload",
                "avatar": first_file,
            },
        )
        self.assertEqual(resp1.status_code, 302)
        self.user.profile.refresh_from_db()
        first_path = self.user.profile.avatar.path
        self.assertTrue(os.path.exists(first_path))

        # Replace with second avatar
        second_file = SimpleUploadedFile(
            "second.jpg",
            make_image_bytes("JPEG", color=(122, 46, 59)),
            content_type="image/jpeg",
        )
        resp2 = self.client.post(
            edit_url,
            data={
                "first_name": "Ava",
                "last_name": "Tar",
                "email": "avatar@gradhall.edu",
                "department": "CS",
                "building": "Oak 101",
                "bio": "Second avatar upload",
                "avatar": second_file,
            },
        )
        self.assertEqual(resp2.status_code, 302)
        self.user.profile.refresh_from_db()
        second_path = self.user.profile.avatar.path

        self.assertNotEqual(first_path, second_path)
        self.assertTrue(os.path.exists(second_path))
        self.assertFalse(
            os.path.exists(first_path),
            "Old avatar file should be deleted when replaced.",
        )
