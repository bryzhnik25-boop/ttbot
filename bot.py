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

logging.basicConfig(format='%(asctime)s - %(levelname)s - %(message)s', level=logging.INFO)

# Стани (тепер без швидкості)
MENU, QTY, ACTORS = range(3)

def load_config():
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def start(update: Update, context: CallbackContext):
    update.message.reply_text(
        "👋 Калькулятор TikTok-агентства (базова швидкість 2 від/год).",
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
    
    # ФІКСОВАНА ШВИДКІСТЬ 2 ВІДЕО НА ГОДИНУ
    speed = 2 
    
    data = context.user_data
    config = load_config()
    r = config['rates']
    
    qty = data['qty']
    actors_count = int(query.data)
    
    # --- МАТЕМАТИКА РОЗРАХУНКУ ---
    # 1. Час зйомки
    total_hours = qty / speed
    
    # 2. Почасові виплати (Оператор + Режисер + Актори)
    pay_operator = r['operator_hour'] * total_hours
    pay_director = r['director_hour'] * total_hours
    pay_actors = (r['actor_hour'] * actors_count) * total_hours
    
    # 3. Виплати за кожне відео (PM + Сценарист + Монтаж)
    pay_pm = r['pm_video'] * qty
    pay_script = r['script_video'] * qty
    pay_edit = r['edit_video'] * qty
    
    # 4. Податки та доп. витрати (Лідген + Скарбничка + Реклама + Доп)
    other_fixes = (r['lidgen_fix'] + r['piggy_bank_fix'] + r['ad_budget'] + r['extra_costs']) * qty
    
    # 5. Маржа власника
    total_founder_fee = r['founder_fee'] * qty
    
    # 6. ПІДСУМКОВА ЦІНА ДЛЯ КЛІЄНТА
    total_client_bill = (pay_operator + pay_director + pay_actors + 
                         pay_pm + pay_script + pay_edit + 
                         other_fixes + total_founder_fee)
    
    price_per_video = total_client_bill / qty

    # --- ФОРМУВАННЯ СПИСКУ КОМАНДИ ---
    team_list = "• Оператор\n• Режисер\n• Project-manager\n• Сценарист\n• Монтажер"
    if actors_count > 0:
        team_list += f"\n• Актори ({actors_count} ос.)"
    else:
        team_list += "\n• Без акторів"

    # --- ПОВІДОМЛЕННЯ ДЛЯ МЕНЕДЖЕРА ---
  # 1. Готуємо числа окремо (робимо пробіл замість коми)
    formatted_price = f"{int(price_per_video):,}".replace(",", " ")
    formatted_total = f"{int(total_client_bill):,}".replace(",", " ")

    # 2. Формуємо текст БЕЗ replace в кінці
    res = (
        f"✅ **Розрахунок завершено ({qty} відео)**\n"
        f"---------------------------\n"
        f"⏱ Час зйомки: {total_hours:.1f} год\n"
        f"👥 **Склад команди:**\n{team_list}\n"
        f"---------------------------\n"
        f"💵 Ціна за 1 відео: **{formatted_price} грн**\n"
        f"💰 **РАЗОМ ДО ОПЛАТИ: {formatted_total} грн**\n"
    )
    
    # 3. Відправляємо (переконайся, що parse_mode на місці)
    query.edit_message_text(res, parse_mode='Markdown')

    # --- ЗВІТ ДЛЯ АДМІНА ---
    admin_id = config['admins'][0]
    admin_report = (
        f"🕵️ **АДМІН-ЗВІТ (Деталізація виплат)**\n"
        f"---------------------------\n"
        f"💳 **ВИПЛАТИ КОМАНДІ:**\n"
        f"• Оператор: {int(pay_operator)} грн\n"
        f"• Режисер: {int(pay_director)} грн\n"
        f"• Актори: {int(pay_actors)} грн\n"
        f"• PM / Сценар / Монтаж: {int(pay_pm + pay_script + pay_edit)} грн\n"
        f"---------------------------\n"
        f"📈 **ПРИБУТОК ВЛАСНИКА:**\n"
        f"• Чиста маржа: **{int(total_founder_fee)} грн**\n"
        f"---------------------------\n"
        f"📊 Інші витрати: {int(other_fixes)} грн"
    )
    
    try:
        context.bot.send_message(chat_id=admin_id, text=admin_report, parse_mode='Markdown')
    except Exception as e:
        logging.error(f"Помилка надсилання звіту адміну: {e}")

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
    print("🚀 Бот запущений (Швидкість: 2 від/год)!")
    updater.start_polling()
    updater.idle()

if __name__ == '__main__':
    main()