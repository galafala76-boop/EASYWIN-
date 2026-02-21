import sqlite3, random, asyncio, logging, time, os
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, 
    MessageHandler, filters, ConversationHandler, ContextTypes
)

# ━━━━━━━━━━━━━━━━ CONFIGURATION ━━━━━━━━━━━━━━━━
TOKEN = "8596344314:AAF9sKmKe3NMYagERVVpeRsicXBksF0WNz8"
ADMIN_ID = 7873270429 
ADMIN_USERNAME = "@ahuhwae" 
OFFICIAL_LOGO = "💎 EASYWIN GLOBAL 💎"
CHANNEL_LINK = "https://t.me/Ieasywin" 

# WALLETS & QR
USDT_ERC20 = "0xd6ea7c77b5c7c2f4bf86608365d59b60902b183c"
USDT_TRC20 = "TA3af4Hpe45EZH9MxtBwfocJKB2S91XEz5"
QR_CODE_LINK_1 = "https://i.postimg.cc/Y9yrFhnN/photo-2026-02-19-20-12-05.jpg"
QR_CODE_LINK_2 = "https://i.postimg.cc/xdQp70d4/photo-2026-02-21-14-56-52.jpg"

WD_AMT, WD_CONFIRM, BET_VAL = range(1, 4)

# ━━━━━━━━━━━━━━━━ DATABASE (RAILWAY PERSISTENT) ━━━━━━━━━━━━━━━━

# This logic checks if Railway's /data volume exists. 
# If it does, it saves the money there so it's NEVER deleted.
DB_PATH = "/data/easywin.db" if os.path.exists("/data") else "easywin.db"

def execute_db(query, params=(), is_select=False):
    """Handles the 'Database Locked' error automatically for many players"""
    attempts = 5
    while attempts > 0:
        try:
            conn = sqlite3.connect(DB_PATH, timeout=20)
            conn.execute("PRAGMA journal_mode=WAL") 
            cursor = conn.cursor()
            cursor.execute(query, params)
            if is_select:
                res = cursor.fetchone()
                conn.close()
                return res
            conn.commit()
            conn.close()
            return True
        except sqlite3.OperationalError as e:
            if "locked" in str(e).lower():
                attempts -= 1
                time.sleep(0.2)
            else: raise e
    return None

def db_init():
    execute_db("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, balance REAL DEFAULT 0.00, username TEXT)")

