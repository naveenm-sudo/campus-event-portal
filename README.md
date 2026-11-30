# Campus Event & Workshop Portal

A Django web application for a Postgraduate Computer Science Department. Students and staff can browse
workshops, coordinators can publish and manage them, and every user has a profile with a photo.

## Features

- Workshop catalog with **exactly 5 workshops per page** (Previous, Next, numbered pages, current page highlighted)
- Workshop details page, plus search by title, speaker or venue
- Full CRUD with the Django ORM and a delete confirmation page
- Signup (with profile photo), login with **username or email**, POST-only logout
- Profile page where users replace their photo (JPG, JPEG, PNG, WEBP, max 2 MB, verified with Pillow)
- Coordinator dashboard with totals and an actions table
- Client-side validation (HTML attributes + `static/js/validation.js`) **and** server-side validation (Django forms)
- Django admin with filters, search, ordering and date drill-down
- Production-ready: Gunicorn, WhiteNoise, PostgreSQL via `DATABASE_URL`, environment-based settings

## Roles and permissions

| Who | Can do |
| --- | --- |
| Visitor | Browse the catalog and details pages |
| Logged-in user | Everything above, plus add workshops and edit/delete **their own** workshops |
| Coordinator (member of the **Coordinators** group, or superuser) | Edit/delete **any** workshop, see every workshop on the dashboard |

Anyone else who tries to edit or delete a workshop they do not own receives a 403 page.

To make someone a coordinator: open `/admin/` > Users, tick **Staff status** (only if they need the admin site),
and add them to the **Coordinators** group. The `seed_workshops` command creates that group for you.

## Project structure

```
campus-event-portal/
├── manage.py
├── requirements.txt
├── build.sh                  # Render build script
├── render.yaml               # optional Render blueprint
├── .env.example
├── .gitignore
├── workshop_portal/          # project package
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── workshops/                # the app
│   ├── models.py             # Workshop, UserProfile
│   ├── forms.py              # all forms and validation
│   ├── views.py
│   ├── urls.py
│   ├── admin.py
│   ├── validators.py         # image validators
│   ├── permissions.py        # coordinator / owner rules
│   ├── backends.py           # username-or-email login
│   ├── signals.py            # auto-create profile
│   ├── context_processors.py
│   ├── utils.py              # Pillow image resize
│   ├── tests.py
│   └── management/commands/seed_workshops.py
├── templates/
│   ├── base.html
│   ├── 403.html, 404.html
│   ├── partials/             # navbar, footer, messages, form_field, pagination, ...
│   └── workshops/            # one template per page
├── static/
│   ├── css/style.css
│   ├── js/validation.js
│   └── images/default-avatar.svg
└── media/profile_images/     # uploaded photos (ignored by Git)
```

## Run locally on Windows (VS Code)

```powershell
cd campus-event-portal
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python manage.py makemigrations workshops
python manage.py migrate
python manage.py seed_workshops
python manage.py createsuperuser     # optional: your own admin account
python manage.py test                # optional: run the automated tests
python manage.py runserver
```

Open http://127.0.0.1:8000/. Demo logins created by `seed_workshops`:

- `coordinator` / `Coordinator@123` (coordinator, can open `/admin/`)
- `student` / `Student@123` (regular user)

Delete or change these accounts before any real deployment.

In VS Code press `Ctrl+Shift+P`, choose **Python: Select Interpreter**, and pick the interpreter inside `venv`.

## Git and GitHub

```bash
git init
git branch -M main
git add .
git commit -m "Initial Django project setup"
# create an empty repository on github.com first, then:
git remote add origin https://github.com/<your-username>/campus-event-portal.git
git push -u origin main
```

Suggested incremental history (commit after each stage while you build or re-create the project):

1. `Initial Django project setup`
2. `Add workshop and profile models`
3. `Implement authentication`
4. `Implement workshop CRUD`
5. `Add profile image validation`
6. `Add pagination`
7. `Improve responsive UI`
8. `Configure production deployment`

Before every push run `git status` and confirm that `.env`, `db.sqlite3`, `venv/` and uploaded photos are **not** listed.
Commit the `workshops/migrations/` folder after running `makemigrations`.

## Deploy on Render

1. Push the project to GitHub (see above).
2. On https://render.com create **New > PostgreSQL**. Pick the free plan, name it `workshop-db`, create it,
   and copy the **Internal Database URL**.
3. Create **New > Web Service**, connect your GitHub repository and set:
   - **Runtime:** Python 3
   - **Build Command:** `./build.sh`
   - **Start Command:** `gunicorn workshop_portal.wsgi:application`
4. Add these **Environment Variables**:

   | Key | Value |
   | --- | --- |
   | `PYTHON_VERSION` | `3.12.3` |
   | `DEBUG` | `False` |
   | `SECRET_KEY` | a long random string (see `.env.example` for a generator command) |
   | `DATABASE_URL` | the Internal Database URL from step 2 |
   | `ALLOWED_HOSTS` | your service hostname, e.g. `campus-workshops.onrender.com` |
   | `CSRF_TRUSTED_ORIGINS` | `https://campus-workshops.onrender.com` |

5. Click **Create Web Service**. `build.sh` installs packages, runs `collectstatic` and applies migrations.
6. Open the **Shell** tab of the service (or run locally against the database) and create your admin:
   `python manage.py createsuperuser`. Optionally load demo data with `python manage.py seed_workshops`.

### Persistent profile photos

Render's filesystem is wiped on every deploy and restart, so uploaded photos need persistent storage.

- **Render persistent disk (paid instance):** add a disk mounted at `/var/data`, then set the environment
  variable `MEDIA_ROOT=/var/data/media`. Photos then survive deploys. Disks are not available on the free plan.
- **Free-plan demo:** photos work but disappear after a redeploy or restart. The default avatar is shown again.
- **Object storage (S3, Cloudflare R2):** install `django-storages[s3]` and point the `default` entry of
  `STORAGES` in `settings.py` at `storages.backends.s3.S3Storage`. Remove the `re_path` media route in
  `workshop_portal/urls.py` when you do this.

Note that the free Render PostgreSQL database expires after a limited period, so check Render's current free-tier terms.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Django secret key (required when `DEBUG=False`) |
| `DEBUG` | `True` locally, `False` in production |
| `ALLOWED_HOSTS` | Comma-separated hostnames |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated origins, including `https://` |
| `DATABASE_URL` | PostgreSQL URL. Empty means local SQLite |
| `DB_SSL_REQUIRE` | `True` only when using Render's external database URL |
| `MEDIA_ROOT` | Folder for uploaded photos (persistent disk path on Render) |

## Troubleshooting

- **`ModuleNotFoundError: No module named 'django'`**: the virtual environment is not active. Run `.\venv\Scripts\Activate.ps1`.
- **`no such table`**: run `python manage.py migrate`.
- **Images or CSS missing on Render**: check the build log for `collectstatic`, and confirm `DEBUG=False` plus the media note above.
- **`DisallowedHost` error**: add the hostname to `ALLOWED_HOSTS`.
- **`CSRF verification failed` on Render**: set `CSRF_TRUSTED_ORIGINS` with the full `https://...` origin.
- **Fonts and icons look plain**: they load from CDNs (Google Fonts, jsDelivr), so an internet connection is needed. The layout still works without them.
