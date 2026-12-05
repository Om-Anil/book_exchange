"""Views for the Community Library & Book Exchange Hub."""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Value
from django.db.models.functions import Replace
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from .forms import BookForm, BookStatusForm, BorrowRequestForm
from .models import Book, BorrowRequest

User = get_user_model()


class BookOwnerMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Allow access only to the owner of the Book; return 403 for other users."""

    def test_func(self) -> bool:
        return self.get_object().owner_id == self.request.user.id

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return redirect_to_login(
                self.request.get_full_path(),
                self.get_login_url(),
                self.get_redirect_field_name(),
            )
        raise PermissionDenied("Only the owner of this listing can modify or delete it.")


class HomeView(TemplateView):
    """Landing page with hero search, live community stats, and recent books."""

    template_name = "books/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["total_books"] = Book.objects.count()
        context["available_books"] = Book.objects.filter(
            status=Book.Status.AVAILABLE
        ).count()
        context["total_members"] = User.objects.filter(is_active=True).count()
        context["recent_books"] = Book.objects.select_related(
            "owner", "owner__profile"
        )[:8]
        category_counts = dict(
            Book.objects.values_list("category").annotate(total=Count("id"))
        )
        context["category_cards"] = [
            {
                "value": value,
                "label": label,
                "count": category_counts.get(value, 0),
            }
            for value, label in Book.Category.choices
            if category_counts.get(value, 0) > 0
        ][:6]
        return context


SORT_OPTIONS = {
    "newest": ("Newest first", "-created_at"),
    "oldest": ("Oldest first", "created_at"),
    "title_asc": ("Title (A–Z)", "title"),
    "title_desc": ("Title (Z–A)", "-title"),
    "author_asc": ("Author (A–Z)", "author"),
}


def safe_paginate(queryset, page_param, per_page: int = 8):
    """
    Paginate queryset safely:
    - Non-integer or <= 0 page parameter -> page 1
    - Out-of-range (> num_pages) page parameter -> last page
    """
    paginator = Paginator(queryset, per_page)
    try:
        page_number = int(page_param)
    except (TypeError, ValueError):
        page_number = 1

    if page_number < 1:
        page_number = 1
    elif page_number > paginator.num_pages:
        page_number = paginator.num_pages

    page_obj = paginator.page(page_number)
    return paginator, page_obj


class BookListView(ListView):
    """Public book catalog with search, filters, sorting, and 8-per-page pagination."""

    model = Book
    template_name = "books/book_list.html"
    context_object_name = "books"
    paginate_by = 8

    def get_filter_params(self):
        params = self.request.GET
        q = params.get("q", "").strip()
        category = params.get("category", "").strip()
        status = params.get("status", "").strip()
        exchange_type = params.get("exchange_type", "").strip()
        sort = params.get("sort", "newest").strip()

        if category not in Book.Category.values:
            category = ""
        if status not in Book.Status.values:
            status = ""
        if exchange_type not in Book.ExchangeType.values:
            exchange_type = ""
        if sort not in SORT_OPTIONS:
            sort = "newest"

        return {
            "q": q,
            "category": category,
            "status": status,
            "exchange_type": exchange_type,
            "sort": sort,
        }

    def get_queryset(self):
        filters = self.get_filter_params()
        qs = Book.objects.select_related("owner", "owner__profile")

        if filters["q"]:
            query = filters["q"]
            compact_isbn = query.replace("-", "").replace(" ", "")
            qs = qs.annotate(
                clean_isbn=Replace(
                    Replace("isbn", Value("-"), Value("")),
                    Value(" "),
                    Value(""),
                )
            ).filter(
                Q(title__icontains=query)
                | Q(author__icontains=query)
                | Q(isbn__icontains=query)
                | Q(clean_isbn__icontains=compact_isbn)
            )

        if filters["category"]:
            qs = qs.filter(category=filters["category"])
        if filters["status"]:
            qs = qs.filter(status=filters["status"])
        if filters["exchange_type"]:
            qs = qs.filter(exchange_type=filters["exchange_type"])

        order_field = SORT_OPTIONS[filters["sort"]][1]
        return qs.order_by(order_field, "id")

    def paginate_queryset(self, queryset, page_size):
        paginator, page_obj = safe_paginate(
            queryset, self.request.GET.get("page"), per_page=page_size
        )
        return paginator, page_obj, page_obj.object_list, page_obj.has_other_pages()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        filters = self.get_filter_params()
        paginator = context["paginator"]
        page_obj = context["page_obj"]

        query_params = self.request.GET.copy()
        query_params.pop("page", None)

        context.update(
            {
                "filters": filters,
                "has_active_filters": any(
                    [
                        filters["q"],
                        filters["category"],
                        filters["status"],
                        filters["exchange_type"],
                        filters["sort"] != "newest",
                    ]
                ),
                "category_choices": Book.Category.choices,
                "status_choices": Book.Status.choices,
                "exchange_type_choices": Book.ExchangeType.choices,
                "sort_choices": [
                    (key, label) for key, (label, _) in SORT_OPTIONS.items()
                ],
                "querystring": query_params.urlencode(),
                "elided_page_range": paginator.get_elided_page_range(
                    page_obj.number, on_each_side=1, on_ends=1
                ),
                "total_results": paginator.count,
            }
        )
        return context


class BookDetailView(DetailView):
    """Book detail page with owner actions and borrow request form."""

    model = Book
    template_name = "books/book_detail.html"
    context_object_name = "book"

    def get_queryset(self):
        return Book.objects.select_related("owner", "owner__profile")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        book = self.object
        user = self.request.user
        is_owner = user.is_authenticated and book.owner_id == user.id
        existing_pending = None
        if user.is_authenticated and not is_owner:
            existing_pending = BorrowRequest.objects.filter(
                book=book,
                requester=user,
                status=BorrowRequest.Status.PENDING,
            ).first()

        context["is_owner"] = is_owner
        context["existing_pending_request"] = existing_pending
        context["status_form"] = BookStatusForm(instance=book) if is_owner else None
        context["borrow_form"] = kwargs.get("borrow_form") or BorrowRequestForm(
            book=book,
            requester=user if user.is_authenticated else None,
        )
        context["pending_requests_count"] = book.borrow_requests.filter(
            status=BorrowRequest.Status.PENDING
        ).count()
        context["related_books"] = (
            Book.objects.filter(category=book.category)
            .exclude(pk=book.pk)
            .select_related("owner", "owner__profile")[:4]
        )
        return context


class BookCreateView(LoginRequiredMixin, CreateView):
    """Create a new book listing owned by the logged-in resident."""

    model = Book
    form_class = BookForm
    template_name = "books/book_form.html"

    def form_valid(self, form):
        form.instance.owner = self.request.user
        messages.success(
            self.request,
            f'"{form.instance.title}" has been added to the community library.',
        )
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(
            self.request,
            "Could not save your book listing. Please fix the errors below.",
        )
        return super().form_invalid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = "Add a Book to the Library"
        context["submit_label"] = "Publish Listing"
        return context


class BookUpdateView(BookOwnerMixin, UpdateView):
    """Update an existing book listing (owner only)."""

    model = Book
    form_class = BookForm
    template_name = "books/book_form.html"

    def form_valid(self, form):
        old_cover = None
        if self.object.pk:
            old_cover = Book.objects.filter(pk=self.object.pk).values_list(
                "cover_image", flat=True
            ).first()
        response = super().form_valid(form)
        new_cover = self.object.cover_image.name if self.object.cover_image else ""
        if old_cover and old_cover != new_cover:
            self.object.cover_image.storage.delete(old_cover)
        messages.success(
            self.request, f'"{self.object.title}" has been updated.'
        )
        return response

    def form_invalid(self, form):
        messages.error(
            self.request, "Could not update the listing. Please check the errors below."
        )
        return super().form_invalid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = f"Edit {self.object.title}"
        context["submit_label"] = "Save Changes"
        return context


class BookDeleteView(BookOwnerMixin, DeleteView):
    """Delete confirmation and removal of a book listing (owner only)."""

    model = Book
    template_name = "books/book_confirm_delete.html"
    context_object_name = "book"
    success_url = reverse_lazy("books:dashboard")

    def form_valid(self, form):
        title = self.object.title
        cover = self.object.cover_image
        if cover and cover.name:
            cover.storage.delete(cover.name)
        messages.success(
            self.request, f'"{title}" has been removed from the library.'
        )
        return super().form_valid(form)


@login_required
@require_POST
def update_book_status(request, pk: int):
    """Allow a book's owner to quickly update availability status."""
    book = get_object_or_404(Book, pk=pk)
    if book.owner_id != request.user.id:
        raise PermissionDenied("Only the book owner can change its status.")

    form = BookStatusForm(request.POST, instance=book)
    if form.is_valid():
        form.save()
        messages.success(
            request,
            f'Status for "{book.title}" updated to {book.get_status_display()}.',
        )
    else:
        messages.error(request, "Invalid availability status selected.")

    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(next_url)
    return redirect(book.get_absolute_url())


