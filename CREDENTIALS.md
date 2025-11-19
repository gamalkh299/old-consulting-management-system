# Login Credentials

## Development Server

**URL:** http://127.0.0.1:8001

## User Accounts

All users have the password: `admin123`

| Username | Email | Password | Role |
|----------|-------|----------|------|
| **admin** | Admin@adaadevelopment.ae | admin123 | **Superuser** |
| manaf | munaf.f@adaadevelopment.ae | admin123 | User |
| samar | samar.m@adaadevelopment.ae | admin123 | User |
| ahmad | - | admin123 | User |
| fadi.f | fadi.f@adaadevelopment.ae | admin123 | User |
| ali | - | admin123 | User |
| mwafaq.k | mwafaq.k@adaadevelopment.ae | admin123 | User |
| mohamad.e | mohamad.e@adaadevelopment.ae | admin123 | User |
| munaf.f | munaf.f@adaadevelopment.ae | admin123 | User |
| esraa.m | esraa.m@adaadevelopment.ae | admin123 | User |
| moayad.i | moayad.i@adaadevelopment.ae | admin123 | User |
| nabhan.m | nabhan.m@adaadevelopment.ae | admin123 | User |
| almotasem.m | almotasem.m@adaadevelopment.ae | admin123 | User |
| mohamed.s | mohamed.s@adaadevelopment.ae | admin123 | User |
| abdelkarim.s | abdelkarim.s@adaadevelopment.ae | admin123 | User |

## Quick Start

```bash
# Install dependencies
poetry install

# Run migrations
poetry run python manage.py migrate

# Start development server
poetry run python manage.py runserver

# Or on a different port
poetry run python manage.py runserver 8001
```

## Admin Access

- **Admin Panel:** http://127.0.0.1:8001/admin/
- **Username:** admin
- **Password:** admin123
