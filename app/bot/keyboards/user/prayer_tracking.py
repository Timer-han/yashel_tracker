from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from ....core.config import config
from ....core.database.models.prayer import Prayer
from ....core.i18n import t


def _undo_button(key: str, mark_id: int, lang: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=t("prayers.undo", lang), callback_data=f"prayer_undo:{key}:{mark_id}")


def get_prayer_adjustment_keyboard(
    prayer_type: str, current_remaining: int, lang: str, mark_id: int | None = None, *, can_edit: bool = True,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if mark_id:
        builder.row(_undo_button(prayer_type, mark_id, lang))
    for n in (1, 5, 10):
        buttons = []
        if n <= current_remaining:
            buttons.append(InlineKeyboardButton(
                text=f"{t('prayers.complete', lang)} {n}", callback_data=f"prayer_adjust:{prayer_type}:complete:{n}",
            ))
        buttons.append(InlineKeyboardButton(
            text=f"{t('prayers.missed', lang)} +{n}", callback_data=f"prayer_adjust:{prayer_type}:miss:{n}",
        ))
        builder.row(*buttons)
    if can_edit:
        builder.row(InlineKeyboardButton(text=t("prayers.manual", lang), callback_data=f"manual_input_{prayer_type}"))
    builder.row(InlineKeyboardButton(text=t("prayers.done", lang), callback_data="adjustment_done"))
    return builder.as_markup()


def get_reset_confirmation_keyboard(token: str, lang: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("prayers.reset_all", lang), callback_data=f"confirm_reset:{token}")
    builder.button(text=t("prayers.cancel", lang), callback_data=f"cancel_reset:{token}")
    return builder.as_markup()


def get_prayer_category_keyboard(lang: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("prayers.regular", lang), callback_data="category_regular")
    builder.button(text=t("prayers.safar", lang), callback_data="category_safar")
    builder.button(text=t("prayers.stats", lang), callback_data="show_stats")
    builder.button(text=t("prayers.reset_all", lang), callback_data="reset_prayers")
    builder.adjust(2, 2)
    return builder.as_markup()


def get_compact_prayer_tracking_keyboard(
    prayers: list[Prayer], category: str, lang: str, undo: tuple[str, int] | None = None,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if undo:
        builder.row(_undo_button(*undo, lang))
    remaining = {p.prayer_type: p.remaining for p in prayers}
    for key in config.PRAYER_TYPES:
        if key.endswith("_safar") != (category == "safar"):
            continue
        count = remaining.get(key, 0)
        builder.row(InlineKeyboardButton(
            text=f"{t(f'prayers.{key}', lang)} · {t('prayers.remaining', lang)} {count}",
            callback_data=f"prayer_info_{key}",
        ))
        actions = []
        if count:
            actions.append(InlineKeyboardButton(text=t("prayers.complete", lang), callback_data=f"prayer_dec_{key}"))
        actions.append(InlineKeyboardButton(text=t("prayers.miss", lang), callback_data=f"prayer_inc_{key}"))
        builder.row(*actions)

    other = "safar" if category == "regular" else "regular"
    builder.row(InlineKeyboardButton(text=t(f"prayers.{other}", lang), callback_data=f"switch_to_{other}"))
    builder.row(InlineKeyboardButton(text=t("prayers.back", lang), callback_data="back_to_categories"))
    return builder.as_markup()