def update_bal(uid, amt):
    execute_db("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (uid,))
    execute_db("UPDATE users SET balance = round(balance + ?, 2) WHERE user_id = ?", (amt, uid))

def get_bal(uid):
    res = execute_db("SELECT balance FROM users WHERE user_id = ?", (uid,), is_select=True)
    if res is None:
        execute_db("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (uid,))
        return 0.00
    return res[0]

# ━━━━━━━━━━━━━━━━ ADMIN COMMANDS ━━━━━━━━━━━━━━━━
async def admin_manage_bal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    cmd = update.message.text.split()[0]
    try:
        t_id, amt = int(context.args[0]), float(context.args[1])
        change = amt if "add" in cmd else -amt
        update_bal(t_id, change)
        await update.message.reply_text(f"✅ User `{t_id}` New Balance: `${get_bal(t_id):.2f}`")
    except: await update.message.reply_text(f"❌ Usage: `{cmd} [ID] [Amount]`")

# ━━━━━━━━━━━━━━━━ GAME LOGIC ━━━━━━━━━━━━━━━━

async def play_sl(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; uid = q.from_user.id; await q.answer()
    bet = context.user_data.get('bet', 0.10)
    if get_bal(uid) < bet: await context.bot.send_message(uid, "❌ តុល្យភាពមិនគ្រប់គ្រាន់ (Low Balance)"); return
    update_bal(uid, -bet)
    
    icons = ["🍊", "🍎", "🍇", "💎", "⭐", "7️⃣"]
    res = random.choices(icons, k=3); res_str = "".join(res)
    
    win_amt = 0
    if res[0] == res[1] == res[2]:
        multi = {"7️⃣":45, "⭐":25, "💎":15, "🍇":3, "🍊":2, "🍎":1.5}
        win_amt = bet * multi[res[0]]
    
    if win_amt > 0: update_bal(uid, win_amt)
    msg = f"🎰 **{res_str}**\n" + (f"🔥 **JACKPOT! +${win_amt:.2f}**" if win_amt > 0 else "💀 **LOSE** (Try again!)")
    kb = [[InlineKeyboardButton("🚀 SPIN AGAIN", callback_data="p_sl"), InlineKeyboardButton("📢 CHANNEL", url=CHANNEL_LINK)],
          [InlineKeyboardButton("🏠 BACK TO MENU", callback_data="home")]]
    await context.bot.send_message(uid, f"{msg}\n💰 Bal: `${get_bal(uid):.2f}`", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")

async def play_dt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; uid = q.from_user.id; await q.answer()
    bet = context.user_data.get('bet', 0.10)
    u_choice = "d" if "p_dt_d" in q.data else "t"
    if get_bal(uid) < bet: await context.bot.send_message(uid, "❌ Low Balance"); return
    update_bal(uid, -bet)
    dv, tv = random.randint(1, 13), random.randint(1, 13)
    winner = "d" if dv > tv else "t" if tv > dv else "tie"
    if u_choice == winner:
        update_bal(uid, bet * 2); msg = f"✅ **WIN! +${bet*2:.2f}**"
    elif winner == "tie":
        update_bal(uid, bet); msg = "🤝 **TIE** (Refunded)"
    else: msg = "💀 **LOSE**"
    kb = [[InlineKeyboardButton("🔄 PLAY AGAIN", callback_data="m_dt"), InlineKeyboardButton("📢 CHANNEL", url=CHANNEL_LINK)],
          [InlineKeyboardButton("🏠 MENU", callback_data="home")]]
    await context.bot.send_message(uid, f"🐲 **DRAGON: {dv}** vs 🐯 **TIGER: {tv}**\n{msg}\n💰 Bal: `${get_bal(uid):.2f}`", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")

async def play_kk(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; uid = q.from_user.id; await q.answer()
    choice_map = {"tiger":"🐯","gourd":"🎃","rooster":"🐓","crab":"🦀","shrimp":"🦐","fish":"🐟"}
    u_pick = choice_map[q.data.split('_')[-1]]; bet = context.user_data.get('bet', 0.10)
    if get_bal(uid) < bet: await context.bot.send_message(uid, "❌ Low Balance"); return
    update_bal(uid, -bet)
    res = [random.choice(list(choice_map.values())) for _ in range(3)]; hits = res.count(u_pick)
    if hits > 0:
        win_amt = bet * (hits + 1); update_bal(uid, win_amt); msg = f"✅ **WIN! +${win_amt:.2f}**"
    else: msg = f"💀 **LOSE**"
    kb = [[InlineKeyboardButton("🎲 PLAY AGAIN", callback_data="m_kk"), InlineKeyboardButton("🏠 MENU", callback_data="home")]]
    await context.bot.send_message(uid, f"🎲 **RESULT: {' '.join(res)}**\n{msg}\n💰 Bal: `${get_bal(uid):.2f}`", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")

# ━━━━━━━━━━━━━━━━ WITHDRAWAL FLOW ━━━━━━━━━━━━━━━━

async def start_wd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if get_bal(uid) < 10:
        await context.bot.send_message(uid, "❌ Minimum withdrawal is **$10.00**."); return ConversationHandler.END
    await context.bot.send_message(uid, "💸 **Withdrawal**\nEnter amount to withdraw ($10+):", parse_mode="Markdown"); return WD_AMT

async def wd_amt_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        val = float(update.message.text)
        if val < 10 or val > get_bal(update.effective_user.id):
            await update.message.reply_text("❌ Invalid amount. Try again:"); return WD_AMT
        context.user_data['wd_val'] = val
        await update.message.reply_text("✅ Send your **Wallet Address & Network** (e.g., USDT TRC20):", parse_mode="Markdown"); return WD_CONFIRM
    except: return WD_AMT

async def wd_final(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user; amt = context.user_data['wd_val']; wallet = update.message.text
    update_bal(user.id, -amt)
    admin_txt = f"🚨 **WD REQUEST**\nUser: @{user.username}\nID: `{user.id}`\nAmount: `${amt}`\nWallet: `{wallet}`"
    await context.bot.send_message(ADMIN_ID, admin_txt, parse_mode="Markdown")
    await update.message.reply_text(f"✅ **Success!** Admin {ADMIN_USERNAME} will pay you soon."); return ConversationHandler.END

# ━━━━━━━━━━━━━━━━ INTERFACE ━━━━━━━━━━━━━━━━

async def handle_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; data = q.data; user = q.from_user; await q.answer()
    if data == "home": return await start(update, context)
    
    elif data == "m_sl":
        info = "🎰 **PREMIUM SLOTS**\nMatch 3 to win big!\n7️⃣=45x | ⭐=25x | 💎=15x\n\nចុច SPIN ដើម្បីចាប់ផ្តើម!"
        kb = [[InlineKeyboardButton("🎰 SPIN NOW", callback_data="p_sl"), InlineKeyboardButton("✍️ SET BET", callback_data="set_bet")],
              [InlineKeyboardButton("📢 JOIN CHANNEL", url=CHANNEL_LINK)],
              [InlineKeyboardButton("🏠 MENU", callback_data="home")]]
        await context.bot.send_message(user.id, info, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
    
    elif data == "m_dt":
        info = "🐲 **DRAGON TIGER**\nGuess the high card. Win = 2x.\n\nជ្រើសរើសខាងដែលអ្នកចង់ចាក់៖"
        kb = [[InlineKeyboardButton("🐲 DRAGON", callback_data="p_dt_d"), InlineKeyboardButton("🐯 TIGER", callback_data="p_dt_t")],
              [InlineKeyboardButton("✍️ SET BET", callback_data="set_bet"), InlineKeyboardButton("📢 CHANNEL", url=CHANNEL_LINK)],
              [InlineKeyboardButton("🏠 MENU", callback_data="home")]]
        await context.bot.send_message(user.id, info, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
    
    elif data == "m_kk":
        info = "🎲 **KLA KLOK (ខ្លាឃ្លោក)**\nPick an animal! Win up to 4x.\n\nជ្រើសរើសរូបសត្វសំណាងរបស់អ្នក៖"
        kb = [[InlineKeyboardButton("🐯",callback_data="p_kk_tiger"), InlineKeyboardButton("🎃",callback_data="p_kk_gourd"), InlineKeyboardButton("🐓",callback_data="p_kk_rooster")],
              [InlineKeyboardButton("🦀",callback_data="p_kk_crab"), InlineKeyboardButton("🦐",callback_data="p_kk_shrimp"), InlineKeyboardButton("🐟",callback_data="p_kk_fish")],
              [InlineKeyboardButton("✍️ SET BET", callback_data="set_bet"), InlineKeyboardButton("🏠 MENU", callback_data="home")]]
        await context.bot.send_message(user.id, info, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
    
    elif data == "m_dep":
        await context.bot.send_message(ADMIN_ID, f"🔔 **DEPOSIT CLICK**: @{user.username} (ID: `{user.id}`)")
        msg = (
            f"📥 **ADD FUNDS (ដាក់ប្រាក់)**\n\n"
            f"🏦 **ABA BANK (SCAN QR)**\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔗 **USDT (TRC20):**\n`{USDT_TRC20}`\n\n"
            f"🔗 **USDT (ERC20):**\n`{USDT_ERC20}`\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⚠️ **Note:** Please send the screenshot to {ADMIN_USERNAME} after payment."
        )
        dep_kb = [[InlineKeyboardButton("✅ I HAVE PAID", callback_data="confirm_pay")], [InlineKeyboardButton("🏠 MENU", callback_data="home")]]
        await context.bot.send_photo(user.id, QR_CODE_LINK_1)
        await context.bot.send_photo(user.id, QR_CODE_LINK_2, caption=msg, reply_markup=InlineKeyboardMarkup(dep_kb), parse_mode="Markdown")
    
    elif data == "confirm_pay":
        await context.bot.send_message(ADMIN_ID, f"💰 **PAYMENT NOTIFICATION**\nUser: @{user.username}\nID: `{user.id}`")
        await context.bot.send_message(user.id, f"✅ **Request Sent!**\nAdmin is verifying. Please send proof to {ADMIN_USERNAME}")

    elif data == "acc":
        ref_link = f"https://t.me/{(await context.bot.get_me()).username}?start={user.id}"
        acc_msg = f"👤 **USER PROFILE**\n🆔 ID: `{user.id}`\n💰 BAL: **${get_bal(user.id):.2f}**\n\n🎁 **REFERRAL LINK:**\n`{ref_link}`"
        await context.bot.send_message(user.id, acc_msg, parse_mode="Markdown")
    
    elif data == "set_bet":
        await context.bot.send_message(user.id, "🎯 **Enter bet amount (e.g., 0.50):**", parse_mode="Markdown"); return BET_VAL

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db_init(); user = update.effective_user
    kb = [[InlineKeyboardButton("🎰 SLOTS", callback_data="m_sl"), InlineKeyboardButton("🐲 DRAGON TIGER", callback_data="m_dt")],
          [InlineKeyboardButton("🎲 KLA KLOK", callback_data="m_kk"), InlineKeyboardButton("👤 ACCOUNT", callback_data="acc")],
          [InlineKeyboardButton("💳 DEPOSIT", callback_data="m_dep"), InlineKeyboardButton("💸 WITHDRAW", callback_data="m_wd")],
          [InlineKeyboardButton("📢 JOIN OFFICIAL CHANNEL", url=CHANNEL_LINK)]]
    await context.bot.send_message(user.id, f"🔥 {OFFICIAL_LOGO} 🔥\n💰 Your Balance: **${get_bal(user.id):.2f}**", 
                                   reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
    return ConversationHandler.END

def main():
    app = Application.builder().token(TOKEN).build()
    db_init()
    conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(start_wd, pattern="m_wd"), CallbackQueryHandler(handle_click, pattern="set_bet")],
        states={
            WD_AMT: [MessageHandler(filters.TEXT & ~filters.COMMAND, wd_amt_step)],
            WD_CONFIRM: [MessageHandler(filters.TEXT & ~filters.COMMAND, wd_final)],
            BET_VAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, lambda u,c: (c.user_data.update({'bet':float(u.message.text)}), asyncio.create_task(start(u,c)))[1])]
        },
        fallbacks=[CommandHandler("start", start)],
        allow_reentry=True
    )
    app.add_handler(conv)
    app.add_handler(CommandHandler("add", admin_manage_bal))
    app.add_handler(CommandHandler("minus", admin_manage_bal))
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(play_sl, pattern="p_sl"))
    app.add_handler(CallbackQueryHandler(play_dt, pattern="p_dt_.*"))
    app.add_handler(CallbackQueryHandler(play_kk, pattern="p_kk_.*"))
    app.add_handler(CallbackQueryHandler(handle_click))
    app.run_polling()

if __name__ == "__main__": main()