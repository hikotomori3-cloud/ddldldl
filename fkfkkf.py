import asyncio
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, StateFilter
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State

# --- ТОЧНЫЕ НАСТРОЙКИ ---
BOT_TOKEN = "8873903471:AAHv7lvD_5QoXgMAl6hIh2ZvnYIYPEJX6Qs"

# Ваш Telegram ID прописан как главный админ
ADMIN_IDS = [8913815694]

# Ваша постоянная многоразовая ссылка на оплату
MULTI_PAY_URL = "http://t.me/send?start=IVAM3VsimnDy"
# ------------------------

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- ВРЕМЕННЫЕ БАЗЫ ДАННЫХ В ПАМЯТИ ---
USER_BALANCES = {}      
USER_PURCHASES = {}     
MARKET_PRODUCTS = []    
GLOBAL_USERS = set()    
ACTIVE_REQUESTS = {}    

# --- МАШИНА СОСТОЯНИЙ (FSM) ---
class BotStates(StatesGroup):
    wait_screenshot = State()           
    admin_broadcast = State()           
    admin_add_admin = State()           
    admin_give_balance_id = State()     
    admin_give_balance_amount = State() 
    admin_take_balance_id = State()     
    admin_take_balance_amount = State() 
    admin_check_user_id = State()       
    add_phone = State()                 
    add_password = State()              
    add_spamblock = State()              
    add_region = State()                
    add_price = State()                 
    delete_product_id = State()         
# --- ГЕНЕРАТОР ГЛАВНОГО МЕНЮ ---
def get_main_menu_keyboard(user_id: int):
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(
        text="👤 Профиль", callback_data="menu_profile", style="primary"
    ))
    builder.row(types.InlineKeyboardButton(
        text="🛒 Маркет", callback_data="menu_market", style="danger"
    ))
    builder.row(types.InlineKeyboardButton(
        text="🛍 Мои покупки", callback_data="menu_purchases", style="success"
    ))
    builder.row(types.InlineKeyboardButton(
        text="💼 Стать продавцом", callback_data="menu_become_seller", style="primary"
    ))
    if user_id in ADMIN_IDS:
        builder.row(types.InlineKeyboardButton(
            text="👑 Панель Администратора", callback_data="menu_admin"
        ))
    return builder.as_markup()

# --- ОБРАБОТЧИКИ КОМАНД ---
@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    GLOBAL_USERS.add(message.from_user.id)
    if message.from_user.id not in USER_BALANCES:
        USER_BALANCES[message.from_user.id] = 0.0
    await message.answer(
        f"👋 Добро пожаловать, {message.from_user.first_name}!\nВыберите раздел:",
        reply_markup=get_main_menu_keyboard(message.from_user.id)
    )

@dp.callback_query(F.data == "menu_become_seller")
async def become_seller(callback_query: types.CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(
        text="⬅️ Назад", callback_data="to_main_menu", style="danger"
    ))
    await callback_query.message.edit_text(
        "💼 Чтобы стать продавцом, напишите @krendelek_266",
        reply_markup=builder.as_markup()
    )
@dp.callback_query(F.data == "menu_profile")
async def open_profile(callback_query: types.CallbackQuery):
    user = callback_query.from_user
    purchases_count = len(USER_PURCHASES.get(user.id, []))
    balance = USER_BALANCES.get(user.id, 0.0)
    text = (
        f"👤 Ваш профиль:\n\n"
        f"🆔 ID: {user.id}\n"
        f"💰 Баланс: {balance} USDT\n"
        f"🛍 Всего куплено: {purchases_count} шт."
    )
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(
        text="💵 Пополнить баланс", callback_data="profile_deposit", style="success"
    ))
    builder.row(types.InlineKeyboardButton(
        text="⬅️ Назад", callback_data="to_main_menu", style="danger"
    ))
    await callback_query.message.edit_text(text, reply_markup=builder.as_markup())

