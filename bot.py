import asyncio
from datetime import datetime
from typing import List

from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart, Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

from config import BOT_TOKEN, ADMINS
from db import init_db, add_client, search_by_name_or_phone


# ----------------- Helpers (keyboard) -----------------
def kb_main() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🆕 Yangi mijoz"), KeyboardButton(text="🔎 Qidirish")],
        ],
        resize_keyboard=True,
    )

def kb_cancel_to_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🏠 Bosh menu")]],
        resize_keyboard=True,
    )

def kb_confirm() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✅ Tasdiqlash"), KeyboardButton(text="❌ Bekor qilish")],
            [KeyboardButton(text="🏠 Bosh menu")],
        ],
        resize_keyboard=True,
    )


def is_admin(user_id: int) -> bool:
    return user_id in ADMINS


def clean_phone(s: str) -> str:
    s = s.strip().replace(" ", "")
    # +998901234567 yoki 998901234567 yoki 901234567
    allowed = set("0123456789+")
    if any(ch not in allowed for ch in s):
        return ""
    # juda qisqa bo'lsa ham xato
    if len(s) < 7:
        return ""
    return s


def parse_date(s: str) -> str:
    s = s.strip()
    # siz xohlagan format: YYYY-MM-DD
    try:
        dt = datetime.strptime(s, "%Y-%m-%d")
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return ""


def format_card(r) -> str:
    # r: aiosqlite.Row
    # created_at ISO -> ko'rinishini soddalashtiramiz
    created_at = r["created_at"]
    try:
        dt = datetime.fromisoformat(created_at)
        date_part = dt.strftime("%Y-%m-%d")
        time_part = dt.strftime("%H:%M")
    except Exception:
        date_part = created_at[:10]
        time_part = created_at[11:16] if len(created_at) >= 16 else ""

    return (
        "━━━━━━━━━━━━━━━━━━\n"
        f"📅 Sana: {date_part}  ⏰ {time_part}\n"
        f"👤 Egasi: {r['owner_name']}\n"
        f"🐄 Mol: {r['cow_name']}\n"
        f"🧬 Urug': {r['insemination']}\n"
        f"📌 Turi: {r['cow_type']} | 🎨 Rang: {r['color']}\n"
        f"🏠 Manzil: {r['address']}\n"
        f"📞 Telefon: {r['phone']}\n"
        "━━━━━━━━━━━━━━━━━━\n"
    )


def chunk_messages(text: str, limit: int = 3900) -> List[str]:
    # Telegram limit ~4096, xavfsiz 3900
    parts = []
    cur = ""
    for block in text.split("\n━━━━━━━━━━━━━━━━━━\n"):
        if not block.strip():
            continue
        block = block + "\n━━━━━━━━━━━━━━━━━━\n"
        if len(cur) + len(block) > limit:
            parts.append(cur)
            cur = block
        else:
            cur += block
    if cur:
        parts.append(cur)
    return parts


# ----------------- FSM States -----------------
class NewClient(StatesGroup):
    owner_name = State()
    cow_name = State()
    date = State()
    cow_type = State()
    color = State()
    insemination = State()
    address = State()
    phone = State()
    confirm = State()

class Search(StatesGroup):
    query = State()


# ----------------- App -----------------
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


@dp.message(Command("id"))
async def cmd_id(message: types.Message):
    await message.answer(f"🆔 Sizning Telegram ID: {message.from_user.id}")


@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Siz admin emassiz.")
        return
    await message.answer("✅ Bosh menyu:", reply_markup=kb_main())


@dp.message(F.text == "🏠 Bosh menu")
async def go_menu(message: types.Message, state: FSMContext):
    await state.clear()
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Siz admin emassiz.")
        return
    await message.answer("✅ Bosh menyu:", reply_markup=kb_main())


