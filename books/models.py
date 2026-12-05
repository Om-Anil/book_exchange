"""Models for the Community Library & Book Exchange Hub."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinLengthValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse

from .validators import (
    normalize_isbn,
    validate_cover_image,
    validate_isbn,
    validate_non_empty_text,
)


class Book(models.Model):
    """A textbook, reference manual, or exam guide listed by a resident."""

    class Category(models.TextChoices):
        COMPUTER_SCIENCE = "computer_science", "Computer Science & AI"
        MATHEMATICS = "mathematics", "Mathematics & Statistics"
        ENGINEERING = "engineering", "Engineering"
        NATURAL_SCIENCES = "natural_sciences", "Natural Sciences"
        ECONOMICS_FINANCE = "economics_finance", "Economics & Finance"
        HUMANITIES = "humanities", "Humanities & Law"
        MEDICINE_BIO = "medicine_bio", "Medicine & Life Sciences"
        EXAM_GUIDES = "exam_guides", "Exam & Reference Guides"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        RESERVED = "reserved", "Reserved"
        BORROWED = "borrowed", "Borrowed"

    class ExchangeType(models.TextChoices):
        LEND = "lend", "Lend"
        SWAP = "swap", "Swap only"

    title = models.CharField(max_length=200, validators=[validate_non_empty_text])
    author = models.CharField(max_length=200, validators=[validate_non_empty_text])
    isbn = models.CharField(
        "ISBN",
        max_length=20,
        validators=[validate_isbn],
        help_text="Valid ISBN-10 or ISBN-13 (hyphens allowed).",
    )
    edition = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(50)],
        help_text="Edition number between 1 and 50.",
    )
    category = models.CharField(
        max_length=40,
        choices=Category.choices,
        default=Category.COMPUTER_SCIENCE,
    )
    description = models.TextField(
        blank=True,
        max_length=2000,
        help_text="Condition notes, highlights, or topics covered.",
    )
    cover_image = models.ImageField(
        upload_to="book_covers/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_cover_image],
    )
    copies = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(20)],
        help_text="Number of copies available (1 to 20).",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.AVAILABLE,
    )
    exchange_type = models.CharField(
        max_length=20,
        choices=ExchangeType.choices,
        default=ExchangeType.LEND,
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="books",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["category"]),
            models.Index(fields=["exchange_type"]),
            models.Index(fields=["isbn"]),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.author})"

    def get_absolute_url(self) -> str:
        return reverse("books:detail", kwargs={"pk": self.pk})

    @property
    def normalized_isbn(self) -> str:
        return normalize_isbn(self.isbn)

    @property
    def is_available(self) -> bool:
        return self.status == self.Status.AVAILABLE

    def clean(self) -> None:
        errors = {}
        if self.title is not None:
            self.title = self.title.strip()
        if self.author is not None:
            self.author = self.author.strip()
        if self.isbn is not None:
            self.isbn = self.isbn.strip()
        if self.description is not None:
            self.description = self.description.strip()

        if not self.title:
            errors["title"] = "Title cannot be empty."
        if not self.author:
            errors["author"] = "Author cannot be empty."
        if self.status not in self.Status.values:
            errors["status"] = "Please select a valid availability status."
        if self.exchange_type not in self.ExchangeType.values:
            errors["exchange_type"] = "Please select a valid exchange type."

        if errors:
            raise ValidationError(errors)


class BorrowRequest(models.Model):
    """A resident's request to borrow or swap a listed book."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"

    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name="borrow_requests",
    )
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="borrow_requests",
    )
    message = models.TextField(
        max_length=1000,
        validators=[
            MinLengthValidator(
                10,
                message="Please include a short note of at least 10 characters.",
            )
        ],
        help_text="Introduce yourself, mention your building/floor, or suggest a swap.",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["book", "requester"],
                condition=Q(status="pending"),
                name="unique_pending_borrow_request_per_user_book",
            )
        ]

    def __str__(self) -> str:
        return f"{self.requester} -> {self.book.title} ({self.get_status_display()})"

    def clean(self) -> None:
        errors = {}
        if self.message is not None:
            self.message = self.message.strip()
        if not self.message or len(self.message) < 10:
            errors["message"] = (
                "Your inquiry message must be at least 10 characters long."
            )

        if self.book_id and self.requester_id:
            if self.book.owner_id == self.requester_id:
                errors["book"] = "You cannot request your own book."

            if self._state.adding and self.book.status != Book.Status.AVAILABLE:
                errors["book"] = (
                    "This book is currently not available for new borrow requests."
                )

            if self.status == self.Status.PENDING:
                duplicate_qs = BorrowRequest.objects.filter(
                    book_id=self.book_id,
                    requester_id=self.requester_id,
                    status=self.Status.PENDING,
                )
                if self.pk:
                    duplicate_qs = duplicate_qs.exclude(pk=self.pk)
                if duplicate_qs.exists():
                    errors["book"] = (
                        "You already have a pending request for this book."
                    )

        if errors:
            raise ValidationError(errors)
