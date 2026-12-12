import hashlib, hmac
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google import genai
from .config import (APP_NAME, FRONTEND_ORIGIN, GEMINI_API_KEY, GEMINI_MODEL,
                     RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET)
from .db import connect, init_db
from .schemas import RegisterIn, LoginIn, ChatIn
from .security import hash_password, verify_password, create_token, decode_token

app = FastAPI(title=APP_NAME, version="1.0.0")
frontend_origins = [FRONTEND_ORIGIN]
if FRONTEND_ORIGIN == "http://localhost:5173":
    frontend_origins.append("http://127.0.0.1:5173")
app.add_middleware(
    CORSMiddleware, allow_origins=frontend_origins, allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"]
)
init_db()

security = HTTPBearer(auto_error=False)

def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(security)):
    if credentials is None:
        raise HTTPException(401, "Please log in")
    try:
        user_id = decode_token(credentials.credentials)
    except ValueError:
        raise HTTPException(401, "Session expired. Please log in again.")
    with connect() as conn:
        row = conn.execute("SELECT id,name,email,credits FROM users WHERE id=?", (user_id,)).fetchone()
    if not row:
        raise HTTPException(401, "User not found")
    return dict(row)

@app.get("/")
def root():
    return {"message": f"{APP_NAME} API is running", "docs": "/docs"}

@app.post("/auth/register")
def register(data: RegisterIn):
    with connect() as conn:
        exists = conn.execute("SELECT id FROM users WHERE email=?", (data.email.lower(),)).fetchone()
        if exists:
            raise HTTPException(409, "Email is already registered")
        cur = conn.execute(
            "INSERT INTO users(name,email,password_hash,credits) VALUES(?,?,?,20)",
            (data.name.strip(), data.email.lower(), hash_password(data.password))
        )
        user_id = cur.lastrowid
    return {"access_token": create_token(user_id), "token_type":"bearer"}

@app.post("/auth/login")
def login(data: LoginIn):
    with connect() as conn:
        row = conn.execute("SELECT id,password_hash FROM users WHERE email=?", (data.email.lower(),)).fetchone()
    if not row or not verify_password(data.password, row["password_hash"]):
        raise HTTPException(401, "Incorrect email or password")
    return {"access_token": create_token(row["id"]), "token_type":"bearer"}

@app.get("/me")
def me(user=Depends(current_user)):
    return user

@app.post("/ai/chat")
def ai_chat(data: ChatIn, user=Depends(current_user)):
    if user["credits"] < 1:
        raise HTTPException(402, "You are out of credits. Please top up.")
    if not GEMINI_API_KEY:
        answer = "Gemini is not configured yet. Add GEMINI_API_KEY to backend/.env and restart the API."
    else:
        try:
            client = genai.Client(api_key=GEMINI_API_KEY)
            response = client.models.generate_content(model=GEMINI_MODEL, contents=data.message)
            answer = response.text or "The AI returned an empty response."
        except Exception as exc:
            raise HTTPException(502, f"AI provider error: {str(exc)[:250]}")
    with connect() as conn:
        conn.execute("UPDATE users SET credits=credits-1 WHERE id=? AND credits>0", (user["id"],))
        conn.execute("INSERT INTO chat_logs(user_id,prompt,answer) VALUES(?,?,?)",
                     (user["id"], data.message, answer))
        remaining = conn.execute("SELECT credits FROM users WHERE id=?", (user["id"],)).fetchone()["credits"]
    return {"answer": answer, "credits": remaining}

@app.get("/ai/history")
def history(user=Depends(current_user)):
    with connect() as conn:
        rows = conn.execute(
            "SELECT id,prompt,answer,created_at FROM chat_logs WHERE user_id=? ORDER BY id DESC LIMIT 30",
            (user["id"],)
        ).fetchall()
    return [dict(r) for r in rows]

@app.post("/payments/order")
def create_order(user=Depends(current_user)):
    # Fixed server-side product: 50 credits for INR 99 (9900 paise).
    amount = 9900
    if not RAZORPAY_KEY_ID or not RAZORPAY_KEY_SECRET:
        return {"demo": True, "message":"Razorpay keys not configured. Use the demo top-up button.", "amount":amount}
    try:
        import razorpay
        client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))
        order = client.order.create({"amount":amount, "currency":"INR",
                                     "receipt":f"nexa_user_{user['id']}_{__import__('uuid').uuid4().hex[:8]}"})
        with connect() as conn:
            conn.execute("INSERT INTO payments(user_id,order_id,amount_paise,status) VALUES(?,?,?,'created')",
                         (user["id"], order["id"], amount))
        return {"demo":False, "key_id":RAZORPAY_KEY_ID, "order_id":order["id"],
                "amount":amount, "currency":"INR", "name":"NexaAI"}
    except Exception as exc:
        raise HTTPException(502, f"Could not create payment order: {str(exc)[:200]}")

@app.post("/payments/verify")
def verify_payment(payload: dict, user=Depends(current_user)):
    order_id = str(payload.get("razorpay_order_id", ""))
    payment_id = str(payload.get("razorpay_payment_id", ""))
    signature = str(payload.get("razorpay_signature", ""))
    if not all([order_id, payment_id, signature]) or not RAZORPAY_KEY_SECRET:
        raise HTTPException(400, "Missing payment details or payment configuration")
    expected = hmac.new(RAZORPAY_KEY_SECRET.encode(),
                        f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise HTTPException(400, "Payment signature verification failed")
    with connect() as conn:
        payment = conn.execute("SELECT id,status FROM payments WHERE order_id=? AND user_id=?",
                               (order_id,user["id"])).fetchone()
        if not payment:
            raise HTTPException(404, "Payment order not found")
        if payment["status"] == "paid":
            return {"message":"Payment already applied", "credits":user["credits"]}
        conn.execute("UPDATE payments SET payment_id=?,status='paid' WHERE id=?",
                     (payment_id,payment["id"]))
        conn.execute("UPDATE users SET credits=credits+50 WHERE id=?", (user["id"],))
        credits = conn.execute("SELECT credits FROM users WHERE id=?", (user["id"],)).fetchone()["credits"]
    return {"message":"Payment verified. 50 credits added.", "credits":credits}

@app.post("/payments/demo-topup")
def demo_topup(user=Depends(current_user)):
    if RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET:
        raise HTTPException(403, "Demo top-up is disabled when Razorpay is configured.")
    with connect() as conn:
        conn.execute("UPDATE users SET credits=credits+50 WHERE id=?", (user["id"],))
        credits = conn.execute("SELECT credits FROM users WHERE id=?", (user["id"],)).fetchone()["credits"]
    return {"message":"Demo credits added (no money charged).", "credits":credits}
