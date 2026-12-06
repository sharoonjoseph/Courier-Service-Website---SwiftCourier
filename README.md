# SwiftCourier — Advanced Courier Management System

## Features
- Customer registration/login with password hashing
- Customer shipment booking and booking history
- Public tracking by tracking number
- Admin dashboard with shipment status updates
- SQLite persistence (database is created automatically)
- Responsive dashboard UI

## Run in VS Code
1. Open this folder in VS Code.
2. Create a virtual environment:
   `python3 -m venv .venv`
3. Activate it:
   - macOS/Linux: `source .venv/bin/activate`
   - Windows: `.venv\\Scripts\\activate`
4. Install: `pip install -r requirements.txt`
5. Create an admin account by setting environment variables before starting:
   - macOS/Linux: `export ADMIN_EMAIL=admin@swiftcourier.local`
   - macOS/Linux: `export ADMIN_PASSWORD=ChangeThisPassword123!`
   - Windows PowerShell: `$env:ADMIN_EMAIL="admin@swiftcourier.local"`
   - Windows PowerShell: `$env:ADMIN_PASSWORD="ChangeThisPassword123!"`
6. Run: `python app.py`
7. Open http://127.0.0.1:5000

If no admin environment variables are set, the app creates a demo admin:
`admin@swiftcourier.local` / `Admin123!`
Change this immediately for any real deployment.

## Demo flow
- Register a customer account.
- Sign in and create a shipment.
- Copy its tracking number and open `/track`.
- Sign in as admin and update shipment status.

## Important
This is an educational project. Before public deployment, configure a strong SECRET_KEY, use HTTPS, add CSRF protection and rate limiting, validate addresses and phone numbers, add email/SMS notifications, and use a production database.
