import random
import string
import time
import requests

API_URL = "http://127.0.0.1:5000"
TOTAL_VISITORS = 25


def random_email():
    name = "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
    domain = random.choice(["gmail.com", "outlook.com", "yahoo.com", "icloud.com"])
    return f"{name}@{domain}"


def random_phone():
    prefix = random.choice(["077", "078", "079"])
    rest = "".join(random.choices(string.digits, k=7))
    return f"+962{prefix[1:]}{rest}"


def random_ip():
    return ".".join(str(random.randint(1, 254)) for _ in range(4))


# 1. إنشاء رابط إحالة حقيقي
res = requests.post(f"{API_URL}/api/create-link").json()
ref_code = res["ref_code"]
print(f"رابط الإحالة: {res['referral_link']}")
print("=" * 55)

used_ips = []

# 2. إرسال زوار عشوائيين
for i in range(1, TOTAL_VISITORS + 1):
    email = random_email()
    phone = random_phone()
    ip = random_ip()

    action = random.choices(
        ["confirm", "drop_off", "duplicate_ip"],
        weights=[65, 20, 15],
        k=1
    )[0]

    if action == "duplicate_ip" and used_ips:
        ip = random.choice(used_ips)

    r = requests.post(f"{API_URL}/api/visit", json={
        "ref_code": ref_code,
        "email": email,
        "phone": phone,
        "ip": ip
    })

    if r.status_code != 201:
        print(f"[زائر #{i}] ❌ مرفوض من السيرفر: {r.json().get('reason')}")
        continue

    used_ips.append(ip)
    otp = r.json()["otp_sent"]

    if action == "drop_off":
        print(f"[زائر #{i}] ⏳ معلّق (Pending): {email} لم يؤكد الـ OTP")
        continue

    # 3. تأكيد الـ OTP
    c = requests.post(f"{API_URL}/api/confirm", json={"email": email, "otp": otp}).json()
    if c.get("reward_unlocked_now"):
        print(f"[زائر #{i}] 🎉 مؤكد! نزلت جائزة جديدة! (إجمالي الجوائز: {c['rewards_earned']})")
    else:
        print(f"[زائر #{i}] ✅ مؤكد ({c['confirmed_count']} إحالات مؤكدة | الجوائز: {c['rewards_earned']})")

    time.sleep(0.1)

# 4. جلب التقرير النهائي من قاعدة البيانات
final_stats = requests.get(f"{API_URL}/api/stats/{ref_code}").json()
print("\n" + "=" * 55)
print("📊 النتيجة الفعلية من قاعدة البيانات (referrals.db):")
print(f"- إحالات مؤكدة: {final_stats['confirmed']}")
print(f"- إحالات معلّقة: {final_stats['pending']}")
print(f"- إجمالي الجوائز المستحقة: {final_stats['rewards_earned']}")
