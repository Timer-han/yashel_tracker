"""Confirms every reply-keyboard menu entry point matches its button label in
all 3 languages -- the bug this guards against: a handler that only matches the
Russian literal would silently stop responding once a user's keyboard renders in
tt/en (see app/core/i18n/translator.py:menu_variants).
"""
from app.bot.handlers.admin import admin_management
from app.bot.handlers.common import help as help_module
from app.bot.handlers.moderator import broadcast, user_statistics
from app.bot.handlers.user import fasting, prayer_calculation, prayer_tracking, settings, statistics
from app.core.i18n import SUPPORTED_LANGUAGES, t


class FakeMessage:
    def __init__(self, text):
        self.text = text


def assert_handler_matches_every_language(router_module, handler_func, menu_key: str):
    # A handler decorated with multiple @router.message(...) filters (e.g. one for
    # the menu button, one for a slash command) registers one HandlerObject per
    # decorator, all sharing the same callback -- so every one of them, and every
    # filter on each, needs to be considered together.
    matching_handlers = [
        h for h in router_module.router.message.handlers if h.callback is handler_func
    ]
    assert matching_handlers, f"{handler_func.__name__} is not registered on this router"

    for lang in SUPPORTED_LANGUAGES:
        label = t(menu_key, lang)
        message = FakeMessage(label)
        matched = any(
            f.callback(message)
            for h in matching_handlers
            for f in h.filters
            if f.magic is not None
        )
        assert matched, (
            f"{handler_func.__name__} does not match {menu_key!r} in {lang!r} (label={label!r})"
        )


def test_prayer_tracking_entry_matches_all_languages():
    assert_handler_matches_every_language(
        prayer_tracking, prayer_tracking.show_prayer_tracking, "menu.mark_prayers"
    )


def test_fasting_entry_matches_all_languages():
    assert_handler_matches_every_language(fasting, fasting.show_fasting_menu, "menu.fasting")


def test_prayer_calculation_entry_matches_all_languages():
    assert_handler_matches_every_language(
        prayer_calculation, prayer_calculation.start_prayer_calculation, "menu.calculate_prayers"
    )


def test_help_entry_matches_all_languages():
    assert_handler_matches_every_language(help_module, help_module.cmd_help, "menu.help")


def test_my_statistics_entry_matches_all_languages():
    assert_handler_matches_every_language(
        statistics, statistics.show_user_statistics, "menu.my_statistics"
    )


def test_settings_entry_matches_all_languages():
    assert_handler_matches_every_language(settings, settings.show_settings, "menu.settings")


def test_broadcast_entry_matches_all_languages():
    assert_handler_matches_every_language(broadcast, broadcast.start_broadcast, "menu.broadcast")


def test_general_statistics_entry_matches_all_languages():
    assert_handler_matches_every_language(
        user_statistics, user_statistics.show_global_statistics, "menu.general_statistics"
    )


def test_admin_management_entry_matches_all_languages():
    assert_handler_matches_every_language(
        admin_management, admin_management.show_admin_management, "menu.admin_management"
    )
