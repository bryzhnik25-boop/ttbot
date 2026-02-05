import logging
import json
import os
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, ReplyKeyboardMarkup
from telegram.ext import (
    Updater,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    Filters,
    ConversationHandler,
    CallbackContext,
)

# --- НАЛАШТУВАННЯ ---
TOKEN = "8211767974:AAHaEzRukv2UmD4UkliN0y0ejtIfaRZG4nI" 
CONFIG_FILE = 'config.json'
PHOTO_PATH = 'tiktok_logo.png' 

logging.basicConfig(format='%(asctime)s - %(levelname)s - %(message)s', level=logging.INFO)

MENU, QTY, ACTORS = range(3)

def load_config():
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def start(update: Update, context: CallbackContext):
    update.message.reply_text(
        "👋 Калькулятор TikTok-агентства готовий.",
        reply_markup=ReplyKeyboardMarkup([['📊 Новий розрахунок']], resize_keyboard=True)
    )
    return MENU

def start_calc(update: Update, context: CallbackContext):
    update.message.reply_text("Введіть загальну кількість відео:")
    return QTY

def get_qty(update: Update, context: CallbackContext):
    if not update.message.text.isdigit():
        update.message.reply_text("⚠️ Будь ласка, введіть число.")
        return QTY
    context.user_data['qty'] = int(update.message.text)
    
    keyboard = [[InlineKeyboardButton(f"{i} актор(и)", callback_data=str(i)) for i in range(4)]]
    update.message.reply_text("Скільки акторів буде на зйомці?", reply_markup=InlineKeyboardMarkup(keyboard))
    return ACTORS

def finish_calc(update: Update, context: CallbackContext):
    query = update.callback_query
    query.answer()
    
    speed = 2 # 2 відео на годину
    data = context.user_data
    config = load_config()
    r = config['rates']
    
    qty = data['qty']
    actors_count = int(query.data)
    
    # --- МАТЕМАТИКА (КРИШТАЛЕВО ЧИСТА) ---
    
    # 1. Почасові на 1 відео (ділимо ставку на 2)
    op_v = r['operator_hour'] / speed
    dir_v = r['director_hour'] / speed
    act_v = (r['actor_hour'] * actors_count) / speed
    
    # 2. Команда фікс на 1 відео
    team_v = r['pm_video'] + r['script_video'] + r['edit_video']
    
    # 3. Витрати та Маржа на 1 відео
    other_v = r['ad_budget'] + r['extra_costs'] + r['lidgen_fix'] + r['piggy_bank_fix']
    margin_v = r['founder_fee']
    
    # ПІДСУМОК ЗА 1 ВІДЕО
    price_per_video = op_v + dir_v + act_v + team_v + other_v + margin_v
    
    # ЗАГАЛЬНИЙ ЧЕК
    total_client_bill = price_per_video * qty
    total_hours = qty / speed

    # --- ПІДГОТОВКА ТЕКСТУ ---
    f_price = f"{price_per_video:,.2f}".replace(",", " ").replace(".", ",")
    f_total = f"{total_client_bill:,.2f}".replace(",", " ").replace(".", ",")

    res_text = (
        f"✅ **Розрахунок завершено ({qty} відео)**\n"
        f"---------------------------\n"
        f"⏱ Час зйомки: {total_hours:.1f} год\n"
        f"👥 Акторів: {actors_count} ос.\n"
        f"---------------------------\n"
        f"💵 Ціна за 1 відео: **{f_price} грн**\n"
        f"💰 **РАЗОМ ДО ОПЛАТИ: {f_total} грн**\n"
    )

    # --- ВІДПРАВКА МЕНЕДЖЕРУ ---
    try:
        if os.path.exists(PHOTO_PATH):
            with open(PHOTO_PATH, 'rb') as photo:
                context.bot.send_photo(chat_id=update.effective_chat.id, photo=photo, caption=res_text, parse_mode='Markdown')
            query.delete_message()
        else:
            query.edit_message_text(res_text, parse_mode='Markdown')
    except Exception as e:
        logging.error(f"Manager send error: {e}")
        query.edit_message_text(res_text, parse_mode='Markdown')

    # --- ВІДПРАВКА АДМІНУ (ТОБІ) ---
    try:
        admin_id = config['admins'][0]
        admin_report = (
            f"🕵️ **АДМІН-ЗВІТ (Деталі)**\n"
            f"---------------------------\n"
            f"📈 Чиста маржа: **{int(margin_v * qty)} грн**\n"
            f"💳 Команда (год+фікс): {int((op_v + dir_v + act_v + team_v) * qty)} грн\n"
            f"📊 Витрати+Скарбничка: {int(other_v * qty)} грн"
        )
        context.bot.send_message(chat_id=admin_id, text=admin_report, parse_mode='Markdown')
    except Exception as e:
        logging.error(f"Admin report error: {e}")

    return MENU

def main():
    updater = Updater(TOKEN)
    dp = updater.dispatcher
    conv = ConversationHandler(
        entry_points=[MessageHandler(Filters.regex('^📊 Новий розрахунок$'), start_calc), CommandHandler('start', start)],
        states={
            MENU: [MessageHandler(Filters.regex('^📊 Новий розрахунок$'), start_calc)],
            QTY: [MessageHandler(Filters.text & ~Filters.command, get_qty)],
            ACTORS: [CallbackQueryHandler(finish_calc)],
        },
        fallbacks=[CommandHandler('start', start)],
    )
    dp.add_handler(conv)
    print("🚀 Бот запущений і рахує без помилок!")
    updater.start_polling()
    updater.idle()

if __name__ == '__main__':
    main()
