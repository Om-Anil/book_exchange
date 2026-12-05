"""Comprehensive test suite for books validation, permissions, requests, and pagination."""

from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from books.forms import BookForm
from books.models import Book, BorrowRequest
from books.validators import validate_isbn

User = get_user_model()


class ISBNValidationTests(TestCase):
    """Verify ISBN-10 and ISBN-13 format and checksum validation."""

    def test_valid_isbn10_and_isbn13_formats(self):
        valid_isbns = [
            "0-262-51087-1",      # ISBN-10 with hyphens
            "0262510871",         # ISBN-10 without hyphens
            "0-8044-2957-X",      # ISBN-10 with uppercase X check digit
            "080442957x",         # ISBN-10 with lowercase x check digit
            "978-0-262-04630-5",  # ISBN-13 (978) with hyphens
            "9780262046305",      # ISBN-13 without hyphens
            "979-10-90636-07-1",  # ISBN-13 (979) with hyphens
        ]
        for isbn in valid_isbns:
            with self.subTest(isbn=isbn):
                validate_isbn(isbn)

    def test_invalid_isbn_checksums_and_formats(self):
        invalid_isbns = [
            "",
            "   ",
            "0-262-51087-2",      # Bad ISBN-10 checksum
            "978-0-262-04630-6",  # Bad ISBN-13 checksum
            "123-0-262-04630-5",  # Invalid ISBN-13 prefix (not 978/979)
            "978-0-262-0463",     # Wrong length (11 digits)
            "978-0-262-04630-A",  # Illegal character
            "-978-0-262-04630-5", # Leading hyphen
            "978--0-262-04630-5", # Consecutive hyphens
        ]
        for isbn in invalid_isbns:
            with self.subTest(isbn=isbn):
                with self.assertRaises(ValidationError):
                    validate_isbn(isbn)


class BookFormValidationTests(TestCase):
    """Verify server-side BookForm validation rules."""

    def _valid_data(self, **overrides):
        data = {
            "title": "  Linear Algebra Done Right  ",
            "author": "  Sheldon Axler  ",
            "isbn": "978-3-031-41025-3",
            "edition": 4,
            "category": Book.Category.MATHEMATICS,
            "exchange_type": Book.ExchangeType.LEND,
            "copies": 2,
            "status": Book.Status.AVAILABLE,
            "description": "  Great copy  ",
        }
        data.update(overrides)
        return data

    def test_valid_form_strips_whitespace(self):
        form = BookForm(data=self._valid_data())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["title"], "Linear Algebra Done Right")
        self.assertEqual(form.cleaned_data["author"], "Sheldon Axler")

    def test_whitespace_only_title_and_author_rejected(self):
        form = BookForm(data=self._valid_data(title="   ", author="\t\n "))
        self.assertFalse(form.is_valid())
        self.assertIn("title", form.errors)
        self.assertIn("author", form.errors)

    def test_edition_bounds(self):
        self.assertFalse(BookForm(data=self._valid_data(edition=0)).is_valid())
        self.assertFalse(BookForm(data=self._valid_data(edition=51)).is_valid())
        self.assertTrue(BookForm(data=self._valid_data(edition=1)).is_valid())
        self.assertTrue(BookForm(data=self._valid_data(edition=50)).is_valid())

    def test_copies_bounds(self):
        self.assertFalse(BookForm(data=self._valid_data(copies=0)).is_valid())
        self.assertFalse(BookForm(data=self._valid_data(copies=21)).is_valid())
        self.assertTrue(BookForm(data=self._valid_data(copies=1)).is_valid())
        self.assertTrue(BookForm(data=self._valid_data(copies=20)).is_valid())

    def test_invalid_status_choice_rejected(self):
        form = BookForm(data=self._valid_data(status="lost_forever"))
        self.assertFalse(form.is_valid())
        self.assertIn("status", form.errors)


