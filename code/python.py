from typing import Any, List

from base_plugin import BasePlugin, MethodHook
from hook_utils import find_class, get_private_field
from client_utils import get_messages_controller, get_last_fragment
from android_utils import run_on_ui_thread, OnClickListener
from ui.settings import Header, Switch, Text, Divider, Input

from java.util import ArrayList as JavaArrayList
from java.lang import Boolean

__id__ = "folder_control"
__name__ = "Folder Control"
__description__ = "Управление скрытием/отображением папок"
__version__ = "2.9.1"
__author__ = "@itNotMax - @MaxExteraPlugins"
__icon__ = "MaxExteraPluginsStickers/14"
__min_version__ = "12.10.6"
__app_version__ = ">=12.5.1"
__sdk_version__ = ">=1.4.3.3"


# ============================================================
# Material Design 3 (M3 / Material You) Python UI Helpers
# Pure Python bit-shifting (Chaquopy-safe: no Color.red/rgb)
# ============================================================

def _to_jint(c):
    c = int(c) & 0xFFFFFFFF
    return c - 0x100000000 if c >= 0x80000000 else c


def _m3_blend(c1, c2, ratio):
    c1 = int(c1) & 0xFFFFFFFF
    c2 = int(c2) & 0xFFFFFFFF
    inv = 1.0 - float(ratio)
    r1, g1, b1 = (c1 >> 16) & 0xFF, (c1 >> 8) & 0xFF, c1 & 0xFF
    r2, g2, b2 = (c2 >> 16) & 0xFF, (c2 >> 8) & 0xFF, c2 & 0xFF
    r = max(0, min(255, int(r1 * inv + r2 * ratio)))
    g = max(0, min(255, int(g1 * inv + g2 * ratio)))
    b = max(0, min(255, int(b1 * inv + b2 * ratio)))
    return 0xFF000000 | (r << 16) | (g << 8) | b


def _m3_with_alpha(c, alpha_byte):
    return _to_jint((int(c) & 0x00FFFFFF) | ((int(alpha_byte) & 0xFF) << 24))


def _m3_color_to_hex(c, include_alpha=False):
    val = int(c) & 0xFFFFFFFF
    r = (val >> 16) & 0xFF
    g = (val >> 8) & 0xFF
    b = val & 0xFF
    if include_alpha:
        a = (val >> 24) & 0xFF
        return f"#{r:02X}{g:02X}{b:02X}{a:02X}"
    return f"#{r:02X}{g:02X}{b:02X}"


def _m3_parse_hex(hex_str):
    if not hex_str:
        return None
    h = str(hex_str).strip()
    if not h.startswith("#"):
        return None
    body = h[1:]
    try:
        if len(body) == 6:
            rgb = int(body, 16) & 0xFFFFFF
            return _to_jint(0xFF000000 | rgb)
        if len(body) == 8:
            rgb = int(body[:6], 16) & 0xFFFFFF
            a = int(body[6:8], 16) & 0xFF
            return _to_jint((a << 24) | rgb)
    except Exception:
        return None
    return None


def _m3_haptic(view):
    try:
        from android.view import HapticFeedbackConstants
        if view is not None:
            view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
    except Exception:
        pass


def _m3_nav_bottom():
    try:
        from org.telegram.messenger import AndroidUtilities
        return max(0, int(AndroidUtilities.navigationBarHeight))
    except Exception:
        return 0


class _M3Palette:
    @staticmethod
    def _sys_color(ctx, name, fallback):
        try:
            from android.os import Build
            if ctx is not None and int(Build.VERSION.SDK_INT) >= 31:
                res_id = ctx.getResources().getIdentifier(name, "color", "android")
                if res_id != 0:
                    return int(ctx.getColor(res_id)) & 0xFFFFFFFF
        except Exception:
            pass
        return fallback

    @classmethod
    def resolve(cls, ctx=None):
        is_dark = False
        try:
            from org.telegram.ui.ActionBar import Theme
            is_dark = bool(Theme.isCurrentThemeDark())
        except Exception:
            pass
        if ctx is None:
            try:
                from org.telegram.messenger import ApplicationLoader
                ctx = ApplicationLoader.applicationContext
            except Exception:
                ctx = None
        return cls(ctx, is_dark)

    def __init__(self, ctx, is_dark):
        self.dark = is_dark
        sc = self._sys_color
        if is_dark:
            n900 = sc(ctx, "system_neutral1_900", 0xFF191C20)
            n800 = sc(ctx, "system_neutral1_800", 0xFF2E3135)
            n1000 = sc(ctx, "system_neutral1_1000", 0xFF0C0E12)
            n100 = sc(ctx, "system_neutral1_100", 0xFFE2E2E9)
            nv200 = sc(ctx, "system_neutral2_200", 0xFFC4C6D0)
            nv400 = sc(ctx, "system_neutral2_400", 0xFF8E9099)
            nv700 = sc(ctx, "system_neutral2_700", 0xFF44474F)

            self.surface = _to_jint(_m3_blend(n900, n1000, 0.55))
            self.surface_container_low = _to_jint(_m3_blend(n900, n1000, 0.25))
            self.surface_container = _to_jint(n900)
            self.surface_container_high = _to_jint(_m3_blend(n900, n800, 0.45))
            self.surface_container_highest = _to_jint(_m3_blend(n900, n800, 0.85))

            self.primary = _to_jint(sc(ctx, "system_accent1_200", 0xFFB0C6FF))
            self.on_primary = _to_jint(sc(ctx, "system_accent1_800", 0xFF002D6E))
            self.primary_container = _to_jint(sc(ctx, "system_accent1_700", 0xFF28437F))
            self.on_primary_container = _to_jint(sc(ctx, "system_accent1_100", 0xFFD9E2FF))

            self.secondary_container = _to_jint(sc(ctx, "system_accent2_700", 0xFF3E4759))
            self.on_secondary_container = _to_jint(sc(ctx, "system_accent2_100", 0xFFDAE2F9))

            self.error_container = _to_jint(0xFF5C1A1B)
            self.on_error_container = _to_jint(0xFFFFDAD6)

            self.on_surface = _to_jint(n100)
            self.on_surface_variant = _to_jint(nv200)
            self.outline = _to_jint(nv400)
            self.outline_variant = _to_jint(nv700)
        else:
            n10 = sc(ctx, "system_neutral1_10", 0xFFFBFBFF)
            n50 = sc(ctx, "system_neutral1_50", 0xFFF0F1F8)
            n100 = sc(ctx, "system_neutral1_100", 0xFFE3E5EE)
            n900 = sc(ctx, "system_neutral1_900", 0xFF1A1B20)
            nv700 = sc(ctx, "system_neutral2_700", 0xFF45464F)
            nv500 = sc(ctx, "system_neutral2_500", 0xFF757780)
            nv200 = sc(ctx, "system_neutral2_200", 0xFFC5C6D0)

            self.surface = _to_jint(_m3_blend(n10, n50, 0.25))
            self.surface_container_low = _to_jint(_m3_blend(n10, n50, 0.55))
            self.surface_container = _to_jint(n50)
            self.surface_container_high = _to_jint(_m3_blend(n50, n100, 0.50))
            self.surface_container_highest = _to_jint(n100)

            self.primary = _to_jint(sc(ctx, "system_accent1_600", 0xFF3E5AA9))
            self.on_primary = _to_jint(0xFFFDFDFF)
            self.primary_container = _to_jint(sc(ctx, "system_accent1_100", 0xFFD9E2FF))
            self.on_primary_container = _to_jint(sc(ctx, "system_accent1_900", 0xFF001945))

            self.secondary_container = _to_jint(sc(ctx, "system_accent2_100", 0xFFDAE2F9))
            self.on_secondary_container = _to_jint(sc(ctx, "system_accent2_900", 0xFF131C2B))

            self.error_container = _to_jint(0xFFFCE4E4)
            self.on_error_container = _to_jint(0xFF8C1D18)

            self.on_surface = _to_jint(n900)
            self.on_surface_variant = _to_jint(nv700)
            self.outline = _to_jint(nv500)
            self.outline_variant = _to_jint(nv200)


