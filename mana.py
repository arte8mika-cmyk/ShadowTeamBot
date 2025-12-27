
import os
import asyncio
import logging
import aiosqlite
 
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    FSInputFile,
)
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
 
 
# ========= CONFIG =========
TOKEN = "8322982155:AAGfdyKkQm7v0oXJNMeOIGeBK1qGmGTf8VQ"
ADMIN_ID = 8447314298  # <-- поставь свой telegram id (int)
DB_PATH = "bot_data.db"
 
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PHOTO_START = os.path.join(BASE_DIR, "shadow.png")
PHOTO_PAYOUT = os.path.join(BASE_DIR, "shadow.png")  # инструкция / картинка
 
manuals = {
    "Мануалы/Обучения": "https://t.me/c/3112320369/3298",
    "FAKE GARANT BOT": "https://t.me/c/3112320369/3377",
    "Мануал по трафику тик ток": "https://t.me/c/3112320369/3310",
}
 
bots_list = {
    "NICEGRAM БОТ": "@infinitycheckerrefound8_bot",
    "ГАРАНТ БОТ": "@NexusGift8_bot",
}
 
 
# ========= FSM =========
class PayoutStates(StatesGroup):
    waiting_amount = State()
 
 
class BroadcastStates(StatesGroup):
    waiting_text = State()
 
 
# ========= DB =========
async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """CREATE TABLE IF NOT EXISTS refs(
                user_id INTEGER PRIMARY KEY,
                refs INTEGER DEFAULT 0
            )"""
        )
        await db.execute(
            """CREATE TABLE IF NOT EXISTS payouts(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT,
                amount REAL,
                status TEXT DEFAULT 'pending',
                type TEXT DEFAULT 'normal'
            )"""
        )
        await db.execute(
            """CREATE TABLE IF NOT EXISTS used_refs(
                user_id INTEGER PRIMARY KEY,
                inviter_id INTEGER
            )"""
        )
        await db.execute(
            """CREATE TABLE IF NOT EXISTS banned(
                user_id INTEGER PRIMARY KEY
            )"""
        )
        await db.execute(
            """CREATE TABLE IF NOT EXISTS users(
                user_id INTEGER PRIMARY KEY
            )"""
        )
        await db.commit()
 
 
async def is_banned(user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT 1 FROM banned WHERE user_id=?", (user_id,)) as cur:
            return (await cur.fetchone()) is not None
 
 
async def ensure_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO users(user_id) VALUES (?)", (user_id,))
        await db.commit()
 
 
async def apply_referral(user_id: int, start_payload: str) -> bool:
    """True если рефка применена."""
    if not start_payload or not start_payload.isdigit():
        return False
 
    inviter = int(start_payload)
    if inviter == user_id:
        return False
 
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT inviter_id FROM used_refs WHERE user_id=?",
            (user_id,),
        ) as cur:
            if await cur.fetchone():
                return False
 
        await db.execute(
            "INSERT INTO used_refs(user_id, inviter_id) VALUES (?, ?)",
            (user_id, inviter),
        )
 
        # Совместимо со старыми SQLite (без ON CONFLICT DO UPDATE)
        await db.execute("INSERT OR IGNORE INTO refs(user_id, refs) VALUES (?, 0)", (inviter,))
        await db.execute("UPDATE refs SET refs = refs + 1 WHERE user_id = ?", (inviter,))
 
        await db.commit()
 
    return True
 
 
# ========= KEYBOARDS =========
def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📘 Мануалы 📘", callback_data="manuals"),
                InlineKeyboardButton(text="🤖 Боты 🤖", callback_data="bots"),
            ],
            [
                InlineKeyboardButton(text="👤 Профиль 👤", callback_data="profile"),
                InlineKeyboardButton(text="💸 Заявка на выплату 💸", callback_data="choose_payout"),
            ],
        ]
    )
 
 
def admin_menu(req_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✔ Одобрить", callback_data=f"approve_{req_id}"),
                InlineKeyboardButton(text="✖ Отклонить", callback_data=f"reject_{req_id}"),
            ]
        ]
    )
 
 
def admin_main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Заявки", callback_data="admin_requests"),
                InlineKeyboardButton(text="Рассылка", callback_data="admin_broadcast"),
            ]
        ]
    )
 
 
def back_kb(to: str = "back") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅ Назад", callback_data=to)]]
    )
 
 
