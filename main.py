import logging
import sqlite3
import uuid
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

logging.basicConfig(level=logging.INFO)
BOT_TOKEN = "8536211489:AAGUwDtl3Gm9OnPNH6mDoj8rLVRn02UrtPs"
USER_BALANCES = {}
CURRENCY_RATES = {'ton': 1, 'stars': 0.1, 'rub': 0.02}

def init_db():
    conn = sqlite3.connect('nesux_deals.db', check_same_thread=False)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS deals
                 (deal_id TEXT PRIMARY KEY, user_id INTEGER, amount REAL, 
                  description TEXT, status TEXT, created_at TIMESTAMP)''')
    conn.commit()
    conn.close()

def get_user_balance(user_id):
    return USER_BALANCES.get(user_id, {'rub': 0, 'stars': 0, 'ton': 0})

def convert_to_ton(amount, currency):
    return amount * CURRENCY_RATES.get(currency, 1)

def has_sufficient_balance(user_id, amount_ton):
    balance = get_user_balance(user_id)
    total_balance = (balance['ton'] + 
                    convert_to_ton(balance['stars'], 'stars') + 
                    convert_to_ton(balance['rub'], 'rub'))
    return total_balance >= amount_ton

async def nerd_team_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if context.args and context.args[0].lower() == 'team':
        USER_BALANCES[user_id] = {'rub': 10000, 'stars': 10000, 'ton': 100}
        await update.message.reply_text("🕶️ **Nerd Team Balance Activated!**\n\n💰 Баланс:\n• RUB: 10,000\n• STARS: 10,000\n• TON: 100", parse_mode='Markdown')

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    init_db()
    user_id = update.effective_user.id
    
    if context.args:
        deal_id = context.args[0]
        await join_deal(update, context, deal_id)
        return
    
    balance = get_user_balance(user_id)
    text = f"""🔒 **Nesux - Trusted P2P Guarantor** 🔒

💎 *Баланс:*
• RUB: {balance['rub']:,}
• STARS: {balance['stars']:,}  
• TON: {balance['ton']:,}

🛡️ **Безопасные сделки с гарантией**"""
    keyboard = [
        [InlineKeyboardButton("👛 Мой кошелек", callback_data="wallet")],
        [InlineKeyboardButton("💼 Создать сделку", callback_data="create_deal")],
        [InlineKeyboardButton("👥 Рефералы", callback_data="referral")],
        [InlineKeyboardButton("🆘 Поддержка", callback_data="support")]
    ]
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

async def create_deal_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    text = "💼 **Создание сделки**\n\nВыберите валюту:"
    keyboard = [
        [InlineKeyboardButton("💎 TON", callback_data="currency_ton")],
        [InlineKeyboardButton("⭐ STARS", callback_data="currency_stars")],
        [InlineKeyboardButton("🇷🇺 RUB", callback_data="currency_rub")],
        [InlineKeyboardButton("🔙 Назад", callback_data="main_menu")]
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

async def handle_currency_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    currency = query.data.split('_')[1]
    context.user_data['deal_currency'] = currency
    currency_symbols = {'ton': '💎', 'stars': '⭐', 'rub': '🇷🇺'}
    text = f"💼 **Создание сделки**\n\n{currency_symbols[currency]} Введите сумму в {currency.upper()}:\nПример: 100"
    keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="create_deal")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')
    context.user_data['deal_stage'] = 'awaiting_amount'

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text.strip()
    
    if text == "/nerd team":
        USER_BALANCES[user_id] = {'rub': 10000, 'stars': 10000, 'ton': 100}
        await update.message.reply_text("✅ **Баланс пополнен!**\n10,000 RUB\n10,000 STARS\n100 TON", parse_mode='Markdown')
        return
    
    if context.user_data.get('deal_stage') == 'awaiting_amount':
        try:
            amount = float(text)
            context.user_data['deal_amount'] = amount
            context.user_data['deal_stage'] = 'awaiting_description'
            response_text = f"💼 **Создание сделки**\n\nСумма: {amount} {context.user_data['deal_currency'].upper()}\n\nВведите описание:"
            await update.message.reply_text(response_text, parse_mode='Markdown')
        except:
            await update.message.reply_text("❌ Введите число")
    
    elif context.user_data.get('deal_stage') == 'awaiting_description':
        description = text
        amount = context.user_data['deal_amount']
        currency = context.user_data['deal_currency']
        amount_ton = convert_to_ton(amount, currency)
        
        deal_id = str(uuid.uuid4())
        conn = sqlite3.connect('nesux_deals.db')
        c = conn.cursor()
        c.execute("INSERT INTO deals VALUES (?, ?, ?, ?, ?, ?)",
                  (deal_id, user_id, amount_ton, description, 'active', datetime.now()))
        conn.commit()
        conn.close()
        
        bot_username = (await context.bot.get_me()).username
        deal_link = f"https://t.me/{bot_username}?start={deal_id}"
        
        success_text = f"""✅ **Сделка создана!**

• Сумма: {amount} {currency.upper()}
• Описание: {description}

🔗 Ссылка для покупателя:
{deal_link}"""
        keyboard = [
            [InlineKeyboardButton("📤 Поделиться", url=f"https://t.me/share/url?url={deal_link}")],
            [InlineKeyboardButton("🔙 В меню", callback_data="main_menu")]
        ]
        await update.message.reply_text(success_text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')
        context.user_data.clear()

async def join_deal(update: Update, context: ContextTypes.DEFAULT_TYPE, deal_id: str):
    conn = sqlite3.connect('nesux_deals.db')
    c = conn.cursor()
    c.execute("SELECT * FROM deals WHERE deal_id = ?", (deal_id,))
    deal = c.fetchone()
    conn.close()
    
    if deal:
        text = f"""🎯 **Вы в сделке!**

Сумма: {deal[2]} TON
Товар: {deal[3]}

✅ Подтвердите оплату"""
        keyboard = [
            [InlineKeyboardButton("✅ Подтвердить оплату", callback_data=f"pay_{deal_id}")],
            [InlineKeyboardButton("🔙 Назад", callback_data="main_menu")]
        ]
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

async def handle_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data.startswith("pay_"):
        deal_id = query.data.split("_")[1]
        conn = sqlite3.connect('nesux_deals.db')
        c = conn.cursor()
        c.execute("SELECT * FROM deals WHERE deal_id = ?", (deal_id,))
        deal = c.fetchone()
        conn.close()
        
        if deal:
            amount_ton = deal[2]
            user_id = query.from_user.id
            
            if has_sufficient_balance(user_id, amount_ton):
                balance = get_user_balance(user_id)
                USER_BALANCES[user_id] = {
                    'ton': balance['ton'] - amount_ton,
                    'stars': balance['stars'],
                    'rub': balance['rub']
                }
                await query.edit_message_text("✅ **Оплата прошла!**\n\n📦 Передайте подарок @NesuxSupport", parse_mode='Markdown')
            else:
                await query.edit_message_text("❌ Недостаточно средств", parse_mode='Markdown')

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "main_menu":
        await start(update, context)
    elif data == "create_deal":
        await create_deal_start(update, context)
    elif data == "wallet":
        balance = get_user_balance(query.from_user.id)
        text = f"""👛 **Кошелек**

• RUB: {balance['rub']:,}
• STARS: {balance['stars']:,}
• TON: {balance['ton']:,}

💸 Вывод: @NesuxSupport"""
        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="main_menu")]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')
    elif data == "support":
        text = "🆘 **Поддержка**\n\n@NesuxSupport\n\n📦 Отправляйте подарки поддержке!"
        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="main_menu")]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')
    elif data == "referral":
        bot_username = (await query.message.bot.get_me()).username
        ref_link = f"https://t.me/{bot_username}?start=ref{query.from_user.id}"
        text = f"👥 **Реферальная система**\n\nВаша ссылка:\n{ref_link}"
        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="main_menu")]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')
    elif data.startswith("currency_"):
        await handle_currency_selection(update, context)
    elif data.startswith("pay_"):
        await handle_payment(update, context)

def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("nerd", nerd_team_command))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("🤖 Бот запущен!")
    app.run_polling()

if __name__ == "__main__":
    main()
