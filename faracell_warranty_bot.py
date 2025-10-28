#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ربات فعال‌سازی گارانتی Faracell با Webhook (Render)"""

import os
import sqlite3
import random
import string
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
WEBHOOK_URL = os.environ.get("WEBHOOK_URL")
PORT = int(os.environ.get("PORT", "10000"))
DB_PATH = "faracell_warranty.db"
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))

FARACELL_START = 140202000
FARACELL_END = 1402022000

def conn():
    return sqlite3.connect(DB_PATH)

def init_db():
    c = conn()
    cur = c.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS devices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        serial TEXT UNIQUE NOT NULL,
        activated INTEGER DEFAULT 0,
        warranty_code TEXT,
        start_date TEXT,
        end_date TEXT,
        activated_by TEXT
    );
    """)
    c.commit()
    c.close()

def get_device(serial: str):
    c = conn()
    cur = c.cursor()
    cur.execute("SELECT id, serial, activated, warranty_code, start_date, end_date, activated_by FROM devices WHERE serial = ?", (serial,))
    r = cur.fetchone()
    c.close()
    return r

def activate_device(serial: str, user_id: str):
    c = conn()
    cur = c.cursor()
    today = datetime.now()
    end_date = today + timedelta(days=365)
    rand = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
    warranty_code = f"G-{today.strftime('%Y%m%d')}-{rand}"
    cur.execute("INSERT OR REPLACE INTO devices (serial, activated, warranty_code, start_date, end_date, activated_by) VALUES (?,?,?,?,?,?)",
                (serial, 1, warranty_code, today.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d"), user_id))
    c.commit()
    c.close()
    return warranty_code, today, end_date

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "سلام 👋\n"
        "برای فعال‌سازی گارانتی Faracell، سریال دستگاه خود را وارد کنید.\n"
        "گارانتی یک‌ساله به‌صورت خودکار فعال می‌شود.\n"
        "/my_warranties — مشاهده گارانتی‌های خود"
    )

async def my_warranties_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    c = conn()
    cur = c.cursor()
    cur.execute("SELECT serial, warranty_code, start_date, end_date FROM devices WHERE activated = 1 AND activated_by = ?", (user_id,))
    rows = cur.fetchall()
    c.close()
    if not rows:
        await update.message.reply_text("شما هنوز گارانتی فعال‌شده‌ای ندارید.")
        return
    lines = [f"سریال: {r[0]}\nکد: {r[1]}\n{r[2]} → {r[3]}" for r in rows]
    await update.message.reply_text("\n\n".join(lines))

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if not text.isdigit():
        await update.message.reply_text("سریال معتبر نیست. لطفاً فقط عدد وارد کنید.")
        return
    serial_num = int(text)
    user_id = str(update.effective_user.id)

    if not (FARACELL_START <= serial_num <= FARACELL_END):
        await update.message.reply_text("❌ سریال Faracell معتبر نیست یا در بازه مجاز قرار ندارد.")
        return

    serial = str(serial_num)
    device = get_device(serial)
    if device and device[2]:
        await update.message.reply_text("⚠️ این سریال قبلاً فعال شده و نمی‌توان دوباره فعال کرد.")
        return

    warranty_code, start_date, end_date = activate_device(serial, user_id)
    await update.message.reply_text(
        f"✅ گارانتی Faracell شما فعال شد!\n\n"
        f"📦 سریال: {serial}\n"
        f"🆔 کد گارانتی: {warranty_code}\n"
        f"📅 شروع: {start_date.strftime('%Y-%m-%d')}\n"
        f"📅 پایان: {end_date.strftime('%Y-%m-%d')}"
    )

async def main():
    if not BOT_TOKEN or not WEBHOOK_URL or ADMIN_ID == 0:
        raise RuntimeError("لطفاً TELEGRAM_BOT_TOKEN، WEBHOOK_URL و ADMIN_ID را تنظیم کنید.")
    init_db()
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("my_warranties", my_warranties_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    await app.bot.set_webhook(WEBHOOK_URL)
    print(f"✅ Webhook set to: {WEBHOOK_URL}")
    await app.run_webhook(listen="0.0.0.0", port=PORT, webhook_url=WEBHOOK_URL)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