def _m3_shape(bg_color, top_r_dp, bot_r_dp, stroke_color=0):
    from android.graphics.drawable import GradientDrawable
    from org.telegram.messenger import AndroidUtilities
    dp = AndroidUtilities.dp
    gd = GradientDrawable()
    gd.setColor(_to_jint(bg_color))
    t_r = float(dp(top_r_dp))
    b_r = float(dp(bot_r_dp))
    if top_r_dp == bot_r_dp:
        gd.setCornerRadius(t_r)
    else:
        gd.setCornerRadii([t_r, t_r, t_r, t_r, b_r, b_r, b_r, b_r])
    if stroke_color:
        gd.setStroke(dp(1), _to_jint(stroke_color))
    return gd


def _m3_ripple(bg_color, ripple_color, top_r_dp, bot_r_dp, stroke_color=0):
    from android.graphics.drawable import GradientDrawable, RippleDrawable
    from android.content.res import ColorStateList
    from org.telegram.messenger import AndroidUtilities
    dp = AndroidUtilities.dp
    t_r = float(dp(top_r_dp))
    b_r = float(dp(bot_r_dp))

    content = _m3_shape(bg_color, top_r_dp, bot_r_dp, stroke_color)

    mask = GradientDrawable()
    mask.setColor(_to_jint(0xFFFFFFFF))
    if top_r_dp == bot_r_dp:
        mask.setCornerRadius(t_r)
    else:
        mask.setCornerRadii([t_r, t_r, t_r, t_r, b_r, b_r, b_r, b_r])

    return RippleDrawable(ColorStateList.valueOf(_to_jint(ripple_color)), content, mask)


def _m3_switch_view(ctx, pal, checked):
    from android.widget import FrameLayout
    from android.view import View, Gravity
    from org.telegram.messenger import AndroidUtilities
    dp = AndroidUtilities.dp
    track = FrameLayout(ctx)
    track.setLayoutParams(FrameLayout.LayoutParams(dp(48), dp(28)))
    track_bg = pal.primary if checked else pal.surface_container_highest
    track_stroke = 0 if checked else pal.outline
    track.setBackground(_m3_shape(track_bg, 999, 999, track_stroke))

    thumb = View(ctx)
    thumb_sz = dp(20 if checked else 14)
    thumb_lp = FrameLayout.LayoutParams(thumb_sz, thumb_sz)
    thumb_lp.gravity = Gravity.CENTER_VERTICAL | (Gravity.RIGHT if checked else Gravity.LEFT)
    if checked:
        thumb_lp.rightMargin = dp(4)
    else:
        thumb_lp.leftMargin = dp(7)
    thumb.setBackground(_m3_shape(pal.on_primary if checked else pal.outline, 999, 999, 0))
    track.addView(thumb, thumb_lp)
    return track


def _m3_make_input(ctx, pal, hint_text):
    from android.widget import EditText
    from org.telegram.messenger import AndroidUtilities
    dp = AndroidUtilities.dp
    et = EditText(ctx)
    et.setHint(hint_text)
    et.setSingleLine(True)
    et.setTextSize(15.0)
    et.setTextColor(pal.on_surface)
    et.setHintTextColor(pal.on_surface_variant)
    et.setBackground(_m3_shape(pal.surface_container_high, 12, 12, pal.outline_variant))
    et.setPadding(dp(14), dp(12), dp(14), dp(12))
    return et


def _m3_make_pill_button(ctx, text, bg_color, fg_color, ripple_color, stroke_color=0, text_size=15.0):
    from android.widget import TextView
    from android.view import Gravity
    from org.telegram.messenger import AndroidUtilities
    btn = TextView(ctx)
    btn.setText(text)
    btn.setAllCaps(False)
    btn.setGravity(Gravity.CENTER)
    btn.setTextSize(float(text_size))
    btn.setTypeface(AndroidUtilities.bold())
    btn.setTextColor(_to_jint(fg_color))
    btn.setBackground(_m3_ripple(bg_color, ripple_color, 999, 999, stroke_color))
    btn.setElevation(0.0)
    btn.setClickable(True)
    btn.setFocusable(True)
    return btn


class GetDialogFiltersHook(MethodHook):
    def __init__(self, plugin):
        self.plugin = plugin

    def after_hooked_method(self, param):
        try:
            if getattr(self.plugin, "_unloaded", False):
                return
            original = param.getResult()
            if original is None or original.size() == 0:
                return

            acc = self.plugin._get_current_account(param.thisObject)
            hidden_ids = self.plugin._get_hidden_ids(acc)
            if not hidden_ids:
                return

            try:
                frag = get_last_fragment()
                if frag is not None:
                    cls_name = str(frag.getClass().getSimpleName())
                    if cls_name in ("FiltersSetupActivity", "FilterCreateActivity"):
                        return
            except Exception:
                pass

            filtered = JavaArrayList()
            default_filter = None
            for i in range(original.size()):
                f = original.get(i)
                try:
                    if f.isDefault():
                        default_filter = f
                except Exception:
                    pass
                if f.id not in hidden_ids:
                    filtered.add(f)

            if filtered.size() == 0 and default_filter is not None:
                filtered.add(default_filter)

            param.setResult(filtered)
        except Exception:
            pass


class FinishAddingTabsHook(MethodHook):
    def __init__(self, plugin):
        self.plugin = plugin

    def after_hooked_method(self, param):
        try:
            ftv = param.thisObject

            corner_radius_str = self.plugin.get_setting("panel_corner_radius", "0")
            try:
                corner_radius = int(corner_radius_str)
                if corner_radius < 0:
                    corner_radius = 0
            except Exception:
                corner_radius = 0

            panel_color_hex = self.plugin.get_setting("panel_color", "")

            from org.telegram.messenger import AndroidUtilities
            from org.telegram.ui.ActionBar import Theme

            if corner_radius > 0 or panel_color_hex:
                from android.graphics.drawable import GradientDrawable
                bg = GradientDrawable()
                bg.setCornerRadius(float(AndroidUtilities.dp(corner_radius)))

                color = None
                if panel_color_hex:
                    color = _m3_parse_hex(panel_color_hex)
                    if color is None:
                        try:
                            from android.graphics import Color
                            h = panel_color_hex.strip()
                            if h.startswith("#") and len(h) == 9:
                                h = "#" + h[7:9] + h[1:7]
                            color = Color.parseColor(h)
                        except Exception:
                            pass

                if color is None:
                    try:
                        bg_key = get_private_field(ftv, "backgroundColorKey")
                        if bg_key is not None and bg_key >= 0:
                            color = Theme.getColor(bg_key)
                    except Exception:
                        pass

                if color is None:
                    color = Theme.getColor(Theme.key_actionBarDefault)

                bg.setColor(color)
                ftv.setBackground(bg)
                ftv.setClipToOutline(corner_radius > 0)

        except Exception:
            pass



