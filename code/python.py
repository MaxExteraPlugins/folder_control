from typing import Any, List

from base_plugin import BasePlugin, MethodHook
from hook_utils import find_class, get_private_field
from client_utils import get_messages_controller, get_last_fragment
from android_utils import run_on_ui_thread
from ui.settings import Header, Switch, Text, Divider, Input

from java.util import ArrayList as JavaArrayList
from java.lang import Boolean

__id__ = "folder_control"
__name__ = "Folder Control"
__description__ = "Управление скрытием/отображением папок"
__version__ = "2.8.5"
__author__ = "@itNotMax - @MaxExteraPlugins"
__icon__ = "MaxExteraPluginsStickers/14"
__min_version__ = "12.10.6"
__app_version__ = ">=12.5.1"
__sdk_version__ = ">=1.4.3.3"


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

# ============================================================
# MaxExteraPlugins Shared Author & Channel Subscription Module
# ============================================================

# ============================================================
# MaxExteraPlugins Shared Author & Channel Subscription Module
# ============================================================
class AuthorChannelHelper:
    CONFIG_URL = "https://raw.githubusercontent.com/MaxExteraPlugins/config/main/links.json"

    DEFAULT_LINKS = {
        "channel_username": "MaxExteraPlugins",
        "channel_url": "https://t.me/MaxExteraPlugins",
        "header": {"ru": "MaxExteraPlugins", "en": "MaxExteraPlugins"},
        "buttons": [
            {"title": {"ru": "Канал автора", "en": "Author's Channel"}, "icon": "msg_channel", "url": "https://t.me/MaxExteraPlugins"},
            {"title": {"ru": "Поддержать автора", "en": "Support author"}, "icon": "msg_share", "url": "https://t.me/itNotMax"},
            {"title": {"ru": "Сообщить о баге", "en": "Report a bug"}, "icon": "msg_help", "url": "https://t.me/itNotMax"}
        ]
    }

    _TEXTS = {
        "install_card_title": {"ru": "Подпишитесь на канал", "en": "Subscribe to channel"},
        "install_card_msg": {
            "ru": (
                "Мы делаем плагины бесплатными и доступными для всех: пожалуйста, "
                "поддержите нас подпиской на официальный канал @MaxExteraPlugins.\n\n"
                "Там публикуются обновления, важные новости и анонсы новых плагинов."
            ),
            "en": (
                "We keep our plugins free and accessible for everyone: please "
                "support us by subscribing to our official channel @MaxExteraPlugins.\n\n"
                "Updates, news, and new plugin announcements are published there."
            )
        },
        "open_channel_btn": {"ru": "Перейти на канал", "en": "Open channel"},
        "remind_later_btn": {"ru": "Напомнить позже", "en": "Remind later"},
        "never_show_btn": {"ru": "Больше не показывать", "en": "Don't show again"},
        "sub_thank_you": {"ru": "Спасибо за подписку на наш канал!", "en": "Thank you for subscribing to our channel!"},
        "settings_channel": {"ru": "Канал автора", "en": "Author's Channel"},
        "settings_donate": {"ru": "Поддержать автора", "en": "Support author"},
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
        self._active_dialog = None

    def on_load(self):
        self._stopped = False
        self._active_dialog = None
        self._load_remote_links_async()
        self._check_initial_subscription_flow()

    def on_event(self, event_type):
        try:
            if self._stopped or self.plugin.get_setting("was_subscribed", False):
                return
            name = str(event_type).upper()
            if name.endswith("START") or name.endswith("RESUME"):
                def _bg_check():
                    try:
                        if self._stopped or self.plugin.get_setting("was_subscribed", False):
                            return
                        if self.is_subscribed():
                            def _ui_done():
                                if self._stopped:
                                    return
                                self.plugin.set_setting("was_subscribed", True)
                                self._dismiss_active_dialog()
                                self._notify_subscribed()
                            from android_utils import run_on_ui_thread
                            run_on_ui_thread(_ui_done)
                    except Exception:
                        pass
                from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
                run_on_queue(_bg_check, EXTERNAL_NETWORK_QUEUE)
        except Exception:
            pass

    def on_unload(self):
        self._stopped = True
        self._dismiss_active_dialog()

    def is_allowed(self) -> bool:
        return True

    def _get_links(self) -> dict:
        raw = self.plugin.get_setting("remote_links_cache", None)
        if raw:
            try:
                import json
                data = json.loads(raw)
                if isinstance(data, dict): return data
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
                last_ts = int(self.plugin.get_setting("remote_links_cache_ts", 0) or 0)
                if now - last_ts < 21600 and self.plugin.get_setting("remote_links_cache", None):
                    if not int(self.plugin.get_setting("resolved_channel_id", 0) or 0):
                        links = self._get_links()
                        self._resolve_channel_in_telegram(links.get("channel_username", "MaxExteraPlugins"))
                    return
                req = urllib.request.Request(self.CONFIG_URL, headers={"User-Agent": "MaxExteraPlugins"})
                with urllib.request.urlopen(req, timeout=4) as resp:
                    if resp.status == 200 and not self._stopped:
                        data = json.loads(resp.read().decode("utf-8"))
                        if isinstance(data, dict):
                            self.plugin.set_setting("remote_links_cache", json.dumps(data))
                            self.plugin.set_setting("remote_links_cache_ts", now)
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
            if not mc: return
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
                        cid = getattr(c, "id", 0)
                        if cid > 0:
                            helper_ref.plugin.set_setting("resolved_channel_id", int(cid))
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
            saved_cid = int(self.plugin.get_setting("resolved_channel_id", 0) or 0)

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
                                    self.plugin.set_setting("resolved_channel_id", cid)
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
                                                        self.plugin.set_setting("resolved_channel_id", cid)
                                                    left = bool(getattr(c, "left", True))
                                                    kicked = bool(getattr(c, "kicked", False))
                                                    if not left and not kicked:
                                                        return True
                        except Exception:
                            pass

                    # 4. Storage check (SQLite on disk)
                    if storage is not None:
                        if saved_cid:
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
                                if saved_cid:
                                    try:
                                        cur = db.queryFinalized("SELECT did FROM dialogs WHERE did = ?", [JLong(-saved_cid)])
                                        if cur is not None:
                                            has_row = bool(cur.next())
                                            cur.dispose()
                                            if has_row:
                                                return True
                                    except Exception:
                                        pass

                                pass
                        except Exception:
                            pass
                except Exception:
                    pass
        except Exception:
            pass
        return False

    def prepend_settings(self, original_items=None) -> list:
        from ui.settings import Header, Text, Divider

        if original_items and any(getattr(x, "text", "") == "MaxExteraPlugins" for x in original_items if type(x).__name__ == "Header"):
            return original_items

        links = self._get_links()
        buttons_config = links.get("buttons")

        author_items = []
        if isinstance(buttons_config, list):
            for btn in buttons_config:
                if not isinstance(btn, dict): continue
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

                if not url: continue

                title_data = btn.get("title")
                if isinstance(title_data, dict):
                    title = title_data.get("ru" if self.is_ru() else "en") or title_data.get("en") or title_data.get("ru") or ""
                elif isinstance(title_data, str) and title_data:
                    title = title_data
                else:
                    title = btn.get("title_ru" if self.is_ru() else "title_en") or btn.get("title_ru") or btn.get("title_en") or ""

                if not title: continue
                icon = str(btn.get("icon") or "msg_channel").strip()

                def make_click(u):
                    return lambda v=None: self._open_url(u, v)

                author_items.append(Text(text=title, icon=icon, on_click=make_click(url)))
        else:
            for k, text_key, icon_name in [
                ("channel_url", "settings_channel", "msg_channel"),
                ("donate_url", "settings_donate", "msg_share"),
                ("bug_report_url", "settings_bug_report", "msg_help")
            ]:
                u = str(links.get(k) or "").strip()
                if u:
                    author_items.append(Text(text=self.tr(text_key), icon=icon_name, on_click=lambda v=None, target_u=u: self._open_url(target_u, v)))

        res = []
        if author_items:
            hdr = links.get("header") or "MaxExteraPlugins"
            if isinstance(hdr, dict):
                hdr_text = hdr.get("ru" if self.is_ru() else "en") or hdr.get("ru") or hdr.get("en") or "MaxExteraPlugins"
            else:
                hdr_text = str(hdr)
            res.append(Header(text=hdr_text))
            res.extend(author_items)
            res.append(Divider())

        if original_items:
            res.extend(original_items)
        return res

    def _dismiss_active_dialog(self):
        try:
            if self._active_dialog is not None:
                self._active_dialog.dismiss()
        except Exception:
            pass
        self._active_dialog = None

    def _is_dialog_active(self) -> bool:
        try:
            if self._active_dialog is not None:
                dlg = self._active_dialog.get_dialog() if hasattr(self._active_dialog, "get_dialog") else self._active_dialog
                return bool(dlg is not None and dlg.isShowing())
        except Exception:
            pass
        return False

    def _notify_subscribed(self):
        try:
            from ui.bulletin import BulletinHelper
            BulletinHelper.show_success(self.tr("sub_thank_you"))
        except Exception:
            pass

    def _check_initial_subscription_flow(self):
        def flow():
            try:
                if self._stopped or self.plugin.get_setting("never_show_sub_prompt", False):
                    return

                current_ver = str(getattr(self.plugin, "__version__", globals().get("__version__", "1.0.0")) or "1.0.0")
                last_prompted_ver = self.plugin.get_setting("last_prompted_version", None)

                # Only show on install (last_prompted_ver is None) or update (last_prompted_ver != current_ver)
                if last_prompted_ver is not None and str(last_prompted_ver) == current_ver:
                    return

                if self.is_subscribed():
                    self.plugin.set_setting("last_prompted_version", current_ver)
                    self.plugin.set_setting("was_subscribed", True)
                    return

                if not self._stopped:
                    self._show_subscription_prompt(current_ver)
            except Exception:
                pass
        from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
        run_on_queue(flow, EXTERNAL_NETWORK_QUEUE, 1500)

    def _create_card_content(self, act, title_text, message_text):
        try:
            from android.widget import LinearLayout, TextView, ImageView
            from android.view import Gravity
            from org.telegram.messenger import AndroidUtilities
            from org.telegram.ui.ActionBar import Theme

            dp = AndroidUtilities.dp

            layout = LinearLayout(act)
            layout.setOrientation(LinearLayout.VERTICAL)
            layout.setGravity(Gravity.CENTER_HORIZONTAL)
            layout.setPadding(dp(24), dp(20), dp(24), dp(10))

            sticker_drawable = None
            if self.icon_sticker:
                try:
                    import client_utils as _cu
                    _csd_fn = getattr(_cu, "create_sticker_drawable", None)
                    if callable(_csd_fn):
                        sticker_drawable = _csd_fn(self.icon_sticker, dp(120), dp(120))
                except Exception:
                    pass

            if sticker_drawable is not None:
                iv = ImageView(act)
                iv.setImageDrawable(sticker_drawable)
                lp_iv = LinearLayout.LayoutParams(dp(120), dp(120))
                lp_iv.gravity = Gravity.CENTER_HORIZONTAL
                lp_iv.bottomMargin = dp(14)
                layout.addView(iv, lp_iv)

            if title_text:
                tt = TextView(act)
                tt.setText(title_text)
                tt.setTextSize(19.0)
                tt.setTypeface(AndroidUtilities.bold())
                tt.setTextColor(Theme.getColor(Theme.key_dialogTextBlack))
                tt.setGravity(Gravity.CENTER_HORIZONTAL)
                lp_t = LinearLayout.LayoutParams(-1, -2)
                lp_t.bottomMargin = dp(8)
                layout.addView(tt, lp_t)

            if message_text:
                mt = TextView(act)
                mt.setText(message_text)
                mt.setTextSize(15.0)
                mt.setTextColor(Theme.getColor(Theme.key_dialogTextBlack))
                mt.setLineSpacing(float(dp(3)), 1.0)
                mt.setGravity(Gravity.CENTER_HORIZONTAL)
                lp_m = LinearLayout.LayoutParams(-1, -2)
                mt.setLayoutParams(lp_m)
                layout.addView(mt)

            return layout
        except Exception:
            return None

    def _show_subscription_prompt(self, current_ver: str):
        def show():
            try:
                if self._stopped or self._is_dialog_active(): return
                from client_utils import get_last_fragment
                frag = get_last_fragment()
                if not frag: return
                act = frag.getParentActivity()
                if not act: return

                links = self._get_links()
                url = links.get("channel_url", "https://t.me/MaxExteraPlugins")

                from ui.alert import AlertDialogBuilder
                b = AlertDialogBuilder(act)
                content = self._create_card_content(act, self.tr("install_card_title"), self.tr("install_card_msg"))
                if content is not None:
                    b.set_view(content)
                else:
                    b.set_title(self.tr("install_card_title"))
                    b.set_message(self.tr("install_card_msg"))

                def on_open_channel(dialog, which):
                    self._dismiss_active_dialog()
                    self.plugin.set_setting("last_prompted_version", current_ver)
                    self._open_url(url)

                def on_remind_later(dialog, which):
                    self._dismiss_active_dialog()
                    self.plugin.set_setting("last_prompted_version", current_ver)

                def on_never_show(dialog, which):
                    self._dismiss_active_dialog()
                    self.plugin.set_setting("never_show_sub_prompt", True)
                    self.plugin.set_setting("last_prompted_version", current_ver)

                b.set_positive_button(self.tr("open_channel_btn"), on_open_channel)
                b.set_neutral_button(self.tr("remind_later_btn"), on_remind_later)
                b.set_negative_button(self.tr("never_show_btn"), on_never_show)

                def on_dismiss(builder):
                    self.plugin.set_setting("last_prompted_version", current_ver)
                try:
                    b.set_on_dismiss_listener(on_dismiss)
                except Exception:
                    pass

                self._active_dialog = b.show()
                self.plugin.set_setting("last_prompted_version", current_ver)
            except Exception:
                pass
        from android_utils import run_on_ui_thread
        run_on_ui_thread(show)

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
            return self._author_helper.prepend_settings(items)
        return items

    def _inner_create_settings(self):
        items = []

        items.append(Header(text="Управление"))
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
