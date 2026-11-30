# Viva Questions and Answers

## Django basics

**1. What is Django and which pattern does it follow?**
A high-level Python web framework. It follows MTV (Model, Template, View): models describe data, templates render HTML, and views hold the request-handling logic. URLs route requests to views.

**2. What is the difference between a project and an app?**
The project (`workshop_portal`) holds settings and the root URL configuration. An app (`workshops`) is a reusable module with models, views and forms. One project can contain many apps.

**3. How does a request travel through this project?**
Browser, then middleware, then `workshop_portal/urls.py`, then `workshops/urls.py`, then a view. The view uses forms and the ORM, and renders a template that extends `base.html`. The response travels back through middleware.

**4. What is template inheritance?**
`base.html` defines the navbar, footer and `{% block title %}` / `{% block content %}`. Every page uses `{% extends "base.html" %}` and fills only the blocks, so the layout is written once.

**5. What does `{% csrf_token %}` do?**
It adds a hidden token to POST forms. Django's CSRF middleware rejects POST requests without a valid token, which stops other sites from submitting forms on a logged-in user's behalf.

## Models and ORM

**6. Which models did you create and how are they related?**
`Workshop` (title, speaker, date, times, venue, seat limit, description, timestamps) has a ForeignKey `created_by` to `User`. `UserProfile` has a OneToOneField to `User` plus the profile image.

**7. Why use ForeignKey for `created_by` and OneToOneField for the profile?**
One user can create many workshops (one-to-many). Each user has exactly one profile (one-to-one).

**8. What does `makemigrations` do compared with `migrate`?**
`makemigrations` writes migration files that describe model changes. `migrate` applies those files to the database.

**9. Show the ORM operations used for CRUD.**
Create: `Workshop.objects.create(...)`. Read: `Workshop.objects.all()`, `.filter()`, `.get()` (through `get_object_or_404`). Update: `workshop.save()`. Delete: `workshop.delete()`.

**10. What is `select_related` and why is it used?**
It joins the related `User` row in the same SQL query, so listing workshops with the creator's name does not run one extra query per row (the N+1 problem).

**11. How is a profile created automatically?**
A `post_save` signal in `signals.py` creates a `UserProfile` whenever a new `User` is saved. `apps.py` imports the signals in `ready()`.

## Validation

**12. Why validate on both client and server?**
Client-side checks give instant feedback. They can be bypassed (disabling JavaScript, crafting requests), so Django forms repeat every rule on the server. The server is the authority.

**13. Where is "end time must be after start time" enforced?**
In `Workshop.clean()`, which a ModelForm calls automatically. The admin site therefore gets the same rule as the public form.

**14. How do you stop past dates for new workshops but still allow editing old ones?**
`WorkshopForm.clean_session_date()` checks `self.is_new` (the instance has no primary key yet). Only new workshops must be today or later.

**15. Explain `clean_<field>()` versus `clean()`.**
`clean_<field>()` validates one field and returns its cleaned value (for example `clean_seat_limit`). `clean()` validates relationships between fields after all fields were cleaned.

## Authentication and security

**16. How are passwords stored?**
Hashed with Django's PBKDF2 hasher (salted). Plain-text passwords are never stored.

**17. How does login with username or email work?**
A custom backend (`EmailOrUsernameBackend`) looks up a user by username or email, case-insensitively, then checks the password with `check_password`. It is registered in `AUTHENTICATION_BACKENDS`.

**18. Why is logout a POST request?**
A GET logout link can be triggered by an image tag on another site. POST with a CSRF token prevents that. Django 5 enforces POST for its own `LogoutView`.

**19. How do you protect pages and records?**
`@login_required` protects views. `can_manage_workshop()` allows only the creator or a coordinator, otherwise the view raises `PermissionDenied` (HTTP 403).

**20. Which production security settings are enabled?**
`DEBUG=False`, a `SECRET_KEY` from the environment, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, secure cookies, HTTPS redirect and HSTS when `DEBUG` is off.

## Images and files

**21. How is the profile image validated?**
Extension (JPG, JPEG, PNG, WEBP), size (max 2 MB), and content: Pillow opens the file and verifies the real format, so a renamed text file or GIF is rejected.

**22. How does the default image work?**
`UserProfile.image_url` returns the uploaded image URL or the static `default-avatar.svg`.

**23. What happens to the old photo when a user uploads a new one?**
`UserProfile.save()` compares with the stored record and deletes the previous file from disk.

**24. Why `enctype="multipart/form-data"` and `request.FILES`?**
File uploads are only sent with multipart encoding, and Django places them in `request.FILES`, not `request.POST`.

## Pagination

**25. How is pagination implemented?**
`Paginator(queryset, 5)` and `paginator.get_page(request.GET.get("page"))`. `get_page` returns page 1 for non-numbers and the last page for out-of-range numbers. The template uses `has_previous`, `has_next` and the page range, disabling Previous on page 1 and Next on the last page.

**26. Why must the queryset be ordered?**
Pages are slices of the result. Without a stable order, items could repeat or vanish between pages. `Workshop.Meta.ordering` provides it.

## Deployment

**27. Why Gunicorn and WhiteNoise?**
`runserver` is for development only. Gunicorn is the production WSGI server. WhiteNoise serves collected static files efficiently from the same app.

**28. What does `collectstatic` do?**
It copies static files from every app and `STATICFILES_DIRS` into `STATIC_ROOT`, where WhiteNoise serves them.

**29. How does the project switch from SQLite to PostgreSQL?**
`dj-database-url` reads `DATABASE_URL`. If it is set, PostgreSQL is used. If not, SQLite is used locally.

**30. Why are uploaded images a problem on Render and how is it solved?**
The container filesystem is temporary. Use a Render persistent disk with `MEDIA_ROOT=/var/data/media`, or external object storage.

**31. Why keep `.env` out of Git?**
It holds secrets (`SECRET_KEY`, database password). A leaked key would let attackers forge sessions. `.gitignore` excludes it and `.env.example` documents the variables.
