# ================= SPEEDx HOSTING BOT =================
import telebot
import sqlite3
import subprocess
import os
from datetime import datetime, timedelta
from flask import Flask
from threading import Thread

# ---------------- CONFIG ----------------
TOKEN = "8522815118:AAFkfv3R_4SYJmC2qJao_FrbN777EQz9VdE"

OWNER_ID = 6411738756
ADMIN_IDS = {7943681408}

SUPPORT_USERNAME = "@SPEEDxOP_01"
UPI_ID = "mohammadasif01@fam"

PREMIUM_PRICE = 29
PREMIUM_DAYS = 30
FREE_BOT_LIMIT = 2

BASE_DIR = os.getcwd()
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
DB_PATH = os.path.join(BASE_DIR, "data.db")

os.makedirs(UPLOAD_DIR, exist_ok=True)

bot = telebot.TeleBot(TOKEN)

# ---------------- KEEP ALIVE ----------------
app = Flask(__name__)

@app.route("/")
def home():
    return "SPEEDx HOSTING BOT RUNNING"

def run_flask():
    app.run(host="0.0.0.0", port=8080)

Thread(target=run_flask, daemon=True).start()

# ---------------- DATABASE ----------------
conn = sqlite3.connect(DB_PATH, check_same_thread=False)
cur = conn.cursor()

cur.execute("""CREATE TABLE IF NOT EXISTS premium (
user_id INTEGER PRIMARY KEY,
expiry TEXT
)""")

cur.execute("""CREATE TABLE IF NOT EXISTS payments (
txn TEXT PRIMARY KEY,
user_id INTEGER,
time TEXT
)""")

cur.execute("""CREATE TABLE IF NOT EXISTS running (
user_id INTEGER,
file TEXT
)""")

conn.commit()

# ---------------- HELPERS ----------------
def is_premium(user_id):
    cur.execute("SELECT expiry FROM premium WHERE user_id=?", (user_id,))
    row = cur.fetchone()
    if not row:
        return False
    if datetime.fromisoformat(row[0]) < datetime.now():
        cur.execute("DELETE FROM premium WHERE user_id=?", (user_id,))
        conn.commit()
        return False
    return True

def get_badge(user_id):
    if user_id == OWNER_ID:
        return "👑 OWNER"
    if user_id in ADMIN_IDS:
        return "🛡 ADMIN"
    if is_premium(user_id):
        return "⭐ PREMIUM"
    return "🆓 FREE"

def running_count(user_id):
    cur.execute("SELECT COUNT(*) FROM running WHERE user_id=?", (user_id,))
    return cur.fetchone()[0]

def valid_txn(txn):
    return txn.isalnum() and 10 <= len(txn) <= 25

# ---------------- START ----------------
@bot.message_handler(commands=["start"])
def start(msg):
    text = f"""
╔════════════════════════════════════╗
║ 🤖 SPEEDx HOSTING 🦁               ║
╠════════════════════════════════════╣
║ 🎖 Status : {get_badge(msg.from_user.id)}
║ ⚡ Host • Run • Manage Bots
║ 🐍 Python Supported
║ 🔄 Auto Restart (Premium)
╚════════════════════════════════════╝
"""
    kb = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("📤 Upload", "📂 Files")
    kb.row("🟢 Running", "💳 Plans")
    kb.row("📜 Terms", "📞 Contact")
    bot.send_message(msg.chat.id, text, reply_markup=kb)

# ---------------- UPLOAD ----------------
@bot.message_handler(content_types=["document"])
def upload(msg):
    user_id = msg.from_user.id
    file = bot.get_file(msg.document.file_id)
    data = bot.download_file(file.file_path)

    user_dir = os.path.join(UPLOAD_DIR, str(user_id))
    os.makedirs(user_dir, exist_ok=True)

    path = os.path.join(user_dir, msg.document.file_name)
    with open(path, "wb") as f:
        f.write(data)

    bot.send_message(msg.chat.id, "✅ File uploaded successfully")