def build_dp() -> Dispatcher:
    return Dispatcher(storage=MemoryStorage())
 
 
# ========= APP =========
async def main():
    logging.basicConfig(level=logging.INFO)
 
    if not TOKEN:
        raise RuntimeError('BOT_TOKEN пустой. Запусти: export BOT_TOKEN="..."')
 
    await init_db()
 
    bot = Bot(token=TOKEN)
    dp = build_dp()
 
    me = await bot.get_me()
    print("RUNNING BOT:", me.username, me.id)
 
    # ---------- START ----------
    @dp.message(CommandStart())
    async def start_cmd(message: Message):
        user_id = message.from_user.id
        username = message.from_user.username or "нет_юзернейма"
 
        if await is_banned(user_id):
            await message.answer("Вы забанены и не можете использовать бота.")
            return
 
        await ensure_user(user_id)
 
        payload = (message.text or "").split(maxsplit=1)
        start_payload = payload[1] if len(payload) > 1 else ""
 
        if await apply_referral(user_id, start_payload):
            await message.answer("Реферальная ссылка активирована! 🎉")
 
        # Фото старт
        try:
            await bot.send_photo(
                chat_id=user_id,
                photo=FSInputFile(PHOTO_START),
                caption=f"Привет, @{username}! Добро пожаловать в рабочий бот ворк тимы Shadow Team. Я создан, чтобы помочь тебе с основными задачами и доступом к важной информации. 👇 Используй **«Меню»** ниже чтобы увидеть все доступные функции и начать работу. Успешного дня! Основная ссылка на тиму:https://t.me/+k25cJJIgE-5kNjEy",
                reply_markup=main_menu(),
            )
        except FileNotFoundError:
            await message.answer(f"Привет, @{username}! Добро пожаловать в рабочий бот ворк тимы Shadow Team. Я создан, чтобы помочь тебе с основными задачами и доступом к важной информации. 👇 Используй **«Меню»** ниже чтобы увидеть все доступные функции и начать работу. Успешного дня! Основная ссылка на тиму:https://t.me/+k25cJJIgE-5kNjEy", reply_markup=main_menu())
 
    # ---------- MANUALS ----------
    @dp.callback_query(F.data == "manuals")
    async def manuals_menu(c: CallbackQuery):
        kb = InlineKeyboardMarkup(inline_keyboard=[])
        for name in manuals:
            kb.inline_keyboard.append([InlineKeyboardButton(text=name, callback_data=f"man_{name}")])
        kb.inline_keyboard.append([InlineKeyboardButton(text="⬅ Назад", callback_data="back")])
        await c.message.answer("Выберите мануал:", reply_markup=kb)
        await c.answer()
 
    @dp.callback_query(F.data.startswith("man_"))
    async def send_manual(c: CallbackQuery):
        name = c.data[4:]
        text = manuals.get(name, "Нет мануала")
        await c.message.answer(text, reply_markup=back_kb("manuals"))
        await c.answer()
 
    # ---------- BOTS ----------
    @dp.callback_query(F.data == "bots")
    async def bots_menu(c: CallbackQuery):
        kb = InlineKeyboardMarkup(inline_keyboard=[])
        for name, url in bots_list.items():
            kb.inline_keyboard.append([InlineKeyboardButton(text=name, url=url)])
        kb.inline_keyboard.append([InlineKeyboardButton(text="⬅ Назад", callback_data="back")])
        await c.message.answer("Боты Shadow Team:", reply_markup=kb)
        await c.answer()
 
    # ---------- PROFILE ----------
    @dp.callback_query(F.data == "profile")
    async def profile(c: CallbackQuery):
        user_id = c.from_user.id
 
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT refs FROM refs WHERE user_id=?", (user_id,)) as cur:
                row = await cur.fetchone()
                refs = row[0] if row else 0
 
            async with db.execute(
                """SELECT COALESCE(SUM(amount), 0)
                   FROM payouts
                   WHERE user_id=? AND status='approved' AND type='normal'""",
                (user_id,),
            ) as cur:
                total_work = (await cur.fetchone())[0]
 
            async with db.execute(
                """SELECT COALESCE(SUM(amount), 0)
                   FROM payouts
                   WHERE user_id=? AND status='approved' AND type='traffic'""",
                (user_id,),
            ) as cur:
                total_traffic = (await cur.fetchone())[0]
 
        me2 = await bot.get_me()
        ref_link = f"https://t.me/{me2.username}?start={user_id}"
 
        await c.message.answer(
            f"Ваш ID: {user_id}\n"
            f"Юзернейм: @{c.from_user.username or 'нет_юзернейма'}\n"
            f"Реферальная ссылка:\n{ref_link}\n"
            f"Рефералов: {refs}\n\n"
            f"📊 Статистика:\n"
            f"Выплачено по ворку: {float(total_work):.2f} руб.\n"
            f"Выплачено по трафику: {float(total_traffic):.2f} руб.",
            reply_markup=back_kb("back"),
        )
        await c.answer()
 
    # ---------- PAYOUT TYPE ----------
    @dp.callback_query(F.data == "choose_payout")
    async def choose_payout_type(c: CallbackQuery):
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="📝 По ворку 📝", callback_data="payout_work"),
                    InlineKeyboardButton(text="🚀 По трафику 🚀", callback_data="payout_traffic"),
                ],
                [InlineKeyboardButton(text="⬅ Назад", callback_data="back")],
            ]
        )
        await c.message.answer("Выберите тип выплаты:", reply_markup=kb)
        await c.answer()
 
    # ---------- PAYOUT START ----------
    @dp.callback_query(F.data.in_({"payout_work", "payout_traffic"}))
    async def start_payout(c: CallbackQuery, state: FSMContext):
        payout_type = "normal" if c.data == "payout_work" else "traffic"
        await state.update_data(payout_type=payout_type)
        await state.set_state(PayoutStates.waiting_amount)
 
        await c.message.answer(
            f"💸 Введите сумму для выплаты ({'по ворку' if payout_type == 'normal' else 'по трафику'}):\n"
            "Пример: 1500 или 2500.75 💸"
        )
        await c.answer()
 
    # ---------- PAYOUT AMOUNT ----------
    @dp.message(PayoutStates.waiting_amount)
    async def process_payout_amount(message: Message, state: FSMContext):
        amount_text = (message.text or "").strip().replace(",", ".")
        try:
            amount = float(amount_text)
        except ValueError:
            await message.answer("❌ Неверный формат суммы. Введите число (например: 1500 или 2500.75) ❌")
            return
 
        if amount <= 0:
            await message.answer("❌ Сумма должна быть больше 0. ❌")
            return
 
        user_data = await state.get_data()
        payout_type = user_data.get("payout_type", "normal")
 
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                """INSERT INTO payouts(user_id, username, amount, type)
                   VALUES (?, ?, ?, ?)""",
                (message.from_user.id, message.from_user.username or "нет_юзера", amount, payout_type),
            )
            await db.commit()
 
            async with db.execute("SELECT last_insert_rowid()") as cur:
                req_id = (await cur.fetchone())[0]
 
        payout_type_text = "по ворку" if payout_type == "normal" else "по трафику"
        admin_message = (
            f"🆕 Новая заявка на выплату!\n"
            f"👤 Пользователь: @{message.from_user.username or 'нет_юзера'} (ID: {message.from_user.id})\n"
            f"💰 Сумма: {amount:.2f} руб.\n"
            f"📋 Тип: {payout_type_text}\n"
            f"🆔 ID заявки: {req_id}"
        )
 
        try:
            await bot.send_message(ADMIN_ID, admin_message, reply_markup=admin_menu(req_id))
        except Exception as e:
            await message.answer(f"⚠ Не смог отправить админу. Проверь ADMIN_ID. Ошибка: {e}")
 
        # Фото инструкция
        try:
            await bot.send_photo(
                chat_id=message.from_user.id,
                photo=FSInputFile(PHOTO_PAYOUT),
                caption=(
                    f"✅ Заявка на сумму {amount:.2f} руб. ({payout_type_text}) создана!\n"
                    f"Администратор получил уведомление.\n"
                    f"Ожидайте обработки заявки."
                ),
            )
        except FileNotFoundError:
            await message.answer(
                f"✅ Заявка на сумму {amount:.2f} руб. ({payout_type_text}) создана!\n"
                f"Администратор получил уведомление.\n"
                f"Ожидайте обработки заявки."
            )
 
        await state.clear()
 
    # ---------- ADMIN APPROVE/REJECT ----------
    @dp.callback_query(F.data.startswith(("approve_", "reject_")))
    async def handle_admin_decision(c: CallbackQuery):
        if c.from_user.id != ADMIN_ID:
            await c.answer("Доступ запрещен!")
            return
 
        action, req_id_str = c.data.split("_", 1)
        req_id = int(req_id_str)
 
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT user_id, amount, type FROM payouts WHERE id=?", (req_id,)) as cur:
                payout_data = await cur.fetchone()
 
            if not payout_data:
                await c.answer("Заявка не найдена!")
                return
 
            user_id, amount, payout_type = payout_data
 
            if action == "approve":
                status = "approved"
                status_text = "✅ Одобрена"
                user_message = (
                    f"🎉 Ваша заявка на выплату {float(amount):.2f} руб. "
                    f"({'по ворку' if payout_type == 'normal' else 'по трафику'}) одобрена!"
                )
            else:
                status = "rejected"
                status_text = "❌ Отклонена"
                user_message = (
                    f"😕 Ваша заявка на выплату {float(amount):.2f} руб. "
                    f"({'по ворку' if payout_type == 'normal' else 'по трафику'}) отклонена."
                )
 
            await db.execute("UPDATE payouts SET status=? WHERE id=?", (status, req_id))
            await db.commit()
 
        try:
            await bot.send_message(user_id, user_message)
        except Exception:
            pass
 
        await c.message.edit_text(
            f"{c.message.text}\n\n{status_text} админом @{c.from_user.username or 'admin'}",
            reply_markup=None,
        )
        await c.answer()
 
    # ---------- ADMIN REQUESTS ----------
    @dp.callback_query(F.data == "admin_requests")
    async def show_admin_requests(c: CallbackQuery):
        if c.from_user.id != ADMIN_ID:
            await c.answer("Доступ запрещен!")
            return
 
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                """SELECT id, user_id, username, amount, type, status
                   FROM payouts
                   WHERE status='pending'
                   ORDER BY id DESC
                   LIMIT 10"""
            ) as cur:
                requests = await cur.fetchall()
 
        if not requests:
            await c.message.answer("Нет pending-заявок.", reply_markup=admin_main_menu())
            await c.answer()
            return
 
        text = "📋 Последние 10 заявок (pending):\n\n"
        for req_id, user_id, username, amount, ptype, status in requests:
            ptype_text = "ворк" if ptype == "normal" else "трафик"
            text += f"🆔 {req_id}: @{username} ({user_id})\n"
            text += f"💰 {float(amount):.2f} руб. ({ptype_text})\n"
            text += f"📊 Статус: {status}\n"
            text += "─" * 30 + "\n"
 
        await c.message.answer(text, reply_markup=admin_main_menu())
        await c.answer()
 
    # ---------- ADMIN BROADCAST ----------
    @dp.callback_query(F.data == "admin_broadcast")
    async def start_broadcast(c: CallbackQuery, state: FSMContext):
        if c.from_user.id != ADMIN_ID:
            await c.answer("Доступ запрещен!")
            return
 
        await state.set_state(BroadcastStates.waiting_text)
        await c.message.answer("Введите текст для рассылки (можно с фото):")
        await c.answer()
 
    @dp.message(BroadcastStates.waiting_text, F.from_user.id == ADMIN_ID)
    async def send_broadcast(message: Message, state: FSMContext):
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT user_id FROM users") as cur:
                users = await cur.fetchall()
 
        sent = 0
        failed = 0
 
        for (user_id,) in users:
            try:
                if message.photo:
                    await bot.send_photo(
                        user_id,
                        message.photo[-1].file_id,
                        caption=message.caption or "",
                    )
                else:
                    await bot.send_message(user_id, message.text or "")
                sent += 1
            except Exception:
                failed += 1
 
            await asyncio.sleep(0.05)
 
        await message.answer(f"✅ Рассылка завершена:\nОтправлено: {sent}\nНе удалось: {failed}")
        await state.clear()
 
    # ---------- BACK ----------
    @dp.callback_query(F.data == "back")
    async def go_back(c: CallbackQuery):
        await c.message.answer("Меню:", reply_markup=main_menu())
        await c.answer()
 
    # ВАЖНО: чтобы polling получал апдейты
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)
 
 
if __name__ == "__main__":
    asyncio.run(main())