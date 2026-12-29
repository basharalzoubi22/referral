import random
import sqlite3
import uuid
from flask import Flask, jsonify, request

app = Flask(__name__)

# الرابط الأساسي لموقعك فقط
BASE_URL = "https://temu.com/u/UUjtudc9t71IFntV"
DB_NAME = "referrals.db"
REFERRALS_PER_REWARD = 5  # كل 5 إحالات مؤكدة = جائزة واحدة


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                ref_code TEXT PRIMARY KEY,
                confirmed_count INTEGER DEFAULT 0,
                rewards_earned INTEGER DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS referrals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ref_code TEXT,
                email TEXT UNIQUE,
                phone TEXT UNIQUE,
                ip TEXT UNIQUE,
                otp TEXT,
                status TEXT DEFAULT 'pending',
                FOREIGN KEY (ref_code) REFERENCES users(ref_code)
            )
        """)
        conn.commit()


# 1. توليد رابط إحالة جديد
@app.route("/api/create-link", methods=["POST"])
def create_link():
    ref_code = uuid.uuid4().hex[:8].upper()
    with get_db() as conn:
        conn.execute("INSERT INTO users (ref_code) VALUES (?)", (ref_code,))
        conn.commit()
    return jsonify({
        "ref_code": ref_code,
        "referral_link": f"{BASE_URL}/?ref={ref_code}"
    }), 201


# 2. تسجيل زيارة/إحالة جديدة (مبدئياً بتكون Pending وما بتعطي جائزة)
@app.route("/api/visit", methods=["POST"])
def record_visit():
    data = request.get_json() or {}
    ref_code = data.get("ref_code")
    email = data.get("email")
    phone = data.get("phone")
    ip = data.get("ip") or request.remote_addr

    if not all([ref_code, email, phone]):
        return jsonify({"error": "بيانات ناقصة"}), 400

    otp = str(random.randint(100000, 999999))

    try:
        with get_db() as conn:
            user = conn.execute("SELECT 1 FROM users WHERE ref_code = ?", (ref_code,)).fetchone()
            if not user:
                return jsonify({"error": "كود الإحالة غير موجود"}), 404

            conn.execute(
                "INSERT INTO referrals (ref_code, email, phone, ip, otp, status) VALUES (?, ?, ?, ?, ?, 'pending')",
                (ref_code, email, phone, ip, otp)
            )
            conn.commit()
        return jsonify({"status": "pending", "otp_sent": otp, "message": "تم تسجيل الزيارة بانتظار تأكيد OTP"}), 201
    except sqlite3.IntegrityError:
        return jsonify({"status": "rejected", "reason": "تكرار في الـ IP أو الإيميل أو رقم الهاتف"}), 409


# 3. تأكيد الإحالة عبر رمز OTP ومنح الجائزة
@app.route("/api/confirm", methods=["POST"])
def confirm_referral():
    data = request.get_json() or {}
    email = data.get("email")
    otp = str(data.get("otp", ""))

    with get_db() as conn:
        ref = conn.execute(
            "SELECT * FROM referrals WHERE email = ? AND otp = ? AND status = 'pending'",
            (email, otp)
        ).fetchone()

        if not ref:
            return jsonify({"status": "failed", "reason": "رمز التحقق غير صحيح أو الإحالة مؤكدة مسبقاً"}), 400

        conn.execute("UPDATE referrals SET status = 'confirmed' WHERE id = ?", (ref["id"],))
        conn.execute(
            "UPDATE users SET confirmed_count = confirmed_count + 1 WHERE ref_code = ?",
            (ref["ref_code"],)
        )

        user = conn.execute(
            "SELECT confirmed_count, rewards_earned FROM users WHERE ref_code = ?",
            (ref["ref_code"],)
        ).fetchone()

        new_rewards = user["confirmed_count"] // REFERRALS_PER_REWARD
        reward_unlocked = new_rewards > user["rewards_earned"]
        if reward_unlocked:
            conn.execute(
                "UPDATE users SET rewards_earned = ? WHERE ref_code = ?",
                (new_rewards, ref["ref_code"])
            )
        conn.commit()

    return jsonify({
        "status": "confirmed",
        "confirmed_count": user["confirmed_count"],
        "rewards_earned": new_rewards,
        "reward_unlocked_now": reward_unlocked
    }), 200


# 4. عرض إحصائيات صاحب رابط الإحالة
@app.route("/api/stats/<ref_code>", methods=["GET"])
def stats(ref_code):
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE ref_code = ?", (ref_code,)).fetchone()
        if not user:
            return jsonify({"error": "غير موجود"}), 404
        pending = conn.execute(
            "SELECT COUNT(*) FROM referrals WHERE ref_code = ? AND status = 'pending'",
            (ref_code,)
        ).fetchone()[0]
    return jsonify({
        "ref_code": user["ref_code"],
        "pending": pending,
        "confirmed": user["confirmed_count"],
        "rewards_earned": user["rewards_earned"]
    })


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=False)