@dp.callback_query(F.data == "profile_deposit")
async def deposit_start(callback_query: types.CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(
        text="💸 Перейти к оплате", url=MULTI_PAY_URL
    ))
    builder.row(types.InlineKeyboardButton(
        text="🔄 Я оплатил(а)", callback_data="deposit_check_multi", style="success"
    ))
    builder.row(types.InlineKeyboardButton(
        text="⬅️ Назад", callback_data="menu_profile", style="danger"
    ))
    await callback_query.message.edit_text(
        "💰 Пополнение баланса\n\n"
        "Перейдите по ссылке, введите любую сумму и оплатите.\n"
        "После оплаты вернитесь и нажмите кнопку проверки.",
        reply_markup=builder.as_markup()
    )

@dp.callback_query(F.data == "deposit_check_multi")
async def deposit_check_multi(callback_query: types.CallbackQuery, state: FSMContext):
    await callback_query.message.edit_text(
        "📸 Отправьте скриншот оплаты\n\n"
        "Прикрепите скриншот чека из Crypto Bot.\n"
        "В описании к фото напишите точную сумму цифрой (например: 5)."
    )
    await state.set_state(BotStates.wait_screenshot)
# Прямая отправка скриншота админу без лишних проверок
@dp.message(BotStates.wait_screenshot, F.photo)
async def process_payment_screenshot(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    username = f"@{message.from_user.username}" if message.from_user.username else "Нет юзера"
    amount_text = message.caption.strip() if message.caption else ""
    try:
        amount = float(amount_text.replace(",", "."))
    except ValueError:
        amount = 0.0

    await message.answer("⏳ Скриншот передан администратору, ожидайте решения.")
    for admin_id in ADMIN_IDS:
        try:
            builder = InlineKeyboardBuilder()
            builder.row(types.InlineKeyboardButton(
                text=f"✅ Одобрить {amount if amount > 0 else '??'} USDT", 
                callback_data=f"adm_pay_yes_{user_id}_{amount}"
            ))
            builder.row(types.InlineKeyboardButton(
                text="❌ Отклонить", callback_data=f"adm_pay_no_{user_id}"
            ))
            await bot.send_photo(
                chat_id=admin_id,
                photo=message.photo[-1].file_id,
                caption=f"🚨 Новый чек на проверку!\n\n"
                        f"👤 От: {user_id} ({username})\n"
                        f"💰 Сумма: {amount if amount > 0 else 'Не указана'} USDT\n\n"
                        f"Выберите действие:",
                reply_markup=builder.as_markup()
            )
        except Exception:
            pass
    await state.clear()

@dp.callback_query(F.data.startswith("adm_pay_yes_"))
async def admin_approve_pay(callback_query: types.CallbackQuery):
    parts = callback_query.data.split("_")
    
    # ИСПРАВЛЕНО: Указаны точные индексы элементов из списка parts
    target_user_id = int(parts[3])
    amount = float(parts[4])
    
    if amount <= 0:
        await callback_query.answer("❌ Сумма не распознана! Начислите вручную.", show_alert=True)
        return
        
    USER_BALANCES[target_user_id] = USER_BALANCES.get(target_user_id, 0.0) + amount
    await callback_query.message.edit_caption(caption=callback_query.message.caption + "\n\n🟢 ОДОБРЕНО АДМИНОМ")
    await callback_query.answer("✅ Деньги зачислены юзеру!")
    
    try:
        await bot.send_message(chat_id=target_user_id, text=f"💰 Ваш скриншот проверен. Зачислено: {amount} USDT!")
    except Exception:
        pass

@dp.callback_query(F.data.startswith("adm_pay_no_"))
async def admin_decline_pay(callback_query: types.CallbackQuery):
    target_user_id = int(callback_query.data.split("_"))
    await callback_query.message.edit_caption(
        caption=callback_query.message.caption + "\n\n🔴 ОТКЛОНЕНО"
    )
    await callback_query.answer("❌ Чек отклонен.")
    try:
        await bot.send_message(
            chat_id=target_user_id, 
            text="❌ Ваш скриншот оплаты был отклонен администрацией."
        )
    except Exception:
        pass
# --- ЛОГИКА МАРКЕТА ---
@dp.callback_query(F.data == "menu_purchases")
async def open_purchases(callback_query: types.CallbackQuery):
    user_id = callback_query.from_user.id
    purchases = USER_PURCHASES.get(user_id, [])
    if not purchases:
        text = "🛍 Мои покупки\n\nУ вас пока нет покупок."
    else:
        text = "🛍 Ваши товары:\n\n"
        for i, item in enumerate(purchases, 1):
            text += f"{i}. {item}\n"
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(
        text="⬅️ Назад", callback_data="to_main_menu", style="danger"
    ))
    await callback_query.message.edit_text(text, reply_markup=builder.as_markup())

