# theme_config.py — palette and static copy for the KeyJoy UI (Minimal Mono style: flat
# near-gray surfaces, no borders on cards, a single accent reserved for the one thing that
# matters most on screen - here, the live ON/OFF state).
THEME = {
    "name": "KeyJoy Minimal Mono",
    "bg_root": "#171717",
    "bg_sidebar": "#171717",
    "bg_card": "#171717",
    "bg_card_alt": "#1d1d1d",
    "bg_hover": "#202020",
    "bg_selected": "#202020",
    "bg_input": "#121212",
    "border": "#2a2a2a",
    "border_strong": "#333333",
    "border_subtle": "#202020",
    "accent": "#4fd1c5",            # teal: distinct from ZimByte's purple, used only for "active"
    "accent_hover": "#78e4da",
    "danger": "#e06464",
    "warning": "#d8a347",
    "success": "#6fcf97",
    "text_primary": "#ededed",
    "text_secondary": "#8c8c8c",
    "text_muted": "#5c5c5c",
    "neutral_fill": "#262626",
    "neutral_fill_hover": "#303030",
    "font_family": "Segoe UI",
    "mono_family": "Consolas",
}

APP_SCHEMA = {
    "app_title": "KeyJoy — Keyboard & Mouse to Virtual Gamepad",
    "brand_title": "KeyJoy",
    "brand_subtitle": "Version 1.0.0",
    "refresh_interval_ms": 50,   # Control tab polls the live stick/button state at ~20 Hz
    "sections": [
        {"key": "control", "label": "Control"},
        {"key": "bindings", "label": "Bindings"},
        {"key": "settings", "label": "Settings"},
        {"key": "profiles", "label": "Profiles"},
    ],
}
