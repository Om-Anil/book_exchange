"""Signals to auto-create user profiles and clean up replaced avatar files."""

from django.contrib.auth import get_user_model
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import Profile

User = get_user_model()


@receiver(post_save, sender=User)
def create_or_ensure_user_profile(sender, instance, created, **kwargs):
    """Automatically create a Profile whenever a new User is created."""
    if created:
        Profile.objects.get_or_create(user=instance)


@receiver(pre_save, sender=Profile)
def delete_old_avatar_on_change(sender, instance, **kwargs):
    """Delete the old avatar file from storage when a user replaces or clears it."""
    if not instance.pk:
        return
    try:
        old_profile = Profile.objects.get(pk=instance.pk)
    except Profile.DoesNotExist:
        return

    old_avatar = old_profile.avatar
    new_avatar = instance.avatar
    if old_avatar and old_avatar.name and (not new_avatar or old_avatar.name != new_avatar.name):
        old_avatar.storage.delete(old_avatar.name)


@receiver(post_delete, sender=Profile)
def delete_avatar_on_profile_delete(sender, instance, **kwargs):
    """Remove avatar file from storage when a Profile is deleted."""
    if instance.avatar and instance.avatar.name:
        instance.avatar.storage.delete(instance.avatar.name)
