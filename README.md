# SmartSpend — Intelligent Finance Tracker

Modern cross-platform personal finance app (Mobile & Web) for tracking expenses, budgets, and financial habits.

## Screenshots

| Dashboard | Auth (Cross-Browser) | Notifications |
|-----------|----------------------|---------------|
| ![Dashboard](assets/screenshots/dashboard.png) | ![Auth](assets/screenshots/Auth_Cross-Browser.png) | ![Notifications](assets/screenshots/Notification.png) |

## Features

- Cross-platform: Android, iOS, Web, Windows
- Secure auth: email/password with email verification, Google Sign-In, biometric unlock, password reset
- Offline-first: transaction & category sync queues
- Dashboard charts, budget alerts, CSV/PDF export
- Recurring transactions + AI assistant with confirmable actions
- English/French localization

## Tech Stack

| Layer | Stack |
|-------|-------|
| Frontend | Flutter, Provider, Hive, fl_chart |
| Backend | Django 5, DRF, SimpleJWT |
| Database | SQLite (local dev) / MySQL (production) |

## Project structure

```
SmartSpend-App/
├── backend/           # Django REST API
├── frontend_new/      # Flutter app
├── assets/            # Screenshots & media
└── .github/workflows/ # CI
```

## Quick start

### 1. Backend

```bash
cd backend
python -m venv venv
.\venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py runserver
```

Set `USE_SQLITE=True` in `.env` for local dev without MySQL.

Generate a real secret before starting the server:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Paste the result into `SECRET_KEY` in `.env`. `DEBUG` now defaults to `False`; set `DEBUG=True` only for local development. `CORS_ALLOW_ALL_ORIGINS` is also opt-in and should remain `False` in production.

### 2. Frontend

```bash
cd frontend_new
flutter pub get
flutter run -d chrome --web-port=5000
```

For a deployed API, pass the URL at build time instead of editing source:

```bash
flutter run --dart-define=API_BASE_URL=https://api.example.com
flutter build web --dart-define=API_BASE_URL=https://api.example.com
```

Android development can reach `http://10.0.2.2:8000`; the checked-in network security config only permits cleartext for localhost/emulator hosts. Use HTTPS for all deployed hosts.

Full setup details (Google OAuth, env vars, tests): see **[frontend_new/README.md](frontend_new/README.md)**.

## Mobile release configuration

The application ID / bundle identifier is `com.smartspend.app`.
If you change it, update the Google OAuth Android/iOS client registrations and the iOS reversed-client-ID URL scheme.

Android release signing is configured through `frontend_new/android/key.properties`:

```bash
cp frontend_new/android/key.properties.example frontend_new/android/key.properties
# Fill in the keystore path, alias, and passwords; never commit this file.
flutter build appbundle --release --dart-define=API_BASE_URL=https://api.example.com
```

Without `key.properties`, local release builds fall back to debug signing and are **not suitable for store distribution**. iOS release builds still require selecting the production development team and provisioning profile in Xcode.

## Recurring transactions

Recurring rules are executed by a management command. Run it once per day from cron, Task Scheduler, or your deployment scheduler:

```bash
cd backend
python manage.py process_recurring_transactions
```

The command is atomic per rule, catches up missed occurrences, handles leap days, and skips rules whose category was deleted. It must be scheduled externally; the repository does not include a running scheduler.

## Contributing

1. Fork the repo
2. Create a branch: `git checkout -b feature/your-feature`
3. Commit and push
4. Open a Pull Request

## License

MIT License
