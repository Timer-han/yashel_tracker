from secrets import token_hex

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from ...keyboards.user.prayer_tracking import (
    get_prayer_adjustment_keyboard,
    get_reset_confirmation_keyboard,
    get_prayer_category_keyboard,
    get_compact_prayer_tracking_keyboard,
)
from ...utils.prayer_utils import prayer_progress_percent
from ...utils.callback_response import send_result_message, show_callback_result
from ....core.services.prayer_service import PrayerService
from ....core.database.models.prayer import Prayer
from ....core.database.repositories.prayer_repository import PrayerTotalsChanged
from ....core.config import config, escape_markdown
from ....core.i18n import menu_variants, t
from ...states.prayer_tracking import PrayerTrackingStates

router = Router()
prayer_service = PrayerService()


async def _language(user_id: int) -> str:
    user = await prayer_service.user_repo.get_user_by_telegram_id(user_id)
    return user.language_code if user else "ru"


def _summary(prayer: Prayer, lang: str) -> str:
    return t(
        "prayers.summary", lang, name=t(f"prayers.{prayer.prayer_type}", lang),
        remaining=prayer.remaining, completed=prayer.completed, total=prayer.total_missed,
    )


@router.message(F.text.in_(menu_variants("menu.mark_prayers")))
async def show_prayer_tracking(message: Message, state: FSMContext):
    await state.clear()
    lang = await _language(message.from_user.id)
    prayers = await prayer_service.get_user_prayers(message.from_user.id)
    if not prayers:
        await message.answer(t("prayers.empty", lang))
        return
    text = t("prayers.choose", lang)
    if all(p.remaining == 0 for p in prayers):
        text = t("prayers.finished", lang) + "\n\n" + text
    await message.answer(text, reply_markup=get_prayer_category_keyboard(lang))


@router.callback_query(F.data.in_({"adjustment_done", "back_to_categories"}))
async def back_to_categories(callback: CallbackQuery):
    lang = await _language(callback.from_user.id)
    await callback.answer()
    await callback.message.edit_text(t("prayers.choose", lang), reply_markup=get_prayer_category_keyboard(lang))


@router.callback_query(F.data.in_({"category_regular", "category_safar", "switch_to_regular", "switch_to_safar"}))
async def show_category(callback: CallbackQuery):
    category = callback.data.rsplit("_", 1)[1]
    lang = await _language(callback.from_user.id)
    prayers = await prayer_service.get_user_prayers(callback.from_user.id)
    await show_callback_result(
        callback, t(f"prayers.{category}", lang) + "\n" + t("prayers.trackingHint", lang),
        reply_markup=get_compact_prayer_tracking_keyboard(prayers, category, lang),
    )


async def _show_counts(
    callback: CallbackQuery, key: str, lang: str, *, detail: bool,
    notice: str = "", mark_id: int | None = None,
):
    prayers = await prayer_service.get_user_prayers(callback.from_user.id)
    prayer = next((p for p in prayers if p.prayer_type == key), Prayer(callback.from_user.id, key))
    if detail:
        title_key = key
        keyboard = get_prayer_adjustment_keyboard(
            key, prayer.remaining, lang, mark_id, can_edit=bool(prayer.total_missed or prayer.completed),
        )
    else:
        title_key = "safar" if key.endswith("_safar") else "regular"
        keyboard = get_compact_prayer_tracking_keyboard(prayers, title_key, lang, (key, mark_id) if mark_id else None)
    summary = _summary(prayer, lang)
    if not notice:
        await show_callback_result(callback, summary, reply_markup=keyboard)
        return

    # Оставляем итог без кнопок в переписке. Дальше меняется только новое меню.
    await show_callback_result(callback, f"{notice}\n{summary}", popup=notice)
    await send_result_message(callback.message, t(f"prayers.{title_key}", lang), reply_markup=keyboard)


@router.callback_query(F.data.startswith("prayer_info_"))
async def show_prayer_info(callback: CallbackQuery):
    key = callback.data.removeprefix("prayer_info_")
    if key not in config.PRAYER_TYPES:
        await callback.answer()
        return
    await _show_counts(callback, key, await _language(callback.from_user.id), detail=True)


@router.callback_query(F.data.startswith(("prayer_inc_", "prayer_dec_", "prayer_adjust:")))
@router.callback_query(F.data.regexp(r"^fast_adjust_(?:fajr|zuhr|asr|maghrib|isha|witr)(?:_safar)?_-?(?:1|5|10)$"))
async def mark_prayer(callback: CallbackQuery):
    data = callback.data
    lang = await _language(callback.from_user.id)
    detail = data.startswith(("prayer_adjust:", "fast_adjust_"))
    if data.startswith("prayer_adjust:"):
        parts = data.split(":")
        if len(parts) != 4:
            await callback.answer()
            return
        _, key, action, amount = parts
    elif detail:
        # Existing Telegram messages use signed changes to the remaining balance.
        key, signed = data.removeprefix("fast_adjust_").rsplit("_", 1)
        action = "complete" if signed.startswith("-") else "miss"
        amount = signed.lstrip("-")
    else:
        key = data.split("_", 2)[2]
        action = "miss" if data.startswith("prayer_inc_") else "complete"
        amount = "1"

    if key not in config.PRAYER_TYPES or action not in ("complete", "miss") or amount not in ("1", "5", "10"):
        await callback.answer(t("prayers.unavailable", lang), show_alert=True)
        return
    apply = prayer_service.increase_missed_prayers if action == "miss" else prayer_service.update_prayer_count
    mark_id = await apply(callback.from_user.id, key, int(amount))
    if not mark_id:
        await callback.answer(t("prayers.unavailable", lang), show_alert=True)
        return
    await _show_counts(
        callback, key, lang, detail=detail, mark_id=mark_id,
        notice=t(f"prayers.marked_{action}", lang, count=amount),
    )