# --------- New client flow ----------
@dp.message(F.text == "🆕 Yangi mijoz")
async def new_client_start(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Siz admin emassiz.")
        return
    await state.clear()
    await state.set_state(NewClient.owner_name)
    await message.answer("👤 Egasining ismi/familiyasini kiriting:", reply_markup=kb_cancel_to_menu())


@dp.message(NewClient.owner_name)
async def step_owner(message: types.Message, state: FSMContext):
    await state.update_data(owner_name=message.text.strip())
    await state.set_state(NewClient.cow_name)
    await message.answer("🐄 Molning nomi/belgisi (masalan: M-12) kiriting:")


@dp.message(NewClient.cow_name)
async def step_cow_name(message: types.Message, state: FSMContext):
    await state.update_data(cow_name=message.text.strip())
    await state.set_state(NewClient.date)
    await message.answer("📅 Sana kiriting (YYYY-MM-DD). Masalan: 2026-02-08")


@dp.message(NewClient.date)
async def step_date(message: types.Message, state: FSMContext):
    d = parse_date(message.text)
    if not d:
        await message.answer("❌ Sana xato. Format: YYYY-MM-DD (masalan 2026-02-08). Qayta kiriting:")
        return
    await state.update_data(date=d)
    await state.set_state(NewClient.cow_type)
    await message.answer("📌 Mol turi (masalan: sigir / buqa / g'unajin):")


@dp.message(NewClient.cow_type)
async def step_type(message: types.Message, state: FSMContext):
    await state.update_data(cow_type=message.text.strip())
    await state.set_state(NewClient.color)
    await message.answer("🎨 Mol rangi:")


@dp.message(NewClient.color)
async def step_color(message: types.Message, state: FSMContext):
    await state.update_data(color=message.text.strip())
    await state.set_state(NewClient.insemination)
    await message.answer("🧬 Qanaqa urug' quyildi (nomi/seriysi):")


@dp.message(NewClient.insemination)
async def step_insem(message: types.Message, state: FSMContext):
    await state.update_data(insemination=message.text.strip())
    await state.set_state(NewClient.address)
    await message.answer("🏠 Manzil (qishloq/tuman/yo'l):")


@dp.message(NewClient.address)
async def step_address(message: types.Message, state: FSMContext):
    await state.update_data(address=message.text.strip())
    await state.set_state(NewClient.phone)
    await message.answer("📞 Telefon raqam (masalan: +998901234567):")


@dp.message(NewClient.phone)
async def step_phone(message: types.Message, state: FSMContext):
    phone = clean_phone(message.text)
    if not phone:
        await message.answer("❌ Telefon raqami xato. Masalan: +998901234567. Qayta kiriting:")
        return
    data = await state.get_data()
    # created_at ISO
    created_at = datetime.now().isoformat(timespec="minutes")

    preview = (
        "🧾 **Ma'lumotlar tayyor. Tasdiqlaysizmi?**\n\n"
        f"📅 Sana: {data['date']}\n"
        f"👤 Egasi: {data['owner_name']}\n"
        f"🐄 Mol: {data['cow_name']}\n"
        f"📌 Turi: {data['cow_type']} | 🎨 Rang: {data['color']}\n"
        f"🧬 Urug': {data['insemination']}\n"
        f"🏠 Manzil: {data['address']}\n"
        f"📞 Telefon: {phone}\n"
        f"⏰ Kiritilgan vaqt: {created_at}\n"
    )

    await state.update_data(phone=phone, created_at=created_at)
    await state.set_state(NewClient.confirm)
    await message.answer(preview, reply_markup=kb_confirm(), parse_mode="Markdown")


@dp.message(NewClient.confirm, F.text == "❌ Bekor qilish")
async def confirm_cancel(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Bekor qilindi. Bosh menyu:", reply_markup=kb_main())


@dp.message(NewClient.confirm, F.text == "✅ Tasdiqlash")
async def confirm_save(message: types.Message, state: FSMContext):
    data = await state.get_data()

    row = {
        "created_at": data["created_at"],
        "owner_name": data["owner_name"],
        "cow_name": data["cow_name"],
        "cow_type": data["cow_type"],
        "color": data["color"],
        "insemination": data["insemination"],
        "address": data["address"],
        "phone": data["phone"],
    }

    await add_client(row)
    await state.clear()
    await message.answer("✅ Saqlandi!\n\nBosh menyu:", reply_markup=kb_main())


@dp.message(NewClient.confirm)
async def confirm_unknown(message: types.Message):
    await message.answer("Iltimos tugmalardan foydalaning: ✅ Tasdiqlash yoki ❌ Bekor qilish.")


# --------- Search flow ----------
@dp.message(F.text == "🔎 Qidirish")
async def search_start(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Siz admin emassiz.")
        return
    await state.clear()
    await state.set_state(Search.query)
    await message.answer("🔍 Ism yoki telefon raqam kiriting (masalan: Ravshan yoki +99890...):", reply_markup=kb_cancel_to_menu())


@dp.message(Search.query)
async def search_do(message: types.Message, state: FSMContext):
    q = message.text.strip()
    rows = await search_by_name_or_phone(q)

    if not rows:
        await message.answer("❌ Topilmadi. Boshqa ism/raqam kiriting yoki 🏠 Bosh menu.")
        return

    header = f"✅ Topildi: {len(rows)} ta yozuv\nQidiruv: **{q}**\n\n"
    body = "".join(format_card(r) for r in rows)
    full = header + body

    for part in chunk_messages(full):
        await message.answer(part, parse_mode="Markdown")

    await state.clear()
    await message.answer("✅ Tugadi. Bosh menyu:", reply_markup=kb_main())


async def main():
    await init_db()
    print("Bot ishga tushdi!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
