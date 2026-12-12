# nexaai-saas-platform

An AI-powered SaaS platform built with React, FastAPI, SQLite, JWT authentication, AI integration,
credit management, and payment gateway integration.

A runnable local starter with registration/login, a credit wallet, Gemini-powered chat (optional),
and Razorpay test-mode checkout (optional).

## Requirements
- Python 3.11+
- Node.js 20+
- VS Code (or another editor)

## 1. Configure backend
Open a terminal in this folder:

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env
```

Open `backend/.env`. The app runs without API keys; authentication and local demo credits work.
Add `GEMINI_API_KEY` to enable Gemini. Add Razorpay test keys to enable checkout.

Run the API:
```bash
uvicorn app.main:app --reload
```
API docs: http://127.0.0.1:8000/docs

## 2. Run frontend
Open a second terminal at the project root:
```bash
cd frontend
npm install
copy .env.example .env
npm run dev
```
Open the URL printed by Vite (normally http://localhost:5173).

## 3. Razorpay test mode
Create a Razorpay account and use its **Test Mode** API key ID and secret in `backend/.env`.
The frontend calls the backend to create an order. Credits are added only after the backend verifies
the Razorpay payment signature. Configure a webhook later for robust production reconciliation.
No real payment is taken in test mode. Live UPI requires Razorpay account approval and activation.

## 4. Gemini
Set `GEMINI_API_KEY` in `backend/.env`. Without it, the chat endpoint returns a friendly setup message.
Do not put secrets in the React `.env` or commit `.env` files.

## 5. Docker
From the project root:
```bash
docker compose up --build
```
Frontend: http://localhost:5173; API: http://localhost:8000/docs.
The compose setup persists SQLite data in a Docker volume.

## Demo behavior
- New accounts receive 20 starter credits.
- Each successful AI chat costs 1 credit.
- Demo top-up adds 50 credits locally when Razorpay keys are not configured.
  This is clearly labelled DEMO and is not a real payment.
- When Razorpay keys are configured, the app uses Razorpay Checkout and signature verification.

## Important before production
This is a learning/portfolio starter, not a production-ready financial service. Before accepting real money:
- use PostgreSQL and managed secrets; do not rely on SQLite;
- add Razorpay webhooks, idempotency, refunds, reconciliation and payment-state handling;
- add email verification, password reset, rate limiting, CSRF/CORS review, audit logs and monitoring;
- review privacy, terms, tax and payment-provider requirements;
- never trust client-side payment status or client-supplied credit amounts.
