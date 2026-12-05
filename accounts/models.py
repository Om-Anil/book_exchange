"""Profile model for resident accounts."""

import os
import uuid

from django.conf import settings
from django.db import models
from django.templatetags.static import static
from django.urls import reverse

from .validators import validate_avatar_image


def avatar_upload_path(instance, filename: str) -> str:
    """Generate a collision-free upload path under media/avatars/."""
    ext = os.path.splitext(filename)[1].lower() or ".png"
    return f"avatars/user_{instance.user_id}_{uuid.uuid4().hex[:12]}{ext}"


class Profile(models.Model):
    """Extended resident profile automatically linked OneToOne with User."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    avatar = models.ImageField(
        upload_to=avatar_upload_path,
        blank=True,
        null=True,
        validators=[validate_avatar_image],
        help_text="JPG, JPEG, PNG, or WEBP up to 2 MB.",
    )
    department = models.CharField(
        max_length=120,
        blank=True,
        help_text="e.g., Computer Science (MSc) or Applied Math (PhD)",
    )
    building = models.CharField(
        max_length=120,
        blank=True,
        help_text="e.g., Oak Wing, Apt 304",
    )
    bio = models.TextField(
        max_length=500,
        blank=True,
        help_text="Tell fellow residents about your research interests or swap preferences.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Profile({self.user.username})"

    def get_absolute_url(self) -> str:
        return reverse("accounts:public_profile", kwargs={"username": self.user.username})

    @property
    def avatar_url(self) -> str:
        """Return uploaded avatar URL or the bundled default avatar."""
        if self.avatar and self.avatar.name:
            try:
                return self.avatar.url
            except ValueError:
                pass
        return static("images/default-avatar.svg")

    @property
    def display_name(self) -> str:
        full_name = self.user.get_full_name().strip()
        return full_name or self.user.username