# ---------------- FILES ----------------
@bot.message_handler(func=lambda m: m.text == "📂 Files")
def files(msg):
    user_dir = os.path.join(UPLOAD_DIR, str(msg.from_user.id))
    if not os.path.exists(user_dir):
        bot.send_message(msg.chat.id, "No files uploaded")
        return

    files = os.listdir(user_dir)
    if not files:
        bot.send_message(msg.chat.id, "No files uploaded")
        return

    for f in files:
        kb = telebot.types.InlineKeyboardMarkup()
        kb.add(
            telebot.types.InlineKeyboardButton("▶️ Run", callback_data=f"run|{f}")
        )
        bot.send_message(msg.chat.id, f"📄 {f}", reply_markup=kb)

# ---------------- RUN BOT ----------------
@bot.callback_query_handler(func=lambda c: c.data.startswith("run|"))
def run_bot(call):
    user_id = call.from_user.id
    filename = call.data.split("|")[1]

    if not is_premium(user_id) and running_count(user_id) >= FREE_BOT_LIMIT:
        bot.send_message(
            call.message.chat.id,
            "🆓 FREE LIMIT REACHED\nMax 2 bots allowed\n⭐ Buy Premium"
        )
        return

    path = os.path.join(UPLOAD_DIR, str(user_id), filename)
    subprocess.Popen(["python", path])

    cur.execute("INSERT INTO running VALUES (?,?)", (user_id, filename))
    conn.commit()

    bot.send_message(call.message.chat.id, "✅ Bot started successfully")

# ---------------- RUNNING ----------------
@bot.message_handler(func=lambda m: m.text == "🟢 Running")
def running(msg):
    cur.execute("SELECT file FROM running WHERE user_id=?", (msg.from_user.id,))
    rows = cur.fetchall()
    if not rows:
        bot.send_message(msg.chat.id, "No running bots")
        return
    text = "🟢 Running Bots:\n"
    for r in rows:
        text += f"• {r[0]}\n"
    bot.send_message(msg.chat.id, text)

# ---------------- PLANS ----------------
@bot.message_handler(func=lambda m: m.text == "💳 Plans")
def plans(msg):
    text = f"""
💳 SPEEDx HOSTING PLANS

🆓 FREE
• Max Bots: 2

⭐ PREMIUM
• Unlimited Bots
• Auto Restart
• Price: ₹{PREMIUM_PRICE} / 30 Days

💳 UPI ID:
{UPI_ID}

Send Transaction ID after payment
"""
    bot.send_message(msg.chat.id, text)

# ---------------- PAYMENT ----------------
@bot.message_handler(func=lambda m: m.text and valid_txn(m.text))
def payment(msg):
    txn = msg.text.strip()
    user_id = msg.from_user.id

    cur.execute("SELECT txn FROM payments WHERE txn=?", (txn,))
    if cur.fetchone():
        bot.send_message(msg.chat.id, "❌ Transaction already used")
        return

    cur.execute("INSERT INTO payments VALUES (?,?,?)",
                (txn, user_id, datetime.now().isoformat()))

    expiry = datetime.now() + timedelta(days=PREMIUM_DAYS)
    cur.execute("INSERT OR REPLACE INTO premium VALUES (?,?)",
                (user_id, expiry.isoformat()))
    conn.commit()

    bot.send_message(msg.chat.id, "⭐ PREMIUM ACTIVATED (30 Days)")
    bot.send_message(
        OWNER_ID,
        f"💰 Premium Activated\nUser: {user_id}\nTxn: {txn}"
    )

# ---------------- TERMS ----------------
@bot.message_handler(func=lambda m: m.text == "📜 Terms")
def terms(msg):
    bot.send_message(msg.chat.id,
"""🧾 TERMS
❌ Scam / Illegal bots
❌ Abuse / Flood
⚠️ Violation = Ban
👑 Admin decision final
""")

# ---------------- CONTACT ----------------
@bot.message_handler(func=lambda m: m.text == "📞 Contact")
def contact(msg):
    bot.send_message(msg.chat.id, f"📞 Support: {SUPPORT_USERNAME}")

# ---------------- START BOT ----------------
print("SPEEDx HOSTING BOT STARTED")
bot.infinity_polling()