@login_required
@require_POST
def create_borrow_request(request, pk: int):
    """Submit a borrow/swap request for an available book."""
    book = get_object_or_404(Book.objects.select_related("owner", "owner__profile"), pk=pk)
    form = BorrowRequestForm(request.POST, book=book, requester=request.user)

    if form.is_valid():
        borrow_request = form.save(commit=False)
        borrow_request.book = book
        borrow_request.requester = request.user
        borrow_request.status = BorrowRequest.Status.PENDING
        borrow_request.full_clean()
        borrow_request.save()
        messages.success(
            request,
            f'Your request for "{book.title}" has been sent to {book.owner.username}.',
        )
        return redirect("books:detail", pk=book.pk)

    # Re-render book detail with inline errors
    for error in form.non_field_errors():
        messages.error(request, error)
    detail_view = BookDetailView()
    detail_view.request = request
    detail_view.object = book
    context = detail_view.get_context_data(object=book, borrow_form=form)
    return render(request, "books/book_detail.html", context, status=400)


class DashboardView(LoginRequiredMixin, TemplateView):
    """Resident dashboard showing My Listings, My Requests, and Requests Received."""

    template_name = "books/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        my_listings = (
            Book.objects.filter(owner=user)
            .annotate(
                pending_count=Count(
                    "borrow_requests",
                    filter=Q(borrow_requests__status=BorrowRequest.Status.PENDING),
                )
            )
            .prefetch_related("borrow_requests")
        )
        my_requests = BorrowRequest.objects.filter(requester=user).select_related(
            "book", "book__owner", "book__owner__profile"
        )
        requests_received = BorrowRequest.objects.filter(
            book__owner=user
        ).select_related("book", "requester", "requester__profile")

        active_tab = self.request.GET.get("tab", "listings")
        if active_tab not in {"listings", "my_requests", "received"}:
            active_tab = "listings"

        context.update(
            {
                "my_listings": my_listings,
                "my_requests": my_requests,
                "requests_received": requests_received,
                "pending_received_count": requests_received.filter(
                    status=BorrowRequest.Status.PENDING
                ).count(),
                "status_choices": Book.Status.choices,
                "active_tab": active_tab,
            }
        )
        return context