# ============================================================
# MaxExteraPlugins Shared Author & Channel Subscription Module
# ============================================================
class AuthorChannelHelper:
    CONFIG_URL = "https://raw.githubusercontent.com/MaxExteraPlugins/config/main/links.json"
    GLOBAL_PREFS_NAME = "max_extera_plugins_global"
    HINT_TAG = "mep_sub_hint_cell"

    DEFAULT_LINKS = {
        "channel_username": "MaxExteraPlugins",
        "channel_url": "https://t.me/MaxExteraPlugins",
        "header": {"ru": "MaxExteraPlugins", "en": "MaxExteraPlugins"},
        "buttons": [
            {"title": {"ru": "Канал автора", "en": "Author's Channel"}, "icon": "msg_channel", "url": "https://t.me/MaxExteraPlugins"},
            {"title": {"ru": "Сообщить о баге", "en": "Report a bug"}, "icon": "msg_help", "url": "https://t.me/MaxExteraBot"}
        ]
    }

    _TEXTS = {
        "hint_title": {"ru": "MaxExteraPlugins", "en": "MaxExteraPlugins"},
        "hint_subtitle": {
            "ru": "Вы используете наши плагины — будем рады подписке!",
            "en": "You use our plugins — we'd appreciate your subscription!"
        },
        "settings_channel": {"ru": "Канал автора", "en": "Author's Channel"},
        "settings_bug_report": {"ru": "Сообщить о баге", "en": "Report a bug"}
    }

    @classmethod
    def is_ru(cls) -> bool:
        try:
            from org.telegram.messenger import LocaleController
            lang = str(LocaleController.getInstance().getCurrentLocale().getLanguage() or "").lower()
            return lang in ("ru", "be", "uk", "kk")
        except Exception:
            return True

    @classmethod
    def tr(cls, key: str) -> str:
        entry = cls._TEXTS.get(key, {})
        return entry.get("ru" if cls.is_ru() else "en", entry.get("en", key))

    def __init__(self, plugin, icon_sticker=None):
        self.plugin = plugin
        self.icon_sticker = icon_sticker or getattr(plugin, "__icon__", "MaxExteraPluginsStickers/1")
        self._stopped = False
        self._not_sub_verified = False
        self._recheck_on_resume = False
        self._dialogs_hooks = []

    def _get_global_prefs(self):
        try:
            from org.telegram.messenger import ApplicationLoader
            ctx = ApplicationLoader.applicationContext
            if ctx is not None:
                return ctx.getSharedPreferences(self.GLOBAL_PREFS_NAME, 0)
        except Exception:
            pass
        return None

    def _get_g_bool(self, key: str, default: bool = False) -> bool:
        try:
            prefs = self._get_global_prefs()
            if prefs is not None:
                return bool(prefs.getBoolean(key, default))
        except Exception:
            pass
        return default

    def _set_g_bool(self, key: str, val: bool):
        try:
            prefs = self._get_global_prefs()
            if prefs is not None:
                prefs.edit().putBoolean(key, bool(val)).apply()
        except Exception:
            pass

    def _get_g_long(self, key: str, default: int = 0) -> int:
        try:
            prefs = self._get_global_prefs()
            if prefs is not None:
                return int(prefs.getLong(key, int(default)))
        except Exception:
            pass
        return int(default)

    def _set_g_long(self, key: str, val: int):
        try:
            prefs = self._get_global_prefs()
            if prefs is not None:
                prefs.edit().putLong(key, int(val)).apply()
        except Exception:
            pass

    def _get_g_str(self, key: str, default=None):
        try:
            prefs = self._get_global_prefs()
            if prefs is not None:
                return prefs.getString(key, default)
        except Exception:
            pass
        return default

    def _set_g_str(self, key: str, val: str):
        try:
            prefs = self._get_global_prefs()
            if prefs is not None:
                prefs.edit().putString(key, str(val)).apply()
        except Exception:
            pass

    def _is_globally_dismissed(self) -> bool:
        if self._get_g_bool("sub_card_dismissed", False):
            return True
        try:
            if bool(self.plugin.get_setting("never_show_sub_prompt", False)):
                self._set_g_bool("sub_card_dismissed", True)
                return True
        except Exception:
            pass
        return False

    def _is_globally_subscribed(self) -> bool:
        if self._get_g_bool("sub_was_subscribed", False):
            return True
        try:
            if bool(self.plugin.get_setting("was_subscribed", False)):
                self._set_g_bool("sub_was_subscribed", True)
                return True
        except Exception:
            pass
        return False

    def on_load(self):
        self._stopped = False
        self._not_sub_verified = False
        self._recheck_on_resume = False
        self._load_remote_links_async()
        if not self._is_globally_dismissed() and not self._is_globally_subscribed():
            self._install_dialogs_hooks()
            self._check_initial_subscription_flow()

    def on_event(self, event_type):
        try:
            if self._stopped or not self._recheck_on_resume:
                return
            if self._is_globally_dismissed() or self._is_globally_subscribed():
                self._recheck_on_resume = False
                self._hide_hint_now()
                return
            name = str(event_type).upper()
            if name.endswith("START") or name.endswith("RESUME"):
                self._recheck_on_resume = False
                def _bg_check():
                    try:
                        if self._stopped:
                            return
                        if self.is_subscribed():
                            self._set_g_bool("sub_was_subscribed", True)
                            try:
                                self.plugin.set_setting("was_subscribed", True)
                            except Exception:
                                pass
                            self._not_sub_verified = False
                            self._hide_hint_now()
                    except Exception:
                        pass
                from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
                run_on_queue(_bg_check, EXTERNAL_NETWORK_QUEUE)
        except Exception:
            pass

    def on_unload(self):
        self._stopped = True
        self._unhook_dialogs()

    def is_allowed(self) -> bool:
        return True

    def _get_links(self) -> dict:
        import json
        raw = self._get_g_str("remote_links_cache", None)
        if not raw:
            raw = self.plugin.get_setting("remote_links_cache", None)
        if raw:
            try:
                data = json.loads(str(raw))
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
        return self.DEFAULT_LINKS

    def _load_remote_links_async(self):
        def worker():
            try:
                if self._stopped:
                    return
                import time, urllib.request, json
                now = int(time.time())
                last_ts = self._get_g_long("remote_links_cache_ts", 0)
                if not last_ts:
                    last_ts = int(self.plugin.get_setting("remote_links_cache_ts", 0) or 0)
                cached = self._get_g_str("remote_links_cache", None) or self.plugin.get_setting("remote_links_cache", None)
                if now - last_ts < 21600 and cached:
                    cid = self._get_g_long("resolved_channel_id", 0) or int(self.plugin.get_setting("resolved_channel_id", 0) or 0)
                    if not cid:
                        links = self._get_links()
                        self._resolve_channel_in_telegram(links.get("channel_username", "MaxExteraPlugins"))
                    return
                req = urllib.request.Request(self.CONFIG_URL, headers={"User-Agent": "MaxExteraPlugins"})
                with urllib.request.urlopen(req, timeout=4) as resp:
                    if resp.status == 200 and not self._stopped:
                        data = json.loads(resp.read().decode("utf-8"))
                        if isinstance(data, dict):
                            raw_str = json.dumps(data)
                            self._set_g_str("remote_links_cache", raw_str)
                            self._set_g_long("remote_links_cache_ts", now)
                            try:
                                self.plugin.set_setting("remote_links_cache", raw_str)
                                self.plugin.set_setting("remote_links_cache_ts", now)
                            except Exception:
                                pass
                            self._resolve_channel_in_telegram(data.get("channel_username", "MaxExteraPlugins"))
            except Exception:
                pass
        from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
        run_on_queue(worker, EXTERNAL_NETWORK_QUEUE)

    def _open_url(self, url: str, view=None):
        try:
            from org.telegram.messenger.browser import Browser
            from org.telegram.messenger import ApplicationLoader
            from client_utils import get_last_fragment
            ctx = None
            if view is not None:
                ctx = view.getContext()
            if ctx is None:
                frag = get_last_fragment()
                if frag is not None:
                    ctx = frag.getParentActivity()
            if ctx is None:
                ctx = ApplicationLoader.applicationContext
            Browser.openUrl(ctx, url)
        except Exception:
            pass

    def _resolve_channel_in_telegram(self, username: str):
        try:
            from org.telegram.messenger import UserConfig, MessagesController
            from org.telegram.tgnet import TLRPC, ConnectionsManager
            from client_utils import RequestCallback
            clean_user = str(username or "").lstrip("@")
            if not clean_user:
                return
            acc = int(UserConfig.selectedAccount)
            mc = MessagesController.getInstance(acc)
            if not mc:
                return
            req = TLRPC.TL_contacts_resolveUsername()
            req.username = clean_user
            helper_ref = self
            def _on_resolved(response, error):
                try:
                    if helper_ref._stopped or error is not None or response is None:
                        return
                    chats = getattr(response, "chats", None)
                    if chats is not None and chats.size() > 0:
                        try:
                            MessagesController.getInstance(acc).putChats(chats, False)
                        except Exception:
                            pass
                        c = chats.get(0)
                        cid = int(getattr(c, "id", 0) or 0)
                        if cid > 0:
                            helper_ref._set_g_long("resolved_channel_id", cid)
                            try:
                                helper_ref.plugin.set_setting("resolved_channel_id", cid)
                            except Exception:
                                pass
                except Exception:
                    pass
            ConnectionsManager.getInstance(acc).sendRequest(req, RequestCallback(_on_resolved, acc))
        except Exception:
            pass

    def is_subscribed(self) -> bool:
        try:
            from org.telegram.messenger import UserConfig, MessagesController, MessagesStorage
            from java.lang import Long as JLong
            links = self._get_links()
            target = str(links.get("channel_username", "MaxExteraPlugins") or "MaxExteraPlugins").lower().lstrip("@")
            saved_cid = self._get_g_long("resolved_channel_id", 0) or int(self.plugin.get_setting("resolved_channel_id", 0) or 0)

            for acc in range(UserConfig.MAX_ACCOUNT_COUNT):
                try:
                    uconf = UserConfig.getInstance(acc)
                    if not uconf.isClientActivated():
                        continue

                    mc = MessagesController.getInstance(acc)
                    storage = MessagesStorage.getInstance(acc)

                    # 1. In-memory check by resolved_channel_id
                    if saved_cid and mc is not None:
                        try:
                            c = mc.getChat(JLong(saved_cid))
                            if c is not None:
                                left = bool(getattr(c, "left", True))
                                kicked = bool(getattr(c, "kicked", False))
                                if not left and not kicked:
                                    return True
                        except Exception:
                            pass

                    # 2. In-memory check by username
                    if mc is not None:
                        try:
                            chat = mc.getUserOrChat(target)
                            if chat is not None:
                                cid = int(getattr(chat, "id", 0) or 0)
                                if cid and not saved_cid:
                                    saved_cid = cid
                                    self._set_g_long("resolved_channel_id", cid)
                                    try:
                                        self.plugin.set_setting("resolved_channel_id", cid)
                                    except Exception:
                                        pass
                                left = bool(getattr(chat, "left", True))
                                kicked = bool(getattr(chat, "kicked", False))
                                if not left and not kicked:
                                    return True
                        except Exception:
                            pass

                    # 3. In-memory dialogs check
                    if mc is not None:
                        try:
                            dialog_lists = []
                            d_chan = getattr(mc, "dialogsChannelsOnly", None)
                            if d_chan is not None and d_chan.size() > 0:
                                dialog_lists.append(d_chan)
                            d_all = mc.getAllDialogs() if hasattr(mc, "getAllDialogs") else getattr(mc, "allDialogs", None)
                            if d_all is not None and d_all.size() > 0:
                                dialog_lists.append(d_all)

                            for d_list in dialog_lists:
                                limit = min(d_list.size(), 300)
                                for i in range(limit):
                                    d = d_list.get(i)
                                    did = getattr(d, "id", 0)
                                    if did < 0:
                                        cid = -did
                                        if saved_cid and cid == saved_cid:
                                            c = mc.getChat(JLong(cid))
                                            if c is not None:
                                                left = bool(getattr(c, "left", True))
                                                kicked = bool(getattr(c, "kicked", False))
                                                if not left and not kicked:
                                                    return True
                                        else:
                                            c = mc.getChat(JLong(cid))
                                            if c is not None:
                                                uname = str(getattr(c, "username", "") or "").lower()
                                                if uname == target:
                                                    if not saved_cid:
                                                        saved_cid = cid
                                                        self._set_g_long("resolved_channel_id", cid)
                                                        try:
                                                            self.plugin.set_setting("resolved_channel_id", cid)
                                                        except Exception:
                                                            pass
                                                    left = bool(getattr(c, "left", True))
                                                    kicked = bool(getattr(c, "kicked", False))
                                                    if not left and not kicked:
                                                        return True
                        except Exception:
                            pass

                    # 4. Storage check (SQLite on disk)
                    if storage is not None and saved_cid:
                        try:
                            if storage.containsLocalDialog(JLong(-saved_cid)):
                                c_sync = storage.getChatSync(JLong(saved_cid))
                                if c_sync is not None:
                                    left = bool(getattr(c_sync, "left", True))
                                    kicked = bool(getattr(c_sync, "kicked", False))
                                    if not left and not kicked:
                                        return True
                                else:
                                    return True
                        except Exception:
                            pass

                        try:
                            db = storage.getDatabase()
                            if db is not None:
                                cur = db.queryFinalized("SELECT did FROM dialogs WHERE did = ?", [JLong(-saved_cid)])
                                if cur is not None:
                                    has_row = bool(cur.next())
                                    cur.dispose()
                                    if has_row:
                                        return True
                        except Exception:
                            pass
                except Exception:
                    pass
        except Exception:
            pass
        return False

    def _build_author_items(self):
        from ui.settings import Header, Text
        links = self._get_links()
        buttons_config = links.get("buttons")

        author_items = []
        if isinstance(buttons_config, list):
            for btn in buttons_config:
                if not isinstance(btn, dict):
                    continue
                raw_url = btn.get("url")
                if isinstance(raw_url, dict):
                    keys = [
                        getattr(self.plugin, "id", None),
                        globals().get("__id__", None),
                        globals().get("__name__", None),
                        self.plugin.__class__.__name__
                    ]
                    keys += [k.lower() for k in keys if isinstance(k, str)]
                    resolved_url = ""
                    for k in keys:
                        if k and k in raw_url:
                            resolved_url = str(raw_url[k] or "").strip()
                            if resolved_url:
                                break
                    url = resolved_url
                elif isinstance(raw_url, str):
                    url = raw_url.strip()
                else:
                    url = ""

                if not url:
                    continue

                title_data = btn.get("title")
                if isinstance(title_data, dict):
                    title = title_data.get("ru" if self.is_ru() else "en") or title_data.get("en") or title_data.get("ru") or ""
                elif isinstance(title_data, str) and title_data:
                    title = title_data
                else:
                    title = btn.get("title_ru" if self.is_ru() else "title_en") or btn.get("title_ru") or btn.get("title_en") or ""

                if not title:
                    continue
                icon = str(btn.get("icon") or "msg_channel").strip()

                def make_click(u):
                    return lambda v=None: self._open_url(u, v)

                author_items.append(Text(text=title, icon=icon, on_click=make_click(url)))
        else:
            for k, text_key, icon_name in [
                ("channel_url", "settings_channel", "msg_channel"),
                ("bug_report_url", "settings_bug_report", "msg_help")
            ]:
                u = str(links.get(k) or "").strip()
                if u:
                    author_items.append(Text(text=self.tr(text_key), icon=icon_name, on_click=lambda v=None, target_u=u: self._open_url(target_u, v)))

        hdr = links.get("header") or "MaxExteraPlugins"
        if isinstance(hdr, dict):
            hdr_text = hdr.get("ru" if self.is_ru() else "en") or hdr.get("ru") or hdr.get("en") or "MaxExteraPlugins"
        else:
            hdr_text = str(hdr)
        return hdr_text, author_items

    def append_settings(self, original_items=None) -> list:
        from ui.settings import Header, Divider

        if original_items and any(getattr(x, "text", "") == "MaxExteraPlugins" for x in original_items if type(x).__name__ == "Header"):
            return original_items

        hdr_text, author_items = self._build_author_items()
        res = list(original_items) if original_items else []
        if author_items:
            if res and type(res[-1]).__name__ != "Divider":
                res.append(Divider())
            res.append(Header(text=hdr_text))
            res.extend(author_items)
        return res

    def prepend_settings(self, original_items=None) -> list:
        return self.append_settings(original_items)

    def _is_main_dialogs_screen(self, fragment) -> bool:
        try:
            if fragment is None:
                return False
            if str(fragment.getClass().getName()) != "org.telegram.ui.DialogsActivity":
                return False
            from hook_utils import get_private_field
            try:
                fid = get_private_field(fragment, "folderId")
                if fid is not None and int(fid) != 0:
                    return False
            except Exception:
                pass
            try:
                only_sel = get_private_field(fragment, "onlySelect")
                if bool(only_sel):
                    return False
            except Exception:
                pass
            return True
        except Exception:
            return False

    def _get_current_dialogs_fragment(self):
        try:
            from java import jclass
            LaunchActivity = jclass("org.telegram.ui.LaunchActivity")
            if hasattr(LaunchActivity, "getLastFragmentIncludeMainTabs"):
                f = LaunchActivity.getLastFragmentIncludeMainTabs()
                if f is not None and self._is_main_dialogs_screen(f):
                    return f
        except Exception:
            pass
        try:
            from client_utils import get_last_fragment
            f = get_last_fragment()
            if f is not None and self._is_main_dialogs_screen(f):
                return f
        except Exception:
            pass
        return None

    def _install_dialogs_hooks(self):
        if self._dialogs_hooks:
            return
        try:
            from hook_utils import find_class
            from base_plugin import MethodHook
            hook_all = getattr(self.plugin, "hook_all_methods", None)
            if hook_all is None:
                return
            dialogs_clazz = find_class("org.telegram.ui.DialogsActivity")
            if dialogs_clazz is None:
                return
            helper_ref = self

            class _MepDialogsHook(MethodHook):
                def after_hooked_method(self, param):
                    try:
                        if helper_ref._stopped or not helper_ref._not_sub_verified:
                            return
                        if helper_ref._is_globally_dismissed() or helper_ref._is_globally_subscribed():
                            helper_ref._hide_hint_on_fragment(param.thisObject)
                            return
                        helper_ref._show_hint_on_fragment(param.thisObject)
                    except Exception:
                        pass

            h_cls = _MepDialogsHook()
            for mname in ("onResume", "onBecomeFullyVisible"):
                try:
                    uh = hook_all(dialogs_clazz, mname, h_cls)
                    if uh is not None:
                        if isinstance(uh, (list, tuple, set)):
                            self._dialogs_hooks.extend([h for h in uh if h is not None])
                        else:
                            self._dialogs_hooks.append(uh)
                except Exception:
                    pass
        except Exception:
            pass

    def _unhook_dialogs(self):
        unhook = getattr(self.plugin, "unhook_method", None)
        if unhook is not None:
            for h in self._dialogs_hooks:
                try:
                    unhook(h)
                except Exception:
                    pass
        self._dialogs_hooks = []

    def _dismiss_hint_forever(self, top_panel, cell):
        self._set_g_bool("sub_card_dismissed", True)
        self._not_sub_verified = False
        self._recheck_on_resume = False
        self._unhook_dialogs()
        try:
            from android.view import View
            if top_panel is not None and cell is not None:
                if hasattr(top_panel, "setViewVisible"):
                    top_panel.setViewVisible(cell, False)
                else:
                    cell.setVisibility(View.GONE)
        except Exception:
            pass

    def _hide_hint_on_fragment(self, fragment):
        try:
            if fragment is None:
                return
            from hook_utils import get_private_field
            from android.view import View
            top_panel = get_private_field(fragment, "topPanelLayout")
            if top_panel is None:
                return
            cell = top_panel.findViewWithTag(self.HINT_TAG)
            if cell is not None:
                if hasattr(top_panel, "setViewVisible"):
                    top_panel.setViewVisible(cell, False)
                else:
                    cell.setVisibility(View.GONE)
        except Exception:
            pass

    def _hide_hint_now(self):
        def _ui():
            try:
                self._hide_hint_on_fragment(self._get_current_dialogs_fragment())
            except Exception:
                pass
        try:
            from android_utils import run_on_ui_thread
            run_on_ui_thread(_ui)
        except Exception:
            pass

    def _show_hint_on_fragment(self, fragment):
        try:
            if self._stopped or not self._is_main_dialogs_screen(fragment):
                return
            if self._is_globally_dismissed() or self._is_globally_subscribed():
                self._hide_hint_on_fragment(fragment)
                return
            from hook_utils import get_private_field
            from android.view import View
            top_panel = get_private_field(fragment, "topPanelLayout")
            if top_panel is None:
                return

            cell = None
            try:
                cell = top_panel.findViewWithTag(self.HINT_TAG)
            except Exception:
                cell = None

            if cell is not None:
                try:
                    if cell.getVisibility() == View.VISIBLE:
                        return
                except Exception:
                    pass

            if cell is None:
                from hook_utils import find_class
                from android_utils import OnClickListener
                hint_cls = find_class("org.telegram.ui.Cells.DialogsHintCell")
                if hint_cls is None:
                    return
                ctx = top_panel.getContext()
                if ctx is None:
                    return
                cell = hint_cls(ctx)
                try:
                    cell.setTag(self.HINT_TAG)
                except Exception:
                    pass
                try:
                    from org.telegram.ui.ActionBar import Theme
                    cell.setBackground(Theme.getSelectorDrawable(False))
                except Exception:
                    pass
                top_panel.addView(cell)

            title = self.tr("hint_title")
            sub = self.tr("hint_subtitle")
            try:
                cell.setText(title, sub, False, False)
            except Exception:
                try:
                    cell.setText(title, sub)
                except Exception:
                    pass

            from android_utils import OnClickListener
            links = self._get_links()
            url = str(links.get("channel_url") or "https://t.me/MaxExteraPlugins")

            def _on_click(v):
                self._recheck_on_resume = True
                self._open_url(url, v)

            def _on_close(v):
                self._dismiss_hint_forever(top_panel, cell)

            cell.setOnClickListener(OnClickListener(_on_click))
            try:
                cell.setOnCloseListener(OnClickListener(_on_close))
            except Exception:
                pass
            try:
                cell.updateColors()
            except Exception:
                pass
            try:
                if hasattr(top_panel, "setViewVisible"):
                    top_panel.setViewVisible(cell, True)
                else:
                    cell.setVisibility(View.VISIBLE)
            except Exception:
                pass
        except Exception:
            pass

    def _check_initial_subscription_flow(self):
        def flow():
            try:
                if self._stopped or self._is_globally_dismissed() or self._is_globally_subscribed():
                    return
                if self.is_subscribed():
                    self._set_g_bool("sub_was_subscribed", True)
                    try:
                        self.plugin.set_setting("was_subscribed", True)
                    except Exception:
                        pass
                    self._unhook_dialogs()
                    return
                if self._stopped or self._is_globally_dismissed():
                    return
                self._not_sub_verified = True
                def _ui():
                    try:
                        if self._stopped or self._is_globally_dismissed() or self._is_globally_subscribed():
                            return
                        frag = self._get_current_dialogs_fragment()
                        if frag is not None:
                            self._show_hint_on_fragment(frag)
                    except Exception:
                        pass
                from android_utils import run_on_ui_thread
                run_on_ui_thread(_ui)
            except Exception:
                pass
        from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
        run_on_queue(flow, EXTERNAL_NETWORK_QUEUE, 1500)