class BookPermissionsAndCRUDTests(TestCase):
    """Verify public viewing and strict owner-only edit/delete/status permissions."""

    def setUp(self):
        self.owner = User.objects.create_user(
            username="owner_user", email="owner@gradhall.edu", password="Password123!"
        )
        self.other = User.objects.create_user(
            username="other_user", email="other@gradhall.edu", password="Password123!"
        )
        self.book = Book.objects.create(
            title="Convex Optimization",
            author="Stephen Boyd, Lieven Vandenberghe",
            isbn="978-0-521-83378-3",
            edition=1,
            category=Book.Category.MATHEMATICS,
            copies=1,
            status=Book.Status.AVAILABLE,
            exchange_type=Book.ExchangeType.LEND,
            owner=self.owner,
        )

    def test_anonymous_can_view_list_and_detail(self):
        self.assertEqual(self.client.get(reverse("books:home")).status_code, 200)
        self.assertEqual(self.client.get(reverse("books:list")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("books:detail", args=[self.book.pk])).status_code,
            200,
        )

    def test_anonymous_redirected_to_login_for_create_edit_delete(self):
        for url in [
            reverse("books:create"),
            reverse("books:update", args=[self.book.pk]),
            reverse("books:delete", args=[self.book.pk]),
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertIn(reverse("accounts:login"), resp.url)

    def test_non_owner_receives_403_on_update_delete_and_status_change(self):
        self.client.login(username="other_user", password="Password123!")

        self.assertEqual(
            self.client.get(reverse("books:update", args=[self.book.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("books:update", args=[self.book.pk]),
                data={"title": "Hacked Title"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("books:delete", args=[self.book.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("books:delete", args=[self.book.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("books:update_status", args=[self.book.pk]),
                data={"status": Book.Status.BORROWED},
            ).status_code,
            403,
        )
        self.book.refresh_from_db()
        self.assertEqual(self.book.title, "Convex Optimization")
        self.assertEqual(self.book.status, Book.Status.AVAILABLE)

    def test_owner_can_create_update_toggle_status_and_delete(self):
        self.client.login(username="owner_user", password="Password123!")

        # Create
        create_resp = self.client.post(
            reverse("books:create"),
            data={
                "title": "Deep Learning",
                "author": "Ian Goodfellow",
                "isbn": "978-0-262-03561-3",
                "edition": 1,
                "category": Book.Category.COMPUTER_SCIENCE,
                "exchange_type": Book.ExchangeType.LEND,
                "copies": 1,
                "status": Book.Status.AVAILABLE,
                "description": "Clean hardcover.",
            },
        )
        self.assertEqual(create_resp.status_code, 302)
        new_book = Book.objects.get(title="Deep Learning")
        self.assertEqual(new_book.owner, self.owner)

        # Quick status update
        status_resp = self.client.post(
            reverse("books:update_status", args=[self.book.pk]),
            data={"status": Book.Status.BORROWED},
        )
        self.assertEqual(status_resp.status_code, 302)
        self.book.refresh_from_db()
        self.assertEqual(self.book.status, Book.Status.BORROWED)

        # Update
        update_resp = self.client.post(
            reverse("books:update", args=[self.book.pk]),
            data={
                "title": "Convex Optimization (Annotated)",
                "author": self.book.author,
                "isbn": self.book.isbn,
                "edition": 2,
                "category": self.book.category,
                "exchange_type": Book.ExchangeType.SWAP,
                "copies": 1,
                "status": Book.Status.AVAILABLE,
                "description": "Updated notes.",
            },
        )
        self.assertEqual(update_resp.status_code, 302)
        self.book.refresh_from_db()
        self.assertEqual(self.book.title, "Convex Optimization (Annotated)")
        self.assertEqual(self.book.exchange_type, Book.ExchangeType.SWAP)

        # Delete confirmation GET + POST
        self.assertEqual(
            self.client.get(reverse("books:delete", args=[self.book.pk])).status_code,
            200,
        )
        del_resp = self.client.post(reverse("books:delete", args=[self.book.pk]))
        self.assertEqual(del_resp.status_code, 302)
        self.assertFalse(Book.objects.filter(pk=self.book.pk).exists())


class BorrowRequestRulesTests(TestCase):
    """Verify borrow-request validation, duplicate prevention, and owner responses."""

    def setUp(self):
        self.owner = User.objects.create_user(
            username="alice", email="alice@gradhall.edu", password="Password123!"
        )
        self.requester = User.objects.create_user(
            username="bob", email="bob@gradhall.edu", password="Password123!"
        )
        self.bystander = User.objects.create_user(
            username="carol", email="carol@gradhall.edu", password="Password123!"
        )
        self.book = Book.objects.create(
            title="Introduction to Algorithms",
            author="Thomas H. Cormen",
            isbn="978-0-262-04630-5",
            edition=4,
            category=Book.Category.COMPUTER_SCIENCE,
            copies=1,
            status=Book.Status.AVAILABLE,
            exchange_type=Book.ExchangeType.LEND,
            owner=self.owner,
        )

    def test_owner_cannot_request_own_book(self):
        self.client.login(username="alice", password="Password123!")
        resp = self.client.post(
            reverse("books:request_borrow", args=[self.book.pk]),
            data={"message": "Trying to request my own textbook listing."},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(BorrowRequest.objects.count(), 0)

    def test_short_message_rejected(self):
        self.client.login(username="bob", password="Password123!")
        resp = self.client.post(
            reverse("books:request_borrow", args=[self.book.pk]),
            data={"message": "   short  "},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(BorrowRequest.objects.count(), 0)

    def test_cannot_request_unavailable_book(self):
        self.book.status = Book.Status.RESERVED
        self.book.save(update_fields=["status"])

        self.client.login(username="bob", password="Password123!")
        resp = self.client.post(
            reverse("books:request_borrow", args=[self.book.pk]),
            data={"message": "Could I borrow this book next week please?"},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(BorrowRequest.objects.count(), 0)

    def test_duplicate_pending_request_prevented(self):
        self.client.login(username="bob", password="Password123!")
        url = reverse("books:request_borrow", args=[self.book.pk])

        first = self.client.post(
            url, data={"message": "Hi Alice! May I borrow CLRS for a week?"}
        )
        self.assertEqual(first.status_code, 302)
        self.assertEqual(BorrowRequest.objects.count(), 1)

        second = self.client.post(
            url, data={"message": "Sending a duplicate pending request here."}
        )
        self.assertEqual(second.status_code, 400)
        self.assertEqual(BorrowRequest.objects.count(), 1)

    def test_accepting_request_sets_book_reserved_and_enforces_owner_only(self):
        borrow_req = BorrowRequest.objects.create(
            book=self.book,
            requester=self.requester,
            message="Hi Alice! Can I borrow CLRS for my algorithms seminar?",
        )

        # Non-owner cannot respond
        self.client.login(username="carol", password="Password123!")
        forbidden = self.client.post(
            reverse("books:respond_request", args=[borrow_req.pk]),
            data={"action": "accept"},
        )
        self.assertEqual(forbidden.status_code, 403)

        # Owner accepts -> request accepted & book becomes Reserved
        self.client.login(username="alice", password="Password123!")
        resp = self.client.post(
            reverse("books:respond_request", args=[borrow_req.pk]),
            data={"action": "accept"},
        )
        self.assertEqual(resp.status_code, 302)
        borrow_req.refresh_from_db()
        self.book.refresh_from_db()
        self.assertEqual(borrow_req.status, BorrowRequest.Status.ACCEPTED)
        self.assertEqual(self.book.status, Book.Status.RESERVED)

    def test_declining_request_allows_new_request_later(self):
        borrow_req = BorrowRequest.objects.create(
            book=self.book,
            requester=self.requester,
            message="Hi Alice! Could I borrow this over the weekend?",
        )
        self.client.login(username="alice", password="Password123!")
        self.client.post(
            reverse("books:respond_request", args=[borrow_req.pk]),
            data={"action": "decline"},
        )
        borrow_req.refresh_from_db()
        self.book.refresh_from_db()
        self.assertEqual(borrow_req.status, BorrowRequest.Status.DECLINED)
        self.assertEqual(self.book.status, Book.Status.AVAILABLE)

        # Requester can submit a new pending request once previous was declined
        self.client.login(username="bob", password="Password123!")
        resp = self.client.post(
            reverse("books:request_borrow", args=[self.book.pk]),
            data={"message": "No worries! Would next Thursday work instead?"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(
            BorrowRequest.objects.filter(
                book=self.book, requester=self.requester, status=BorrowRequest.Status.PENDING
            ).count(),
            1,
        )


class PaginationAndFilteringTests(TestCase):
    """Verify 8-per-page pagination, edge cases, search, filters, and query preservation."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="reader", email="reader@gradhall.edu", password="Password123!"
        )
        valid_isbns = [
            "978-0-262-04630-5",
            "978-0-387-31073-2",
            "978-0-262-03561-3",
            "978-1-449-37332-0",
            "978-1-985-08659-3",
            "978-0-13-461099-3",
            "0-262-51087-1",
            "978-3-031-41025-3",
            "978-0-07-054235-8",
            "978-0-534-24312-8",
            "978-0-521-83378-3",
            "978-0-387-40272-7",
            "978-0-13-814757-0",
            "978-0-13-468571-7",
            "978-0-13-431965-0",
            "978-1-108-42041-9",
            "978-0-306-44790-7",
            "978-0-19-927029-3",
        ]
        for idx, isbn in enumerate(valid_isbns, start=1):
            Book.objects.create(
                title=f"Graduate Textbook {idx:02d}",
                author=f"Professor Author {idx:02d}",
                isbn=isbn,
                edition=1,
                category=(
                    Book.Category.COMPUTER_SCIENCE
                    if idx <= 10
                    else Book.Category.MATHEMATICS
                ),
                copies=1,
                status=(
                    Book.Status.AVAILABLE if idx % 2 == 0 else Book.Status.RESERVED
                ),
                exchange_type=(
                    Book.ExchangeType.SWAP if idx % 3 == 0 else Book.ExchangeType.LEND
                ),
                owner=self.user,
            )

    def test_pagination_eight_per_page_and_edge_cases(self):
        url = reverse("books:list")

        # Page 1: 8 items, Page 1 of 3
        resp1 = self.client.get(url)
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(len(resp1.context["books"]), 8)
        self.assertEqual(resp1.context["page_obj"].number, 1)
        self.assertEqual(resp1.context["paginator"].num_pages, 3)

        # Page 3: remaining 2 items
        resp3 = self.client.get(f"{url}?page=3")
        self.assertEqual(resp3.status_code, 200)
        self.assertEqual(len(resp3.context["books"]), 2)
        self.assertEqual(resp3.context["page_obj"].number, 3)

        # Non-integer -> page 1
        resp_alpha = self.client.get(f"{url}?page=notanumber")
        self.assertEqual(resp_alpha.status_code, 200)
        self.assertEqual(resp_alpha.context["page_obj"].number, 1)

        # Zero / negative -> page 1
        resp_zero = self.client.get(f"{url}?page=0")
        self.assertEqual(resp_zero.context["page_obj"].number, 1)
        resp_neg = self.client.get(f"{url}?page=-5")
        self.assertEqual(resp_neg.context["page_obj"].number, 1)

        # Out-of-range too large -> last page (page 3)
        resp_big = self.client.get(f"{url}?page=9999")
        self.assertEqual(resp_big.status_code, 200)
        self.assertEqual(resp_big.context["page_obj"].number, 3)
        self.assertEqual(len(resp_big.context["books"]), 2)

    def test_search_filters_sorting_and_querystring_preservation(self):
        url = reverse("books:list")

        # Hyphen-insensitive ISBN search
        resp_isbn = self.client.get(f"{url}?q=9780262046305")
        self.assertEqual(resp_isbn.status_code, 200)
        self.assertEqual(resp_isbn.context["total_results"], 1)

        # Category filter across pages preserves query string
        resp_cat = self.client.get(
            f"{url}?category={Book.Category.COMPUTER_SCIENCE}&sort=title_asc&page=2"
        )
        self.assertEqual(resp_cat.status_code, 200)
        self.assertEqual(resp_cat.context["total_results"], 10)
        self.assertEqual(len(resp_cat.context["books"]), 2)
        self.assertIn("category=computer_science", resp_cat.context["querystring"])
        self.assertIn("sort=title_asc", resp_cat.context["querystring"])
        self.assertNotIn("page=", resp_cat.context["querystring"])

        # Exchange type + status combined filter
        resp_combo = self.client.get(
            f"{url}?status={Book.Status.AVAILABLE}&exchange_type={Book.ExchangeType.SWAP}"
        )
        self.assertEqual(resp_combo.status_code, 200)
        for book in resp_combo.context["books"]:
            self.assertEqual(book.status, Book.Status.AVAILABLE)
            self.assertEqual(book.exchange_type, Book.ExchangeType.SWAP)

    def test_seed_books_command_runs_cleanly_and_is_idempotent(self):
        out = StringIO()
        call_command("seed_books", "--reset", stdout=out)
        self.assertEqual(Book.objects.count(), 26)
        self.assertGreaterEqual(BorrowRequest.objects.count(), 5)

        # Running again without --reset does not duplicate
        call_command("seed_books", stdout=out)
        self.assertEqual(Book.objects.count(), 26)
