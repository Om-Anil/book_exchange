"""Forms for resident signup, login, and profile editing."""

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import Profile
from .validators import validate_avatar_image

User = get_user_model()


class SignUpForm(UserCreationForm):
    """Resident registration form with basic profile details."""

    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={"placeholder": "you@gradhall.edu", "autocomplete": "email"}
        ),
    )
    first_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={"placeholder": "First name"}),
    )
    last_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={"placeholder": "Last name"}),
    )
    department = forms.CharField(
        max_length=120,
        required=False,
        widget=forms.TextInput(
            attrs={"placeholder": "e.g., Computer Science (MSc)"}
        ),
    )
    building = forms.CharField(
        max_length=120,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "e.g., Oak Wing, Apt 304"}),
    )

    class Meta:
        model = User
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "password1",
            "password2",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {"placeholder": "Choose a username", "autocomplete": "username"}
        )
        self.fields["password1"].widget.attrs.update(
            {"placeholder": "Create a strong password"}
        )
        self.fields["password2"].widget.attrs.update(
            {"placeholder": "Confirm your password"}
        )

    def clean_first_name(self):
        value = self.cleaned_data.get("first_name", "").strip()
        if not value:
            raise forms.ValidationError("First name cannot be blank.")
        return value

    def clean_last_name(self):
        value = self.cleaned_data.get("last_name", "").strip()
        if not value:
            raise forms.ValidationError("Last name cannot be blank.")
        return value

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "An account with this email address already exists."
            )
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        if commit:
            user.save()
            profile, _ = Profile.objects.get_or_create(user=user)
            profile.department = self.cleaned_data.get("department", "").strip()
            profile.building = self.cleaned_data.get("building", "").strip()
            profile.save()
        return user


class StyledAuthenticationForm(AuthenticationForm):
    """Login form with clean placeholder attributes."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {"placeholder": "Enter your username", "autocomplete": "username"}
        )
        self.fields["password"].widget.attrs.update(
            {"placeholder": "Enter your password", "autocomplete": "current-password"}
        )


class UserUpdateForm(forms.ModelForm):
    """Form for editing core User fields on the Edit Profile page."""

    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")
        widgets = {
            "first_name": forms.TextInput(attrs={"placeholder": "First name"}),
            "last_name": forms.TextInput(attrs={"placeholder": "Last name"}),
            "email": forms.EmailInput(attrs={"placeholder": "you@gradhall.edu"}),
        }

    def clean_first_name(self):
        return self.cleaned_data.get("first_name", "").strip()

    def clean_last_name(self):
        return self.cleaned_data.get("last_name", "").strip()

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()
        if (
            User.objects.filter(email__iexact=email)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError(
                "Another resident is already using this email address."
            )
        return email


class ProfileUpdateForm(forms.ModelForm):
    """Form for updating resident profile details and uploading/replacing avatar."""

    class Meta:
        model = Profile
        fields = ("avatar", "department", "building", "bio")
        widgets = {
            "avatar": forms.ClearableFileInput(
                attrs={
                    "accept": ".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp",
                    "data-validate-avatar": "true",
                }
            ),
            "department": forms.TextInput(
                attrs={"placeholder": "e.g., Computer Science (MSc)"}
            ),
            "building": forms.TextInput(
                attrs={"placeholder": "e.g., Oak Wing, Apt 304"}
            ),
            "bio": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Share your study area, preferred lending window, or books you'd like to swap.",
                }
            ),
        }

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        # avatar is False when Clear checkbox is ticked, or None when unchanged/empty
        if avatar and hasattr(avatar, "size") and hasattr(avatar, "file"):
            validate_avatar_image(avatar)
        return avatar

    def clean_department(self):
        return self.cleaned_data.get("department", "").strip()

    def clean_building(self):
        return self.cleaned_data.get("building", "").strip()

    def clean_bio(self):
        return self.cleaned_data.get("bio", "").strip()
