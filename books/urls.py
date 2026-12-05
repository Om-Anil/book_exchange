"""URL routing for the books app."""

from django.urls import path

from . import views

app_name = "books"

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("books/", views.BookListView.as_view(), name="list"),
    path("books/new/", views.BookCreateView.as_view(), name="create"),
    path("books/<int:pk>/", views.BookDetailView.as_view(), name="detail"),
    path("books/<int:pk>/edit/", views.BookUpdateView.as_view(), name="update"),
    path("books/<int:pk>/delete/", views.BookDeleteView.as_view(), name="delete"),
    path("books/<int:pk>/status/", views.update_book_status, name="update_status"),
    path(
        "books/<int:pk>/request/",
        views.create_borrow_request,
        name="request_borrow",
    ),
    path("dashboard/", views.DashboardView.as_view(), name="dashboard"),
    path(
        "dashboard/requests-received/",
        views.RequestsReceivedView.as_view(),
        name="requests_received",
    ),
    path(
        "requests/<int:pk>/respond/",
        views.respond_borrow_request,
        name="respond_request",
    ),
]