@router.callback_query(F.data.startswith("prayer_undo:"))
async def undo_mark(callback: CallbackQuery):
    lang = await _language(callback.from_user.id)
    parts = callback.data.split(":")
    if (
        len(parts) != 3 or parts[1] not in config.PRAYER_TYPES or not parts[2].isdecimal()
        or not await prayer_service.undo_mark(callback.from_user.id, parts[1], int(parts[2]))
    ):
        await callback.answer(t("prayers.unavailable", lang), show_alert=True)
        return
    await _show_counts(callback, parts[1], lang, detail=False, notice=t("prayers.undone", lang))


@router.callback_query(F.data == "show_stats")
async def show_stats_from_tracking(callback: CallbackQuery):
    """Показ статистики из интерфейса отслеживания"""
    stats = await prayer_service.get_user_statistics(callback.from_user.id)
    
    stats_text = (
        "📊 *Ваша статистика:*\n\n"
        f"📝 Всего пропущено: *{stats['total_missed']}*\n"
        f"✅ Восполнено: *{stats['total_completed']}*\n"
        f"⏳ Осталось: *{stats['total_remaining']}*\n\n"
    )
    
    if stats['total_completed'] > 0 and stats['total_missed'] > 0:
        progress = prayer_progress_percent(stats['total_missed'], stats['total_remaining'])
        stats_text += escape_markdown(f"📈 Прогресс: {progress:.1f}%")
    
    await callback.answer()
    await callback.message.answer(stats_text, parse_mode="MarkdownV2")

@router.callback_query(F.data == "reset_prayers")
async def confirm_reset_prayers(callback: CallbackQuery, state: FSMContext):
    lang = await _language(callback.from_user.id)
    prayers = await prayer_service.get_user_prayers(callback.from_user.id)
    if not prayers:
        await callback.answer(t("prayers.empty", lang), show_alert=True)
        return
    token = token_hex(8)
    counts = {p.prayer_type: (p.total_missed, p.completed) for p in prayers}
    await state.set_data({"reset_token": token, "counts": counts})
    await state.set_state(PrayerTrackingStates.confirmation_reset)
    await callback.answer()
    await callback.message.answer(
        t("prayers.clear_warning", lang, missed=sum(p.total_missed for p in prayers),
          completed=sum(p.completed for p in prayers)),
        reply_markup=get_reset_confirmation_keyboard(token, lang),
    )


@router.callback_query(F.data.in_({"confirm_reset", "cancel_reset"}))
@router.callback_query(F.data.startswith(("confirm_reset:", "cancel_reset:")))
async def resolve_prayer_reset(callback: CallbackQuery, state: FSMContext):
    lang = await _language(callback.from_user.id)
    action, _, token = callback.data.partition(":")
    draft = await state.get_data()
    if (await state.get_state() != PrayerTrackingStates.confirmation_reset.state
            or not token or token != draft.get("reset_token")):
        await callback.answer(t("prayers.stale_reset", lang), show_alert=True)
        return
    result = "prayers.clear_cancelled"
    if action == "confirm_reset":
        try:
            await prayer_service.reset_user_prayers(callback.from_user.id, expected_counts=draft["counts"])
            result = "prayers.cleared"
        except PrayerTotalsChanged:
            result = "prayers.stale_reset"
    await state.clear()
    await show_callback_result(callback, t(result, lang))


@router.callback_query(F.data == "safar_divider")
async def safar_divider_handler(callback: CallbackQuery):
    """Обработчик разделителя сафар намазов"""
    await callback.answer("✈️ Это сафар намазы - сокращенные намазы для путешествий", show_alert=True)


@router.callback_query(F.data.startswith("manual_input_"))
async def start_manual_input(callback: CallbackQuery, state: FSMContext):
    key = callback.data.removeprefix("manual_input_")
    lang = await _language(callback.from_user.id)
    prayer = await prayer_service.prayer_repo.get_prayer(callback.from_user.id, key)
    if key not in config.PRAYER_TYPES or not prayer:
        await callback.answer(t("prayers.unavailable", lang), show_alert=True)
        return
    await state.set_data({"editing_prayer_type": key, "total": prayer.total_missed, "completed": prayer.completed})
    await state.set_state(PrayerTrackingStates.manual_input)
    await callback.answer()
    await callback.message.edit_text(_summary(prayer, lang) + "\n\n" + t("prayers.enter_completed", lang))


@router.message(PrayerTrackingStates.manual_input)
async def process_manual_input(message: Message, state: FSMContext):
    data = await state.get_data()
    key = data["editing_prayer_type"]
    lang = await _language(message.from_user.id)
    try:
        new_count = int(message.text or "")
    except ValueError:
        new_count = -1
    if not 0 <= new_count <= data["total"]:
        await message.answer(t("prayers.invalid", lang, total=data["total"]))
        return
    change = new_count - data["completed"]
    if change:
        changed = await prayer_service.update_prayer_count(
            message.from_user.id, key, change, expected_counts=(data["total"], data["completed"]),
        )
        if not changed:
            await state.clear()
            await message.answer(t("prayers.unavailable", lang))
            return
    await state.clear()
    prayer = await prayer_service.prayer_repo.get_prayer(message.from_user.id, key)
    if prayer:
        if change:
            await message.answer(_summary(prayer, lang))
        await message.answer(
            t(f"prayers.{key}", lang) if change else _summary(prayer, lang),
            reply_markup=get_prayer_adjustment_keyboard(key, prayer.remaining, lang),
        )
