"""Forms and server-side validation for books and borrow requests."""

from django import forms

from .models import Book, BorrowRequest
from .validators import validate_cover_image, validate_isbn


class BookForm(forms.ModelForm):
    """Create/edit form for resident book listings."""

    class Meta:
        model = Book
        fields = (
            "title",
            "author",
            "isbn",
            "edition",
            "category",
            "exchange_type",
            "copies",
            "status",
            "cover_image",
            "description",
        )
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "placeholder": "e.g., Introduction to Algorithms",
                    "required": True,
                    "data-validate-required": "Title is required.",
                }
            ),
            "author": forms.TextInput(
                attrs={
                    "placeholder": "e.g., Thomas H. Cormen, Charles E. Leiserson",
                    "required": True,
                    "data-validate-required": "Author is required.",
                }
            ),
            "isbn": forms.TextInput(
                attrs={
                    "placeholder": "e.g., 978-0-262-04630-5 or 0-262-51087-1",
                    "required": True,
                    "data-validate-isbn": "true",
                }
            ),
            "edition": forms.NumberInput(
                attrs={
                    "min": 1,
                    "max": 50,
                    "required": True,
                    "data-validate-range": "1,50",
                }
            ),
            "copies": forms.NumberInput(
                attrs={
                    "min": 1,
                    "max": 20,
                    "required": True,
                    "data-validate-range": "1,20",
                }
            ),
            "cover_image": forms.ClearableFileInput(
                attrs={
                    "accept": ".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp",
                    "data-validate-cover": "true",
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Add condition notes, edition highlights, or preferred swap topics...",
                }
            ),
        }

    def clean_title(self):
        title = self.cleaned_data.get("title", "").strip()
        if not title:
            raise forms.ValidationError("Title cannot be empty or whitespace only.")
        return title

    def clean_author(self):
        author = self.cleaned_data.get("author", "").strip()
        if not author:
            raise forms.ValidationError("Author cannot be empty or whitespace only.")
        return author

    def clean_isbn(self):
        isbn = self.cleaned_data.get("isbn", "").strip()
        validate_isbn(isbn)
        return isbn

    def clean_edition(self):
        edition = self.cleaned_data.get("edition")
        if edition is None or edition < 1 or edition > 50:
            raise forms.ValidationError("Edition must be between 1 and 50.")
        return edition

    def clean_copies(self):
        copies = self.cleaned_data.get("copies")
        if copies is None or copies < 1 or copies > 20:
            raise forms.ValidationError("Copies must be between 1 and 20.")
        return copies

    def clean_status(self):
        status = self.cleaned_data.get("status")
        if status not in Book.Status.values:
            raise forms.ValidationError("Please choose a valid availability status.")
        return status

    def clean_exchange_type(self):
        exchange_type = self.cleaned_data.get("exchange_type")
        if exchange_type not in Book.ExchangeType.values:
            raise forms.ValidationError("Please choose a valid exchange type.")
        return exchange_type

    def clean_cover_image(self):
        image = self.cleaned_data.get("cover_image")
        if image and hasattr(image, "size") and hasattr(image, "file"):
            validate_cover_image(image)
        return image

    def clean_description(self):
        return self.cleaned_data.get("description", "").strip()


class BookStatusForm(forms.ModelForm):
    """Quick availability status toggle for book owners."""

    class Meta:
        model = Book
        fields = ("status",)

    def clean_status(self):
        status = self.cleaned_data.get("status")
        if status not in Book.Status.values:
            raise forms.ValidationError("Please select a valid status.")
        return status


class BorrowRequestForm(forms.ModelForm):
    """Inquiry form for residents requesting to borrow or swap a book."""

    class Meta:
        model = BorrowRequest
        fields = ("message",)
        widgets = {
            "message": forms.Textarea(
                attrs={
                    "rows": 3,
                    "minlength": 10,
                    "required": True,
                    "placeholder": "Hi! I live in Cedar Wing and would love to borrow this for two weeks...",
                    "data-validate-minlength": "10",
                }
            ),
        }

    def __init__(self, *args, book=None, requester=None, **kwargs):
        self.book = book
        self.requester = requester
        super().__init__(*args, **kwargs)

    def clean_message(self):
        message = self.cleaned_data.get("message", "").strip()
        if len(message) < 10:
            raise forms.ValidationError(
                "Please enter a message of at least 10 characters."
            )
        return message

    def clean(self):
        cleaned_data = super().clean()
        if self.book is not None and self.requester is not None:
            if self.book.owner_id == self.requester.id:
                raise forms.ValidationError("You cannot request your own book.")
            if self.book.status != Book.Status.AVAILABLE:
                raise forms.ValidationError(
                    "This book is currently unavailable for borrow requests."
                )
            if BorrowRequest.objects.filter(
                book=self.book,
                requester=self.requester,
                status=BorrowRequest.Status.PENDING,
            ).exists():
                raise forms.ValidationError(
                    "You already have a pending request for this book."
                )
        return cleaned_data
