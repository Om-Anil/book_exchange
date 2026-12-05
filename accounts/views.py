"""Views for resident authentication, public profiles, and profile editing."""

from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import get_object_or_404, redirect, render

from books.models import Book

from .forms import (
    ProfileUpdateForm,
    SignUpForm,
    StyledAuthenticationForm,
    UserUpdateForm,
)
from .models import Profile

User = get_user_model()


def signup_view(request):
    """Register a new resident account and sign them in immediately."""
    if request.user.is_authenticated:
        return redirect("books:dashboard")

    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                f"Welcome to GradHall Library, {user.first_name or user.username}! Your account is ready.",
            )
            return redirect("books:dashboard")
        messages.error(request, "Please correct the highlighted errors below.")
    else:
        form = SignUpForm()

    return render(request, "accounts/signup.html", {"form": form})


class CustomLoginView(LoginView):
    """Sign in view with styled form and flash message."""

    template_name = "accounts/login.html"
    authentication_form = StyledAuthenticationForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        messages.success(
            self.request,
            f"Welcome back, {form.get_user().first_name or form.get_user().username}!",
        )
        return super().form_valid(form)


class CustomLogoutView(LogoutView):
    """POST-only logout view (Django 5 default) with confirmation message."""

    http_method_names = ["post", "options"]

    def post(self, request, *args, **kwargs):
        messages.info(request, "You have been signed out.")
        return super().post(request, *args, **kwargs)


@login_required
def my_profile_view(request):
    """Redirect logged-in user to their own public profile."""
    return redirect("accounts:public_profile", username=request.user.username)


def public_profile_view(request, username: str):
    """Display a resident's profile and all books they have listed."""
    profile_user = get_object_or_404(User, username=username)
    profile, _ = Profile.objects.get_or_create(user=profile_user)
    listings = Book.objects.filter(owner=profile_user).select_related("owner", "owner__profile")
    available_count = listings.filter(status=Book.Status.AVAILABLE).count()

    return render(
        request,
        "accounts/profile.html",
        {
            "profile_user": profile_user,
            "profile": profile,
            "listings": listings,
            "available_count": available_count,
            "is_own_profile": request.user.is_authenticated
            and request.user == profile_user,
        },
    )


@login_required
def edit_profile_view(request):
    """Allow the signed-in user to edit their account details and avatar."""
    profile, _ = Profile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        user_form = UserUpdateForm(request.POST, instance=request.user)
        profile_form = ProfileUpdateForm(
            request.POST, request.FILES, instance=profile
        )
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, "Your profile has been updated.")
            return redirect("accounts:public_profile", username=request.user.username)
        messages.error(request, "Please fix the errors below before saving.")
    else:
        user_form = UserUpdateForm(instance=request.user)
        profile_form = ProfileUpdateForm(instance=profile)

    return render(
        request,
        "accounts/edit_profile.html",
        {
            "user_form": user_form,
            "profile_form": profile_form,
            "profile": profile,
        },
    )