@dp.callback_query(F.data == "menu_market")
async def open_market(callback_query: types.CallbackQuery):
    available_products = [p for p in MARKET_PRODUCTS if not p['sold']]
    
    # Считаем общее количество доступных аккаунтов в базе
    count_items = len(available_products)
    
    if not available_products:
        builder = InlineKeyboardBuilder()
        builder.row(types.InlineKeyboardButton(
            text="⬅️ Назад", callback_data="to_main_menu", style="danger"
        ))
        await callback_query.message.edit_text(
            "🛒 В наличии: 0 акков.\nМаркет пуст.", 
            reply_markup=builder.as_markup()
        )
        return
        
    text = f"🛒 В наличии аккаунтов: {count_items} шт.\n\nВыберите интересующий аккаунт для покупки:"
    builder = InlineKeyboardBuilder()
    
    for p in available_products:
        # Кнопка сразу показывает регион и цену вместо слова 'Посмотреть'
        builder.row(types.InlineKeyboardButton(
            text=f"{p['region']} | {p['price']} USDT", 
            callback_data=f"view_id_{p['id']}", 
            style="primary"
        ))
        
    builder.row(types.InlineKeyboardButton(
        text="⬅️ Назад", callback_data="to_main_menu", style="danger"
    ))
    await callback_query.message.edit_text(text, reply_markup=builder.as_markup())

@dp.callback_query(F.data.startswith("view_id_"))
async def view_market_product(callback_query: types.CallbackQuery):
    product_id = int(callback_query.data.split("_")[2])
    product = next((p for p in MARKET_PRODUCTS if p['id'] == product_id and not p['sold']), None)
    if not product:
        await callback_query.answer("❌ Товар не найден.", show_alert=True)
        return
    text = (
        f"📦 Подтверждение покупки аккаунта №{product['id']}\n\n"
        f"🌍 Регион: {product['region']}\n"
        f"⚠️ Спамблок: {product['spamblock']}\n"
        f"🔑 Пароль: Скрыт до покупки\n"
        f"📞 Номер: Скрыт до покупки\n\n"
        f"💰 К списанию: {product['price']} USDT"
    )
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(
        text=f"💳 Подтвердить покупку", 
        callback_data=f"buy_id_{product['id']}", 
        style="success"
    ))
    builder.row(types.InlineKeyboardButton(
        text="⬅️ Отмена", callback_data="menu_market", style="danger"
    ))
    await callback_query.message.edit_text(text, reply_markup=builder.as_markup())

@dp.callback_query(F.data.startswith("buy_id_"))
async def buy_market_product(callback_query: types.CallbackQuery):
    product_id = int(callback_query.data.split("_")[2])
    user_id = callback_query.from_user.id
    product = next((p for p in MARKET_PRODUCTS if p['id'] == product_id and not p['sold']), None)
    if not product:
        await callback_query.answer("❌ Товар уже продан или удален!", show_alert=True)
        return
    user_balance = USER_BALANCES.get(user_id, 0.0)
    if user_balance < product['price']:
        await callback_query.answer("❌ Недостаточно средств на балансе!", show_alert=True)
        return
        
    USER_BALANCES[user_id] -= product['price']
    product['sold'] = True
    product_data_text = f"📱 Тел: {product['phone']} | 🔑 Пароль: {product['password']} | 🌍 Регион: {product['region']}"
    if user_id not in USER_PURCHASES:
        USER_PURCHASES[user_id] = []
    USER_PURCHASES[user_id].append(product_data_text)
    
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(text="📥 Получить код", callback_data=f"getcode_{product['id']}", style="success"))
    builder.row(types.InlineKeyboardButton(text="🔗 Вход по QR (Блок)", callback_data="qr_inactive", style="danger"))
    builder.row(types.InlineKeyboardButton(text="🛍 Мои покупки", callback_data="menu_purchases", style="primary"))
    await callback_query.message.edit_text(
        f"🎉 Товар №{product['id']} оплачен!\n\n📞 Телефон: `{product['phone']}`\n🔑 Пароль: `{product['password']}`\n🌍 Регион: {product['region']}\n\nДля входа используйте кнопки ниже:",
        reply_markup=builder.as_markup()
    )