class RequestsReceivedView(LoginRequiredMixin, ListView):
    """Dedicated Requests Received page for book owners to accept or decline."""

    model = BorrowRequest
    template_name = "books/requests_received.html"
    context_object_name = "requests_received"

    def get_queryset(self):
        return BorrowRequest.objects.filter(
            book__owner=self.request.user
        ).select_related("book", "requester", "requester__profile")


@login_required
@require_POST
def respond_borrow_request(request, pk: int):
    """Allow a book owner to accept or decline an incoming borrow request."""
    borrow_request = get_object_or_404(
        BorrowRequest.objects.select_related("book", "requester"),
        pk=pk,
    )
    if borrow_request.book.owner_id != request.user.id:
        raise PermissionDenied("Only the book owner can respond to this request.")

    action = request.POST.get("action", "").strip().lower()
    if borrow_request.status != BorrowRequest.Status.PENDING:
        messages.warning(
            request,
            f"This request has already been {borrow_request.get_status_display().lower()}.",
        )
    elif action == "accept":
        with transaction.atomic():
            borrow_request.status = BorrowRequest.Status.ACCEPTED
            borrow_request.save(update_fields=["status"])
            book = borrow_request.book
            book.status = Book.Status.RESERVED
            book.save(update_fields=["status", "updated_at"])
        messages.success(
            request,
            f'Accepted request from {borrow_request.requester.username}. "{borrow_request.book.title}" is now marked Reserved.',
        )
    elif action == "decline":
        borrow_request.status = BorrowRequest.Status.DECLINED
        borrow_request.save(update_fields=["status"])
        messages.info(
            request,
            f"Declined request from {borrow_request.requester.username}.",
        )
    else:
        messages.error(request, "Invalid request action.")

    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(next_url)
    return redirect("books:requests_received")
