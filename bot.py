import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

from telegram import Update
from telegram.ext import (
    ApplicationBuilder, MessageHandler, CommandHandler,
    filters, ContextTypes
)

TOKEN = os.getenv("BOT_TOKEN")
GROUP_ID = int(os.getenv("GROUP_ID"))

# رسالة_ايدي (بالقروب) -> ايدي الطالبة على تيليجرام
# تنمسح لو انعاد تشغيل البوت، بس هذا مقبول لأنها استفسارات قصيرة المدى
message_map = {}

# --------------------------
# Dummy HTTP Server (لتلبية متطلب المنفذ بـ Render)
# --------------------------
class DummyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")
    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()
    def log_message(self, format, *args):
        pass

def run_server():
    port = int(os.getenv("PORT", 10000))
    HTTPServer(("0.0.0.0", port), DummyHandler).serve_forever()

# --------------------------
# مساعدة
# --------------------------
async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    admins = await context.bot.get_chat_administrators(GROUP_ID)
    return any(a.user.id == user_id for a in admins)

# --------------------------
# 🚀 /start
# --------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return
    await update.message.reply_text(
        "🪻 حياكِ الله.\n\n"
        "تقدرين ترسلين استفساراتك للشيخ أحمد ثابت مباشرة من هنا.\n"
        "رسالتك بتوصل باسمك مخفي، برقم حساب فقط.\n\n"
        "🪻 أكاديمية رياض الجنان 🪻"
    )

# --------------------------
# 👩‍🎓 رسالة من الطالبة → توصل للقروب
# --------------------------
async def handle_student_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return

    student_id = update.effective_user.id

    info_msg = await context.bot.send_message(
        chat_id=GROUP_ID,
        text=(
            f"📩 <b>استفسار جديد</b>\n"
            f"🔢 رقم الحساب: <code>{student_id}</code>\n\n"
            f"👇 للرد، اعملي Reply على هذي الرسالة."
        ),
        parse_mode="HTML"
    )

    copied = await context.bot.copy_message(
        chat_id=GROUP_ID,
        from_chat_id=update.effective_chat.id,
        message_id=update.message.message_id
    )

    message_map[info_msg.message_id] = student_id
    message_map[copied.message_id] = student_id

    await update.message.reply_text("✅ تم إرسال استفسارك. بيوصلك الرد بأقرب وقت إن شاء الله 🪻")

# --------------------------
# 👨‍🏫 رد من القروب → يوصل للطالبة
# --------------------------
async def handle_group_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg.reply_to_message:
        return

    student_id = message_map.get(msg.reply_to_message.message_id)
    if not student_id:
        return

    if not await is_admin(update, context):
        return

    try:
        await context.bot.copy_message(
            chat_id=student_id,
            from_chat_id=GROUP_ID,
            message_id=msg.message_id
        )
        await msg.reply_text("✅ تم إرسال الرد للطالبة.")
    except Exception:
        await msg.reply_text("⚠️ ما قدر يوصل الرد (يمكن الطالبة أوقفت البوت).")

# --------------------------
# تشغيل
# --------------------------
def main():
    threading.Thread(target=run_server, daemon=True).start()

    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & ~filters.COMMAND, handle_student_message
    ))
    app.add_handler(MessageHandler(
        filters.Chat(chat_id=GROUP_ID) & filters.REPLY, handle_group_reply
    ))
    app.run_polling()

if __name__ == "__main__":
    main()