@dp.callback_query(F.data.startswith("getcode_"))
async def get_code_action(callback_query: types.CallbackQuery):
    product_id = int(callback_query.data.split("_")[1])
    user_id = callback_query.from_user.id
    await callback_query.answer("📨 Запрос кода отправлен!", show_alert=True)
    await callback_query.message.reply("⏳ Код передан админу, ожидайте.")
    for admin_id in ADMIN_IDS:
        try:
            msg = await bot.send_message(
                chat_id=admin_id,
                text=f"🔔 Запрос кода!\n\nЮзер: {user_id}\nТовар №{product_id}\n\n💬 ОТВЕТЬТЕ (Reply) кодом."
            )
            ACTIVE_REQUESTS[msg.message_id] = user_id
        except Exception:
            pass

@dp.callback_query(F.data == "qr_inactive")
async def qr_inactive_action(callback_query: types.CallbackQuery):
    await callback_query.answer("❌ Вход по QR-коду недоступен.", show_alert=True)

# --- УЛУЧШЕННАЯ АДМИН-ПАНЕЛЬ ---
@dp.callback_query(F.data == "menu_admin")
async def open_admin(callback_query: types.CallbackQuery):
    if callback_query.from_user.id not in ADMIN_IDS:
        await callback_query.answer("⛔ Нет доступа!", show_alert=True)
        return
    text = (
        f"👑 Панель Администратора\n\n"
        f"👥 Юзеров в базе: {len(GLOBAL_USERS)}\n"
        f"📦 Товаров: {len(MARKET_PRODUCTS)} шт."
    )
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(text="📢 Рассылка", callback_data="admin_broadcast", style="primary"))
    builder.row(types.InlineKeyboardButton(text="➕ Выдать админку", callback_data="admin_add_admin", style="primary"))
    builder.row(types.InlineKeyboardButton(text="💰 Выдача баланса", callback_data="admin_give_balance", style="success"))
    builder.row(types.InlineKeyboardButton(text="📉 Конфисковать деньги", callback_data="admin_take_balance", style="danger"))
    builder.row(types.InlineKeyboardButton(text="🔍 Посмотреть баланс юзера", callback_data="admin_check_user", style="primary"))
    builder.row(types.InlineKeyboardButton(text="📦 Добавить товар", callback_data="admin_add_product", style="success"))
    builder.row(types.InlineKeyboardButton(text="🗑 Удалить товар", callback_data="admin_delete_product", style="danger"))
    builder.row(types.InlineKeyboardButton(text="⬅️ В меню", callback_data="to_main_menu", style="danger"))
    await callback_query.message.edit_text(text, reply_markup=builder.as_markup())