class FolderControlPlugin(BasePlugin):
    def on_app_event(self, event_type):
        if hasattr(self, "_author_helper"):
            self._author_helper.on_event(event_type)

    def on_plugin_unload(self):
        self._unloaded = True
        if hasattr(self, "_hidden_cache"):
            self._hidden_cache.clear()
        if hasattr(self, "_author_helper"):
            self._author_helper.on_unload()
        self._notify_all_accounts_filters_changed()

    def on_plugin_load(self):
        self._unloaded = False
        self._hidden_cache = {}
        self._author_helper = AuthorChannelHelper(self, icon_sticker="MaxExteraPluginsStickers/14")
        self._author_helper.on_load()
        try:
            mc_class = find_class("org.telegram.messenger.MessagesController")
            if mc_class:
                method = mc_class.getClass().getDeclaredMethod("getDialogFilters")
                method.setAccessible(True)
                self.hook_method(method, GetDialogFiltersHook(self))
        except Exception:
            pass

        try:
            ftv_class = find_class("org.telegram.ui.Components.FilterTabsView")
            if ftv_class:
                finish_method = ftv_class.getClass().getDeclaredMethod("finishAddingTabs", Boolean.TYPE)
                finish_method.setAccessible(True)
                self.hook_method(finish_method, FinishAddingTabsHook(self))
        except Exception:
            pass

        self._notify_filters_changed(delay=500)

    def _get_all_filters(self):
        try:
            mc = get_messages_controller()
            if mc is None:
                return []
            filters = get_private_field(mc, "dialogFilters")
            if filters is None:
                return []
            result = []
            for i in range(filters.size()):
                result.append(filters.get(i))
            return result
        except Exception:
            return []

    def _get_filter_name(self, f):
        try:
            if f.isDefault():
                try:
                    from org.telegram.messenger import LocaleController, R
                    return LocaleController.getString(R.string.FilterAllChats)
                except Exception:
                    return "Все чаты"
            return f.name if f.name else f"Папка {f.id}"
        except Exception:
            return f.name if f.name else f"Папка {f.id}"

    def _open_folder_settings(self, view):
        try:
            fragment = get_last_fragment()
            if fragment is None:
                return
            cls = find_class("org.telegram.ui.FiltersSetupActivity")
            if cls is None:
                return
            activity = cls.getClass().getDeclaredConstructor().newInstance()
            fragment.presentFragment(activity)
        except Exception:
            pass

    def _get_current_account(self, mc=None):
        if mc is not None:
            try:
                return int(mc.getCurrentAccount())
            except Exception:
                pass
        try:
            from org.telegram.messenger import UserConfig
            return int(UserConfig.selectedAccount)
        except Exception:
            return 0

    def _get_hidden_ids(self, account=None):
        acc = self._get_current_account() if account is None else int(account)
        cache = getattr(self, "_hidden_cache", None)
        if cache is None:
            self._hidden_cache = {}
            cache = self._hidden_cache
        if acc not in cache:
            key = f"hidden_folder_ids_{acc}"
            stored = self.get_setting(key, None)
            if stored is None:
                legacy = self.get_setting("hidden_folder_ids", None)
                if isinstance(legacy, list) and legacy:
                    stored = list(legacy)
                    self.set_setting(key, stored)
                else:
                    stored = []
            try:
                cache[acc] = set(int(x) for x in stored)
            except Exception:
                cache[acc] = set()
        return cache[acc]

    def _set_hidden_ids(self, ids_set, account=None):
        acc = self._get_current_account() if account is None else int(account)
        if not hasattr(self, "_hidden_cache"):
            self._hidden_cache = {}
        cleaned = set(int(x) for x in ids_set)
        self._hidden_cache[acc] = cleaned
        self.set_setting(f"hidden_folder_ids_{acc}", sorted(cleaned))

    def _notify_filters_changed(self, delay=0, account=None):
        def do_notify():
            try:
                from org.telegram.messenger import NotificationCenter, UserConfig
                acc = int(UserConfig.selectedAccount) if account is None else int(account)
                nc = NotificationCenter.getInstance(acc)
                nc.postNotificationName(NotificationCenter.dialogFiltersUpdated)
            except Exception:
                pass
        run_on_ui_thread(do_notify, delay=delay)

    def _notify_all_accounts_filters_changed(self):
        def do_notify():
            try:
                from org.telegram.messenger import NotificationCenter, UserConfig
                for acc in range(UserConfig.MAX_ACCOUNT_COUNT):
                    try:
                        if UserConfig.getInstance(acc).isClientActivated():
                            NotificationCenter.getInstance(acc).postNotificationName(
                                NotificationCenter.dialogFiltersUpdated
                            )
                    except Exception:
                        pass
            except Exception:
                pass
        run_on_ui_thread(do_notify)

    def _on_folder_toggle(self, folder_id, account=None):
        def handler(new_value):
            acc = self._get_current_account() if account is None else int(account)
            hidden_ids = set(self._get_hidden_ids(acc))
            if new_value:
                hidden_ids.discard(int(folder_id))
            else:
                hidden_ids.add(int(folder_id))
            self._set_hidden_ids(hidden_ids, acc)
            self._notify_filters_changed(account=acc)
        return handler

    def _on_customization_change(self, _):
        self._notify_filters_changed()

    def create_settings(self):
        try:
            items = self._inner_create_settings()
        except Exception:
            items = []
        if hasattr(self, '_author_helper'):
            return self._author_helper.append_settings(items)
        return items

    def _open_m3_manager_sheet(self, view=None):
        def _show():
            try:
                from android.widget import (
                    FrameLayout,
                    HorizontalScrollView,
                    LinearLayout,
                    ScrollView,
                    TextView,
                )
                from android.view import View, Gravity
                from org.telegram.messenger import AndroidUtilities
                from org.telegram.ui.ActionBar import BottomSheet, Theme
                from ui.bulletin import BulletinHelper

                frag = get_last_fragment()
                act = view.getContext() if view is not None else None
                if frag is not None and frag.getParentActivity() is not None:
                    act = frag.getParentActivity()
                if act is None:
                    return

                dp = AndroidUtilities.dp
                pal = _M3Palette.resolve(act)
                nav_bottom = _m3_nav_bottom()
                acc = self._get_current_account()
                filters = self._get_all_filters()
                hidden_ids = set(self._get_hidden_ids(acc))

                sheet = BottomSheet(act, False)
                sheet.setApplyBottomPadding(False)
                try:
                    sheet.setBackgroundColor(pal.surface_container_low)
                except Exception:
                    pass
                try:
                    sheet.fixNavigationBar(pal.surface_container_low)
                except Exception:
                    pass

                scroll = ScrollView(act)
                scroll.setFillViewport(True)
                scroll.setBackground(_m3_shape(pal.surface_container_low, 28, 0, 0))
                scroll.setElevation(0.0)

                lay = LinearLayout(act)
                lay.setOrientation(LinearLayout.VERTICAL)
                lay.setPadding(dp(20), dp(10), dp(20), dp(20) + nav_bottom)
                scroll.addView(lay, FrameLayout.LayoutParams(-1, -2))

                handle = View(act)
                handle.setBackground(_m3_shape(_m3_with_alpha(pal.outline, 0x66), 999, 999, 0))
                h_lp = LinearLayout.LayoutParams(dp(36), dp(4))
                h_lp.gravity = Gravity.CENTER_HORIZONTAL
                h_lp.bottomMargin = dp(12)
                lay.addView(handle, h_lp)

                title_tv = TextView(act)
                title_tv.setText("Folder Control")
                title_tv.setTextColor(pal.on_surface)
                title_tv.setTextSize(22.0)
                title_tv.setTypeface(AndroidUtilities.bold())
                lay.addView(title_tv)

                subtitle_tv = TextView(act)
                subtitle_tv.setTextColor(pal.on_surface_variant)
                subtitle_tv.setTextSize(13.5)
                subtitle_tv.setPadding(0, dp(3), 0, dp(14))
                lay.addView(subtitle_tv)

                def _update_counter():
                    total = len(filters)
                    visible_cnt = sum(1 for f in filters if int(f.id) not in hidden_ids)
                    subtitle_tv.setText(f"Показано {visible_cnt} из {total} папок")

                _update_counter()

                # ---- Card 1: Folders visibility ----
                folders_card = LinearLayout(act)
                folders_card.setOrientation(LinearLayout.VERTICAL)
                folders_card.setBackground(_m3_shape(pal.surface_container_high, 20, 20, 0))
                folders_card.setElevation(0.0)
                folders_card.setPadding(dp(16), dp(14), dp(16), dp(14))

                fc_hdr = TextView(act)
                fc_hdr.setText("Видимость папок")
                fc_hdr.setTextColor(pal.on_surface)
                fc_hdr.setTextSize(16.0)
                fc_hdr.setTypeface(AndroidUtilities.bold())
                fc_hdr.setPadding(0, 0, 0, dp(10))
                folders_card.addView(fc_hdr)

                quick_row = LinearLayout(act)
                quick_row.setOrientation(LinearLayout.HORIZONTAL)
                qr_lp = LinearLayout.LayoutParams(-1, -2)
                qr_lp.bottomMargin = dp(10)
                folders_card.addView(quick_row, qr_lp)

                switch_holders = {}

                def _refresh_switches():
                    for fid_k, holder in switch_holders.items():
                        holder.removeAllViews()
                        holder.addView(_m3_switch_view(act, pal, fid_k not in hidden_ids))
                    _update_counter()

                btn_show_all = _m3_make_pill_button(
                    act,
                    "Показать все",
                    pal.primary_container,
                    pal.on_primary_container,
                    _m3_with_alpha(pal.on_primary_container, 0x22),
                    0,
                    13.0,
                )
                btn_show_all.setPadding(dp(14), 0, dp(14), 0)

                def _on_show_all(v):
                    _m3_haptic(v)
                    hidden_ids.clear()
                    for f in filters:
                        self.set_setting(f"folder_visible_{acc}_{int(f.id)}", True)
                    self._set_hidden_ids(hidden_ids, acc)
                    self._notify_filters_changed(account=acc)
                    _refresh_switches()

                btn_show_all.setOnClickListener(OnClickListener(_on_show_all))
                lp_sa = LinearLayout.LayoutParams(0, dp(36), 1.0)
                lp_sa.rightMargin = dp(8)
                quick_row.addView(btn_show_all, lp_sa)

                btn_only_default = _m3_make_pill_button(
                    act,
                    "Только основная",
                    pal.secondary_container,
                    pal.on_secondary_container,
                    _m3_with_alpha(pal.on_secondary_container, 0x22),
                    0,
                    13.0,
                )
                btn_only_default.setPadding(dp(14), 0, dp(14), 0)

                def _on_only_default(v):
                    _m3_haptic(v)
                    hidden_ids.clear()
                    for f in filters:
                        is_def = False
                        try:
                            is_def = bool(f.isDefault())
                        except Exception:
                            pass
                        fid = int(f.id)
                        if not is_def:
                            hidden_ids.add(fid)
                        self.set_setting(f"folder_visible_{acc}_{fid}", is_def)
                    self._set_hidden_ids(hidden_ids, acc)
                    self._notify_filters_changed(account=acc)
                    _refresh_switches()

                btn_only_default.setOnClickListener(OnClickListener(_on_only_default))
                quick_row.addView(btn_only_default, LinearLayout.LayoutParams(0, dp(36), 1.0))

                if not filters:
                    empty_tv = TextView(act)
                    empty_tv.setText("Папки не найдены")
                    empty_tv.setTextColor(pal.on_surface_variant)
                    empty_tv.setTextSize(14.0)
                    empty_tv.setPadding(0, dp(4), 0, dp(4))
                    folders_card.addView(empty_tv)
                else:
                    for idx, f in enumerate(filters):
                        fid = int(f.id)
                        fname = str(self._get_filter_name(f))
                        is_vis = fid not in hidden_ids

                        row = LinearLayout(act)
                        row.setOrientation(LinearLayout.HORIZONTAL)
                        row.setGravity(Gravity.CENTER_VERTICAL)
                        row.setBackground(
                            _m3_ripple(
                                pal.surface_container,
                                _m3_with_alpha(pal.on_surface, 0x1A),
                                16,
                                16,
                                0,
                            )
                        )
                        row.setPadding(dp(14), dp(10), dp(12), dp(10))
                        row.setClickable(True)
                        row.setFocusable(True)

                        name_tv = TextView(act)
                        name_tv.setText(fname)
                        name_tv.setTextColor(pal.on_surface)
                        name_tv.setTextSize(15.0)
                        row.addView(name_tv, LinearLayout.LayoutParams(0, -2, 1.0))

                        sw_holder = FrameLayout(act)
                        sw_holder.addView(_m3_switch_view(act, pal, is_vis))
                        switch_holders[fid] = sw_holder
                        row.addView(sw_holder, LinearLayout.LayoutParams(-2, -2))

                        def _make_toggle(target_fid, target_holder):
                            def _on_row_click(v):
                                _m3_haptic(v)
                                if target_fid in hidden_ids:
                                    hidden_ids.discard(target_fid)
                                    now_vis = True
                                else:
                                    hidden_ids.add(target_fid)
                                    now_vis = False
                                self.set_setting(f"folder_visible_{acc}_{target_fid}", now_vis)
                                self._set_hidden_ids(hidden_ids, acc)
                                self._notify_filters_changed(account=acc)
                                target_holder.removeAllViews()
                                target_holder.addView(_m3_switch_view(act, pal, now_vis))
                                _update_counter()
                            return _on_row_click

                        row.setOnClickListener(OnClickListener(_make_toggle(fid, sw_holder)))
                        r_lp = LinearLayout.LayoutParams(-1, -2)
                        if idx < len(filters) - 1:
                            r_lp.bottomMargin = dp(6)
                        folders_card.addView(row, r_lp)

                fc_lp = LinearLayout.LayoutParams(-1, -2)
                fc_lp.bottomMargin = dp(12)
                lay.addView(folders_card, fc_lp)

                # ---- Card 2: Panel customization ----
                style_card = LinearLayout(act)
                style_card.setOrientation(LinearLayout.VERTICAL)
                style_card.setBackground(_m3_shape(pal.surface_container_high, 20, 20, 0))
                style_card.setElevation(0.0)
                style_card.setPadding(dp(16), dp(14), dp(16), dp(14))

                sc_hdr = TextView(act)
                sc_hdr.setText("Кастомизация панели")
                sc_hdr.setTextColor(pal.on_surface)
                sc_hdr.setTextSize(16.0)
                sc_hdr.setTypeface(AndroidUtilities.bold())
                sc_hdr.setPadding(0, 0, 0, dp(10))
                style_card.addView(sc_hdr)

                preview_bar = LinearLayout(act)
                preview_bar.setOrientation(LinearLayout.HORIZONTAL)
                preview_bar.setGravity(Gravity.CENTER_VERTICAL)
                preview_bar.setPadding(dp(14), dp(10), dp(14), dp(10))
                for p_idx, p_label in enumerate(["Все чаты", "Личные", "Каналы"]):
                    ptv = TextView(act)
                    ptv.setText(p_label)
                    ptv.setTextSize(13.0)
                    ptv.setTypeface(AndroidUtilities.bold() if p_idx == 0 else None)
                    ptv.setTextColor(pal.primary if p_idx == 0 else pal.on_surface_variant)
                    p_lp = LinearLayout.LayoutParams(-2, -2)
                    p_lp.rightMargin = dp(14)
                    preview_bar.addView(ptv, p_lp)
                pv_lp = LinearLayout.LayoutParams(-1, -2)
                pv_lp.bottomMargin = dp(12)
                style_card.addView(preview_bar, pv_lp)

                rad_lbl = TextView(act)
                rad_lbl.setText("Закругление углов (dp)")
                rad_lbl.setTextColor(pal.on_surface_variant)
                rad_lbl.setTextSize(13.0)
                rad_lbl.setTypeface(AndroidUtilities.bold())
                rad_lbl.setPadding(0, 0, 0, dp(6))
                style_card.addView(rad_lbl)

                cur_rad = str(self.get_setting("panel_corner_radius", "0") or "0")
                input_radius = _m3_make_input(act, pal, "0 (например: 24)")
                input_radius.setText(cur_rad)
                ir_lp = LinearLayout.LayoutParams(-1, -2)
                ir_lp.bottomMargin = dp(8)
                style_card.addView(input_radius, ir_lp)

                rad_chips_scroll = HorizontalScrollView(act)
                rad_chips_scroll.setHorizontalScrollBarEnabled(False)
                rad_chips_row = LinearLayout(act)
                rad_chips_row.setOrientation(LinearLayout.HORIZONTAL)
                rad_chips_scroll.addView(rad_chips_row)

                col_lbl = TextView(act)
                col_lbl.setText("Цвет панели (#RRGGBB или #RRGGBBAA)")
                col_lbl.setTextColor(pal.on_surface_variant)
                col_lbl.setTextSize(13.0)
                col_lbl.setTypeface(AndroidUtilities.bold())
                col_lbl.setPadding(0, dp(10), 0, dp(6))

                cur_col = str(self.get_setting("panel_color", "") or "")
                input_color = _m3_make_input(act, pal, "Пусто = стандартный")
                input_color.setText(cur_col)

                def _refresh_preview():
                    try:
                        r_val = max(0, min(48, int(str(input_radius.getText() or "0").strip() or "0")))
                    except Exception:
                        r_val = 0
                    c_str = str(input_color.getText() or "").strip()
                    c_val = _m3_parse_hex(c_str)
                    if c_val is None:
                        try:
                            c_val = Theme.getColor(Theme.key_actionBarDefault)
                        except Exception:
                            c_val = pal.surface_container
                    preview_bar.setBackground(_m3_shape(c_val, r_val, r_val, pal.outline_variant))

                for r_preset in ("0", "12", "18", "24", "32"):
                    chip = _m3_make_pill_button(
                        act,
                        f"{r_preset} dp",
                        pal.surface_container,
                        pal.on_surface,
                        _m3_with_alpha(pal.on_surface, 0x1A),
                        pal.outline_variant,
                        12.5,
                    )
                    chip.setPadding(dp(12), 0, dp(12), 0)

                    def _make_rad_click(val):
                        def _on_c(v):
                            _m3_haptic(v)
                            input_radius.setText(val)
                            _refresh_preview()
                        return _on_c

                    chip.setOnClickListener(OnClickListener(_make_rad_click(r_preset)))
                    c_lp = LinearLayout.LayoutParams(-2, dp(32))
                    c_lp.rightMargin = dp(6)
                    rad_chips_row.addView(chip, c_lp)

                style_card.addView(rad_chips_scroll, LinearLayout.LayoutParams(-1, -2))
                style_card.addView(col_lbl)
                ic_lp = LinearLayout.LayoutParams(-1, -2)
                ic_lp.bottomMargin = dp(8)
                style_card.addView(input_color, ic_lp)

                col_chips_scroll = HorizontalScrollView(act)
                col_chips_scroll.setHorizontalScrollBarEnabled(False)
                col_chips_row = LinearLayout(act)
                col_chips_row.setOrientation(LinearLayout.HORIZONTAL)
                col_chips_scroll.addView(col_chips_row)

                color_presets = [
                    ("Стандарт", ""),
                    ("Surface", _m3_color_to_hex(pal.surface_container)),
                    ("Primary", _m3_color_to_hex(pal.primary_container)),
                    ("Secondary", _m3_color_to_hex(pal.secondary_container)),
                    ("Glass", _m3_color_to_hex(_m3_with_alpha(pal.surface_container_high, 0xCC), True)),
                ]
                for c_title, c_hex in color_presets:
                    chip = _m3_make_pill_button(
                        act,
                        c_title,
                        pal.surface_container,
                        pal.on_surface,
                        _m3_with_alpha(pal.on_surface, 0x1A),
                        pal.outline_variant,
                        12.5,
                    )
                    chip.setPadding(dp(12), 0, dp(12), 0)

                    def _make_col_click(val):
                        def _on_c(v):
                            _m3_haptic(v)
                            input_color.setText(val)
                            _refresh_preview()
                        return _on_c

                    chip.setOnClickListener(OnClickListener(_make_col_click(c_hex)))
                    c_lp = LinearLayout.LayoutParams(-2, dp(32))
                    c_lp.rightMargin = dp(6)
                    col_chips_row.addView(chip, c_lp)

                style_card.addView(col_chips_scroll, LinearLayout.LayoutParams(-1, -2))
                _refresh_preview()

                sc_lp = LinearLayout.LayoutParams(-1, -2)
                sc_lp.bottomMargin = dp(14)
                lay.addView(style_card, sc_lp)

                # ---- Footer Capsule Actions ----
                btn_apply = _m3_make_pill_button(
                    act,
                    "Сохранить и применить",
                    pal.primary,
                    pal.on_primary,
                    _m3_with_alpha(pal.on_primary, 0x33),
                    0,
                    15.0,
                )

                def _on_apply(v):
                    _m3_haptic(v)
                    new_rad = str(input_radius.getText() or "0").strip() or "0"
                    new_col = str(input_color.getText() or "").strip()
                    self.set_setting("panel_corner_radius", new_rad)
                    self.set_setting("panel_color", new_col)
                    self._notify_filters_changed()
                    sheet.dismiss()
                    try:
                        BulletinHelper.show_success("Настройки панели применены")
                    except Exception:
                        pass

                btn_apply.setOnClickListener(OnClickListener(_on_apply))
                lp_ap = LinearLayout.LayoutParams(-1, dp(48))
                lp_ap.bottomMargin = dp(8)
                lay.addView(btn_apply, lp_ap)

                bottom_row = LinearLayout(act)
                bottom_row.setOrientation(LinearLayout.HORIZONTAL)

                btn_reset = _m3_make_pill_button(
                    act,
                    "Сбросить стиль",
                    pal.secondary_container,
                    pal.on_secondary_container,
                    _m3_with_alpha(pal.on_secondary_container, 0x22),
                    0,
                    14.0,
                )

                def _on_reset(v):
                    _m3_haptic(v)
                    input_radius.setText("0")
                    input_color.setText("")
                    self.set_setting("panel_corner_radius", "0")
                    self.set_setting("panel_color", "")
                    self._notify_filters_changed()
                    _refresh_preview()

                btn_reset.setOnClickListener(OnClickListener(_on_reset))
                lp_rs = LinearLayout.LayoutParams(0, dp(44), 1.0)
                lp_rs.rightMargin = dp(8)
                bottom_row.addView(btn_reset, lp_rs)

                btn_close = _m3_make_pill_button(
                    act,
                    "Закрыть",
                    pal.surface_container_high,
                    pal.on_surface,
                    _m3_with_alpha(pal.on_surface, 0x1A),
                    pal.outline_variant,
                    14.0,
                )
                btn_close.setOnClickListener(OnClickListener(lambda v: (_m3_haptic(v), sheet.dismiss())))
                bottom_row.addView(btn_close, LinearLayout.LayoutParams(0, dp(44), 1.0))
                lay.addView(bottom_row, LinearLayout.LayoutParams(-1, -2))

                sheet.setCustomView(scroll)
                sheet.show()
            except Exception:
                pass

        run_on_ui_thread(_show)

    def _inner_create_settings(self):
        items = []

        items.append(Header(text="Управление"))
        items.append(Text(
            text="Панель управления (M3)",
            icon="msg_customize",
            on_click=self._open_m3_manager_sheet,
        ))
        items.append(Text(
            text="Настроить папки",
            icon="msg_folders",
            on_click=self._open_folder_settings,
        ))
        items.append(Divider())

        items.append(Header(text="Папки"))

        acc = self._get_current_account()
        filters = self._get_all_filters()
        hidden_ids = self._get_hidden_ids(acc)

        for f in filters:
            folder_id = f.id
            folder_name = self._get_filter_name(f)
            is_visible = folder_id not in hidden_ids
            items.append(Switch(
                key=f"folder_visible_{acc}_{folder_id}",
                text=folder_name,
                default=is_visible,
                on_change=self._on_folder_toggle(folder_id, acc),
            ))

        items.append(Divider())
        items.append(Header(text="Кастомизация панели"))

        items.append(Input(
            key="panel_corner_radius",
            text="Закругление углов (dp)",
            default="0",
            subtext="Стандартное значение: 24. Введите число в dp",
            on_change=self._on_customization_change,
        ))

        items.append(Input(
            key="panel_color",
            text="Цвет панели",
            default="",
            subtext="Укажите HEX в формате #RRGGBB или #RRGGBBAA (например: #FF5733 или #FF573380). \nПусто = стандартный",
            on_change=self._on_customization_change,
        ))

        return items
