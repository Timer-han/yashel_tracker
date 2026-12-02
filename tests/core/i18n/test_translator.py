from app.core.i18n import SUPPORTED_LANGUAGES, menu_variants, normalize_language, t
from app.core.i18n.translator import _load_catalog


def test_all_supported_languages_have_a_catalog_file():
    for lang in SUPPORTED_LANGUAGES:
        catalog = _load_catalog(lang)
        assert isinstance(catalog, dict)
        assert catalog  # not empty


def test_every_key_present_in_ru_is_present_in_tt_and_en():
    ru_keys = set(_load_catalog("ru").keys())
    for lang in SUPPORTED_LANGUAGES:
        if lang == "ru":
            continue
        missing = ru_keys - set(_load_catalog(lang).keys())
        assert not missing, f"{lang}.json is missing keys: {missing}"


def test_t_returns_the_requested_language():
    assert t("language.button.en", "en") == "English"
    assert t("language.button.en", "ru") == "English"  # button labels stay self-named


def test_t_formats_kwargs():
    result = t("start.welcome_back", "ru", display_name="Ivan", menu_title="Главное меню")
    assert "Ivan" in result
    assert "Главное меню" in result


def test_t_falls_back_to_default_language_for_missing_key():
    assert t("totally_unknown_key", "tt") == "totally_unknown_key"


def test_t_falls_back_to_ru_for_unsupported_language_code():
    assert t("language.button.ru", "fr") == t("language.button.ru", "ru")


def test_normalize_language_supported_codes():
    assert normalize_language("ru") == "ru"
    assert normalize_language("tt-RU") == "tt"
    assert normalize_language("en-US") == "en"


def test_normalize_language_unsupported_or_missing_defaults_to_ru():
    assert normalize_language("fr") == "ru"
    assert normalize_language(None) == "ru"
    assert normalize_language("") == "ru"


def test_menu_variants_includes_every_supported_language():
    variants = menu_variants("menu.help")
    assert variants == {
        t("menu.help", "ru"),
        t("menu.help", "tt"),
        t("menu.help", "en"),
    }
    assert "ℹ️ Помощь" in variants
    assert "ℹ️ Help" in variants