@dp.message(F.reply_to_message)
async def handle_admin_reply_code(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    reply_msg_id = message.reply_to_message.message_id
    if reply_msg_id in ACTIVE_REQUESTS:
        target_user_id = ACTIVE_REQUESTS[reply_msg_id]
        code_text = message.text.strip()
        try:
            await bot.send_message(chat_id=target_user_id, text=f"🔑 Код от администратора:\n\n👉 `{code_text}`")
            await message.answer(f"✅ Код `{code_text}` доставлен!")
            del ACTIVE_REQUESTS[reply_msg_id]
        except Exception as e:
            await message.answer(f"❌ Ошибка отправки: {e}")

@dp.callback_query(F.data == "admin_check_user")
async def admin_check_user_start(callback_query: types.CallbackQuery, state: FSMContext):
    await callback_query.message.edit_text("🆔 Введите Telegram ID пользователя:")
    await state.set_state(BotStates.admin_check_user_id)

@dp.message(BotStates.admin_check_user_id)
async def admin_check_user_finish(message: types.Message, state: FSMContext):
    try:
        target_id = int(message.text.strip())
        balance = USER_BALANCES.get(target_id, 0.0)
        purchases_count = len(USER_PURCHASES.get(target_id, []))
        await message.answer(f"📊 Юзер `{target_id}`:\n\n💰 Баланс: {balance} USDT\n🛍 Покупок: {purchases_count} шт.")
    except ValueError:
        await message.answer("❌ Введите числовой ID.")
    await state.clear()

@dp.callback_query(F.data == "admin_take_balance")
async def admin_take_balance_start(callback_query: types.CallbackQuery, state: FSMContext):
    await callback_query.message.edit_text("🆔 Введите ID для изъятия средств:")
    await state.set_state(BotStates.admin_take_balance_id)

@dp.message(BotStates.admin_take_balance_id)
async def admin_take_balance_id_received(message: types.Message, state: FSMContext):
    try:
        target_id = int(message.text.strip())
        await state.update_data(target_id=target_id)
        await message.answer("📉 Введите сумму для конфискации:")
        await state.set_state(BotStates.admin_take_balance_amount)
    except ValueError:
        await message.answer("❌ Введите число ID.")
        await state.clear()

@dp.message(BotStates.admin_take_balance_amount)
async def admin_take_balance_amount_received(message: types.Message, state: FSMContext):
    try:
        amount = float(message.text.replace(",", "."))
        data = await state.get_data()
        target_id = data['target_id']
        current_bal = USER_BALANCES.get(target_id, 0.0)
        USER_BALANCES[target_id] = max(0.0, current_bal - amount)
        await message.answer(f"📉 Списано {amount} USDT у `{target_id}`!\nНовый баланс: {USER_BALANCES[target_id]} USDT")
        try:
            await bot.send_message(chat_id=target_id, text=f"📉 С вашего баланса списано: {amount} USDT.")
        except Exception:
            pass
    except ValueError:
        await message.answer("❌ Введите число.")
    await state.clear()
@dp.callback_query(F.data == "admin_add_admin")
async def admin_add_start(callback_query: types.CallbackQuery, state: FSMContext):
    await callback_query.message.edit_text("🆔 Введите Telegram ID:")
    await state.set_state(BotStates.admin_add_admin)

@dp.message(BotStates.admin_add_admin)
async def admin_add_finish(message: types.Message, state: FSMContext):
    try:
        new_id = int(message.text.strip())
        if new_id not in ADMIN_IDS:
            ADMIN_IDS.append(new_id)
            await message.answer(f"✅ Добавлен админ `{new_id}`!")
        else:
            await message.answer("ℹ️ Уже админ.")
    except ValueError:
        await message.answer("❌ Введите число.")
    await state.clear()

@dp.callback_query(F.data == "admin_give_balance")
async def admin_give_balance_start(callback_query: types.CallbackQuery, state: FSMContext):
    await callback_query.message.edit_text("🆔 Введите ID пользователя:")
    await state.set_state(BotStates.admin_give_balance_id)

@dp.message(BotStates.admin_give_balance_id)
async def admin_give_balance_id_received(message: types.Message, state: FSMContext):
    try:
        target_id = int(message.text.strip())
        await state.update_data(target_id=target_id)
        await message.answer("💰 Введите сумму в USDT:")
        await state.set_state(BotStates.admin_give_balance_amount)
    except ValueError:
        await message.answer("❌ Введите число ID.")
        await state.clear()

@dp.message(BotStates.admin_give_balance_amount)
async def admin_give_balance_amount_received(message: types.Message, state: FSMContext):
    try:
        amount = float(message.text.replace(",", "."))
        data = await state.get_data()
        target_id = data['target_id']
        USER_BALANCES[target_id] = USER_BALANCES.get(target_id, 0.0) + amount
        await message.answer(f"✅ Начислено {amount} USDT юзеру `{target_id}`!")
        try:
            await bot.send_message(chat_id=target_id, text=f"💰 Вам начислено: {amount} USDT!")
        except Exception:
            pass
    except ValueError:
        await message.answer("❌ Введите число.")
    await state.clear()

@dp.callback_query(F.data == "admin_broadcast")
async def admin_broadcast_start(callback_query: types.CallbackQuery, state: FSMContext):
    await callback_query.message.edit_text("📢 Введите текст рассылки:")
    await state.set_state(BotStates.admin_broadcast)

@dp.message(BotStates.admin_broadcast)
async def admin_broadcast_finish(message: types.Message, state: FSMContext):
    count = 0
    for user_id in GLOBAL_USERS:
        try:
            await bot.send_message(chat_id=user_id, text=f"📢 Объявление:\n\n{message.text}")
            count += 1
            await asyncio.sleep(0.05)
        except Exception:
            pass
    await message.answer(f"📢 Рассылка завершена. Отправлено: {count}.")
    await state.clear()

@dp.callback_query(F.data == "admin_add_product")
async def add_product_start(callback_query: types.CallbackQuery, state: FSMContext):
    await callback_query.message.edit_text("📞 [1/5] Номер телефона:")
    await state.set_state(BotStates.add_phone)

@dp.message(BotStates.add_phone)
async def add_product_phone(message: types.Message, state: FSMContext):
    await state.update_data(phone=message.text)
    await message.answer("🔑 [2/5] Пароль аккаунта:")
    await state.set_state(BotStates.add_password)

@dp.message(BotStates.add_password)
async def add_product_pass(message: types.Message, state: FSMContext):
    await state.update_data(password=message.text)
    await message.answer("⚠️ [3/5] Спамблок? До какого числа?:")
    await state.set_state(BotStates.add_spamblock)

@dp.message(BotStates.add_spamblock)
async def add_product_spam(message: types.Message, state: FSMContext):
    raw_spam = message.text.strip().lower()
    formatted_spam = "✅ Отсутствует" if raw_spam in ["нет", "no", "нету"] else f"⏳ Ограничения ({message.text})"
    await state.update_data(spamblock=formatted_spam)
    await message.answer("🌍 [4/5] Регион товара (рф, узб):")
    await state.set_state(BotStates.add_region)

@dp.message(BotStates.add_region)
async def add_product_region(message: types.Message, state: FSMContext):
    raw_region = message.text.strip().lower()
    if raw_region in ["рф", "россия", "ru", "rus"]:
        formatted_region = "🇷🇺 Россия"
    elif raw_region in ["узб", "узбекистан", "uzb"]:
        formatted_region = "🇺🇿 Узбекистан"
    else:
        formatted_region = f"🌍 {message.text}"
    await state.update_data(region=formatted_region)
    await message.answer("💰 [5/5] Стоимость в USDT (число):")
    await state.set_state(BotStates.add_price)

@dp.message(BotStates.add_price)
async def add_product_price(message: types.Message, state: FSMContext):
    try:
        price = float(message.text.replace(",", "."))
    except ValueError:
        await message.answer("❌ Введите число.")
        return
    data = await state.get_data()
    product_id = len(MARKET_PRODUCTS) + 1
    MARKET_PRODUCTS.append({
        "id": product_id, "phone": data['phone'], "password": data['password'],
        "spamblock": data['spamblock'], "region": data['region'], "price": price, "sold": False
    })
    await message.answer(f"✅ Товар №{product_id} добавлен за {price} USDT")
    await state.clear()

@dp.callback_query(F.data == "admin_delete_product")
async def delete_product_start(callback_query: types.CallbackQuery, state: FSMContext):
    text = "📋 ID для удаления:\n\n"
    active_items = [p for p in MARKET_PRODUCTS if not p['sold']]
    if not active_items:
        await callback_query.message.edit_text("❌ Нет активных товаров.")
        return
    for p in active_items:
        text += f"🆔 ID: `{p['id']}` — {p['region']} ({p['price']} USDT)\n"
    text += "\n✏️ Введите ID для удаления:"
    await callback_query.message.edit_text(text)
    await state.set_state(BotStates.delete_product_id)

@dp.message(BotStates.delete_product_id)
async def delete_product_finish(message: types.Message, state: FSMContext):
    try:
        prod_id = int(message.text.strip())
        product = next((p for p in MARKET_PRODUCTS if p['id'] == prod_id and not p['sold']), None)
        if product:
            product['sold'] = True
            await message.answer(f"🗑 Товар №{prod_id} удален.")
        else:
            await message.answer("❌ ID не найден.")
    except ValueError:
        await message.answer("❌ Введите число.")
    await state.clear()

@dp.callback_query(F.data == "to_main_menu")
async def back_to_menu(callback_query: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback_query.message.edit_text(
        f"👋 Добро пожаловать, {callback_query.from_user.first_name}!\nВыберите раздел:",
        reply_markup=get_main_menu_keyboard(callback_query.from_user.id)
    )

# --- ЗАПУСК БОТА ---
async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
