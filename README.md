# GradHall Library — Community Library & Book Exchange Hub

A peer-to-peer Django 5 web application for a postgraduate student housing complex where residents list textbooks, reference manuals, and exam guides to **lend** or **swap** right down the hall.

---

## Features

- **Warm Library Aesthetic**: Mobile-first responsive design with deep forest green (`#1B4332`), burgundy (`#7A2E3B`), cream parchment (`#FAF6EE`), Playfair Display serif headings, and stylized hardcover placeholders when a book has no cover image.
- **Full Book CRUD & Owner Permissions**: Authenticated residents can add listings, quickly toggle availability (`Available`, `Reserved`, `Borrowed`), edit, or delete their own books. Non-owners attempting to edit, delete, or change status receive `403 Forbidden`.
- **Borrow & Swap Request Workflow**: Residents send borrow/swap inquiries (min 10 characters) on available books. Duplicate pending requests, self-requests, and requests on unavailable books are blocked both in the browser and on the server. Owners review requests on their **Dashboard** or **Requests Received** page; accepting a request automatically marks the book **Reserved**.
- **Dual Client + Server Validation**:
  - Real **ISBN-10** and **ISBN-13** format and checksum validation (hyphens allowed).
  - Stripped non-empty title/author, edition `1–50`, copies `1–20`, valid status/exchange choices.
  - Avatar upload validation: `JPG`/`JPEG`/`PNG`/`WEBP` only, max `2 MB`, verified as a real image with Pillow (and decoded in-browser on the client), automatic cleanup of replaced avatar files, and a bundled default avatar fallback.
- **Catalog Search, Filters, Sorting & Safe Pagination**:
  - Hyphen-insensitive search across title, author, and ISBN.
  - Filter by subject category, availability status, and exchange type (`Lend` / `Swap only`), plus 5 sorting modes.
  - 8 books per page using Django `Paginator`, preserving active query strings across pages and safely normalizing invalid (`?page=abc`, `?page=0`) or out-of-range (`?page=999`) page numbers.
- **Production-Ready Configuration**: Environment-driven settings via `python-decouple`, SQLite locally / `DATABASE_URL` (PostgreSQL) in production, WhiteNoise compressed manifest static files, Gunicorn `Procfile`, `runtime.txt`, and `build.sh`.

---

## Tech Stack

- **Backend**: Python 3.11+ (tested on 3.13), Django 5.2, Pillow, WhiteNoise, Gunicorn, `dj-database-url`, `python-decouple`, `psycopg2-binary`
- **Frontend**: HTML5, custom mobile-first CSS (CSS variables, Flexbox/Grid), Vanilla JavaScript
- **Database**: SQLite locally, PostgreSQL via `DATABASE_URL` in production

---

## Local Setup

1. **Create and activate a virtual environment**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables**

   Copy `.env.example` to `.env` and adjust values as needed for local development:

   ```bash
   cp .env.example .env
   ```

   For local development, keep `DEBUG=True` and leave `DATABASE_URL` unset to use SQLite.

4. **Apply migrations**

   ```bash
   python manage.py migrate
   ```

5. **Seed demo residents, 26 textbooks, and sample borrow requests**

   ```bash
   python manage.py seed_books
   ```

   > Pass `--reset` (`python manage.py seed_books --reset`) to wipe existing books/requests and re-seed from scratch.

6. **Run the development server**

   ```bash
   python manage.py runserver
   ```

   Visit <http://127.0.0.1:8000/>.

---

## Demo Resident Accounts

All seeded demo accounts use the password **`DemoPass123!`**:

| Username | Name | Department | Wing |
| --- | --- | --- | --- |
| `ananya` | Ananya Sharma | Computer Science (MSc) | Oak Wing, Apt 304 |
| `marcus` | Marcus Chen | Applied Mathematics (PhD) | Maple Wing, Apt 212 |
| `priya` | Priya Nair | Electrical Engineering (MEng) | Cedar Wing, Apt 408 |
| `liam` | Liam O'Connor | Quantitative Economics (MSc) | Birch Wing, Apt 115 |
| `sofia` | Sofia Rodriguez | Molecular Biology (PhD) | Oak Wing, Apt 509 |

---

## Running Tests & System Checks

```bash
# Run full test suite (ISBN, permissions, avatar upload/cleanup, borrow rules, pagination)
python manage.py test -v 2

# Django system checks
python manage.py check

# Production deployment checklist (override DEBUG=False and strong SECRET_KEY)
DEBUG=False SECRET_KEY="your-long-random-production-secret-key" ALLOWED_HOSTS="example.com" python manage.py check --deploy
```

---

## Production Deployment

This project is pre-configured for PaaS hosts such as **Render**, **Railway**, or **Heroku**.

### 1. Required Environment Variables

Set these in your host's environment settings (never commit `.env`):

| Variable | Example / Notes |
| --- | --- |
| `SECRET_KEY` | Strong 50+ char random string (`python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`) |
| `DEBUG` | `False` (default in `settings.py`) |
| `ALLOWED_HOSTS` | `your-app.onrender.com,library.yourdomain.edu` |
| `CSRF_TRUSTED_ORIGINS` | `https://your-app.onrender.com,https://library.yourdomain.edu` |
| `DATABASE_URL` | `postgres://user:password@host:5432/dbname` |

When `DEBUG=False`, HTTPS hardening (`SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, and `SECURE_HSTS_SECONDS=31536000`) is automatically enabled and can be tuned via environment variables.

### 2. Build & Start Commands

- **Build command**: `./build.sh` (installs requirements, runs `collectstatic`, applies migrations)
- **Start command**: `gunicorn book_exchange.wsgi:application --bind 0.0.0.0:$PORT --workers 3` (defined in `Procfile`)

### 3. Static & Media Files in Production

- **Static files**: Served directly and efficiently by **WhiteNoise** (`CompressedManifestStaticFilesStorage`) from `STATIC_ROOT` (`staticfiles/`).
- **Media uploads (avatars & book covers)**: Ephemeral containers on PaaS hosts wipe local `media/` files on redeploy. In production, either:
  1. Attach a **persistent disk** mounted at `media/`, **or**
  2. Switch to cloud object storage (Amazon S3, Cloudflare R2, Google Cloud Storage, or Cloudinary) by installing `django-storages` (or `django-cloudinary-storage`) and setting the `DEFAULT_FILE_STORAGE_BACKEND` environment variable (used by `STORAGES["default"]["BACKEND"]` in `book_exchange/settings.py`), e.g.:

     ```bash
     DEFAULT_FILE_STORAGE_BACKEND=storages.backends.s3.S3Storage
     ```
