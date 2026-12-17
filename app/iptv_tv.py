#!/usr/bin/env python3
"""IPTV Player - simple, remote-controlled TV for everyone.

Screens:
  * PLAYLISTS  - pick a big list (News, Sports, ...)
  * CHANNELS   - pick a channel inside the chosen list
  * PLAYING    - video is on; a small overlay can show now/next

Remote:
  Up/Down  move selection      OK    choose / play
  Left/Right change column      Back  go back one screen
  Home     back to first screen Menu  show channel list while watching
  Vol +/-  volume               Power quit / restart handled by system
"""
import os
import sys
import math
import time
import threading

os.environ.setdefault("SDL_VIDEODRIVER", "kmsdrm")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")  # audio goes through mpv
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from iptv_config import load_config, EPG
from iptv_player import Player
import iptv_input as ir
from iptv_web import ControlServer
from iptv_movies import MovieState
import iptv_thumbs
import iptv_posters
import iptv_livepics
import iptv_profiles
import iptv_config
import iptv_net
import iptv_stream
import iptv_movieinfo
import iptv_movietech

# screens that must never be seen in simple mode: it falls back to the channel
FOLDER_PRECACHE = 150          # posters pre-downloaded per movie folder
SIMPLE_FALLBACK = ("playlists", "channels", "series", "seasons", "episodes",
                   "loading", "resume", "info")
MENU_SCREENS = ("playlists", "channels", "series")   # screens with the left menu
# screens where the screensaver may start (never while playing / in setup)
SAVER_STATES = ("playlists", "channels", "series", "seasons", "episodes",
                "info", "resume")
SECTIONS = ("movies", "live", "series")
SECTION_LABELS = {"live": "Live", "movies": "Movies", "series": "Series"}
def _ui_state_path():
    return os.path.join(iptv_profiles.state_dir(), "ui_state.json")


WEB_PORT = int(os.environ.get("IPTV_WEB_PORT", "8080"))


def _local_ip():
    """Best-effort primary LAN IPv4 address of this machine."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def web_app_url():
    return "http://%s:%d" % (_local_ip(), WEB_PORT)


def _fmt_time(seconds):
    seconds = int(max(0, seconds))
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h:
        return "%d:%02d:%02d" % (h, m, s)
    return "%d:%02d" % (m, s)

# ---- colours (dark, high contrast, easy on the eyes) --------------------
BG = (18, 20, 28)
PANEL = (30, 33, 45)
SELECT = (0, 122, 204)
SELECT_TEXT = (255, 255, 255)
TEXT = (225, 228, 235)
DIM = (140, 145, 160)
ACCENT = (90, 200, 120)
MENU_BG = (20, 22, 31)
TILE_BG = (10, 12, 18)
POPUP_BG = (28, 31, 43, 250)

THEMES = {
    "dark": dict(BG=(18, 20, 28), PANEL=(30, 33, 45), SELECT=(0, 122, 204),
                 SELECT_TEXT=(255, 255, 255), TEXT=(225, 228, 235),
                 DIM=(140, 145, 160), ACCENT=(90, 200, 120),
                 MENU_BG=(20, 22, 31), TILE_BG=(10, 12, 18),
                 POPUP_BG=(28, 31, 43, 250)),
    "fireplace": dict(BG=(22, 15, 12), PANEL=(44, 30, 24), SELECT=(200, 92, 26),
                      SELECT_TEXT=(255, 244, 230), TEXT=(240, 226, 208),
                      DIM=(160, 140, 120), ACCENT=(240, 170, 60),
                      MENU_BG=(28, 19, 15), TILE_BG=(14, 9, 7),
                      POPUP_BG=(40, 27, 21, 250)),
    "christmas": dict(BG=(13, 27, 20), PANEL=(26, 52, 38), SELECT=(184, 32, 47),
                      SELECT_TEXT=(255, 255, 255), TEXT=(242, 240, 230),
                      DIM=(148, 168, 154), ACCENT=(232, 194, 90),
                      MENU_BG=(15, 32, 23), TILE_BG=(8, 18, 13),
                      POPUP_BG=(20, 40, 31, 250)),
    "pink": dict(BG=(255, 214, 232), PANEL=(255, 238, 246), SELECT=(232, 38, 128),
                 SELECT_TEXT=(255, 255, 255), TEXT=(86, 16, 56),
                 DIM=(158, 82, 122), ACCENT=(18, 146, 94),
                 MENU_BG=(255, 194, 222), TILE_BG=(255, 226, 240),
                 POPUP_BG=(255, 244, 250, 250)),
    "light": dict(BG=(243, 245, 249), PANEL=(224, 229, 238), SELECT=(0, 105, 180),
                  SELECT_TEXT=(255, 255, 255), TEXT=(28, 34, 48),
                  DIM=(95, 104, 120), ACCENT=(30, 140, 75),
                  MENU_BG=(230, 234, 242), TILE_BG=(205, 211, 224),
                  POPUP_BG=(255, 255, 255, 250)),
}


def set_theme(name):
    """Switch the TV colours (same setting as the web app's theme)."""
    globals().update(THEMES.get(name, THEMES["dark"]))

SPLASH_DIR = "/usr/share/plymouth/themes/easyiptvbox"
SPLASH_BOOT = os.path.join(SPLASH_DIR, "splash.png")
SPLASH_SHUTDOWN = os.path.join(SPLASH_DIR, "shutdown.png")
FONT_NAME = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

SCREEN_PLAYLISTS = "playlists"
SCREEN_CHANNELS = "channels"
SCREEN_PLAYING = "playing"
SCREEN_POWER = "power"       # power prompt (Shutdown / Standby)
SCREEN_STANDBY = "standby"   # black screen; any key wakes
SCREEN_INFO = "info"         # movie fact sheet (plot, cast, rating) before playing
SCREEN_RESUME = "resume"     # "Continue / Start over" prompt for a movie
SCREEN_SERIES = "series"     # list of series in the Series category
SCREEN_SEASONS = "seasons"   # seasons of a chosen series
SCREEN_EPISODES = "episodes" # episodes of a chosen season
SCREEN_LOADING = "loading"   # "Loading..." while fetching episodes
SCREEN_HELP = "help"         # instructions page
SCREEN_REMOTE = "remote_access"  # VPN QR + instructions
SCREEN_LEARN = "learn"       # IR remote learning wizard
SCREEN_WIFI_LIST = "wifi_list"      # pick a Wi-Fi network
SCREEN_WIFI_KEYBOARD = "wifi_kbd"   # on-screen keyboard for the password
SCREEN_WIFI_CONNECT = "wifi_connect"  # connecting / result
SCREEN_SIMPLE_MSG = "simple_msg"    # simple mode: status text (waiting / no channel works)
SCREEN_PROFILES = "profiles"  # list of profiles to switch between
SCREEN_PIN = "pin"           # numeric PIN pad to open a protected profile
SCREEN_SEARCH = "search"     # search everything on the TV (keyboard + results)
SCREEN_TEXT = "text"         # on-screen keyboard for a filter / a category name
SCREEN_ADDCAT = "addcat"     # pick the live category a channel is added to


class App:
    def __init__(self):
        self.cfg = load_config()
        set_theme(self.cfg.theme)
        self.player = Player()
        self.remote = ir.RemoteInput()
        self.epg = EPG(self.cfg.epg_sources, self.cfg.epg_refresh_hours)
        # web remote + config editor shares the remote's action queue
        self.web = ControlServer(self.remote.q, port=WEB_PORT)

        self.screen_state = SCREEN_PLAYLISTS
        self.pl_index = 0          # selected playlist
        self._ox = 0               # left offset of the content (menu width)
        self.menu_focus = False    # keyboard focus is in the left menu
        self.menu_prof = None      # 0 = the profile row in the menu is highlighted
        self.menu_search = False   # the search row in the menu is highlighted
        self._flt = {"live": "", "movies": "", "series": ""}   # list filters
        self._flt_focus = False    # focus is on the filter bar above a list
        self._sr = None            # search screen state
        self._te = None            # text entry state (filter / category name)
        self._ac = None            # "add channel to category" state
        self.folder_root = None    # Movies playlist while a movie folder is open
        self._folder_index = 0     # position of the open folder in the Movies list
        self._folder_loading = None   # name of the folder being loaded
        self._info = None             # movie fact sheet: {idx, channel, data}
        self._saver = False           # screensaver showing
        self._idle_ask_until = 0.0    # "Are you still there?" shown until
        self._live_idle_ref = time.time()
        self._last_input = time.time()
        self._glow = None             # cached fireplace glow (w, h, surface)
        self._info_ver = 0
        self._folder_info = {}     # folder key -> {"count", "preview": [poster urls]}
        self._folder_busy = False
        self._folder_again = False
        self.prof_sel = 0          # selected row in the profile list
        self._epg_lock = threading.Lock()
        self._epg_busy = False
        self._epg_again = False
        self._epg_sig = None
        self.simple_msg = ""
        self._simple_pending = None      # channel index waiting for key presses to settle
        self._simple_apply_at = 0.0
        self._simple_retry_at = 0.0
        self._simple_hold_until = 0.0
        self._simple_menu_since = 0.0
        self._simple_started_at = 0.0
        self._simple_fail = 0
        self._banner_until = 0.0
        self._simple_net_ok = True
        self._simple_net_thread = False
        self._loaded_profile = iptv_profiles.ACTIVE
        self._pin_target = None
        self._pin_buf = ""
        self._pin_idx = 4
        self._pin_msg = ""
        self.live_sel = 0          # selected live category tile
        self.section = self._load_ui_state()
        self.ch_index = 0          # selected channel
        self.current_playlist = None
        self.current_channel = None
        self.overlay_until = 0     # show info overlay while playing until this time
        self.message = ""
        self.message_until = 0
        self.movies = MovieState()
        # live-channel thumbnail scanning
        self.thumbs = iptv_thumbs.ThumbScanner()
        self.show_thumbs = False        # thumbnail grid view for current category
        self._thumb_surfaces = {}       # url -> pygame.Surface (loaded lazily)
        self._poster_surfaces = {}      # (url, w, h) -> scaled poster surface
        self.scan_menu = False          # "rescan all / only new" prompt open
        self.sm_index = 0               # selected item in the scan prompt
        # movie overlay menu state (only used while watching a movie)
        self.movie_menu = None     # None | "main" | "audio" | "subs"
        self.mm_index = 0          # selected item in the movie menu
        self.seek_target = 0.0     # seconds, where the time line is pointing
        self._movie_url = None     # url of the movie currently playing
        # IR-learn + Wi-Fi wizard state (safe defaults for the redraw signature)
        self._learn_idx = 0
        self._learn_msg = ""
        self._learn_map = {}
        self._wifi_index = 0
        self._wifi_scanning = False
        self._wifi_connecting = False
        self._wifi_password = ""
        self._wifi_status = ""
        self._kb_row = 0
        self._kb_col = 0
        self._kb_mode = "lower"
        self._last_saved_pos = 0.0
        # live TV pause/timeshift menu state
        # series navigation state
        self.series_index = 0      # selected series in the Series category
        self.season_index = 0      # selected season
        self.episode_index = 0     # selected episode
        self.current_series = None # {series_id, name, logo}
        self.current_seasons = []  # [{season, name, episodes:[...]}]
        self._series_channel_ctx = None  # remember which "channel" is the episode

        self._display_active = False
        # Start the web remote / config editor FIRST, so it works even when
        # no TV is connected yet.
        try:
            self.web.start()
            print("Web remote available on port %d" % WEB_PORT, flush=True)
        except Exception as e:
            print("Web server failed to start: %s" % e, flush=True)
        pygame.font.init()
        self._init_display()  # becomes active only if a TV is connected

    # -- setup -----------------------------------------------------------
    def _display_connected(self):
        """True if an HDMI output currently has a TV/monitor connected."""
        import glob
        for path in glob.glob("/sys/class/drm/*/status"):
            try:
                with open(path) as f:
                    if f.read().strip() == "connected":
                        return True
            except OSError:
                pass
        return False

    def _init_display(self):
        """Try to bring up the pygame/DRM display. Safe to call repeatedly.

        Returns True if the display is active. If no TV is connected we stay
        headless (the web remote/editor still works) and try again later.
        """
        if self._display_active:
            return True
        if not self._display_connected():
            return False
        # Hand the screen over from the boot splash (Plymouth holds DRM until
        # told to quit; --retain-splash keeps the image up until we draw).
        if not getattr(self, "_plymouth_done", False):
            self._plymouth_done = True
            try:
                import subprocess
                subprocess.run(["sudo", "/usr/bin/plymouth", "quit",
                                "--retain-splash"], timeout=5,
                               capture_output=True)
            except Exception:
                pass
        try:
            pygame.display.init()
            pygame.font.init()
            try:
                self.surface = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            except pygame.error:
                self.surface = pygame.display.set_mode((1280, 720))
            pygame.mouse.set_visible(False)
            self.W, self.H = self.surface.get_size()
            self._display_active = True
            self._load_fonts()
            self._last_sig = None  # force a fresh redraw
            if not (self.cfg.simple_mode and getattr(self, "_shown_once", False)):
                self._show_image(SPLASH_BOOT)
            self._shown_once = True
            return True
        except Exception as e:
            print("Display init failed, staying headless: %s" % e, flush=True)
            try:
                pygame.display.quit()
            except Exception:
                pass
            self._display_active = False
            return False

    def _release_display(self):
        """Give up the DRM display so mpv can render fullscreen video.

        SDL's kmsdrm backend stays DRM *master* even after display.quit(),
        which stops mpv from becoming master (audio plays, no video). We
        explicitly DROP the DRM master on any /dev/dri fd we still hold, then
        close it, before launching mpv.
        """
        self._drop_drm_master_and_close()
        try:
            pygame.display.quit()
        except Exception:
            pass
        self._drop_drm_master_and_close()
        self._display_active = False

    def _drop_drm_master_and_close(self):
        """Drop DRM master and close any /dev/dri/card* fds this process holds."""
        import fcntl
        # DRM_IOCTL_DROP_MASTER = _IO('d', 0x1f) = 0x641f
        DRM_IOCTL_DROP_MASTER = 0x641f
        fd_dir = "/proc/self/fd"
        try:
            entries = os.listdir(fd_dir)
        except OSError:
            return
        for name in entries:
            try:
                target = os.readlink(os.path.join(fd_dir, name))
            except OSError:
                continue
            # card* nodes carry the DRM master; leave renderD* alone
            if target.startswith("/dev/dri/card"):
                fd = int(name)
                try:
                    fcntl.ioctl(fd, DRM_IOCTL_DROP_MASTER, 0)
                except OSError:
                    pass
                try:
                    os.close(fd)
                except OSError:
                    pass

    def _acquire_display(self):
        """Take the DRM display back for the menus (after video)."""
        return self._init_display()

    def _font(self, px, bold=False):
        key = (int(px), bool(bold))
        cache = self.__dict__.setdefault("_font_cache", {})
        f = cache.get(key)
        if f is None:
            f = pygame.font.Font(FONT_BOLD if bold else FONT_NAME, key[0])
            cache[key] = f
            self.__dict__.setdefault("_font_spec", {})[id(f)] = key
        return f

    def _fit(self, font, text, color, max_w, min_scale=0.65):
        """Render `text` so it fits in `max_w` pixels: shrink the font step by
        step (down to `min_scale`), and only if it still doesn't fit shorten
        it with an ellipsis."""
        text = str(text)
        max_w = max(20, int(max_w))
        if font.size(text)[0] <= max_w:
            return font.render(text, True, color)
        px, bold = self._font_spec.get(id(font), (font.get_height(), False))
        f = font
        scale = 0.95
        while scale >= min_scale - 1e-6:
            f = self._font(px * scale, bold)
            if f.size(text)[0] <= max_w:
                return f.render(text, True, color)
            scale -= 0.05
        while text and f.size(text + "\u2026")[0] > max_w:
            text = text[:-1]
        return f.render(text.rstrip() + "\u2026", True, color)

    def _wrap(self, font, text, max_w):
        """Split `text` into lines no wider than `max_w`."""
        lines, cur = [], ""
        lead = text[:len(text) - len(text.lstrip())]
        for word in text.split():
            trial = (cur + " " + word) if cur else lead + word
            if font.size(trial)[0] <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = lead + "  " + word if lead else word
        if cur:
            lines.append(cur)
        return lines or [""]

    def _load_fonts(self):
        s = self.cfg.text_scale
        base = self.H / 24.0
        self.f_title = self._font(base * 1.9 * s, bold=True)
        self.f_item = self._font(base * 1.3 * s, bold=True)
        self.f_count = self._font(base * 1.3 * s * 0.5)   # half the item size
        self.f_small = self._font(base * 0.95 * s)
        self.f_hint = self._font(base * 0.8)
        self.f_clock = self._font(base * 1.0)
        # smaller fonts for the thumbnail grid so 3 rows fit on a TV
        self.f_grid_header = self._font(base * 1.35 * s, bold=True)
        self.f_grid_label = self._font(base * 0.7 * s)

    # -- helpers ---------------------------------------------------------
    def notify(self, text, seconds=2.5):
        self.message = text
        self.message_until = time.time() + seconds

    def _show_volume(self):
        """Volume 0-10 (or Mute), on the picture while something plays."""
        text = ("Mute" if self.player.muted
                else "Volume %d" % round(self.player.volume / 10.0))
        self.notify(text)
        if self.player.is_running():
            self.player.osd_message(text)

    def _live_channels_for_epg(self):
        """(tvg_id, name) for the live channels of ALL profiles: the TV guide
        is shared by every profile."""
        out, seen = [], set()
        prev = getattr(iptv_profiles._local, "pid", None)
        try:
            for pid in iptv_profiles.ids():
                try:
                    if pid == iptv_profiles.ACTIVE and prev is None:
                        cfg = self.cfg
                    else:
                        iptv_profiles.set_request(pid)
                        cfg = load_config()
                except Exception:
                    continue
                for pl in cfg.playlists:
                    if pl.is_movies or getattr(pl, "is_series", False):
                        continue
                    for c in pl.channels:
                        k = (c.tvg_id, c.name)
                        if k not in seen:
                            seen.add(k)
                            out.append(k)
        finally:
            iptv_profiles.set_request(prev)
        return out

    def _precache_folders(self):
        """In the background: for every Movies folder, work out the preview
        posters of its tile and queue its first posters for download at low
        priority (never ahead of what is on screen). Runs one job at a time."""
        with self._epg_lock:
            if self._folder_busy:
                self._folder_again = True
                return
            self._folder_busy = True

        def work():
            while True:
                self._folder_again = False
                try:
                    prov = self.cfg._data.get("provider") or {}
                    for pl in list(self.cfg.playlists):
                        if not pl.is_movies:
                            continue
                        for fo in list(pl.folders):
                            items = iptv_config.movies_in_category(
                                fo.get("id", ""), fo.get("name", ""), prov)
                            urls = [m["logo"] for m in items
                                    if m["logo"].startswith("http")]
                            self._folder_info[self._folder_key(fo)] = {
                                "count": len(items), "preview": urls[:4]}
                            iptv_posters.request(urls[:4])            # tile collage
                            iptv_posters.request(urls[:FOLDER_PRECACHE], low=True)
                            self._last_sig = None
                except Exception as e:
                    print("folder pre-cache failed: %s" % e, flush=True)
                with self._epg_lock:
                    if not self._folder_again:
                        self._folder_busy = False
                        return
        threading.Thread(target=work, daemon=True).start()

    def _schedule_epg_rebuild(self, force=False):
        """Rebuild the automatic TV-guide mapping in the background.

        Matching every channel against the provider's guide is heavy, so it
        never runs twice at once: requests that arrive meanwhile are folded
        into one follow-up run, and a run is skipped when the set of live
        channels has not changed since the last one."""
        with self._epg_lock:
            if self._epg_busy:
                self._epg_again = True
                return
            self._epg_busy = True

        def work():
            import iptv_epg
            while True:
                self._epg_again = False
                try:
                    live = self._live_channels_for_epg()
                    sig = hash(tuple(sorted(live)))
                    if live and (force or sig != self._epg_sig):
                        iptv_epg.build_auto_epg(live)
                        self._epg_sig = sig
                except Exception as e:
                    print("EPG rebuild failed: %s" % e, flush=True)
                try:
                    self.epg.refresh()
                except Exception:
                    pass
                with self._epg_lock:
                    if not self._epg_again:
                        self._epg_busy = False
                        return
        threading.Thread(target=work, daemon=True).start()

    def start_epg_thread(self):
        EPG_HOURS = 24.0

        def build_and_load(force=False):
            # (Re)build the automatic fuzzy mapping + filtered guide if it is
            # missing or older than 24h. Then (re)load the EPG.
            try:
                import iptv_epg
                if force or iptv_epg.map_age_hours() > EPG_HOURS:
                    live = self._live_channels_for_epg()
                    if live:
                        iptv_epg.build_auto_epg(live)
            except Exception as e:
                print("Auto-EPG build failed: %s" % e, flush=True)
            try:
                self.epg.refresh(force=force)
            except Exception as e:
                print("EPG refresh failed: %s" % e, flush=True)

        # initial load in the background (uses existing cache if fresh)
        threading.Thread(target=build_and_load, daemon=True).start()

        # periodic refresh every 24h, when idle (not watching)
        def loop():
            while True:
                time.sleep(EPG_HOURS * 3600)
                while self.screen_state == SCREEN_PLAYING:
                    time.sleep(300)
                build_and_load(force=True)
        threading.Thread(target=loop, daemon=True).start()

    def start_provider_refresh_thread(self):
        """Refresh the provider caches (channels / movies / series) every
        `refresh_hours` (the 'Refresh every (hours)' setting), but only while
        the device is idle (not watching). Everything else reads the cache,
        so this keeps searches and startup fast."""
        prov = (self.cfg._data.get("provider") or {})
        if not prov.get("enabled"):
            return

        def loop():
            from iptv_config import (fetch_provider_channels,
                                     fetch_provider_movies,
                                     fetch_provider_series,
                                     fetch_provider_limits)
            # connection limit: check at startup (if the saved value is old
            # or missing) and on every refresh below; the picture scan uses it
            try:
                fetch_provider_limits(
                    prov, max_age_hours=max(1.0, float(getattr(
                        self.cfg, "refresh_hours", 96))))
            except Exception as e:
                print("Provider limits check failed: %s" % e, flush=True)
            while True:
                hours = max(8.0, float(getattr(self.cfg, "refresh_hours", 96)))
                time.sleep(hours * 3600)
                # wait until the box is idle (nobody watching on the TV or
                # streaming to a phone) before refreshing
                while (self.screen_state == SCREEN_PLAYING
                       or iptv_stream.busy(grace=120)):
                    time.sleep(300)
                prov_now = self.cfg._data.get("provider") or {}
                if not prov_now.get("enabled"):
                    continue
                # Force-refresh each cache. Failures are non-fatal (kept cache).
                for label, fn in (("limits", fetch_provider_limits),
                                   ("channels", fetch_provider_channels),
                                   ("movies", fetch_provider_movies),
                                   ("series", fetch_provider_series)):
                    try:
                        fn(prov_now, force=True)
                    except Exception as e:
                        print("Provider %s refresh failed: %s" % (label, e),
                              flush=True)
                    # small gap so we don't hammer the provider back-to-back
                    time.sleep(10)
                # saved searches: add any new matches from the fresh lists
                try:
                    import iptv_watch
                    for pid in iptv_profiles.ids():
                        iptv_profiles.set_request(pid)
                        try:
                            iptv_watch.check()
                        finally:
                            iptv_profiles.clear_request()
                except Exception as e:
                    print("saved search check failed: %s" % e, flush=True)
                # re-expand categories/series from the fresh caches
                try:
                    self.reload_config()
                except Exception as e:
                    print("reload after refresh failed: %s" % e, flush=True)
        threading.Thread(target=loop, daemon=True).start()

    # -- navigation actions ---------------------------------------------
    def act(self, a):
        self._last_input = time.time()
        self._live_idle_ref = self._last_input
        if self._idle_ask_until:             # "Are you still there?" answered
            self._idle_ask_until = 0.0
            if self.player.is_running():
                self.player.osd_clear()
                if getattr(self, "_live_paused", False):
                    self._live_resume()
            return
        if self._saver:                  # any button only ends the screensaver
            self._saver = False
            self._last_sig = None
            return
        # Standby: any button wakes the box back up.
        if self.screen_state == SCREEN_STANDBY:
            self._wake_from_standby()
            return
        # Setup screens capture all buttons for their own navigation.
        if self.screen_state == SCREEN_LEARN:
            # The learn screen reads raw IR directly; only web/keyboard actions
            # reach here. MENU skips the current button, BACK cancels.
            if a == ir.MENU:
                self._learn_skip()
            elif a == ir.BACK:
                self._cancel_learn()
            return
        if self.screen_state == SCREEN_WIFI_LIST:
            self._act_wifi_list(a)
            return
        if self.screen_state == SCREEN_WIFI_KEYBOARD:
            self._act_wifi_keyboard(a)
            return
        if self.screen_state == SCREEN_WIFI_CONNECT:
            self._act_wifi_connect(a)
            return
        # Power button opens the Shutdown / Standby prompt from anywhere.
        if a == ir.POWER:
            if self.screen_state == SCREEN_PLAYING and self.is_movie_playing():
                self._save_movie_position()
            self.open_power_menu()
            return
        if self.screen_state == SCREEN_POWER:
            self._act_power(a)
            return
        if self.screen_state == SCREEN_RESUME:
            self._act_resume(a)
            return

        if a in (ir.VOL_UP,):
            self.player.volume_up(); self._show_volume(); return
        if a in (ir.VOL_DOWN,):
            self.player.volume_down(); self._show_volume(); return
        if a == "mute":
            self.player.toggle_mute(); self._show_volume(); return
        if self.screen_state == SCREEN_SEARCH:
            self._act_search(a)
            return
        if self.screen_state == SCREEN_TEXT:
            self._act_text_entry(a)
            return
        if self.screen_state == SCREEN_ADDCAT:
            self._act_addcat(a)
            return
        if self.cfg.simple_mode and self.screen_state in (
                SCREEN_PLAYING, SCREEN_SIMPLE_MSG):
            self._act_simple(a)
            return
        if self.screen_state == SCREEN_REMOTE:
            self.screen_state = SCREEN_POWER   # any key: back to the menu
            self._last_sig = None
            return
        if self.screen_state == SCREEN_HELP:
            self.screen_state = SCREEN_POWER   # any key: back to the menu
            self._last_sig = None
            return
        if self.screen_state == SCREEN_PIN:
            self._act_pin(a)
            return
        if self.screen_state == SCREEN_PROFILES:
            self._act_profiles(a)
            return
        if self.screen_state in MENU_SCREENS:
            self._normalize_home()
            if self.menu_focus:
                self._act_menu(a)
                return
        if a == ir.HOME:
            if self.screen_state == SCREEN_PLAYING and self.is_movie_playing():
                self._save_movie_position()
            self.go_home(); return

        if self.screen_state == SCREEN_PLAYLISTS:
            self._act_playlists(a)
        elif self.screen_state == SCREEN_CHANNELS:
            self._act_channels(a)
        elif self.screen_state == SCREEN_SERIES:
            self._act_series(a)
        elif self.screen_state == SCREEN_SEASONS:
            self._act_seasons(a)
        elif self.screen_state == SCREEN_EPISODES:
            self._act_episodes(a)
        elif self.screen_state == SCREEN_LOADING:
            self._act_loading(a)
        elif self.screen_state == SCREEN_INFO:
            self._act_info(a)
        elif self.screen_state == SCREEN_PLAYING:
            self._act_playing(a)

    def _save_movie_position(self):
        try:
            if self._movie_url:
                self.movies.save_position(
                    self._movie_url, self.player.time_pos(),
                    self.player.duration())
        except Exception:
            pass

    # -- left menu / sections ---------------------------------------------
    def _ui_state_read(self):
        try:
            import json
            with open(_ui_state_path(), "r", encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    def _ui_state_update(self, **kw):
        try:
            import json
            d = self._ui_state_read()
            d.update(kw)
            os.makedirs(os.path.dirname(_ui_state_path()), exist_ok=True)
            tmp = _ui_state_path() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(tmp, _ui_state_path())
        except Exception:
            pass

    def _load_ui_state(self):
        sec = self._ui_state_read().get("section")
        if sec in SECTIONS:
            return sec
        return "live"       # first run: Live is the only section with content

    def _save_ui_state(self):
        self._ui_state_update(section=self.section)

    def _live_cats(self):
        return [i for i, p in enumerate(self.cfg.playlists)
                if not getattr(p, "is_movies", False)
                and not getattr(p, "is_series", False)]

    def _section_playlist(self, sec):
        for i, p in enumerate(self.cfg.playlists):
            if sec == "movies" and getattr(p, "is_movies", False):
                return i
            if sec == "series" and getattr(p, "is_series", False):
                return i
        return None

    def _enter_section(self):
        """Show the page of the selected menu section."""
        self.thumbs.stop()
        self.scan_menu = False
        if self.section == "live":
            cats = self._live_cats()
            vis = self._vis("live", [self.cfg.playlists[i].display_name
                                     for i in cats])
            self.live_sel = max(0, min(self.live_sel, len(vis) - 1))
            if vis:
                self.pl_index = cats[vis[self.live_sel]]
            self.screen_state = SCREEN_PLAYLISTS
        else:
            idx = self._section_playlist(self.section)
            if idx is None:
                self.section = "live"
                self.screen_state = SCREEN_PLAYLISTS
            else:
                self.pl_index = idx
                self.open_playlist(idx)
        self._last_sig = None

    def _normalize_home(self):
        """The start screen is the page of the selected section."""
        if self.screen_state == SCREEN_PLAYLISTS and self.section != "live":
            self._enter_section()

    def _menu_profiles(self):
        """Profiles to choose from (only once an extra profile exists)."""
        if iptv_profiles.extra_count() <= 0:
            return []
        return iptv_profiles.list_profiles()

    def _act_menu(self, a):
        has_prof = bool(self._menu_profiles())
        if self.menu_prof is not None and not has_prof:
            self.menu_prof = None
        ns = len(SECTIONS)
        n_all = ns + (1 if has_prof else 0) + 1      # + the search row
        if a in (ir.UP, ir.DOWN):
            if self.menu_search:
                pos = n_all - 1
            elif self.menu_prof is not None:
                pos = ns
            else:
                pos = SECTIONS.index(self.section)
            pos = (pos + (1 if a == ir.DOWN else -1)) % n_all
            self.menu_prof = None
            self.menu_search = False
            if pos < ns:
                self.section = SECTIONS[pos]
                self._flt[self.section] = ""
                self._flt_focus = False
                self._save_ui_state()
                self._enter_section()
            elif pos == n_all - 1:
                self.menu_search = True         # OK opens the search
            else:
                self.menu_prof = 0              # the profile row; OK opens the list
        elif a == ir.OK and self.menu_search:
            self._open_search()
        elif a == ir.OK and self.menu_prof is not None:
            self._open_profile_list()
        elif a in (ir.OK, ir.RIGHT):
            self.menu_prof = None
            self.menu_search = False
            self.menu_focus = False
        elif a in (ir.BACK, ir.MENU, ir.HOME):
            self.open_power_menu()

    def _open_profile_list(self):
        profs = self._menu_profiles()
        if not profs:
            return
        self.prof_sel = next((i for i, p in enumerate(profs)
                              if p["id"] == iptv_profiles.ACTIVE), 0)
        self.screen_state = SCREEN_PROFILES
        self._last_sig = None

    def _act_profiles(self, a):
        profs = self._menu_profiles()
        n = len(profs)
        if not n:
            self.screen_state = SCREEN_PLAYLISTS
            self._enter_section()
            return
        self.prof_sel = min(self.prof_sel, n - 1)
        if a == ir.UP:
            self.prof_sel = (self.prof_sel - 1) % n
        elif a == ir.DOWN:
            self.prof_sel = (self.prof_sel + 1) % n
        elif a == ir.OK:
            self._pick_profile(profs[self.prof_sel])
        elif a in (ir.BACK, ir.LEFT, ir.MENU, ir.HOME):
            self.menu_prof = None
            self._enter_section()

    # -- profiles ------------------------------------------------------------
    def _pick_profile(self, p):
        if p["id"] == iptv_profiles.ACTIVE:
            self.menu_prof = None
            self.notify("Already using %s" % p["name"], 2)
            self._enter_section()
            return
        if p["has_pin"]:
            self._pin_target = p
            self._pin_buf = ""
            self._pin_idx = 4
            self._pin_msg = ""
            self.screen_state = SCREEN_PIN
            return
        self._switch_profile(p["id"])

    def _switch_profile(self, pid):
        if not iptv_profiles.exists(pid):
            return
        iptv_profiles.ACTIVE = pid
        self._apply_profile()
        self.notify("Profile: %s" % iptv_profiles.name_of(pid), 3)

    def _apply_profile(self):
        """Load the active profile's settings, categories and watch state."""
        self.thumbs.stop()
        if self.player.is_running():
            self.player.stop()
            self._acquire_display()
        self._loaded_profile = iptv_profiles.ACTIVE
        try:
            self.cfg = load_config()
        except Exception as e:
            self.notify("Profile error: %s" % e, 5)
            return
        set_theme(self.cfg.theme)
        self._load_fonts()
        self.movies = MovieState()
        self._movie_url = None
        self.movie_menu = None
        self._poster_surfaces = {}
        self._thumb_surfaces = {}
        self.current_playlist = None
        self.current_series = None
        self.current_channel = None
        self.live_sel = self.ch_index = self.series_index = 0
        self.menu_prof = None
        self.menu_focus = True
        self.section = self._load_ui_state()
        self._enter_section()
        self._last_sig = None

        self._schedule_epg_rebuild()      # guide covers every profile's channels
        self._precache_folders()

    PIN_KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "<", "0", "OK"]

    def _act_pin(self, a):
        i = self._pin_idx
        if a == ir.UP and i >= 3:
            self._pin_idx = i - 3
        elif a == ir.DOWN and i <= 8:
            self._pin_idx = i + 3
        elif a == ir.LEFT and i % 3 > 0:
            self._pin_idx = i - 1
        elif a == ir.RIGHT and i % 3 < 2:
            self._pin_idx = i + 1
        elif a == ir.BACK:
            self.screen_state = SCREEN_PROFILES
            self._last_sig = None
        elif a == ir.OK:
            k = self.PIN_KEYS[i]
            self._pin_msg = ""
            if k == "<":
                self._pin_buf = self._pin_buf[:-1]
            elif k == "OK":
                self._submit_pin()
            elif len(self._pin_buf) < 6:
                self._pin_buf += k

    def _submit_pin(self):
        p = self._pin_target
        if len(self._pin_buf) < 4:
            self._pin_msg = "The PIN has 4 to 6 digits"
            return
        try:
            ok = iptv_profiles.check_pin(p["id"], self._pin_buf)
        except PermissionError as e:
            self._pin_buf = ""
            self._pin_msg = str(e)
            return
        self._pin_buf = ""
        if not ok:
            self._pin_msg = "Wrong PIN"
            return
        self.screen_state = SCREEN_PLAYLISTS
        self._switch_profile(p["id"])

    def _act_playlists(self, a):
        """Live section: grid of category tiles."""
        cats = self._live_cats()
        vis = self._vis("live", [self.cfg.playlists[i].display_name
                                 for i in cats])
        if self._flt_act("live", a, len(vis), len(cats)):
            return
        if not vis:
            if a in (ir.BACK, ir.LEFT):
                self.menu_focus = True
            return
        if a == ir.MENU:
            self._open_search()
            return
        self.live_sel = min(self.live_sel, len(vis) - 1)
        r = self._poster_nav(a, self.live_sel, len(vis), cols=self.LIVE_COLS)
        if r is None:
            self.menu_focus = True
        elif r == "ok":
            self.pl_index = cats[vis[self.live_sel]]
            self.open_playlist(self.pl_index)
        elif a == ir.UP and r == self.live_sel:
            self._flt_focus = True               # up from the first row
        else:
            self.live_sel = r
            self.pl_index = cats[vis[r]]

    # -- movie folders (provider movie categories shown as folders) -----------
    @staticmethod
    def _folder_key(fo):
        return str(fo.get("id") or fo.get("name") or "")

    def _open_folder(self, fo):
        """Load the category's movies in the background, then show them."""
        root = self.current_playlist
        self._folder_loading = fo.get("name") or "folder"
        self._folder_index = self.ch_index
        prov = self.cfg._data.get("provider") or {}

        def work():
            try:
                items = iptv_config.movies_in_category(fo.get("id", ""),
                                                       fo.get("name", ""), prov)
            except Exception:
                items = []
            self._folder_result = (fo, root, items)
            self.remote.q.put("__folder_loaded__")
        threading.Thread(target=work, daemon=True).start()

    def _folder_loaded(self):
        res = getattr(self, "_folder_result", None)
        if not res or self._folder_loading is None:
            return                       # cancelled while loading
        fo, root, items = res
        self._folder_loading = None
        from iptv_config import Playlist, Channel
        pl = Playlist(fo.get("name") or "Folder", is_movies=True)
        pl.channels = [Channel(m["name"], m["url"], m["logo"]) for m in items
                       if m.get("url")]
        pl.folder_of = root
        self.folder_root = root
        self.current_playlist = pl
        self.ch_index = 0
        self.screen_state = SCREEN_CHANNELS
        self._last_sig = None

    def _close_folder(self):
        root = self.folder_root
        if root is not None:
            self.current_playlist = root
            self.ch_index = max(0, min(self._folder_index,
                                       len(root.folders) + len(root.channels) - 1))
        self.folder_root = None
        self._last_sig = None

    def _act_movies(self, a):
        """Movies page: folders first, then single movies; OK on a folder
        opens it, Back / Left on the first column goes up one level."""
        pl = self.current_playlist
        if self._folder_loading:
            if a in (ir.BACK, ir.LEFT, ir.HOME):
                self._folder_loading = None
            return
        inside = self.folder_root is not None
        nf = 0 if inside else len(pl.folders)
        names = ([] if inside else [fo.get("name", "") for fo in pl.folders]) \
            + [c.name for c in pl.channels]
        vis = list(range(len(names))) if inside else self._vis("movies", names)
        n = len(vis)
        if not inside and self._flt_act("movies", a, n, len(names)):
            return
        if n == 0:
            if a in (ir.BACK, ir.LEFT):
                if inside:
                    self._close_folder()
                else:
                    self.menu_focus = True
            return
        if a == ir.MENU and not inside:
            self._open_search()
            return
        self.ch_index = min(self.ch_index, n - 1)
        r = self._poster_nav(a, self.ch_index, n)
        if r is None:
            if inside:
                self._close_folder()
            else:
                self.menu_focus = True
        elif r == "ok":
            ri = vis[self.ch_index]
            if ri < nf:
                self._open_folder(pl.folders[ri])
            else:
                self._open_info(ri - nf)
        elif a == ir.UP and r == self.ch_index and not inside:
            self._flt_focus = True               # up from the first row
        else:
            self.ch_index = r

    def _open_info(self, idx):
        """OK on a movie: show its fact sheet first (play from there)."""
        ch = self.current_playlist.channels[idx]
        self._info = {"idx": idx, "channel": ch,
                      "data": iptv_movieinfo.cached(ch.url),
                      "tech": iptv_movietech.cached(ch.url)}
        if ch.logo:
            iptv_posters.request([ch.logo])
        self.screen_state = SCREEN_INFO
        self._last_sig = None
        if self._info["data"] is None:
            info = self._info
            prov = self.cfg._data.get("provider") or {}

            def work():
                d = iptv_movieinfo.fetch(ch.url, ch.name, prov)
                info["data"] = d
                self._info_ver += 1
            threading.Thread(target=work, daemon=True).start()
        if self._info["tech"] is None:
            info = self._info

            def tech():
                # reading the file header uses the provider's one connection:
                # only when nothing is playing or being scanned
                try:
                    if (self.player.is_running() or iptv_stream.busy()
                            or self.thumbs.is_scanning()):
                        return
                    info["tech_pending"] = True
                    self._info_ver += 1
                    d = iptv_movietech.probe(ch.url)
                    if d:
                        info["tech"] = d
                finally:
                    info["tech_pending"] = False
                    self._info_ver += 1
            threading.Thread(target=tech, daemon=True).start()

    def _open_series_info(self, idx):
        """OK on a series: show its fact sheet first (seasons from there)."""
        se = self.current_playlist.series[idx]
        sid = str(se["series_id"])
        from iptv_config import Channel
        self._info = {"kind": "series", "idx": idx,
                      "channel": Channel(se["name"], "", se.get("logo", "")),
                      "data": iptv_movieinfo.cached("series:" + sid)}
        if se.get("logo"):
            iptv_posters.request([se["logo"]])
        self.screen_state = SCREEN_INFO
        self._last_sig = None
        if self._info["data"] is None:
            info = self._info
            prov = self.cfg._data.get("provider") or {}

            def work():
                info["data"] = iptv_movieinfo.fetch_series(sid, se["name"], prov)
                self._info_ver += 1
            threading.Thread(target=work, daemon=True).start()

    def _act_info(self, a):
        info = self._info
        series = bool(info and info.get("kind") == "series")
        back = SCREEN_SERIES if series else SCREEN_CHANNELS
        if info is None:
            self.screen_state = SCREEN_CHANNELS
            return
        if a == ir.OK:
            if series:
                self.open_series(info["idx"])
            else:
                self._grid_play = None
                self.play_channel(info["idx"])
            self._last_sig = None
        elif a in (ir.BACK, ir.LEFT):
            self.screen_state = back
            self._last_sig = None

    def _draw_info(self):
        info = self._info
        if info is None:
            return
        ch, d = info["channel"], info["data"]
        W, H = self.W, self.H
        sr = info.get("kind") == "series"
        self._draw_header((d or {}).get("title") or ch.name if sr else ch.name)
        m = int(W * 0.06)
        top = int(H * 0.19)
        ph = int(H * 0.58)
        pw = int(ph * 2 / 3)
        rect = pygame.Rect(m, top, pw, ph)
        pygame.draw.rect(self.surface, TILE_BG, rect, border_radius=10)
        surf = self._poster_surface(ch.logo, pw, ph)
        if surf is not None:
            self.surface.blit(surf, (m + (pw - surf.get_width()) // 2,
                                     top + (ph - surf.get_height()) // 2))
        x = m + pw + int(W * 0.035)
        maxw = W - x - m
        bottom = top + ph                # text stays beside the poster
        y = top

        def block(text, font, col, limit_y):
            """Draw wrapped text, cut with ... when it would pass limit_y."""
            nonlocal y
            lines = self._wrap(font, text, maxw)
            lh = font.get_linesize() + 2
            room = max(0, int((limit_y - y) // lh))
            if room < len(lines):
                lines = lines[:room]
                if lines:
                    lines[-1] = lines[-1].rstrip(" .,;") + "\u2026"
            for ln in lines:
                self.surface.blit(font.render(ln, True, col), (x, y))
                y += lh

        if d is None:
            block("Loading details...", self.f_small, DIM, bottom)
        else:
            meta = [str(d.get("year") or "")]
            if d.get("runtime"):
                h_, m_ = divmod(int(d["runtime"]), 60)
                meta.append(("%dh %02dmin" % (h_, m_) if h_ else "%d min" % m_)
                            + (" per episode" if sr else ""))
            if d.get("genre"):
                meta.append(d["genre"])
            meta = [p for p in meta if p]
            if meta:
                block("  -  ".join(meta), self.f_small, TEXT, bottom)
            if d.get("rating"):
                block("Rating %.1f / 10%s" % (d["rating"], " (%s)" % d["rating_src"]
                                              if d.get("rating_src") else ""),
                      self.f_small, ACCENT, bottom)
            y += 8
            # director / cast keep the space at the bottom; the plot gets the rest
            extra = []
            if d.get("director"):
                extra.append("Director: " + d["director"])
            if d.get("cast"):
                extra.append("Cast: " + d["cast"])
            lh_h = self.f_hint.get_linesize() + 2
            need = 0
            for e in extra:
                need += min(3, len(self._wrap(self.f_hint, e, maxw))) * lh_h
            # file details (quality, audio, subtitles) sit at the very bottom;
            # the space is kept while they are being read, so nothing jumps
            tech = None if sr else info.get("tech")
            tech_lines = []
            if tech:
                sm = iptv_movietech.summary(tech, self.movies.audio_langs,
                                            self.movies.sub_langs)
                if sm.get("quality"):
                    tech_lines.append((sm["quality"], TEXT))
                if sm.get("audio"):
                    tech_lines.append(("Audio: " + sm["audio"] + (
                        "" if sm["audio_match"] else "  (none of your usual languages)"),
                        TEXT if sm["audio_match"] else DIM))
                if sm.get("subs"):
                    tech_lines.append(("Subtitles: " + sm["subs"] + (
                        "" if sm["subs_match"] else "  (none of your usual languages)"),
                        TEXT if sm["subs_match"] else DIM))
                elif sm.get("no_subs"):
                    tech_lines.append(("Subtitles: none in the file", DIM))
            tech_h = 0
            if tech_lines or (not sr and info.get("tech_pending")):
                tech_h = 3 * lh_h + 10
            plot_limit = bottom - need - tech_h - (12 if extra else 0)
            block(d.get("plot") or "No description available.", self.f_small,
                  TEXT if d.get("plot") else DIM, plot_limit)
            y += 12
            for e in extra:
                block(e, self.f_hint, DIM, min(bottom - tech_h, y + 3 * lh_h))
            y = bottom - tech_h + 10
            for txt, col in tech_lines[:3]:
                block(txt, self.f_hint, col, bottom + lh_h)
        # the play button
        bw, bh = int(W * 0.30), int(H * 0.085)
        by = int(H * 0.84) - bh // 2
        pygame.draw.rect(self.surface, SELECT, (m, by, bw, bh), border_radius=14)
        series = info.get("kind") == "series"
        rec = None if series else self.movies.get_position(ch.url)
        label = "Seasons" if series else (
            "Continue" if rec and rec.get("pos", 0) > 15 else "Play")
        t = self.f_item.render(label, True, SELECT_TEXT)
        self.surface.blit(t, (m + bw // 2 - t.get_width() // 2,
                              by + bh // 2 - t.get_height() // 2))
        self._draw_hint("OK to open the seasons  -  Back to the series" if series
                        else "OK to play  -  Back to the movies")

    def _act_channels(self, a):
        if self.current_playlist.is_movies:
            self._act_movies(a)
            return
        chans = self.current_playlist.channels
        n = len(chans)
        if n == 0:
            if a in (ir.BACK, ir.LEFT):
                if self.current_playlist.is_movies:
                    self.menu_focus = True
                else:
                    self.screen_state = SCREEN_PLAYLISTS
            return
        # The scan-choice prompt takes priority when open.
        if self.scan_menu:
            self._act_scan_menu(a)
            return
        if a == ir.MENU:
            # Menu opens a small prompt: rescan all, or only new/empty ones.
            self.scan_menu = True
            self.sm_index = 0
            return
        if self.show_thumbs:
            # picture grid: every channel is shown (uploaded picture, grabbed
            # frame or colored square); the selection is ch_index.
            cols = self._thumb_cols()
            gi = self.ch_index = max(0, min(self.ch_index, n - 1))
            r = self._poster_nav(a, gi, n, cols=cols)
            if r is None:                  # Back / Left on first column
                self.thumbs.stop()
                self.screen_state = SCREEN_PLAYLISTS   # category tiles
            elif r == "ok":
                self._grid_play = None
                self.play_channel(gi)
            else:
                self.ch_index = r
            return
        # plain list view
        if a == ir.UP:
            self.ch_index = (self.ch_index - 1) % n
        elif a == ir.DOWN:
            self.ch_index = (self.ch_index + 1) % n
        elif a in (ir.OK,):
            self._grid_play = None
            self.play_channel(self.ch_index)
        elif a in (ir.BACK, ir.LEFT):
            self.thumbs.stop()
            self.screen_state = SCREEN_PLAYLISTS

    SCAN_MENU = ["Rescan all channels", "Only old / missing pictures"]

    def _act_scan_menu(self, a):
        n = len(self.SCAN_MENU)
        if a == ir.UP:
            self.sm_index = (self.sm_index - 1) % n
        elif a == ir.DOWN:
            self.sm_index = (self.sm_index + 1) % n
        elif a in (ir.BACK, ir.MENU):
            self.scan_menu = False
        elif a == ir.OK:
            force = (self.sm_index == 0)   # "Rescan all" = force
            self.scan_menu = False
            self.show_thumbs = True
            self._start_thumb_scan(force=force)

    def _start_thumb_scan(self, force=False, quiet=False):
        urls = [c.url for c in self.current_playlist.channels]
        # Remove the thumbnails that will be re-grabbed first, so stale
        # pictures don't linger: all of them for "Rescan all", only the old
        # (> 1 hour) ones otherwise - fresh ones are kept and skipped.
        for u in urls:
            if force or iptv_thumbs.needs_scan(u):
                try:
                    os.remove(iptv_thumbs.thumb_path(u))
                except OSError:
                    pass
        self._thumb_surfaces = {}
        self.thumbs.start(urls, force=force)
        if quiet:
            return
        if self.thumbs.total > 0:
            self.notify("Scanning %d channels..." % self.thumbs.total, 3)
        else:
            self.notify("Thumbnails ready", 2)

    LIVE_COLS = 5

    def _resume_scan(self):
        """Back in a live picture grid after watching: continue the scan.
        Fresh pictures are skipped, so it picks up where it was stopped."""
        pl = self.current_playlist
        if (pl and self.show_thumbs and self._is_live_category()
                and pl.channels and not self.thumbs.is_scanning()):
            self._start_thumb_scan(force=False, quiet=True)

    def _thumb_cols(self):
        return self.LIVE_COLS

    # -- series navigation (series -> seasons -> episodes) --------------
    def _act_series(self, a):
        series = self.current_playlist.series
        vis = self._vis("series", [se["name"] for se in series])
        n = len(vis)
        if self._flt_act("series", a, n, len(series)):
            return
        if n == 0:
            if a in (ir.BACK, ir.LEFT):
                self.menu_focus = True
            return
        if a == ir.MENU:
            self._open_search()
            return
        self.series_index = min(self.series_index, n - 1)
        r = self._poster_nav(a, self.series_index, n)
        if r is None:
            self.menu_focus = True
        elif r == "ok":
            self._open_series_info(vis[self.series_index])
        elif a == ir.UP and r == self.series_index:
            self._flt_focus = True               # up from the first row
        else:
            self.series_index = r

    POSTER_COLS = 6

    def _poster_nav(self, a, i, n, cols=None):
        """Move in the poster grid. Returns the new index, "ok", None (leave
        the grid: Back, or Left on the first column) or i (unchanged)."""
        cols = cols or self.POSTER_COLS
        if a == ir.UP:
            return i - cols if i - cols >= 0 else i
        if a == ir.DOWN:
            return min(n - 1, i + cols) if i + cols < n or i // cols < (n - 1) // cols else i
        if a == ir.LEFT:
            return None if i % cols == 0 else i - 1
        if a == ir.RIGHT:
            return min(n - 1, i + 1)
        if a == ir.OK:
            return "ok"
        if a == ir.BACK:
            return None
        return i

    def open_series(self, idx):
        # Don't start a second fetch while one is already running (the provider
        # only allows one connection; piling up requests stalls everything).
        if getattr(self, "_series_fetching", False):
            return
        self.current_series = self.current_playlist.series[idx]
        self._loading_label = self.current_series["name"]
        self._loading_result = None      # ("ok", data) / ("err", msg) / ("cancel", None)
        self.screen_state = SCREEN_LOADING
        sid = self.current_series["series_id"]
        prov = self.cfg._data.get("provider") or {}
        max_age = getattr(self.cfg, "refresh_hours", 96)
        self._series_fetching = True

        def worker():
            try:
                from iptv_config import fetch_series_episodes
                data = fetch_series_episodes(prov, sid, max_age_hours=max_age)
                self._loading_result = ("ok", data)
            except Exception as e:
                self._loading_result = ("err", str(e))
            finally:
                self._series_fetching = False
        threading.Thread(target=worker, daemon=True).start()

    def _finish_open_series(self, result):
        """Called on the main thread once the episode fetch finishes."""
        kind, payload = result
        if kind == "err":
            self.screen_state = SCREEN_SERIES
            self.notify("Could not load series (try again in a minute)", 5)
            return
        self.current_seasons = payload.get("seasons", [])
        if not self.current_seasons:
            self.screen_state = SCREEN_SERIES
            self.notify("No episodes found for this series", 4)
            return
        self.season_index = 0
        # If there's only one season, jump straight to episodes.
        if len(self.current_seasons) == 1:
            self.open_season(0, back=SCREEN_SERIES)
        else:
            self.screen_state = SCREEN_SEASONS

    def _act_loading(self, a):
        # Allow the user to back out of a slow load.
        if a in (ir.BACK, ir.HOME):
            self._loading_result = ("cancel", None)
            self.screen_state = SCREEN_SERIES

    def _act_seasons(self, a):
        n = len(self.current_seasons)
        if a == ir.UP:
            self.season_index = (self.season_index - 1) % n
        elif a == ir.DOWN:
            self.season_index = (self.season_index + 1) % n
        elif a in (ir.BACK, ir.LEFT):
            self.screen_state = SCREEN_SERIES
        elif a == ir.OK:
            self.open_season(self.season_index)

    def open_season(self, idx, back=SCREEN_SEASONS):
        self.season_index = idx
        self._season_back = back
        self.episode_index = 0
        self.screen_state = SCREEN_EPISODES

    def _act_episodes(self, a):
        eps = self.current_seasons[self.season_index]["episodes"]
        n = len(eps)
        if n == 0:
            if a in (ir.BACK, ir.LEFT):
                self.thumbs.stop()
                self.screen_state = SCREEN_PLAYLISTS
            return
        if a == ir.UP:
            self.episode_index = (self.episode_index - 1) % n
        elif a == ir.DOWN:
            self.episode_index = (self.episode_index + 1) % n
        elif a in (ir.BACK, ir.LEFT):
            self.screen_state = getattr(self, "_season_back", SCREEN_SEASONS)
        elif a == ir.OK:
            self.play_episode(self.episode_index)

    def play_episode(self, idx):
        ep = self.current_seasons[self.season_index]["episodes"][idx]
        # Build a lightweight "channel" so playing code can reuse everything.
        from iptv_config import Channel
        label = "%s - %s" % (self.current_series["name"], ep["title"])
        self.current_channel = Channel(label, ep["url"])
        # Episodes behave like movies: resume + track prefs.
        rec = self.movies.get_position(ep["url"])
        if rec and rec.get("pos", 0) > 15:
            self.resume_rec = rec
            self.resume_index = 0
            self._episode_return = SCREEN_EPISODES
            self.screen_state = SCREEN_RESUME
            return
        self._start_movie(start=0)

    def is_movie_playing(self):
        # Movies category OR a series episode both get the rich controls.
        if self.current_playlist and self.current_playlist.is_movies:
            return True
        if self.current_playlist and getattr(self.current_playlist,
                                             "is_series", False):
            return self._movie_url is not None
        return False


    def _act_playing(self, a):
        # Movies and series episodes get a rich pause/menu experience; live
        if self.is_movie_playing():
            self._act_movie(a)
            return
        # Live TV: simple direct controls (no menu).
        #   OK    -> pause / resume
        #   Right -> skip 30s forward
        #   Left  -> skip 30s back
        #   Up/Dn -> change channel   Back/Menu -> channel list
        chans = self.current_playlist.channels
        if a in (ir.BACK, ir.MENU):
            self.player.stop()
            self._acquire_display()
            self.screen_state = SCREEN_CHANNELS
            self._resume_scan()
        elif a in (ir.UP, ir.DOWN):
            step = -1 if a == ir.UP else 1
            order = getattr(self, "_grid_play", None)
            if order and self.ch_index in order:
                # started from the picture grid: only channels with a picture
                pos = (order.index(self.ch_index) + step) % len(order)
                self.ch_index = order[pos]
                self._grid_index = pos
            else:
                self.ch_index = (self.ch_index + step) % len(chans)
            self.play_channel(self.ch_index)
        elif a == ir.OK:
            self._live_toggle_pause()
        elif a == ir.RIGHT:
            self._live_resume()
            self.player.seek_relative(30)
        elif a == ir.LEFT:
            self._live_resume()
            self.player.seek_relative(-30)

    # -- live TV: pause shows the TV guide -------------------------------
    def _live_toggle_pause(self):
        """OK pauses the channel and shows the guide for the next hours; OK
        again resumes."""
        if getattr(self, "_live_paused", False):
            self._live_resume()
        else:
            self._live_paused = True
            self.player.set_property("pause", True)
            self._show_guide()

    def _live_resume(self):
        self._live_paused = False
        self.player.set_property("pause", False)
        self.player.osd_clear()

    def _guide_ass(self, ch, rows):
        """ASS text for the guide panel (top left, over the paused picture)."""
        head = (r"{\an7}{\pos(70,50)}{\bord3}{\shad0}{\1c&HFFFFFF&}"
                r"{\3c&H000000&}{\fs46}{\b1}%s{\b0}" % self._ass_escape(ch.name))
        lines = [head, r"{\fs30}{\1c&HA0A0A0&}TV guide"]
        if not rows:
            lines.append(r"{\fs36}{\1c&HFFFFFF&}No TV guide for this channel")
        for start, _stop, title, is_now in rows:
            hhmm = time.strftime("%H:%M", time.localtime(start))
            title = " ".join(str(title).split())
            if len(title) > 48:
                title = title[:47].rstrip() + "\u2026"
            col = r"{\1c&H4CC85A&}" if is_now else r"{\1c&HFFFFFF&}"
            lines.append(r"{\fs36}%s%s  %s%s" % (
                col, hhmm, self._ass_escape(title),
                "   (now)" if is_now else ""))
        lines.append(r"{\fs28}{\1c&HA0A0A0&}Press OK to continue")
        return r"\N".join(lines)

    def _show_guide(self):
        ch = self.current_channel
        if ch is None:
            return
        try:
            rows = self.epg.upcoming(ch.tvg_id, ch.name, hours=8, limit=9)
        except Exception:
            rows = []
        self.player.osd_show(self._guide_ass(ch, rows))

    # -- movie playback controls (OSD menu drawn by mpv) ----------------
    def _act_movie(self, a):
        if self.movie_menu is None:
            # Watching normally. OK pauses and opens the menu.
            if a == ir.OK:
                self.player.set_property("pause", True)
                self._open_movie_menu()
            elif a in (ir.BACK, ir.MENU):
                self._exit_movie(to_channels=True)
            elif a == ir.LEFT:
                self.player.seek_relative(-30)
                self.player.osd_message("\u23EA 30s")
            elif a == ir.RIGHT:
                self.player.seek_relative(30)
                self.player.osd_message("\u23E9 30s")
            return

        if self.movie_menu == "main":
            self._act_movie_main(a)
        elif self.movie_menu == "audio":
            self._act_movie_tracklist(a, "audio")
        elif self.movie_menu == "subs":
            self._act_movie_tracklist(a, "subs")

    MOVIE_MAIN = ["Resume", "Audio track", "Subtitles", "Stop"]

    def _on_timeline(self):
        """The time line at the bottom is the row after the last menu item."""
        return self.mm_index == len(self.MOVIE_MAIN)

    def _open_movie_menu(self):
        self.movie_menu = "main"
        self.mm_index = 0
        self.seek_target = self.player.time_pos() or 0.0
        self._draw_movie_menu()

    def _close_movie_menu(self, resume=True):
        self.movie_menu = None
        self.player.osd_clear()
        if resume:
            self.player.set_property("pause", False)

    def _act_movie_main(self, a):
        n = len(self.MOVIE_MAIN) + 1       # the menu items and the time line
        if a == ir.UP:
            self.mm_index = (self.mm_index - 1) % n
            self._draw_movie_menu()
        elif a == ir.DOWN:
            self.mm_index = (self.mm_index + 1) % n
            self._draw_movie_menu()
        elif a in (ir.LEFT, ir.RIGHT) and self._on_timeline():
            dur = self.player.duration() or 0
            step = max(30, dur * 0.02)     # ~2% per press, min 30s
            if a == ir.LEFT:
                self.seek_target = max(0, self.seek_target - step)
            else:
                self.seek_target = min(dur or self.seek_target + step,
                                       self.seek_target + step)
            self._draw_movie_menu()
        elif a in (ir.BACK, ir.MENU):
            self._close_movie_menu(resume=True)
        elif a == ir.OK and self._on_timeline():
            self.player.seek_to(self.seek_target)
            self._close_movie_menu(resume=True)
        elif a == ir.OK:
            item = self.MOVIE_MAIN[self.mm_index]
            if item == "Resume":
                self._close_movie_menu(resume=True)
            elif item == "Audio track":
                self.movie_menu = "audio"; self.mm_index = 0
                self._draw_tracklist("audio")
            elif item == "Subtitles":
                self.movie_menu = "subs"; self.mm_index = 0
                self._draw_tracklist("subs")
            elif item == "Stop":
                self._exit_movie(to_channels=True)

    def _audio_options(self):
        return self.player.audio_tracks()

    def _sub_options(self):
        # subtitle list plus an explicit "Off" entry
        return self.player.sub_tracks()

    def _act_movie_tracklist(self, a, kind):
        if kind == "audio":
            opts = self._audio_options()
            labels = [self._track_label(t) for t in opts]
        else:
            opts = self._sub_options()
            labels = ["Off"] + [self._track_label(t) for t in opts]
        n = max(1, len(labels))
        if a == ir.UP:
            self.mm_index = (self.mm_index - 1) % n
            self._draw_tracklist(kind)
        elif a == ir.DOWN:
            self.mm_index = (self.mm_index + 1) % n
            self._draw_tracklist(kind)
        elif a in (ir.BACK,):
            self.movie_menu = "main"; self.mm_index = 0
            self._draw_movie_menu()
        elif a == ir.OK:
            if kind == "audio":
                if opts:
                    t = opts[self.mm_index]
                    self.player.set_audio(t["id"])
                    self.movies.set_audio_lang(t.get("lang") or "")
                    self.player.osd_message("Audio: " + self._track_label(t))
            else:
                if self.mm_index == 0:
                    self.player.set_sub("no")
                    self.movies.set_sub_pref("", False)
                    self.player.osd_message("Subtitles off")
                else:
                    t = opts[self.mm_index - 1]
                    self.player.set_sub(t["id"])
                    self.movies.set_sub_pref(t.get("lang") or "", True)
                    self.player.osd_message("Subtitles: " + self._track_label(t))
            self.movie_menu = "main"; self.mm_index = 0
            self._draw_movie_menu()

    def _exit_movie(self, to_channels=True):
        # save resume position before stopping
        try:
            pos = self.player.time_pos()
            dur = self.player.duration()
            if self._movie_url:
                self.movies.save_position(self._movie_url, pos, dur)
        except Exception:
            pass
        self.movie_menu = None
        self._movie_url = None
        self.player.stop()
        self._acquire_display()
        # Series episodes go back to the episode list; movies to the movie
        # list; anything else to the home menu.
        if self.current_playlist and getattr(self.current_playlist,
                                             "is_series", False):
            self.screen_state = SCREEN_EPISODES
        elif to_channels:
            self.screen_state = SCREEN_CHANNELS
        else:
            self.screen_state = SCREEN_PLAYLISTS

    # -- movie OSD drawing (rendered by mpv over the paused frame) -------
    @staticmethod
    def _track_label(t):
        lang = (t.get("lang") or "").upper()
        title = t.get("title") or ""
        parts = [p for p in (lang, title) if p]
        return " - ".join(parts) if parts else ("Track %s" % t.get("id"))

    @staticmethod
    def _ass_escape(s):
        return s.replace("\\", "\\\\").replace("{", "(").replace("}", ")")

    def _ass_menu(self, title, items, sel):
        lines = [r"{\an5}{\fs42}{\b1}%s{\b0}" % self._ass_escape(title), r"{\fs34}"]
        # show at most 9 items, scrolled so the selection stays visible
        vis = 9
        start = 0
        if len(items) > vis:
            start = max(0, min(sel - vis // 2, len(items) - vis))
        if start > 0:
            lines.append(r"{\c&HA0A0A0&}" + "\u25b2" + r" %d more{\c&HFFFFFF&}" % start)
        for i, it in list(enumerate(items))[start:start + vis]:
            if i == sel:
                lines.append(r"{\c&H4CC85A&}> %s{\c&HFFFFFF&}"
                             % self._ass_escape(it))
            else:
                lines.append("  " + self._ass_escape(it))
        rest = len(items) - (start + vis)
        if len(items) > vis and rest > 0:
            lines.append(r"{\c&HA0A0A0&}" + "\u25bc" + r" %d more{\c&HFFFFFF&}" % rest)
        return r"\N".join(lines)

    def _draw_movie_menu(self):
        on_line = self._on_timeline()
        ass = self._ass_menu("Movie", self.MOVIE_MAIN,
                             -1 if on_line else self.mm_index)
        self.player.osd_show(ass)
        self._draw_timeline(on_line)

    # time line at the bottom of the screen, drawn in a 1280 x 720 space
    TL_RES = (1280, 720)
    TL_X0, TL_X1, TL_Y = 236, 1086, 660

    def _draw_timeline(self, selected):
        dur = self.player.duration() or 0
        cur = max(0.0, min(self.seek_target, dur) if dur else self.seek_target)
        frac = (cur / dur) if dur else 0.0
        x0, x1, y = self.TL_X0, self.TL_X1, self.TL_Y
        h = 10 if selected else 5            # thicker when selected
        xm = x0 + int((x1 - x0) * frac)
        hi = "&H4CC85A&" if selected else "&HE0E0E0&"
        shapes = (
            r"{\an7\pos(0,0)\bord0\shad0\p1\c&H707070&}"
            "m %d %d l %d %d l %d %d l %d %d"
            r"{\c%s}"
            "m %d %d l %d %d l %d %d l %d %d"
            r"{\c%s}"
            "m %d %d l %d %d l %d %d l %d %d"           # marker
            r"{\c%s}"
            "m 64 %d l 92 %d l 64 %d"                   # play icon
        ) % (x0, y - h, x1, y - h, x1, y + h, x0, y + h,
             hi, x0, y - h, xm, y - h, xm, y + h, x0, y + h,
             hi, xm - 3, y - h - 8, xm + 3, y - h - 8, xm + 3, y + h + 8,
             xm - 3, y + h + 8,
             hi, y - 15, y, y + 15)
        self.player.osd_show(shapes, overlay_id=2, res=self.TL_RES)
        col = r"{\c%s}" % hi
        self.player.osd_show(
            r"{\an6\pos(%d,%d)\fs30\bord2\shad0}%s%s"
            % (x0 - 16, y, col, _fmt_time(cur)),
            overlay_id=3, res=self.TL_RES)
        self.player.osd_show(
            r"{\an4\pos(%d,%d)\fs30\bord2\shad0}%s"
            % (x1 + 16, y, _fmt_time(dur)),
            overlay_id=4, res=self.TL_RES)
        if selected:
            self.player.osd_show(
                r"{\an5\pos(640,%d)\fs24\bord2\shad0}"
                "Left / Right to move, OK to jump" % (y + 42),
                overlay_id=5, res=self.TL_RES)
        else:
            self.player.osd_clear(5)

    def _draw_tracklist(self, kind):
        if kind == "audio":
            opts = self._audio_options()
            labels = [self._track_label(t) for t in opts]
            title = "Audio track"
            if not labels:
                labels = ["(only one track)"]
            # highlight current
        else:
            opts = self._sub_options()
            labels = ["Off"] + [self._track_label(t) for t in opts]
            title = "Subtitles"
        ass = self._ass_menu(title, labels, self.mm_index)
        for oid in (2, 3, 4, 5):
            self.player.osd_clear(oid)
        self.player.osd_show(ass)


    def go_home(self):
        self.thumbs.stop()
        self.player.stop()
        self._acquire_display()
        self.screen_state = SCREEN_PLAYLISTS
        self.menu_focus = True

    # -- power menu / standby -------------------------------------------
    def open_power_menu(self):
        self.thumbs.stop()
        self.player.stop()
        self._acquire_display()
        self.power_index = 0  # first row is "Power off"
        self._return_screen = (self.screen_state
                               if self.screen_state in (SCREEN_PLAYLISTS,
                                                        SCREEN_CHANNELS,
                                                        SCREEN_SERIES)
                               else SCREEN_PLAYLISTS)
        self.screen_state = SCREEN_POWER

    POWER_OPTIONS = ["Power off",
                     "Standby (screen off)",
                     "Add a remote",
                     "Wi-Fi setup",
                     "Remote access",
                     "Instructions",
                     "Cancel"]

    def _act_power(self, a):
        n = len(self.POWER_OPTIONS)
        if a == ir.UP:
            self.power_index = (self.power_index - 1) % n
        elif a == ir.DOWN:
            self.power_index = (self.power_index + 1) % n
        elif a in (ir.BACK, ir.HOME, ir.MENU):
            self.screen_state = self._return_screen
        elif a == ir.OK:
            choice = self.POWER_OPTIONS[self.power_index]
            if choice == "Add a remote":
                self.open_learn_remote()
            elif choice == "Wi-Fi setup":
                self.open_wifi_setup(reason="menu")
            elif choice == "Instructions":
                self.screen_state = SCREEN_HELP
            elif choice == "Remote access":
                self._open_remote_access()
            elif choice.startswith("Standby"):
                self.enter_standby()
            elif choice == "Power off":
                self.shutdown()
            else:
                self.screen_state = self._return_screen
        self._last_sig = None

    def enter_standby(self):
        self.player.stop()
        self.screen_state = SCREEN_STANDBY
        self._last_sig = None

    def _wake_from_standby(self):
        self._acquire_display()
        self.screen_state = SCREEN_PLAYLISTS
        self._last_sig = None
        self.notify("Welcome back", 2)

    def _show_image(self, path):
        """Draw a full-screen image (splash) right away. Returns True if shown."""
        try:
            if not self._display_active or not os.path.exists(path):
                return False
            img = pygame.image.load(path)
            img = pygame.transform.smoothscale(img, (self.W, self.H))
            self.surface.blit(img, (0, 0))
            pygame.display.flip()
            return True
        except Exception as e:
            print("splash failed: %s" % e, flush=True)
            return False

    def shutdown(self):
        self.player.stop()
        self._acquire_display()
        if not self._show_image(SPLASH_SHUTDOWN):
            self.notify("Shutting down...", 5)
            self._draw()
            if self._display_active:
                pygame.display.flip()
        self._shutting_down = True
        import subprocess
        try:
            subprocess.Popen(["sudo", "poweroff"])
        except Exception as e:
            print("poweroff failed: %s" % e, flush=True)

    # ==================================================================
    #  IR remote learning wizard
    # ==================================================================
    def open_learn_remote(self):
        """Start the learn-remote wizard. Captures raw IR so it works even
        when no remote currently controls the box."""
        self.thumbs.stop()
        self.player.stop()
        self._acquire_display()
        self._learn_return = (self.screen_state
                              if self.screen_state in (SCREEN_PLAYLISTS,)
                              else SCREEN_PLAYLISTS)
        self._learn_idx = 0
        self._learn_map = {}          # action -> (protocol, scancode)
        self._learn_msg = ""
        self._learn_done = False
        self._learner = ir.RemoteLearner(self.remote)
        self.remote.pause()           # don't let presses drive the UI
        if not self._learner.start():
            self.remote.resume()
            self.notify("Could not start IR capture", 4)
            return
        self._learner.flush()
        self.screen_state = SCREEN_LEARN
        self._last_sig = None

    def _learn_poll(self):
        """Called from the main loop while on the learn screen. Grabs the next
        captured press and advances the wizard."""
        if self.screen_state != SCREEN_LEARN or self._learn_done:
            return
        if getattr(self._learner, "keyboard_seen", None):
            # a USB remote (keyboard-type, e.g. air mouse) was pressed:
            # it works as it is, no learning needed
            self._cancel_learn()
            self.notify("This remote works as a keyboard - no setup needed. "
                        "Its buttons already control the box.", 8)
            return
        press = self._learner.next_press(timeout=0)
        if not press:
            return
        proto, scan = press
        action, label, keycode = ir.LEARN_BUTTONS_FULL[self._learn_idx]
        # reject a scancode already used for another button
        # Pressing the already-learned OK button skips this step (handy for
        # small remotes that lack some buttons, e.g. the Apple Remote).
        ok_entry = self._learn_map.get("ok")
        if ok_entry and scan == ok_entry[1]:
            self._learn_skip()
            return
        used = {s for (_p, s, _k) in self._learn_map.values()}
        if scan in used:
            self._learn_msg = "Already used - try a different button"
            self._last_sig = None
            return
        self._learn_map[action] = (proto, scan, keycode)
        self._learn_idx += 1
        self._learn_msg = ""
        if self._learn_idx >= len(ir.LEARN_BUTTONS_FULL):
            self._finish_learn()
        else:
            self._learner.flush()
        self._last_sig = None

    def _learn_skip(self):
        """Skip the current button (not all remotes have every key)."""
        if self.screen_state != SCREEN_LEARN:
            return
        self._learn_idx += 1
        self._learn_msg = ""
        if self._learn_idx >= len(ir.LEARN_BUTTONS_FULL):
            self._finish_learn()
        else:
            self._learner.flush()
        self._last_sig = None

    def _finish_learn(self):
        self._learn_done = True
        self._learner.stop()
        codes = {scan: action
                 for action, (_proto, scan, _key) in self._learn_map.items()}
        if not codes:
            self.remote.resume()
            self.notify("No buttons learned", 4)
            self.screen_state = self._learn_return
            self._last_sig = None
            return
        remotes = ir.load_learned()
        names = {r.get("name") for r in remotes}
        n = 1
        while "Remote %d" % n in names:
            n += 1
        remotes.append({"name": "Remote %d" % n, "codes": codes})
        try:
            ir.save_learned(remotes)
            ok = True
        except Exception as e:
            print("save remotes failed: %s" % e, flush=True)
            ok = False
        self.remote.reload_learned()
        self.remote.resume()
        self.notify("Remote saved" if ok else "Could not save remote", 4)
        # After learning, if there is no network, go straight to Wi-Fi setup.
        if not iptv_net.has_network():
            self.open_wifi_setup(reason="no-network")
        else:
            self.screen_state = self._learn_return
        self._last_sig = None

    def _cancel_learn(self):
        try:
            self._learner.stop()
        except Exception:
            pass
        # restore the saved keymap + its protocols (we had enabled "all")
        try:
            iptv_net.load_keymap_live()
        except Exception:
            pass
        self.remote.resume()
        self.screen_state = getattr(self, "_learn_return", SCREEN_PLAYLISTS)
        self._last_sig = None

    # ==================================================================
    #  Wi-Fi setup wizard
    # ==================================================================
    def open_wifi_setup(self, reason=""):
        self.thumbs.stop()
        self.player.stop()
        self._acquire_display()
        self._wifi_return = (self.screen_state
                             if self.screen_state in (SCREEN_PLAYLISTS,)
                             else SCREEN_PLAYLISTS)
        self._wifi_networks = []
        self._wifi_index = 0
        self._wifi_ssid = ""
        self._wifi_secured = True
        self._wifi_scanning = True
        self._wifi_scan_result = None
        self.screen_state = SCREEN_WIFI_LIST
        self._last_sig = None
        self._start_wifi_scan()

    def _start_wifi_scan(self):
        self._wifi_scanning = True
        self._wifi_scan_result = None
        self._last_sig = None

        def worker():
            nets = iptv_net.scan_wifi(rescan=True)
            saved = iptv_net.saved_ssids()
            for npt in nets:
                npt["saved"] = npt["ssid"] in saved
            self._wifi_scan_result = nets
        threading.Thread(target=worker, daemon=True).start()

    def _wifi_poll(self):
        """Pick up a finished background scan/connect from the main loop."""
        if self.screen_state == SCREEN_WIFI_LIST and self._wifi_scanning \
                and self._wifi_scan_result is not None:
            self._wifi_networks = self._wifi_scan_result
            self._wifi_scan_result = None
            self._wifi_scanning = False
            self._wifi_index = 0
            self._last_sig = None
        if self.screen_state == SCREEN_WIFI_CONNECT \
                and getattr(self, "_wifi_connect_result", None) is not None:
            ok, msg = self._wifi_connect_result
            self._wifi_connect_result = None
            self._wifi_connecting = False
            if ok:
                self._wifi_status = "Connected!"
                self.notify("Wi-Fi connected", 3)
                # done - leave setup
                self.screen_state = getattr(self, "_wifi_return",
                                            SCREEN_PLAYLISTS)
            else:
                self._wifi_status = msg or "Could not connect"
            self._last_sig = None

    WIFI_LIST_EXTRA = ["Rescan", "Back"]

    def _act_wifi_list(self, a):
        if self._wifi_scanning:
            if a in (ir.BACK,):
                self.screen_state = getattr(self, "_wifi_return",
                                            SCREEN_PLAYLISTS)
                self._last_sig = None
            return
        total = len(self._wifi_networks) + len(self.WIFI_LIST_EXTRA)
        if a == ir.UP:
            self._wifi_index = (self._wifi_index - 1) % total
            self._last_sig = None
        elif a == ir.DOWN:
            self._wifi_index = (self._wifi_index + 1) % total
            self._last_sig = None
        elif a in (ir.BACK,):
            self.screen_state = getattr(self, "_wifi_return", SCREEN_PLAYLISTS)
            self._last_sig = None
        elif a == ir.OK:
            if self._wifi_index < len(self._wifi_networks):
                net = self._wifi_networks[self._wifi_index]
                self._wifi_ssid = net["ssid"]
                self._wifi_secured = net["secured"]
                if net.get("saved"):
                    self._begin_wifi_connect(use_saved=True)
                elif not net["secured"]:
                    self._begin_wifi_connect(password="")
                else:
                    self._open_wifi_keyboard()
            else:
                extra = self._wifi_index - len(self._wifi_networks)
                if self.WIFI_LIST_EXTRA[extra] == "Rescan":
                    self._start_wifi_scan()
                else:
                    self.screen_state = getattr(self, "_wifi_return",
                                                SCREEN_PLAYLISTS)
                    self._last_sig = None

    # -- on-screen keyboard (QWERTY) ------------------------------------
    _KB_LOWER = [
        list("1234567890"),
        list("qwertyuiop"),
        list("asdfghjkl"),
        list("zxcvbnm"),
        ["SHIFT", "SYM", "SPACE", "DEL", "DONE"],
    ]
    _KB_UPPER = [
        list("1234567890"),
        list("QWERTYUIOP"),
        list("ASDFGHJKL"),
        list("ZXCVBNM"),
        ["SHIFT", "SYM", "SPACE", "DEL", "DONE"],
    ]
    _KB_SYM = [
        list("!@#$%^&*()"),
        list("-_=+[]{}"),
        list(";:'\",.<>"),
        list("/?\\|`~"),
        ["abc", "SPACE", "DEL", "DONE"],
    ]

    # layouts for searching / naming: with the Norwegian letters
    _KBT_LOWER = [
        list("1234567890"),
        list("qwertyuiop\u00e5"),
        list("asdfghjkl\u00f8\u00e6"),
        list("zxcvbnm,.-"),
        ["SHIFT", "SYM", "SPACE", "DEL", "DONE"],
    ]
    _KBT_UPPER = [
        list("1234567890"),
        list("QWERTYUIOP\u00c5"),
        list("ASDFGHJKL\u00d8\u00c6"),
        list("ZXCVBNM,.-"),
        ["SHIFT", "SYM", "SPACE", "DEL", "DONE"],
    ]

    def _kb_layout(self, text=False):
        if self._kb_mode == "sym":
            return self._KB_SYM
        if self._kb_mode == "upper":
            return self._KBT_UPPER if text else self._KB_UPPER
        return self._KBT_LOWER if text else self._KB_LOWER

    def _kb_reset(self, mode="lower"):
        self._kb_mode = mode
        self._kb_row = 0
        self._kb_col = 0

    def _kb_key(self, key, text, maxlen=60, autoshift=False):
        """Apply one pressed key to `text`. Returns (text, done)."""
        if key == "SHIFT":
            self._kb_reset("lower" if self._kb_mode == "upper" else "upper")
        elif key == "SYM":
            self._kb_reset("sym")
        elif key == "abc":
            self._kb_reset("lower")
        elif key == "SPACE":
            text += " "
        elif key == "DEL":
            text = text[:-1]
        elif key == "DONE":
            return text, True
        else:
            text += key
            if autoshift and self._kb_mode == "upper":
                self._kb_mode = "lower"
        return text[:maxlen], False

    def _kb_move(self, a, rows):
        """Arrow keys on the keyboard grid. True when `a` was an arrow."""
        self._kb_row = min(self._kb_row, len(rows) - 1)
        self._kb_col = min(self._kb_col, len(rows[self._kb_row]) - 1)
        if a == ir.UP:
            self._kb_row = (self._kb_row - 1) % len(rows)
        elif a == ir.DOWN:
            self._kb_row = (self._kb_row + 1) % len(rows)
        elif a == ir.LEFT:
            self._kb_col = (self._kb_col - 1) % len(rows[self._kb_row])
        elif a == ir.RIGHT:
            self._kb_col = (self._kb_col + 1) % len(rows[self._kb_row])
        else:
            return False
        self._kb_col = min(self._kb_col, len(rows[self._kb_row]) - 1)
        return True

    def _draw_kb_grid(self, rows, left, top, width, kh, font, active=True):
        """The keyboard keys; the selected one is highlighted when active."""
        for r, row in enumerate(rows):
            n = len(row)
            cw = width // max(1, n)
            for c, key in enumerate(row):
                x = left + c * cw
                y = top + r * kh
                selected = active and r == self._kb_row and c == self._kb_col
                pygame.draw.rect(self.surface, SELECT if selected else PANEL,
                                 (x + 4, y + 4, cw - 8, kh - 10),
                                 border_radius=8)
                lbl = {"SPACE": "space", "DEL": "\u232b", "DONE": "Done",
                       "SHIFT": "\u21e7", "SYM": "123#", "abc": "abc"}.get(
                           key, key)
                t = font.render(lbl, True, SELECT_TEXT if selected else TEXT)
                self.surface.blit(t, (x + cw // 2 - t.get_width() // 2,
                                      y + (kh - 10) // 2 - t.get_height() // 2 + 4))

    def _open_wifi_keyboard(self):
        self._wifi_password = ""
        self._kb_mode = "lower"
        self._kb_row = 0
        self._kb_col = 0
        self._kb_show = False
        self.screen_state = SCREEN_WIFI_KEYBOARD
        self._last_sig = None

    def _act_wifi_keyboard(self, a):
        rows = self._kb_layout()
        self._kb_row = min(self._kb_row, len(rows) - 1)
        row = rows[self._kb_row]
        self._kb_col = min(self._kb_col, len(row) - 1)
        if a == ir.UP:
            self._kb_row = (self._kb_row - 1) % len(rows)
            self._kb_col = min(self._kb_col, len(rows[self._kb_row]) - 1)
        elif a == ir.DOWN:
            self._kb_row = (self._kb_row + 1) % len(rows)
            self._kb_col = min(self._kb_col, len(rows[self._kb_row]) - 1)
        elif a == ir.LEFT:
            self._kb_col = (self._kb_col - 1) % len(row)
        elif a == ir.RIGHT:
            self._kb_col = (self._kb_col + 1) % len(row)
        elif a == ir.BACK:
            # Back = delete a character (quick), or leave if empty
            if self._wifi_password:
                self._wifi_password = self._wifi_password[:-1]
            else:
                self.screen_state = SCREEN_WIFI_LIST
        elif a == ir.OK:
            self._kb_press(row[self._kb_col])
        self._last_sig = None

    def _kb_press(self, key):
        if key == "SHIFT":
            self._kb_mode = "lower" if self._kb_mode == "upper" else "upper"
            self._kb_row = 0
            self._kb_col = 0
        elif key in ("SYM",):
            self._kb_mode = "sym"
            self._kb_row = 0
            self._kb_col = 0
        elif key == "abc":
            self._kb_mode = "lower"
            self._kb_row = 0
            self._kb_col = 0
        elif key == "SPACE":
            self._wifi_password += " "
        elif key == "DEL":
            self._wifi_password = self._wifi_password[:-1]
        elif key == "DONE":
            self._begin_wifi_connect(password=self._wifi_password)
        else:
            self._wifi_password += key

    # -- text entry (list filter, name of a new category) ----------------
    def _open_text_entry(self, title, text, on_done, on_cancel, caps=False,
                         hint="Arrows to move  -  OK to type  -  Back to delete  -  "
                              "pick Done when finished", maxlen=40):
        self._te = {"title": title, "text": text, "done": on_done,
                    "cancel": on_cancel, "hint": hint, "maxlen": maxlen,
                    "auto": caps}
        self._kb_reset("upper" if caps else "lower")
        self.screen_state = SCREEN_TEXT
        self._last_sig = None

    def _act_text_entry(self, a):
        te = self._te
        if te is None:
            self.screen_state = SCREEN_PLAYLISTS
            return
        rows = self._kb_layout(True)
        if self._kb_move(a, rows):
            pass
        elif a == ir.BACK:
            if te["text"]:
                te["text"] = te["text"][:-1]
            else:
                te["cancel"]()
        elif a == ir.OK:
            key = rows[self._kb_row][self._kb_col]
            te["text"], done = self._kb_key(key, te["text"], te["maxlen"],
                                            autoshift=te["auto"])
            if done:
                te["done"](te["text"].strip())
        self._last_sig = None

    def _draw_text_entry(self):
        te = self._te or {"title": "", "text": "", "hint": ""}
        self._draw_header(te["title"])
        fld_y = int(self.H * 0.2)
        pygame.draw.rect(self.surface, PANEL,
                         (int(self.W * 0.06), fld_y, int(self.W * 0.88),
                          int(self.H * 0.09)), border_radius=10)
        t = self._fit(self.f_item, te["text"] + "_", TEXT, self.W * 0.82)
        self.surface.blit(t, (int(self.W * 0.08), fld_y + int(self.H * 0.015)))
        self._draw_kb_grid(self._kb_layout(True), int(self.W * 0.06),
                           int(self.H * 0.34), int(self.W * 0.88),
                           int(self.H * 0.11), self.f_item)
        self._draw_hint(te["hint"])

    # -- list filter (bar above the Live / Movies / Series pages) --------
    def _vis(self, sec, names):
        """Positions in `names` that match this section's filter."""
        words = self._flt[sec].casefold().split()
        if not words:
            return list(range(len(names)))
        return [i for i, n in enumerate(names)
                if all(w in str(n).casefold() for w in words)]

    def _flt_reset_sel(self):
        self.live_sel = self.series_index = 0
        if self.folder_root is None:
            self.ch_index = 0

    def _flt_act(self, sec, a, n, total):
        """Keys while the filter bar has the focus. True when `a` was used.
        n = how many items pass the filter, total = how many there are."""
        if total == 0:
            self._flt_focus = False
            return False
        if n == 0 and self._flt[sec]:
            self._flt_focus = True        # nothing left to select
        if not self._flt_focus:
            return False
        if a == ir.DOWN and n:
            self._flt_focus = False
        elif a == ir.OK:
            def done(text):
                self._flt[sec] = text
                self._flt_reset_sel()
                self._flt_focus = True
                self.screen_state = (SCREEN_PLAYLISTS if sec == "live" else
                                     SCREEN_SERIES if sec == "series" else
                                     SCREEN_CHANNELS)
                self._last_sig = None

            def cancel():
                self.screen_state = (SCREEN_PLAYLISTS if sec == "live" else
                                     SCREEN_SERIES if sec == "series" else
                                     SCREEN_CHANNELS)
                self._last_sig = None
            self._open_text_entry("Filter %s" % SECTION_LABELS[sec].lower(),
                                  self._flt[sec], done, cancel)
        elif a == ir.BACK and self._flt[sec]:
            self._flt[sec] = ""
            self._flt_reset_sel()
            self._flt_focus = False
        elif a in (ir.BACK, ir.LEFT):
            self._flt_focus = False
            self.menu_focus = True
        elif a == ir.MENU:
            self._open_search()
        self._last_sig = None
        return True

    def _draw_filter_bar(self, left, width, text, focus):
        h = int(self.H * 0.07)
        y = int(self.H * 0.025)
        x = left + int(self.W * 0.03)
        w = int(width * 0.94)
        pygame.draw.rect(self.surface, SELECT if focus else PANEL,
                         (x, y, w, h), border_radius=12)
        col = SELECT_TEXT if focus else TEXT
        self._draw_search_icon(x + int(h * 0.55), y + h // 2, int(h * 0.26),
                               col)
        label = ("Filter: " + text) if text else "Filter  (press OK to type)"
        t = self._fit(self.f_small, label, col if text else
                      (SELECT_TEXT if focus else DIM), w - h * 2)
        self.surface.blit(t, (x + int(h * 1.1), y + h // 2 - t.get_height() // 2))
        if text:
            c = self._fit(self.f_hint, "Back clears",
                          SELECT_TEXT if focus else DIM, w * 0.2)
            self.surface.blit(c, (x + w - c.get_width() - 20,
                                  y + h // 2 - c.get_height() // 2))

    def _draw_search_icon(self, cx, cy, r, color):
        """A small magnifying glass."""
        w = max(2, r // 4)
        c = (cx - r // 3, cy - r // 3)
        pygame.draw.circle(self.surface, color, c, r, w)
        d = int(r * 0.7)
        pygame.draw.line(self.surface, color, (c[0] + d, c[1] + d),
                         (cx + r, cy + r), w + 1)

    # -- search everything on the TV -------------------------------------
    def _open_search(self):
        self.menu_focus = False
        self.menu_search = False
        self.menu_prof = None
        self._flt_focus = False
        self._kb_reset("lower")
        self._sr = {"text": "", "zone": "kb", "res": [], "sel": 0,
                    "index": self._search_index()}
        self.screen_state = SCREEN_SEARCH
        self._last_sig = None

    def _close_search(self):
        self.screen_state = SCREEN_PLAYLISTS
        self.menu_focus = True
        self.menu_search = True
        self._enter_section()
        self._last_sig = None

    def _search_index(self):
        """Lower-cased names of everything that can be searched, built once
        when the search opens (a keystroke is then only a quick scan)."""
        live, movies, series, seen = [], [], [], set()
        for pi, pl in enumerate(self.cfg.playlists):
            if getattr(pl, "is_movies", False):
                movies += [(c.name.casefold(), pi, ci, c)
                           for ci, c in enumerate(pl.channels)]
            elif getattr(pl, "is_series", False):
                series += [(se["name"].casefold(), pi, ci, se)
                           for ci, se in enumerate(pl.series)]
            else:
                for ci, c in enumerate(pl.channels):
                    if c.url not in seen:
                        seen.add(c.url)
                        live.append((c.name.casefold(), pi, ci, c))
        # TV guide: guide channel -> first live channel that uses it
        guide, joined = {}, {}
        progs = getattr(self.epg, "programmes", {}) or {}
        for _n, pi, ci, c in live:
            try:
                cid = self.epg._resolve(c.tvg_id, c.name)
            except Exception:
                cid = None
            if cid and cid in progs and cid not in guide:
                guide[cid] = (pi, ci, c)
                joined[cid] = "\n".join(p[2].casefold() for p in progs[cid])
        return {"live": live, "movies": movies, "series": series,
                "guide": guide, "joined": joined}

    @staticmethod
    def _when(start, stop=None):
        now = time.time()
        if start <= now:
            return "Now" + (" (until %s)" % time.strftime(
                "%H:%M", time.localtime(stop)) if stop else "")
        t, n = time.localtime(start), time.localtime(now)
        day0 = time.mktime((n.tm_year, n.tm_mon, n.tm_mday, 0, 0, 0, 0, 0, -1))
        days = int((start - day0) // 86400)
        label = ("Today" if days <= 0 else "Tomorrow" if days == 1 else
                 time.strftime("%a %d %b", t))
        return "%s %s" % (label, time.strftime("%H:%M", t))

    def _search_results(self, text):
        words = text.casefold().split()
        if not words:
            return []
        idx = self._sr["index"]
        pls = self.cfg.playlists
        out = []

        def scan(items, kind, tag, limit):
            k = 0
            for name, pi, ci, obj in items:
                if all(w in name for w in words):
                    title = obj.name if kind != "series" else obj["name"]
                    sub = tag if kind != "live" else "Live  -  " + \
                        pls[pi].display_name
                    out.append({"kind": kind, "title": title, "sub": sub,
                                "pi": pi, "ci": ci, "ch": obj})
                    k += 1
                    if k >= limit:
                        break
        scan(idx["live"], "live", "Live", 15)
        now = time.time()
        hits = []
        progs = getattr(self.epg, "programmes", {}) or {}
        for cid, (pi, ci, c) in idx["guide"].items():
            if not all(w in idx["joined"][cid] for w in words):
                continue
            for start, stop, title in progs.get(cid, ()):
                if stop > now and all(w in title.casefold() for w in words):
                    hits.append((start, stop, title, pi, ci, c))
        hits.sort(key=lambda h: h[0])
        for start, stop, title, pi, ci, c in hits[:40]:
            out.append({"kind": "epg", "title": title,
                        "sub": "%s  -  %s" % (self._when(start, stop), c.name),
                        "pi": pi, "ci": ci, "ch": c})
        scan(idx["movies"], "movie", "Movie", 15)
        scan(idx["series"], "series", "Series", 15)
        return out

    def _act_search(self, a):
        sr = self._sr
        if sr is None:
            self.screen_state = SCREEN_PLAYLISTS
            return
        if a == ir.HOME:
            self.go_home()
            return
        res = sr["res"]
        if sr["zone"] == "res":
            if a == ir.UP:
                sr["sel"] = (sr["sel"] - 1) % len(res)
            elif a == ir.DOWN:
                sr["sel"] = (sr["sel"] + 1) % len(res)
            elif a in (ir.LEFT, ir.BACK):
                sr["zone"] = "kb"
            elif a == ir.OK:
                self._search_open(res[sr["sel"]])
            elif a == ir.MENU:
                self._search_add(res[sr["sel"]])
            self._last_sig = None
            return
        rows = self._kb_layout(True)
        if a == ir.RIGHT and res and \
                self._kb_col >= len(rows[min(self._kb_row, len(rows) - 1)]) - 1:
            sr["zone"] = "res"
        elif self._kb_move(a, rows):
            pass
        elif a == ir.BACK:
            if sr["text"]:
                sr["text"] = sr["text"][:-1]
                sr["res"] = self._search_results(sr["text"])
                sr["sel"] = 0
            else:
                self._close_search()
        elif a == ir.OK:
            key = rows[self._kb_row][self._kb_col]
            sr["text"], done = self._kb_key(key, sr["text"], 40)
            if done:
                if res:
                    sr["zone"] = "res"
            else:
                sr["res"] = self._search_results(sr["text"])
                sr["sel"] = 0
        self._last_sig = None

    def _search_open(self, r):
        pls = self.cfg.playlists
        if r["pi"] >= len(pls):
            return
        pl = pls[r["pi"]]
        self.folder_root = None
        self._folder_loading = None
        self.menu_focus = False
        self._flt_focus = False
        if r["kind"] in ("live", "epg"):
            self.section = "live"
            self.current_playlist = pl
            self.pl_index = r["pi"]
            self.show_thumbs = self._is_live_category()
            self.ch_index = r["ci"]
            self.screen_state = SCREEN_CHANNELS
            self._grid_play = None
            self.play_channel(r["ci"])
        elif r["kind"] == "movie":
            self.section = "movies"
            self._flt["movies"] = ""
            self.current_playlist = pl
            self.pl_index = r["pi"]
            self.show_thumbs = False
            self.ch_index = len(pl.folders) + r["ci"]
            self.screen_state = SCREEN_CHANNELS
            self._open_info(r["ci"])
        else:
            self.section = "series"
            self._flt["series"] = ""
            self.current_playlist = pl
            self.pl_index = r["pi"]
            self.series_index = r["ci"]
            self.screen_state = SCREEN_SERIES
            self._open_series_info(r["ci"])
        self._save_ui_state()
        self._last_sig = None

    def _search_add(self, r):
        if r["kind"] not in ("live", "epg"):
            self.notify("Only channels can be added to a category", 3)
            return
        self._open_addcat(r["ch"], SCREEN_SEARCH)

    def _draw_search(self):
        sr = self._sr or {"text": "", "res": [], "sel": 0, "zone": "kb"}
        self._draw_header("Search")
        W, H = self.W, self.H
        left = int(W * 0.06)
        fy, fh = int(H * 0.15), int(H * 0.08)
        pygame.draw.rect(self.surface, PANEL,
                         (left, fy, int(W * 0.88), fh), border_radius=10)
        self._draw_search_icon(left + int(fh * 0.55), fy + fh // 2,
                               int(fh * 0.26), DIM)
        txt = sr["text"] + "_" if sr["zone"] == "kb" else sr["text"]
        t = self._fit(self.f_item, txt if sr["text"] or sr["zone"] == "kb"
                      else "", TEXT, W * 0.6)
        self.surface.blit(t, (left + int(fh * 1.1),
                              fy + fh // 2 - t.get_height() // 2))
        if sr["text"]:
            n = len(sr["res"])
            c = self.f_hint.render("%d result%s" % (n, "" if n == 1 else "s"),
                                   True, DIM)
            self.surface.blit(c, (left + int(W * 0.88) - c.get_width() - 20,
                                  fy + fh // 2 - c.get_height() // 2))
        kw = int(W * 0.50)
        self._draw_kb_grid(self._kb_layout(True), left, int(H * 0.27), kw,
                           int(H * 0.095), self.f_small,
                           active=sr["zone"] == "kb")
        # results
        rx, rw = left + kw + int(W * 0.03), int(W * 0.88) - kw - int(W * 0.03)
        top, row_h = int(H * 0.27), int(H * 0.095)
        res = sr["res"]
        if not res:
            msg = ("Type to search channels, the TV guide, movies and series"
                   if not sr["text"] else "Nothing found")
            m = self._fit(self.f_small, msg, DIM, rw)
            self.surface.blit(m, (rx, top + 8))
        visible = max(1, int(H * 0.60 // row_h))
        sel = min(sr["sel"], max(0, len(res) - 1))
        start = max(0, min(sel - visible // 2, max(0, len(res) - visible)))
        for row, i in enumerate(range(start, min(start + visible, len(res)))):
            r = res[i]
            y = top + row * row_h
            on = sr["zone"] == "res" and i == sel
            pygame.draw.rect(self.surface, SELECT if on else PANEL,
                             (rx, y + 2, rw, row_h - 8), border_radius=10)
            t1 = self._fit(self.f_small, r["title"],
                           SELECT_TEXT if on else TEXT, rw - 28)
            t2 = self._fit(self.f_hint, r["sub"],
                           SELECT_TEXT if on else DIM, rw - 28)
            gap = (row_h - 8 - t1.get_height() - t2.get_height()) // 2
            self.surface.blit(t1, (rx + 14, y + 2 + max(1, gap)))
            self.surface.blit(t2, (rx + 14, y + 2 + max(1, gap) + t1.get_height()))
        if sr["zone"] == "res":
            self._draw_hint("OK to open  -  Menu adds a channel to a category"
                            "  -  Back to the keyboard")
        else:
            self._draw_hint("OK to type  -  Right for the results  -  "
                            "Back to delete  -  Done jumps to the results")

    # -- add a channel to a live category --------------------------------
    def _open_addcat(self, ch, back):
        labels, seen = [], set()
        for i in self._live_cats():
            nm = self.cfg.playlists[i].display_name
            if nm.casefold() not in seen:
                seen.add(nm.casefold())
                labels.append(nm)
        self._ac = {"ch": ch, "labels": labels, "sel": 0, "back": back}
        self.screen_state = SCREEN_ADDCAT
        self._last_sig = None

    def _act_addcat(self, a):
        ac = self._ac
        if ac is None:
            self.screen_state = SCREEN_PLAYLISTS
            return
        n = len(ac["labels"]) + 1             # first row: a new category
        if a == ir.UP:
            ac["sel"] = (ac["sel"] - 1) % n
        elif a == ir.DOWN:
            ac["sel"] = (ac["sel"] + 1) % n
        elif a in (ir.BACK, ir.LEFT):
            self.screen_state = ac["back"]
        elif a == ir.OK:
            if ac["sel"] == 0:
                def done(text):
                    if text:
                        self._add_to_category(ac["ch"], text)
                    else:
                        self.screen_state = SCREEN_ADDCAT

                def cancel():
                    self.screen_state = SCREEN_ADDCAT
                    self._last_sig = None
                self._open_text_entry(
                    "Name of the new category", "", done, cancel, caps=True,
                    hint="If a category with this name exists, the channel is "
                         "added to it  -  Done to save")
            else:
                self._add_to_category(ac["ch"], ac["labels"][ac["sel"] - 1])
        self._last_sig = None

    def _add_to_category(self, ch, label):
        """Put one channel in the live category `label`: added to the category
        when it exists (the same name, or the same short name), else a new
        category is created."""
        label = " ".join(label.split())
        low = label.casefold()
        back = self._ac["back"] if self._ac else SCREEN_PLAYLISTS
        fixed = {pl.display_name.casefold() for pl in self.cfg.playlists
                 if getattr(pl, "is_movies", False)
                 or getattr(pl, "is_series", False)}
        if low in fixed or low in ("movies", "series"):
            self.notify("Choose another name", 3)
            self.screen_state = SCREEN_ADDCAT
            return
        try:
            from iptv_web import build_config_yaml
            data = iptv_profiles.read_config_data()
            pls = data.setdefault("playlists", [])
            target = None
            for p in pls:
                if p.get("is_movies") or p.get("is_series"):
                    continue
                names = {str(p.get("alias") or "").strip().casefold(),
                         str(p.get("name") or "").strip().casefold()}
                if low in names:
                    target = p
                    break
            entry = {"name": ch.name, "url": ch.url}
            if ch.logo:
                entry["logo"] = ch.logo
            if ch.tvg_id:
                entry["tvg_id"] = ch.tvg_id
            have = {c.url for pl in self.cfg.playlists
                    if pl.display_name.casefold() == low
                    for c in pl.channels}
            if ch.url in have:
                self.notify("%s is already in %s" % (ch.name, label), 4)
            else:
                if target is None:
                    pls.append({"name": label, "channels": [entry]})
                else:
                    target.setdefault("channels", []).append(entry)
                iptv_profiles.write_config_text(build_config_yaml(data))
                self.cfg = load_config()
                self._schedule_epg_rebuild()
                self.notify("Added %s to %s" % (ch.name, label), 4)
        except Exception as e:
            self.notify("Could not save: %s" % e, 5)
        self.screen_state = back
        if back == SCREEN_SEARCH and self._sr is not None:
            self._sr["index"] = self._search_index()
            self._sr["res"] = self._search_results(self._sr["text"])
        self._last_sig = None

    def _draw_addcat(self):
        ac = self._ac or {"ch": None, "labels": [], "sel": 0}
        name = ac["ch"].name if ac["ch"] else ""
        self._draw_list("Add %s to a category" % name,
                        ["+  New category..."] + ac["labels"], ac["sel"],
                        "OK to add  -  Back to cancel")

    # -- connecting -----------------------------------------------------
    def _begin_wifi_connect(self, password=None, use_saved=False):
        self._wifi_connecting = True
        self._wifi_connect_result = None
        self._wifi_status = "Connecting to %s ..." % self._wifi_ssid
        self.screen_state = SCREEN_WIFI_CONNECT
        self._last_sig = None
        ssid = self._wifi_ssid

        def worker():
            if use_saved:
                ok, msg = iptv_net.connect_saved(ssid)
                if not ok:
                    # saved profile failed - fall through to asking password
                    ok, msg = (False, msg)
            else:
                ok, msg = iptv_net.connect_wifi(ssid, password)
            self._wifi_connect_result = (ok, msg)
        threading.Thread(target=worker, daemon=True).start()

    def _act_wifi_connect(self, a):
        if self._wifi_connecting:
            return  # ignore input while connecting
        # result shown: OK/Back to retry or go back
        if a in (ir.OK, ir.BACK):
            if self._wifi_secured:
                self._open_wifi_keyboard()
            else:
                self.screen_state = SCREEN_WIFI_LIST
                self._start_wifi_scan()
            self._last_sig = None

    def reload_config(self):
        """Re-read config.yaml (after the web editor saved it)."""
        self.player.stop()
        self._acquire_display()
        try:
            self.cfg = load_config()
        except Exception as e:
            self.notify("Config error: %s" % e, 5)
            return
        set_theme(self.cfg.theme)
        self._load_fonts()
        self.epg = EPG(self.cfg.epg_sources, self.cfg.epg_refresh_hours)
        self.pl_index = 0
        self.ch_index = 0
        self.current_playlist = None
        self.current_channel = None
        self.screen_state = SCREEN_PLAYLISTS
        self.menu_focus = False
        self.live_sel = 0
        self._enter_section()
        self.notify("Settings updated", 3)
        # rebuild the automatic EPG mapping only if the channels changed
        # (single background job, never several at once)
        self._schedule_epg_rebuild()
        self._precache_folders()

    def open_playlist(self, idx):
        # Stop any thumbnail scan from the previous category so it doesn't keep
        # running in the background (and block the new category's scan).
        self.thumbs.stop()
        self.current_playlist = self.cfg.playlists[idx]
        self.folder_root = None
        self._folder_loading = None
        self._grid_play = None
        self.ch_index = 0
        self.show_thumbs = self._is_live_category()   # live: picture grid
        self.scan_menu = False
        self._thumb_surfaces = {}
        if getattr(self.current_playlist, "is_series", False):
            self.series_index = 0
            self.screen_state = SCREEN_SERIES
        else:
            self.screen_state = SCREEN_CHANNELS
            if self.show_thumbs and self.current_playlist.channels:
                # live category: refresh only old / missing pictures
                self._start_thumb_scan(force=False, quiet=True)

    def _is_live_category(self):
        pl = self.current_playlist
        return bool(pl and not pl.is_movies
                    and not getattr(pl, "is_series", False))

    def _thumbs_ready_ratio(self):
        chans = self.current_playlist.channels
        if not chans:
            return 0.0
        have = sum(1 for c in chans if iptv_thumbs.has_thumb(c.url))
        return have / len(chans)

    # ==================================================================
    #  Simple mode: boot straight into a fixed list of live channels
    # ==================================================================
    @staticmethod
    def _ass(s):
        return (str(s).replace("\\", "/").replace("{", "(").replace("}", ")")
                .replace("\n", " "))

    def _simple_chans(self):
        return self.cfg.simple_channels

    def _simple_groups(self):
        """The list as the viewer sees it: every channel / movie is one item,
        and all episodes of one added season together are one item."""
        groups = []
        key = lambda c: ":".join(c.gid.split(":")[:2]) if c.gid else ""
        for i, c in enumerate(self._simple_chans()):
            if groups and key(c) and key(self._simple_chans()[groups[-1][0]]) == key(c):
                groups[-1].append(i)
            else:
                groups.append([i])
        return groups

    def _simple_group_no(self, idx):
        for g, members in enumerate(self._simple_groups()):
            if idx in members:
                return g
        return 0

    def _simple_entry(self, g):
        """Channel index to start for item g: a season continues with the
        episode in progress, else the first one not watched yet."""
        members = self._simple_groups()[g % len(self._simple_groups())]
        if len(members) == 1:
            return members[0]
        chans = self._simple_chans()
        last = self._ui_state_read().get("simple_last")
        for i in members:
            if chans[i].url == last:
                return i
        for i in members:
            if self.movies.get_position(chans[i].url):
                return i
        for i in members:
            if not self.movies.is_watched(chans[i].url):
                return i
        return members[0]

    def _simple_last_index(self):
        last = self._ui_state_read().get("simple_last")
        for i, c in enumerate(self._simple_chans()):
            if c.url == last:
                return i
        return 0

    def _simple_set_msg(self, text, retry=0.0):
        self.simple_msg = text
        self._simple_retry_at = time.time() + retry if retry else 0.0
        if self.screen_state != SCREEN_SIMPLE_MSG:
            self.thumbs.stop()
            if self.player.is_running():
                self.player.stop()
            self._acquire_display()
            self.screen_state = SCREEN_SIMPLE_MSG
        self._last_sig = None

    def _simple_start(self, idx=None, auto=False, keep_fail=False):
        """Play a channel of the simple-mode list (the last watched one when
        no index is given)."""
        chans = self._simple_chans()
        if not chans:
            return
        if self.screen_state == SCREEN_PLAYING and self.is_movie_playing() \
                and self.player.is_running():
            self._save_movie_position()          # keep the place in the movie
        if iptv_profiles.ACTIVE != iptv_profiles.DEFAULT:
            iptv_profiles.ACTIVE = iptv_profiles.DEFAULT   # box-wide mode
            self._apply_profile()
            return
        if not self._simple_net_ok:
            self._simple_set_msg("Waiting for the network...", retry=3)
            return
        now = time.time()
        n = len(chans)
        if idx is None:
            idx = self._simple_last_index()
        if auto and now - self._simple_started_at < 20:
            # the stream keeps dying right after it starts: try the next one
            self._simple_fail += 1
            if self._simple_fail >= 2 * n:
                self._simple_fail = 0
                self._simple_set_msg("No channel is working right now.\n"
                                     "Trying again in a moment...", retry=30)
                return
            if self._simple_fail >= 2:
                idx = (self.ch_index + 1) % n
        elif not auto and not keep_fail:
            self._simple_fail = 0
        idx %= n
        from iptv_config import Playlist
        pl = Playlist("Simple")
        pl.channels = list(chans)
        is_media = getattr(chans[idx], "kind", "live") == "movie"
        pl.is_movies = is_media        # movies/episodes: resume, saved place
        self.current_playlist = pl
        self.show_thumbs = False
        self._grid_play = None
        self.ch_index = idx
        self._simple_pending = None
        self._simple_started_at = now
        self._idle_tries = 0
        self._idle_since = 0
        if is_media:
            self._movie_url = None
            self.current_channel = chans[idx]
            self._episode_return = SCREEN_CHANNELS
            rec = self.movies.get_position(chans[idx].url)
            start = int(rec["pos"]) if rec and rec.get("pos", 0) > 15 else 0
            self._start_movie(start=start)       # no question: just continue
        else:
            self.play_channel(idx)
        if self.screen_state == SCREEN_PLAYING:
            self._ui_state_update(simple_last=chans[idx].url)
            self._simple_banner(idx)

    def _simple_media_ended(self):
        """Simple mode: a movie / episode stopped playing. When it ran to the
        end, the next item of the list starts by itself (the list wraps
        around). Returns True when handled here."""
        if not (self.is_movie_playing() and self._movie_url):
            return False
        url = self._movie_url
        last = getattr(self, "_last_progress", None)
        ended = bool(last and last[0] == url and last[2]
                     and last[1] >= last[2] - 120)
        n = len(self._simple_chans())
        if ended:
            self.movies.mark_watched(url)
            self.movies.clear_position(url)
        elif last and last[0] == url and last[2]:
            self.movies.save_position(url, last[1], last[2])
        self._movie_url = None
        self.movie_menu = None
        if ended:
            nxt = (self.ch_index + 1) % n
            if not (nxt > self.ch_index and
                    nxt in self._simple_groups()[
                        self._simple_group_no(self.ch_index)]):
                # series finished (or a single movie): next item of the list
                nxt = self._simple_entry(
                    self._simple_group_no(self.ch_index) + 1)
            self._simple_start(nxt)
        else:                       # died: retry it, or move on if it keeps dying
            self._simple_start(self.ch_index, auto=True)
        return True

    def _simple_banner(self, idx, hold=4.0):
        """Big channel number + name (+ now playing) over the picture, drawn
        by mpv itself because mpv owns the screen while a channel plays."""
        chans = self._simple_chans()
        if not chans or not self.player.is_running():
            return
        ch = chans[idx % len(chans)]
        body = (r"{\an7}{\pos(70,50)}{\bord3}{\shad0}{\1c&HFFFFFF&}"
                r"{\3c&H000000&}{\fs60}{\b1}%d  %s{\b0}" % (
                    self._simple_group_no(idx % len(chans)) + 1,
                    self._ass(ch.name)))
        try:
            cur, _nxt = self.epg.now_next(ch.tvg_id, ch.name) \
                if getattr(ch, "kind", "live") == "live" else (None, None)
        except Exception:
            cur = None
        if cur:
            body += r"\N{\fs38}%s" % self._ass(cur[2])
        self.player.osd_show(body)
        self._banner_until = time.time() + hold

    def _simple_step(self, step):
        n = len(self._simple_groups())
        base = self._simple_pending if self._simple_pending is not None \
            else self.ch_index
        g = (self._simple_group_no(base) + step) % n
        self._simple_pending = self._simple_entry(g)
        self._simple_apply_at = time.time() + 0.6   # let quick presses settle
        if self.screen_state == SCREEN_PLAYING:
            self._simple_banner(self._simple_pending, hold=3.0)

    def _act_simple(self, a):
        """Simple mode: Left = previous channel; every other button (except
        volume / mute, handled before, and Power) = next channel."""
        if not self._simple_chans():
            return
        if self.screen_state != SCREEN_PLAYING:
            return                     # message screen: nothing to switch yet
        self._simple_step(-1 if a == ir.LEFT else 1)

    def _simple_tick(self):
        """Called every main-loop pass while simple mode is on."""
        now = time.time()
        if not self._simple_net_thread:
            self._simple_net_thread = True

            def poll():
                while True:
                    try:
                        self._simple_net_ok = iptv_net.has_network(timeout=3)
                    except Exception:
                        self._simple_net_ok = True
                    time.sleep(3)
            threading.Thread(target=poll, daemon=True).start()
        if self._banner_until and now > self._banner_until:
            self._banner_until = 0.0
            if self.screen_state == SCREEN_PLAYING:
                self.player.osd_clear()
        if (self._simple_pending is not None and now >= self._simple_apply_at
                and self.screen_state == SCREEN_PLAYING):
            idx, self._simple_pending = self._simple_pending, None
            if idx == self.ch_index:            # pressed around back to it
                if self.player.is_running():
                    self._simple_banner(idx)
                return
            self._simple_start(idx)
            return
        if self.screen_state == SCREEN_SIMPLE_MSG and self._simple_retry_at \
                and now >= self._simple_retry_at:
            self._simple_retry_at = 0.0
            self._simple_start(None if not self.current_playlist
                               else self.ch_index)
            return
        # any normal screen (after the power menu, wake from standby, a dead
        # stream, a settings reload ...) goes straight back to the channel
        if self.screen_state in SIMPLE_FALLBACK:
            if not self._simple_menu_since:
                self._simple_menu_since = now
            if (now - self._simple_menu_since > 0.3
                    and now >= self._simple_hold_until):
                self._simple_menu_since = 0.0
                self._simple_start(
                    None if not self.current_playlist else self.ch_index,
                    auto=True)
        else:
            self._simple_menu_since = 0.0

    def _draw_simple_msg(self, text=None):
        lines = (text or self.simple_msg or "").split("\n")
        y = int(self.H * 0.40)
        for ln in lines:
            s = self.f_item.render(ln, True, TEXT)
            self.surface.blit(s, (self.W // 2 - s.get_width() // 2, y))
            y += s.get_height() + 8
        h = self.f_hint.render("Press the power button for settings", True, DIM)
        self.surface.blit(h, (self.W // 2 - h.get_width() // 2,
                              self.H - h.get_height() - 24))

    def _play_on_tv(self, req):
        """"Play on TV" from the web app: start a channel / movie / episode."""
        if not req:
            return
        if self.screen_state == SCREEN_STANDBY:
            self._wake_from_standby()
        if self.cfg.simple_mode:
            # only items of the simple list can be played on the TV
            for i, c in enumerate(self._simple_chans()):
                if c.url == req.get("url"):
                    self._simple_start(i)
                    return
            self.notify("Simple mode is on", 3)
            return
        if self.screen_state in (SCREEN_LEARN, SCREEN_WIFI_LIST,
                                 SCREEN_WIFI_KEYBOARD, SCREEN_WIFI_CONNECT,
                                 SCREEN_REMOTE, SCREEN_HELP):
            self.notify("Finish the setup on the TV first", 4)
            return
        if self.screen_state == SCREEN_PLAYING and self.is_movie_playing():
            self._save_movie_position()
        want = req.get("profile") or iptv_profiles.DEFAULT
        if want != iptv_profiles.ACTIVE and iptv_profiles.exists(want):
            self._switch_profile(want)          # the web app already checked the PIN
        self._force_play = True
        try:
            self._play_on_tv_inner(req)
        finally:
            self._force_play = False

    def _play_on_tv_inner(self, req):
        url, kind = req["url"], req["kind"]
        pls = self.cfg.playlists
        self.menu_focus = False
        self.scan_menu = False
        if kind == "episode":
            sid = req.get("sid", "")
            pi = self._section_playlist("series")
            ser = None
            if pi is not None:
                ser = next((x for x in pls[pi].series
                            if str(x["series_id"]) == sid), None)
            if ser is None:
                self.notify("Series not found on the TV", 4)
                return
            try:
                from iptv_config import fetch_series_episodes
                data = fetch_series_episodes(
                    self.cfg._data.get("provider") or {}, sid,
                    max_age_hours=getattr(self.cfg, "refresh_hours", 96))
            except Exception:
                self.notify("Could not load the series", 4)
                return
            seasons = data.get("seasons", [])
            for si, se in enumerate(seasons):
                for ei, ep in enumerate(se["episodes"]):
                    if ep["url"] == url:
                        self.current_playlist = pls[pi]
                        self.current_series = ser
                        self.current_seasons = seasons
                        self.series_index = pls[pi].series.index(ser)
                        self.open_season(si, back=(SCREEN_SEASONS
                                                   if len(seasons) > 1
                                                   else SCREEN_SERIES))
                        self.section = "series"
                        self._save_ui_state()
                        self._play_from_saved(ep["title"], url, ep, ser)
                        return
            self.notify("Episode not found", 4)
            return
        for pi, pl in enumerate(pls):
            if bool(getattr(pl, "is_series", False)):
                continue
            if bool(pl.is_movies) != (kind == "movie"):
                continue
            for ci, c in enumerate(pl.channels):
                if c.url == url:
                    self.pl_index = pi
                    self.current_playlist = pl
                    self.folder_root = None
                    self.ch_index = ci + (len(pl.folders) if pl.is_movies else 0)
                    self._grid_play = None
                    self.show_thumbs = not pl.is_movies
                    self.section = "movies" if pl.is_movies else "live"
                    self._save_ui_state()
                    if pl.is_movies:
                        self.current_channel = c
                        self._episode_return = SCREEN_CHANNELS
                        rec = self.movies.get_position(c.url)
                        pos = int(rec.get("pos", 0)) if rec else 0
                        self._start_movie(start=pos if pos > 15 else 0)
                    else:
                        self.play_channel(ci)
                    return
        self.notify("Not found on the TV", 4)

    def _play_from_saved(self, title, url, ep, ser):
        from iptv_config import Channel
        self.current_channel = Channel("%s - %s" % (ser["name"], title), url)
        self._episode_return = SCREEN_EPISODES
        rec = self.movies.get_position(url)
        pos = int(rec.get("pos", 0)) if rec else 0
        self._start_movie(start=pos if pos > 15 else 0)

    def _stream_busy(self):
        """True (and tells the user) if a phone/computer is streaming."""
        if getattr(self, "_force_play", False):
            return False        # "Play on TV": the web app already took over
        if iptv_stream.busy():
            self.notify("Busy - playing on another device", 4)
            return True
        return False

    def play_channel(self, idx):
        if self._stream_busy():
            return
        self.current_channel = self.current_playlist.channels[idx]
        # Movies: if we have a saved position, ask whether to continue.
        if self.is_movie_playing():
            self._episode_return = SCREEN_CHANNELS
            rec = self.movies.get_position(self.current_channel.url)
            if rec and rec.get("pos", 0) > 15:
                self.resume_rec = rec
                self.resume_index = 0  # 0 = Continue, 1 = Start over
                self.screen_state = SCREEN_RESUME
                return
            self._start_movie(start=0)
            return
        self._idle_tries = 0
        self._idle_since = 0
        self._launch(self.current_channel.url, live=True)
        self.screen_state = SCREEN_PLAYING
        self.overlay_until = 0

    def _launch(self, url, **kwargs):
        """Show a loading screen, release DRM, then start mpv."""
        self._live_paused = False
        self._idle_ask_until = 0.0
        self._live_idle_ref = time.time()
        self._crop_done = False
        self._crop_tries = 0
        self._subname_done = False
        # Apply the configured live-TV audio-sync offset (seconds) to live
        # streams only. Movies/series keep the stream's own timing.
        if kwargs.get("live") and "audio_delay" not in kwargs:
            ad = getattr(self.cfg, "audio_delay", 0.0)
            if ad:
                kwargs["audio_delay"] = ad
        # Stop any thumbnail scan so it doesn't fight the player for the
        # provider's single allowed connection.
        self.thumbs.stop()
        was_playing = self.player.is_running()
        if not was_playing and self._display_active:
            self.surface.fill(BG)
            msg = self.f_title.render("Loading %s ..." % self.current_channel.name,
                                      True, TEXT)
            self.surface.blit(msg, (self.W // 2 - msg.get_width() // 2,
                                    self.H // 2 - msg.get_height() // 2))
            pygame.display.flip()
            time.sleep(0.3)
            self._release_display()
        self.player.play(url, **kwargs)

    def _move_watched_first(self):
        """What you start watching moves to the top of its list (the movie, or
        the series an episode belongs to). A movie opened from a folder moves
        to the top of the saved Movies list only if it is saved there."""
        pl = self.current_playlist
        try:
            if pl is not None and pl.name == "Simple":
                return                   # simple mode: its own fixed list
            if pl is not None and pl.is_movies and self.current_channel:
                kind, key = "movies", self.current_channel.url
                root = getattr(pl, "folder_of", None)
                target = root or pl
                items = target.channels
                pos = next((i for i, c in enumerate(items) if c.url == key), -1)
            elif pl is not None and getattr(pl, "is_series", False) \
                    and self.current_series:
                kind, key = "series", str(self.current_series["series_id"])
                items = pl.series
                pos = next((i for i, s in enumerate(items)
                            if str(s["series_id"]) == key), -1)
                root = None
            else:
                return
            if pos <= 0:
                return                  # not in the list, or already first
            if iptv_profiles.move_to_top(kind, key, iptv_profiles.ACTIVE):
                items.insert(0, items.pop(pos))      # keep the TV's list in step
                if kind == "movies":
                    if root is None:                 # on the Movies page itself
                        self.ch_index = len(pl.folders)   # folders come first
                else:
                    self.series_index = 0
        except Exception as e:
            print("could not move to top: %s" % e, flush=True)

    def _start_movie(self, start=0):
        if self._stream_busy():
            if self.screen_state in (SCREEN_RESUME, SCREEN_PLAYING):
                self.screen_state = getattr(self, "_episode_return",
                                            SCREEN_CHANNELS)
            return
        url = self.current_channel.url
        self._movie_url = url
        self.movie_menu = None
        self._move_watched_first()
        self._launch(
            url,
            start=start,
            alang=self.movies.audio_lang,
            slang=self.movies.sub_lang,
            want_subs=self.movies.subs_on,
        )
        self.screen_state = SCREEN_PLAYING
        self.overlay_until = 0
        self._last_saved_pos = time.time()

    # -- resume prompt --------------------------------------------------
    def _act_resume(self, a):
        if a in (ir.UP, ir.DOWN):
            self.resume_index ^= 1
        elif a in (ir.BACK,):
            self.screen_state = getattr(self, "_episode_return", SCREEN_CHANNELS)
        elif a == ir.OK:
            if self.resume_index == 0:
                self._start_movie(start=int(self.resume_rec.get("pos", 0)))
            else:
                self.movies.clear_position(self.current_channel.url)
                self._start_movie(start=0)

    # -- drawing ---------------------------------------------------------
    def _grid_cols(self):
        n = len(self.cfg.playlists)
        if n <= 3:
            return 1
        if n <= 8:
            return 2
        return 3

    def _draw(self):
        if not getattr(self, "_display_active", True):
            return  # mpv owns the screen while playing
        if self.screen_state == SCREEN_STANDBY:
            self.surface.fill((0, 0, 0))
            hint = self.f_small.render("Press any button to turn on",
                                       True, (60, 64, 74))
            self.surface.blit(hint, (self.W // 2 - hint.get_width() // 2,
                                     int(self.H * 0.9)))
            return
        if self._saver and self.screen_state in SAVER_STATES:
            self._draw_saver()
            return
        self.surface.fill(BG)
        self._ox = 0
        if (self.cfg.theme in ("fireplace", "christmas", "pink")
                and not self.cfg.simple_mode
                and self.screen_state in SAVER_STATES):
            if self.cfg.theme == "fireplace":
                self._draw_glow()
            elif self.cfg.theme == "pink":
                self._draw_pink_sky(time.time(), 40, 0.9)
            else:
                self._draw_snow(time.time(), 34, 0.55)
        if self.cfg.simple_mode and self.screen_state in SIMPLE_FALLBACK:
            self._draw_simple_msg("Starting...")      # never show the menus
            self._draw_message()
            return
        if self.screen_state == SCREEN_SIMPLE_MSG:
            self._draw_simple_msg()
            self._draw_message()
            return
        if self.screen_state in MENU_SCREENS:
            self._normalize_home()
            self._draw_menu()
        if self.screen_state == SCREEN_PLAYLISTS:
            self._draw_playlists()
        elif self.screen_state == SCREEN_CHANNELS:
            self._draw_channels()
        elif self.screen_state == SCREEN_POWER:
            self._draw_power()
        elif self.screen_state == SCREEN_RESUME:
            self._draw_resume()
        elif self.screen_state == SCREEN_INFO:
            self._draw_info()
        elif self.screen_state == SCREEN_SERIES:
            ser = self.current_playlist.series
            vis = self._vis("series", [se["name"] for se in ser])
            self._draw_poster_grid(
                "", len(vis),
                lambda k: (ser[vis[k]]["name"], ser[vis[k]].get("logo", ""),
                           False),
                self.series_index, "OK to open  -  Menu to search  -  "
                "Left for menu",
                empty=("Nothing matches the filter." if self._flt["series"]
                       else "No series added yet."),
                focused=not self.menu_focus and not self._flt_focus,
                flt=self._flt["series"] if ser else None,
                flt_focus=self._flt_focus and not self.menu_focus)
        elif self.screen_state == SCREEN_SEASONS:
            self._draw_list(self.current_series["name"],
                            [s["name"] for s in self.current_seasons],
                            self.season_index,
                            "OK to open  -  Back to series",
                            green=[bool(s["episodes"]) and all(
                                self.movies.is_watched(e["url"])
                                for e in s["episodes"])
                                for s in self.current_seasons])
        elif self.screen_state == SCREEN_EPISODES:
            eps = self.current_seasons[self.season_index]["episodes"]
            title = "%s - %s" % (self.current_series["name"],
                                 self.current_seasons[self.season_index]["name"])
            self._draw_list(title, [self._short_episode(e["title"]) for e in eps],
                            self.episode_index,
                            "OK to play  -  Back to seasons",
                            empty="No episodes.",
                            green=[self._episode_progress(e["url"])
                                   for e in eps])
        elif self.screen_state == SCREEN_LOADING:
            self._draw_loading()
        elif self.screen_state == SCREEN_HELP:
            self._draw_help()
        elif self.screen_state == SCREEN_REMOTE:
            self._draw_remote_access()
        elif self.screen_state == SCREEN_LEARN:
            self._draw_learn()
        elif self.screen_state == SCREEN_WIFI_LIST:
            self._draw_wifi_list()
        elif self.screen_state == SCREEN_WIFI_KEYBOARD:
            self._draw_wifi_keyboard()
        elif self.screen_state == SCREEN_PROFILES:
            self._draw_profile_list()
        elif self.screen_state == SCREEN_PIN:
            self._draw_pin()
        elif self.screen_state == SCREEN_SEARCH:
            self._draw_search()
        elif self.screen_state == SCREEN_TEXT:
            self._draw_text_entry()
        elif self.screen_state == SCREEN_ADDCAT:
            self._draw_addcat()
        elif self.screen_state == SCREEN_WIFI_CONNECT:
            self._draw_wifi_connect()
        self._draw_message()

    def _draw_loading(self):
        label = getattr(self, "_loading_label", "")
        self._draw_header(label)
        # animated dots
        dots = "." * (1 + int(time.time() * 2) % 3)
        msg = self.f_title.render("Loading episodes" + dots, True, TEXT)
        self.surface.blit(msg, (self.W // 2 - msg.get_width() // 2,
                                int(self.H * 0.45)))
        self._draw_hint("Please wait  -  Back to cancel")

    def _episode_progress(self, url):
        """True when watched, a fraction (0..1) of how far it has been
        watched, or False."""
        if self.movies.is_watched(url):
            return True
        rec = self.movies.get_position(url) or {}
        dur = rec.get("duration") or 0
        if dur and rec.get("pos"):
            return max(0.02, min(0.98, rec["pos"] / float(dur)))
        return False

    def _draw_list(self, title, items, sel, hint, empty="Nothing here.",
                   green=None):
        """Generic vertical list (used for series / seasons / episodes)."""
        self._draw_header(title)
        if not items:
            msg = self.f_item.render(empty, True, DIM)
            self.surface.blit(msg, (int(self.W * 0.06), int(self.H * 0.4)))
            self._draw_hint(hint)
            return
        top = int(self.H * 0.18)
        row_h = int(self.H * 0.11)
        visible = max(1, int((self.H * 0.7) // row_h))
        start = max(0, min(sel - visible // 2, max(0, len(items) - visible)))
        left = int(self.W * 0.06)
        w = int(self.W * 0.88)
        for row, i in enumerate(range(start, min(start + visible, len(items)))):
            y = top + row * row_h
            is_sel = (i == sel)
            color = SELECT if is_sel else PANEL
            pygame.draw.rect(self.surface, color, (left, y, w, row_h - 12),
                             border_radius=14)
            tcol = SELECT_TEXT if is_sel else TEXT
            gcol = (150, 240, 170) if is_sel else ACCENT
            g = green[i] if green else False
            part = g if (isinstance(g, float) and 0 < g < 1) else None
            if g and part is None:
                tcol = gcol
            t = self._fit(self.f_item, items[i], tcol, w - 56)
            tpos = (left + 28, y + (row_h - 12) // 2 - t.get_height() // 2)
            self.surface.blit(t, tpos)
            if part is not None:     # the first part of the letters is green
                t2 = self._fit(self.f_item, items[i], gcol, w - 56)
                self.surface.blit(
                    t2, tpos, (0, 0, int(t2.get_width() * part),
                               t2.get_height()))
        self._draw_hint(hint)

    def _poster_surface(self, src, w, h, cover=False):
        """Scaled picture for a tile, or None. `src` is a provider poster URL
        (cached on disk by iptv_posters) or a local file path."""
        if not src:
            return None
        if src.startswith("/"):
            path = src
        elif iptv_posters.has_poster(src):
            path = iptv_posters.poster_path(src)
        else:
            return None
        try:
            mt = os.path.getmtime(path)
        except OSError:
            return None
        key = (path, w, h, cover)
        hit = self._poster_surfaces.get(key)
        if hit and hit[0] == mt:
            return hit[1]
        try:
            img = pygame.image.load(path).convert()
            iw, ih = img.get_size()
            if cover:
                k = max(w / iw, h / ih)
                sc = pygame.transform.smoothscale(
                    img, (max(w, int(iw * k)), max(h, int(ih * k))))
                surf = pygame.Surface((w, h))
                surf.blit(sc, ((w - sc.get_width()) // 2,
                               (h - sc.get_height()) // 2))
            else:
                k = min(w / iw, h / ih)
                surf = pygame.transform.smoothscale(
                    img, (max(1, int(iw * k)), max(1, int(ih * k))))
        except Exception:
            return None
        if len(self._poster_surfaces) > 200:
            self._poster_surfaces.clear()
        self._poster_surfaces[key] = (mt, surf)
        return surf

    def _text_tile(self, rect, name, bg, fg):
        """A tile without a picture: filled box with the wrapped title."""
        pygame.draw.rect(self.surface, bg, rect, border_radius=8)
        x, y, w, h = rect
        lines, cur = [], ""
        for wd in name.split():
            t = (cur + " " + wd).strip()
            if self.f_grid_label.size(t)[0] <= w - 16 or not cur:
                cur = t
            else:
                lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
        lh = self.f_grid_label.get_height()
        shown = max(1, min(len(lines), 6, (h - 8) // lh))
        yy = y + max(4, (h - lh * shown) // 2)
        for ln in lines[:shown]:
            t = self._fit(self.f_grid_label, ln, fg, w - 12)
            self.surface.blit(t, (x + (w - t.get_width()) // 2, yy))
            yy += lh

    def _draw_folder_tile(self, tile, name, extra):
        """A movie folder: a 2x2 collage of its first posters (or a folder
        icon until they are downloaded), with the movie count."""
        x, y, w, h = tile
        pygame.draw.rect(self.surface, TILE_BG, tile, border_radius=8)
        shown = 0
        hw, hh = w // 2, (h - int(h * 0.16)) // 2
        for i, url in enumerate((extra.get("preview") or [])[:4]):
            s = self._poster_surface(url, hw - 2, hh - 2, True)
            if s is not None:
                self.surface.blit(s, (x + (i % 2) * hw + 1, y + (i // 2) * hh + 1))
                shown += 1
        if not shown:                       # folder icon
            fw, fh = int(w * 0.5), int(h * 0.34)
            fx, fy = x + (w - fw) // 2, y + int(h * 0.22)
            col = (200, 160, 60)
            pygame.draw.rect(self.surface, col, (fx, fy - fh // 6, fw // 2, fh // 4),
                             border_radius=6)
            pygame.draw.rect(self.surface, col, (fx, fy, fw, fh), border_radius=8)
        # strip with the count along the bottom of the tile
        strip = int(h * 0.16)
        pygame.draw.rect(self.surface, (0, 0, 0), (x, y + h - strip, w, strip),
                         border_bottom_left_radius=8, border_bottom_right_radius=8)
        cnt = extra.get("count")
        label = ("%d movies" % cnt) if cnt else "Folder"
        s = self._fit(self.f_grid_label, label, (230, 200, 120), w - 12)
        self.surface.blit(s, (x + (w - s.get_width()) // 2,
                              y + h - strip + (strip - s.get_height()) // 2))

    def _draw_poster_grid(self, title, n, get, sel, hint, empty="Nothing here.",
                          cols=6, rows=2, aspect=2 / 3, colored=False,
                          cover=False, focused=True, subtitle="", flt=None,
                          flt_focus=False):
        """Grid of tiles. get(i) -> (name, picture, watched); picture is a
        provider URL, a local file path or ''. Colored/dark text tile when
        there is no picture."""
        head = title.strip()
        if head:
            self._draw_header(head, font=self.f_grid_header)
        if subtitle:     # status text, bottom left (e.g. picture scan progress)
            st = self._fit(self.f_hint, subtitle, DIM, (self.W - self._ox) * 0.6)
            self.surface.blit(st, (self._ox + int(self.W * 0.03),
                                   self.H - st.get_height() - 20))
        left0 = self._ox
        avail_w = self.W - left0
        if flt is not None:      # the filter bar above the tiles
            self._draw_filter_bar(left0, avail_w, flt, flt_focus)
        if n == 0:
            msg = self.f_item.render(empty, True, DIM)
            self.surface.blit(msg, (left0 + int(self.W * 0.03),
                                    int(self.H * 0.4)))
            self._draw_hint(hint)
            return
        top = int(self.H * (0.16 if head else 0.06))
        if flt is not None:
            top = max(top, int(self.H * 0.115))
        gap = int(self.W * 0.014)
        vgap = int(self.H * 0.025)
        area_w = int(avail_w * 0.94)
        area_h = int(self.H * 0.80) - top
        label_h = int(self.H * 0.045)
        cell_h = (area_h - vgap * (rows - 1)) // rows
        img_h = cell_h - label_h
        img_w = int(img_h * aspect)
        if img_w * cols + gap * (cols - 1) > area_w:
            img_w = (area_w - gap * (cols - 1)) // cols
            img_h = int(img_w / aspect)
        total_w = img_w * cols + gap * (cols - 1)
        left = left0 + (avail_w - total_w) // 2
        per_page = cols * rows
        sel = max(0, min(sel, n - 1))
        start = (sel // per_page) * per_page
        page = [get(k) for k in range(start, min(n, start + per_page))]
        # download this page (first) and the next three in the background
        ahead = [get(k) for k in range(start, min(n, start + per_page * 4))]
        urls = [e[1] for e in ahead if e[1].startswith("http")]
        for e in ahead:
            if len(e) > 3 and e[3] and e[3].get("preview"):
                urls.extend(e[3]["preview"])
        iptv_posters.request(urls)
        for rel, entry in enumerate(page):
            name, logo, watched = entry[:3]
            extra = entry[3] if len(entry) > 3 else None
            pos = start + rel
            x = left + (rel % cols) * (img_w + gap)
            y = top + (rel // cols) * (cell_h + vgap)
            is_sel = focused and (pos == sel)
            pygame.draw.rect(self.surface, SELECT if is_sel else PANEL,
                             (x - 4, y - 4, img_w + 8, img_h + label_h + 8),
                             border_radius=10)
            tile = pygame.Rect(x, y, img_w, img_h)
            if extra and extra.get("folder"):
                self._draw_folder_tile(tile, name, extra)
                col = SELECT_TEXT if is_sel else TEXT
                t = self._fit(self.f_grid_label, name, col, img_w - 4)
                self.surface.blit(t, (x + 2, y + img_h + 4))
                continue
            surf = self._poster_surface(logo, img_w, img_h, cover)
            if surf is not None:
                self.surface.blit(surf, (x + (img_w - surf.get_width()) // 2,
                                         y + (img_h - surf.get_height()) // 2))
            elif colored:
                self._text_tile(tile, name, iptv_livepics.color_for(name),
                                SELECT_TEXT)
            else:
                self._text_tile(tile, name, TILE_BG, DIM)
            if watched:
                pygame.draw.rect(self.surface, ACCENT, tile, width=4,
                                 border_radius=8)
            col = SELECT_TEXT if is_sel else (ACCENT if watched else TEXT)
            t = self._fit(self.f_grid_label, name, col, img_w - 4)
            self.surface.blit(t, (x + 2, y + img_h + 4))
        pages = (n + per_page - 1) // per_page
        if pages > 1:
            cur = start // per_page + 1
            t = self.f_hint.render("%d/%d" % (cur, pages), True, DIM)
            m = int(self.W * 0.03)
            ty = self.H - t.get_height() - 20
            tx = self.W - m - t.get_width()
            self.surface.blit(t, (tx, ty))
            ah = max(8, t.get_height() // 2)
            cy = ty + t.get_height() // 2
            if cur < pages:      # arrow to the right: more pages ahead
                x0 = tx + t.get_width() + 8
                pts = [(x0, cy - ah // 2), (x0, cy + ah // 2), (x0 + ah, cy)]
                pygame.draw.polygon(self.surface, DIM, pts)
            if cur > 1:          # arrow to the left: pages behind
                x0 = tx - 8
                pts = [(x0, cy - ah // 2), (x0, cy + ah // 2), (x0 - ah, cy)]
                pygame.draw.polygon(self.surface, DIM, pts)

    def _draw_resume(self):
        self._draw_header(self.current_channel.name)
        pos = int(self.resume_rec.get("pos", 0))
        sub = self.f_small.render("You stopped at %s" % _fmt_time(pos),
                                  True, DIM)
        self.surface.blit(sub, (int(self.W * 0.06), int(self.H * 0.22)))
        options = ["Continue watching", "Start from the beginning"]
        top = int(self.H * 0.36)
        row_h = int(self.H * 0.14)
        left = int(self.W * 0.10)
        w = int(self.W * 0.80)
        for i, label in enumerate(options):
            y = top + i * row_h
            sel = (i == self.resume_index)
            color = SELECT if sel else PANEL
            pygame.draw.rect(self.surface, color, (left, y, w, row_h - 16),
                             border_radius=14)
            tcol = SELECT_TEXT if sel else TEXT
            t = self.f_item.render(label, True, tcol)
            self.surface.blit(t, (left + 30,
                                  y + (row_h - 16) // 2 - t.get_height() // 2))
        self._draw_hint("Up / Down to choose  -  OK to confirm  -  Back to cancel")

    def _draw_power(self):
        self._draw_header("Menu")
        top = int(self.H * 0.20)
        row_h = int(min(self.H * 0.13, self.H * 0.68 / len(self.POWER_OPTIONS)))
        left = int(self.W * 0.10)
        w = int(self.W * 0.80)
        for i, label in enumerate(self.POWER_OPTIONS):
            y = top + i * row_h
            sel = (i == self.power_index)
            color = SELECT if sel else PANEL
            pygame.draw.rect(self.surface, color, (left, y, w, row_h - 14),
                             border_radius=14)
            tcol = SELECT_TEXT if sel else TEXT
            t = self._fit(self.f_item, label, tcol, w - 60)
            self.surface.blit(t, (left + 30,
                                  y + (row_h - 14) // 2 - t.get_height() // 2))
        self._draw_hint("Up / Down to choose  -  OK to confirm  -  Back to cancel")

    HELP_LINES = [
        "Arrows: move around      OK: open / play",
        "BACK: go back one step      HOME: back to the start page",
        "MENU, BACK or HOME on the start page: open this menu",
        "",
        "While watching live TV:",
        "  OK pause / resume      LEFT / RIGHT skip 30 s      UP / DOWN change channel",
        "While watching a movie or episode:",
        "  OK opens the menu (audio, subtitles, jump to time, stop)",
        "In a channel list: MENU refreshes the channel pictures",
        "",
        "POWER on the remote switches the box off and on.",
        "Settings: scan the QR code on the start page with a phone.",
        "New place / no Wi-Fi: Menu > Wi-Fi setup.  New remote: Menu > Add a remote.",
    ]

    def _draw_help(self):
        self._draw_header("Instructions")
        max_w = self.W * 0.88
        avail = self.H * 0.70
        px, bold = self._font_spec.get(id(self.f_small),
                                       (self.f_small.get_height(), False))
        scale = 1.0
        while True:
            f = self._font(px * scale, bold)
            lines = []
            for line in self.HELP_LINES:
                lines += self._wrap(f, line, max_w) if line else [""]
            step = int(f.get_linesize() * 1.15)
            if step * len(lines) <= avail or scale <= 0.55:
                break
            scale -= 0.05
        y = int(self.H * 0.17)
        for line in lines:
            if line:
                self.surface.blit(f.render(line, True, TEXT),
                                  (int(self.W * 0.06), y))
            y += step
        self._draw_hint("Press any button to go back")

    def _short_episode(self, t):
        """Drop the series name the provider repeats in every episode title
        ("NF - Cold Case ... - S01E01 - ..." -> "S01E01 - ...")."""
        name = (self.current_series or {}).get("name", "")
        t = str(t)
        if name and t.lower().startswith(name.lower()):
            rest = t[len(name):].lstrip(" -:|")
            if rest:
                return rest
        return t

    def _open_remote_access(self):
        self.thumbs.stop()
        self._acquire_display()
        self._return_screen = getattr(self, "_return_screen", SCREEN_PLAYLISTS)
        try:
            import iptv_remote
            self._ra_status = iptv_remote.status()
        except Exception:
            self._ra_status = {}
        self.screen_state = SCREEN_REMOTE
        self._last_sig = None

    def _matrix_surface(self, text, target_px):
        import qrcode
        q = qrcode.QRCode(border=2, box_size=1,
                          error_correction=qrcode.constants.ERROR_CORRECT_L)
        q.add_data(text)
        q.make(fit=True)
        m = q.get_matrix()
        n = len(m)
        sc = max(1, target_px // n)
        surf = pygame.Surface((n * sc, n * sc))
        surf.fill((255, 255, 255))
        for r, row in enumerate(m):
            for c, v in enumerate(row):
                if v:
                    pygame.draw.rect(surf, (0, 0, 0), (c * sc, r * sc, sc, sc))
        return surf

    def _draw_remote_access(self):
        self._draw_header("Remote access")
        st = getattr(self, "_ra_status", {}) or {}
        last = getattr(self.web, "last_vpn_conf", None)
        fresh = last and time.time() - last[2] < 1800
        left = int(self.W * 0.06)
        if fresh:
            qr = self._matrix_surface(last[1], int(self.H * 0.62))
            x = self.W - qr.get_width() - int(self.W * 0.05)
            pygame.draw.rect(self.surface, (255, 255, 255),
                             (x - 8, int(self.H * 0.17) - 8,
                              qr.get_width() + 16, qr.get_height() + 16),
                             border_radius=8)
            self.surface.blit(qr, (x, int(self.H * 0.17)))
            text_w = x - left - 40
        else:
            text_w = self.W * 0.88
        dd = st.get("duckdns") or {}
        lines = []
        if fresh:
            lines += ["New device: %s" % last[0],
                      "Scan the code with the WireGuard app:",
                      "  + > Create from QR code", ""]
        else:
            lines += ["To add a phone: open the web app (scan the QR code",
                      "on the start page) > Settings > Remote access >",
                      "Add device. Its code is then shown here.", ""]
        lines += ["Status: %s" % ("ON" if st.get("running") else "OFF"),
                  "Home address: %s" % (dd.get("domain") or "not set"),
                  "Router: forward UDP %s to %s" % (st.get("port", 51821),
                                                    st.get("lan_ip", "")),
                  "",
                  "Away from home: switch WireGuard on and open",
                  "  http://10.66.0.1:8080"]
        y = int(self.H * 0.17)
        step = int(self.f_small.get_linesize() * 1.25)
        for line in lines:
            if line:
                t = self._fit(self.f_small, line, TEXT, text_w)
                self.surface.blit(t, (left, y))
            y += step
        self._draw_hint("Press any button to go back")

    def _draw_header(self, title, font=None):
        t = self._fit(font or self.f_title, title, TEXT,
                      (self.W - self._ox) * 0.78)
        self.surface.blit(t, (self._ox + int(self.W * 0.03 if self._ox
                                             else self.W * 0.06),
                              int(self.H * 0.05)))

    # -- fireplace theme: menu glow and screensaver ------------------------
    SAVER_FPS = 12

    @staticmethod
    def _flicker(t):
        """Slow, irregular 0..1 flicker like a fire (sum of a few sines)."""
        v = (0.62 + 0.18 * math.sin(t * 1.3) + 0.12 * math.sin(t * 3.1 + 1.0)
             + 0.08 * math.sin(t * 7.3 + 2.0))
        return max(0.0, min(1.0, v))

    def _anim_sig(self):
        """Part of the redraw signature: changes only when an animation needs
        a new frame (screensaver, or a visible step of the menu glow)."""
        if self.screen_state not in SAVER_STATES or self.cfg.simple_mode:
            return 0
        t = time.time()
        if self._saver:
            th = self.cfg.theme
            if th == "pink":
                return int(t * 6) + 1             # gentle glitter, 6 frames a second
            if th in ("christmas", "fireplace"):
                return int(t * self.SAVER_FPS) + 1
            return int(t // 60) + 1               # static: only the moving clock
        if self.cfg.theme == "fireplace":
            return int(self._flicker(t) * 14) + 1
        if self.cfg.theme == "christmas":
            return int(t * 6) + 1             # faint snow on the menus
        if self.cfg.theme == "pink":
            return int(t * 6) + 1             # twinkling glitter on the menus
        return 0

    IDLE_ANSWER_SECONDS = 120

    def _live_idle_tick(self):
        """Live TV left running for hours with nobody pressing a button: ask
        "Are you still there?", and close the channel if nobody answers."""
        hours = getattr(self.cfg, "live_idle_hours", 0)
        live = (self.screen_state == SCREEN_PLAYING and self.player.is_running()
                and not self.is_movie_playing() and not self.cfg.simple_mode)
        if not live or not hours:
            self._idle_ask_until = 0.0
            self._live_idle_ref = time.time()
            return
        now = time.time()
        if not self._idle_ask_until:
            if now - self._live_idle_ref < hours * 3600:
                return
            self._idle_ask_until = now + self.IDLE_ANSWER_SECONDS
            self._idle_shown = 0
        left = int(self._idle_ask_until - now)
        if left <= 0:
            self._idle_ask_until = 0.0
            self._live_idle_ref = now
            self.player.stop()
            self._acquire_display()
            self.screen_state = (SCREEN_CHANNELS if self.current_playlist
                                 else SCREEN_PLAYLISTS)
            self._last_sig = None
            self.notify("Live TV stopped: nobody was watching", 6)
            return
        if left != self._idle_shown:        # redraw once a second
            self._idle_shown = left
            self.player.osd_show(
                r"{\an5}{\bord4}{\shad0}{\1c&HFFFFFF&}{\3c&H000000&}"
                r"{\fs64}{\b1}Are you still there?{\b0}\N{\fs40}Press any button to keep watching\N"
                r"{\fs34}{\1c&HA0A0A0&}The channel closes in %d:%02d" % (left // 60, left % 60))

    def _season_tick(self):
        """Seasonal themes (Christmas from 1 December): checked at start and
        then every ten minutes, in the background."""
        now = time.time()
        if now - getattr(self, "_season_t", 0) < 600:
            return
        self._season_t = now

        def work():
            try:
                import iptv_season
                if iptv_season.check():
                    self._season_changed = True
            except Exception as e:
                print("season check failed: %s" % e, flush=True)
        threading.Thread(target=work, daemon=True).start()

    def _season_apply(self):
        """A seasonal check changed a theme: show it at once."""
        try:
            self.cfg.theme = load_config().theme
        except Exception:
            return
        set_theme(self.cfg.theme)
        self._saver = False
        self._qr_cache = None
        self._last_sig = None

    def _saver_tick(self):
        now = time.time()
        mins = getattr(self.cfg, "screensaver_minutes", 0)
        if self.screen_state not in SAVER_STATES or not self._display_active:
            self._last_input = now        # watching / setup: the clock restarts
            if self._saver:
                self._saver = False
                self._last_sig = None
            return
        if (mins and not self._saver and not self.cfg.simple_mode
                and now - self._last_input > mins * 60):
            self._saver = True
            self._last_sig = None
        elif self._saver and (not mins or self.cfg.simple_mode):
            self._saver = False
            self._last_sig = None

    def _draw_glow(self):
        """A faint warm glow along the bottom edge that flickers slowly."""
        w, h = self.W, int(self.H * 0.30)
        if not self._glow or self._glow[0] != (w, h):
            g = pygame.Surface((w, h), pygame.SRCALPHA)
            for yy in range(h):
                k = (yy / float(h)) ** 2.2          # 0 at the top, 1 at the bottom
                g.fill((255, 120, 40, int(70 * k)), (0, yy, w, 1))
            self._glow = ((w, h), g)
        g = self._glow[1]
        g.set_alpha(int(255 * (0.35 + 0.65 * self._flicker(time.time()))))
        self.surface.blit(g, (0, self.H - h))

    def _fire_layer(self, w, h, t):
        """One frame of the fireplace at low resolution (w x h)."""
        s = pygame.Surface((w, h))
        s.fill((14, 7, 5))
        cx = w // 2
        base = int(h * 0.86)
        # warm light on the "wall" behind the fire
        glow = self._flicker(t)
        if not hasattr(self, "_fire_halo") or self._fire_halo[0] != (w, h):
            hl = pygame.Surface((w, h), pygame.SRCALPHA)
            for r in range(int(h * 0.62), 0, -3):
                a = int(46 * (1 - r / (h * 0.62)) ** 1.6)
                pygame.draw.ellipse(hl, (255, 110, 30, a),
                                    (cx - r * 1.5, base - r * 1.15, r * 3.0, r * 2.0))
            self._fire_halo = ((w, h), hl)
        halo = self._fire_halo[1]
        halo.set_alpha(int(150 + 105 * glow))
        s.blit(halo, (0, 0))
        # logs
        pygame.draw.rect(s, (46, 26, 15), (cx - int(w * 0.24), base - 3, int(w * 0.48), 11), border_radius=5)
        pygame.draw.rect(s, (36, 20, 11), (cx - int(w * 0.18), base - 9, int(w * 0.36), 10), border_radius=5)
        pygame.draw.rect(s, (60, 32, 16), (cx - int(w * 0.21), base + 4, int(w * 0.42), 9), border_radius=4)
        # flames: four colour layers, big to small, so they glow in the middle
        n = 11
        layers = ((1.00, 1.00, (150, 32, 8)), (0.80, 0.76, (225, 92, 14)),
                  (0.55, 0.52, (255, 170, 48)), (0.30, 0.30, (255, 226, 130)))
        for sc_w, sc_h, col in layers:
            for i in range(n):
                f = i / float(n - 1)
                mid = 1.0 - abs(f - 0.5) * 2.0           # tall in the middle
                ph = i * 1.9
                x = cx + (f - 0.5) * w * 0.34 + math.sin(t * (0.9 + 0.06 * i) + ph) * w * 0.010
                hh = (h * (0.20 + 0.40 * mid) *
                      (0.78 + 0.22 * math.sin(t * (1.6 + 0.1 * i) + ph * 1.3)
                       + 0.07 * math.sin(t * 5.3 + i))) * sc_h
                bw = w * 0.040 * sc_w * (0.75 + 0.5 * mid)
                sway = math.sin(t * (1.2 + 0.05 * i) + ph) * w * 0.020
                left, right = [], []
                for k in range(9):                        # a curved tongue
                    u = k / 8.0
                    half = bw * (1.0 - u) ** 0.75 * (1.0 + 0.22 * math.sin(u * 7.0 + ph + t * 3.2))
                    cxu = x + sway * u ** 1.6
                    yy = base - hh * u
                    left.append((cxu - half, yy))
                    right.append((cxu + half, yy))
                pygame.draw.polygon(s, col, left + right[::-1])
        # a few sparks drifting up
        for k in range(14):
            life = (t * (0.10 + 0.018 * (k % 5)) + k * 0.137) % 1.0
            sx = cx + math.sin(k * 2.3 + t * 0.7) * w * (0.04 + 0.12 * life)
            sy = base - h * 0.15 - life * h * 0.6
            c = int(255 * (1 - life))
            s.set_at((int(sx), int(sy)), (c, int(c * 0.55), int(c * 0.15)))
        return s

    def _draw_snow(self, t, n, bright):
        """Slowly falling snowflakes (deterministic from the time, so there is
        nothing to keep track of). `bright` is 0..1."""
        W, H = self.W, self.H
        for k in range(n):
            depth = 0.35 + 0.65 * ((k * 53) % 17) / 16.0      # near = big, fast
            speed = 0.020 + 0.050 * depth
            y = (t * speed + ((k * 7919) % 1013) / 1013.0) % 1.0 * (H + 20) - 10
            x = (((k * 104729) % 997) / 997.0 * W
                 + math.sin(t * (0.4 + 0.3 * depth) + k) * W * 0.012)
            r = 1 + int(2.2 * depth)
            c = int(255 * bright * (0.45 + 0.55 * depth))
            pygame.draw.circle(self.surface, (c, c, min(255, c + 8)),
                               (int(x), int(y)), r)

    def _draw_tree(self, t):
        """A Christmas tree with twinkling lights, centred low on the screen."""
        W, H = self.W, self.H
        cx = W // 2
        base = int(H * 0.86)
        th = int(H * 0.58)                      # tree height
        tw = int(th * 0.62)
        pygame.draw.rect(self.surface, (70, 42, 22),
                         (cx - int(tw * 0.05), base - int(th * 0.05),
                          int(tw * 0.10), int(th * 0.07)))
        tiers = 4
        top = base - th
        lights = []
        for i in range(tiers):
            y0 = top + int(th * (0.08 + i * 0.215))
            y1 = top + int(th * (0.33 + i * 0.215))
            half = int(tw * (0.20 + i * 0.27) / 2) + 6
            green = (18 + i * 5, 74 + i * 7, 40 + i * 3)
            pygame.draw.polygon(self.surface, green,
                                [(cx, y0), (cx - half, y1), (cx + half, y1)])
            for j in range(5 + i * 2):          # lights along the tier edge
                f = (j + 0.5) / (5 + i * 2)
                lx = cx - half + 2 * half * f
                ly = y1 - int((y1 - y0) * 0.12) - int(
                    (1 - abs(2 * f - 1)) * (y1 - y0) * 0.30)
                lights.append((int(lx), int(ly), i * 7 + j))
        palette = ((235, 60, 60), (250, 205, 80), (90, 170, 255), (255, 255, 255))
        for lx, ly, idx in lights:
            on = 0.5 + 0.5 * math.sin(t * (1.3 + 0.17 * (idx % 5)) + idx * 1.9)
            c = palette[idx % 4]
            col = tuple(int(30 + (v - 30) * (0.25 + 0.75 * on)) for v in c)
            pygame.draw.circle(self.surface, col, (lx, ly), max(3, H // 150))
            if on > 0.7:                        # a soft halo when lit
                halo = tuple(v // 4 for v in c)
                pygame.draw.circle(self.surface, halo, (lx, ly), max(6, H // 75), 2)
        # the star
        sy = top + int(th * 0.01)
        sr = max(10, H // 45)
        pulse = 0.8 + 0.2 * math.sin(t * 2.0)
        pts = []
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            rr = sr * (1.0 if k % 2 == 0 else 0.45)
            pts.append((cx + rr * math.cos(ang), sy + rr * math.sin(ang)))
        pygame.draw.polygon(self.surface, (int(255 * pulse), int(215 * pulse), 90), pts)

    # -- pink theme: glitter, stars, hearts, bows and lipstick --------------
    _PK_COLORS = ((255, 120, 190), (255, 175, 216), (255, 255, 255),
                  (255, 214, 110), (204, 150, 255), (255, 92, 170))
    _PK_COLORS_LIGHT = ((240, 60, 140), (255, 110, 175), (255, 255, 255),
                        (240, 176, 40), (170, 110, 235), (214, 30, 120))
    _pk_base = None          # background the shapes fade towards
    # what floats by: mostly glitter, sometimes a heart or star, now and then
    # a bow or a lipstick
    _PK_KINDS = ("spark", "spark", "heart", "spark", "star", "spark", "heart",
                 "spark", "bow", "spark", "star", "lipstick")

    def _pk_mix(self, col, k):
        """Colour `col` faded towards the background by k (0..1)."""
        b = self._pk_base or BG
        return tuple(int(b[i] + (col[i] - b[i]) * k) for i in range(3))

    def _pk_spark(self, cx, cy, r, col):
        """A glitter sparkle: a thin four-pointed star."""
        r = max(2, r)
        i = max(1, r // 4)
        if sum(col) > 700 and sum(self._pk_base or BG) > 450:
            h = r + 2                       # white glitter: pink edge on a light page
            pygame.draw.polygon(self.surface, (240, 90, 160), [
                (cx, cy - h), (cx + i + 1, cy - i - 1), (cx + h, cy),
                (cx + i + 1, cy + i + 1), (cx, cy + h), (cx - i - 1, cy + i + 1),
                (cx - h, cy), (cx - i - 1, cy - i - 1)])
        pygame.draw.polygon(self.surface, col, [
            (cx, cy - r), (cx + i, cy - i), (cx + r, cy), (cx + i, cy + i),
            (cx, cy + r), (cx - i, cy + i), (cx - r, cy), (cx - i, cy - i)])

    def _pk_star(self, cx, cy, r, col):
        pts = []
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            rr = r * (1.0 if k % 2 == 0 else 0.45)
            pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
        pygame.draw.polygon(self.surface, col, pts)

    def _pk_heart(self, cx, cy, r, col):
        rr = max(2, int(r * 0.56))
        pygame.draw.circle(self.surface, col, (int(cx - r * 0.5), int(cy - r * 0.3)), rr)
        pygame.draw.circle(self.surface, col, (int(cx + r * 0.5), int(cy - r * 0.3)), rr)
        pygame.draw.polygon(self.surface, col, [
            (cx - r * 1.04, cy - r * 0.1), (cx + r * 1.04, cy - r * 0.1),
            (cx, cy + r * 1.1)])

    def _pk_bow(self, cx, cy, r, col, dark=None, light=None):
        """A ribbon bow: two loops, a knot and two tails."""
        s = self.surface
        dark = dark or self._pk_mix(col, 0.62)
        light = light or tuple(min(255, c + 55) for c in col)
        for sg in (-1, 1):
            pygame.draw.polygon(s, dark, [        # tail
                (cx + sg * r * 0.06, cy), (cx + sg * r * 0.64, cy + r * 1.05),
                (cx + sg * r * 0.34, cy + r * 0.92),
                (cx - sg * r * 0.10, cy + r * 0.14)])
            pygame.draw.polygon(s, col, [         # loop
                (cx, cy), (cx + sg * r, cy - r * 0.64),
                (cx + sg * r * 1.14, cy - r * 0.08),
                (cx + sg * r, cy + r * 0.64)])
            pygame.draw.polygon(s, light, [       # shine in the loop
                (cx + sg * r * 0.30, cy - r * 0.04),
                (cx + sg * r * 0.86, cy - r * 0.40),
                (cx + sg * r * 0.92, cy - r * 0.12)])
            pygame.draw.polygon(s, dark, [        # fold line
                (cx, cy), (cx + sg * r, cy - r * 0.64),
                (cx + sg * r * 0.96, cy - r * 0.52), (cx + sg * r * 0.12, cy + r * 0.05)], 0)
        pygame.draw.circle(s, col, (int(cx), int(cy)), max(3, int(r * 0.24)))
        pygame.draw.circle(s, light, (int(cx - r * 0.06), int(cy - r * 0.07)),
                           max(2, int(r * 0.10)))

    def _pk_lipstick(self, cx, cy, h, col):
        """An upright lipstick: gold case, silver collar and a bullet."""
        w = max(6, int(h * 0.30))
        top = cy - h // 2
        s = self.surface
        gold, gold2 = (232, 180, 80), (190, 135, 50)
        pygame.draw.rect(s, gold2, (cx - w // 2, top + int(h * 0.58), w, int(h * 0.42)),
                         border_radius=max(2, w // 8))
        pygame.draw.rect(s, gold, (cx - w // 2 + w // 8, top + int(h * 0.58),
                                   w // 4, int(h * 0.42)))
        pygame.draw.rect(s, (225, 228, 235), (cx - int(w * 0.46), top + int(h * 0.46),
                                              int(w * 0.92), int(h * 0.12)),
                         border_radius=max(2, w // 8))
        bw = int(w * 0.76)
        bt = top + int(h * 0.04)
        pygame.draw.polygon(s, col, [
            (cx - bw // 2, top + int(h * 0.46)), (cx - bw // 2, bt + int(h * 0.20)),
            (cx - bw // 2 + bw // 5, bt + int(h * 0.04)), (cx + bw // 2, bt),
            (cx + bw // 2, top + int(h * 0.46))])
        pygame.draw.polygon(s, tuple(min(255, c + 70) for c in col), [
            (cx - bw // 2 + 3, top + int(h * 0.44)), (cx - bw // 2 + 3, bt + int(h * 0.22)),
            (cx - bw // 2 + bw // 5, bt + int(h * 0.08)),
            (cx - bw // 2 + bw // 5, top + int(h * 0.44))])

    def _draw_pink_sky(self, t, n, bright, base=None):
        """Floating glitter, hearts, stars, bows and lipsticks (deterministic
        from the time, like the snow). `bright` is 0..1; `base` is the
        background they fade towards (the theme background by default)."""
        W, H = self.W, self.H
        u = H / 1080.0
        self._pk_base = base
        pal = (self._PK_COLORS_LIGHT if sum(base or BG) > 450
               else self._PK_COLORS)
        for k in range(n):
            kind = self._PK_KINDS[k % len(self._PK_KINDS)]
            depth = 0.4 + 0.6 * ((k * 53) % 17) / 16.0
            speed = 0.012 + 0.030 * depth
            up = kind in ("heart", "bow")        # hearts and bows float up
            ph = ((k * 7919) % 1013) / 1013.0
            y = ((-t * speed if up else t * speed) + ph) % 1.0 * (H + 80) - 40
            x = (((k * 104729) % 997) / 997.0 * W
                 + math.sin(t * (0.3 + 0.3 * depth) + k) * W * 0.015)
            col = pal[(k * 5 + 1) % len(pal)]
            tw = 0.5 + 0.5 * math.sin(t * (1.5 + depth * 2.5) + k * 1.7)
            c = self._pk_mix(col, bright * (0.55 + 0.45 * depth))
            if kind == "spark":
                self._pk_spark(int(x), int(y), int((4 + 9 * depth) * u * (0.35 + 0.65 * tw)),
                               self._pk_mix(col, bright * (0.4 + 0.6 * tw)))
            elif kind == "star":
                self._pk_star(int(x), int(y), int((8 + 8 * depth) * u), c)
            elif kind == "heart":
                self._pk_heart(int(x), int(y), int((8 + 10 * depth) * u), c)
            elif kind == "bow":
                self._pk_bow(int(x), int(y), int((16 + 12 * depth) * u),
                             self._pk_mix((236, 64, 150) if sum(base or BG) > 450
                                          else (255, 105, 180), bright * 0.9))
            else:
                self._pk_lipstick(int(x), int(y), int((46 + 24 * depth) * u),
                                  self._pk_mix((235, 40, 100), bright * 0.9))

    def _draw_pink_saver(self, t):
        """Screensaver: a big glittering bow with a heart and a lipstick."""
        W, H = self.W, self.H
        base = (46, 12, 38)
        bg = getattr(self, "_pk_bg", None)
        if bg is None or bg.get_size() != (W, H):       # soft rose gradient, made once
            bg = pygame.Surface((W, H))
            for yy in range(0, H, 6):
                f = yy / float(H)
                pygame.draw.rect(bg, (int(40 + 40 * f), int(10 + 8 * f),
                                      int(34 + 22 * f)), (0, yy, W, 6))
            self._pk_bg = bg
        self.surface.blit(bg, (0, 0))
        self._draw_pink_sky(t, 48, 0.9, base)
        self._pk_base = base
        cx, cy = W // 2, int(H * 0.5)
        r = int(H * 0.27)
        glow = 0.85 + 0.15 * math.sin(t * 1.4)
        self._pk_bow(cx, cy, r, self._pk_mix((255, 105, 180), glow))
        self._pk_heart(int(W * 0.80), int(H * 0.58),
                       int(H * 0.11 * (1 + 0.06 * math.sin(t * 2.2))),
                       self._pk_mix((255, 92, 160), glow))
        self._pk_lipstick(int(W * 0.20), int(H * 0.56), int(H * 0.46),
                          self._pk_mix((235, 40, 100), glow))
        self._pk_star(int(W * 0.30), int(H * 0.22), int(H * 0.05),
                      self._pk_mix((255, 214, 110), 0.5 + 0.5 * abs(math.sin(t))))
        self._pk_star(int(W * 0.72), int(H * 0.26), int(H * 0.04),
                      self._pk_mix((255, 214, 110), 0.5 + 0.5 * abs(math.sin(t + 1.3))))
        for j in range(20):                      # glitter on the bow
            ang = j * 2.399 + 0.5
            rad = r * (0.2 + 0.95 * (((j * 37) % 23) / 23.0))
            sx = cx + int(math.cos(ang) * rad * 1.05)
            sy = cy + int(math.sin(ang) * rad * 0.62)
            tw = abs(math.sin(t * 2.0 + j * 1.3))
            self._pk_spark(sx, sy, int((3 + 9 * tw) * H / 1080.0),
                           (255, 255, 255) if j % 3 else (255, 230, 150))
        self._pk_base = None

    def _draw_saver(self):
        t = time.time()
        W, H = self.W, self.H
        if self.cfg.theme == "christmas":
            self.surface.fill((8, 16, 22))
            # snow on the ground
            pygame.draw.rect(self.surface, (200, 210, 222),
                             (0, int(H * 0.92), W, H - int(H * 0.92)))
            pygame.draw.ellipse(self.surface, (214, 223, 234),
                                (-W // 8, int(H * 0.90), W + W // 4, int(H * 0.10)))
            self._draw_tree(t)
            self._draw_snow(t, 110, 0.8)
            col = (120, 150, 130)
        elif self.cfg.theme == "pink":
            self._draw_pink_saver(t)
            col = (255, 170, 214)
        elif self.cfg.theme == "fireplace":
            lw, lh = max(240, W // 4), max(135, H // 4)
            small = self._fire_layer(lw, lh, t)
            # shrink then enlarge: softens the edges into a glowing flame
            soft = pygame.transform.smoothscale(small, (lw // 2, lh // 2))
            pygame.transform.smoothscale(soft, (W, H), self.surface)
            col = (150, 104, 66)
        else:
            self.surface.fill((0, 0, 0))
            col = (70, 72, 82)
        # the clock moves a little every minute (no burn-in)
        m = int(t // 60)
        txt = self.f_title.render(time.strftime("%H:%M"), True, col)
        fr = ((m * 37) % 100) / 100.0
        if self.cfg.theme == "christmas":       # keep clear of the tree
            x = int(W * ((0.05 + 0.14 * fr) if m % 2 == 0 else (0.72 + 0.14 * fr)))
        else:
            x = int(W * (0.06 + 0.70 * fr))
        y = int(H * (0.06 + 0.36 * ((m * 61) % 100) / 100.0))
        x = min(x, W - txt.get_width() - int(W * 0.03))
        self.surface.blit(txt, (x, y))

    def _draw_clock(self):
        if not self.cfg.show_clock:
            return
        s = time.strftime("%H:%M")
        t = self.f_clock.render(s, True, DIM)
        self.surface.blit(t, (self.W - t.get_width() - int(self.W * 0.04),
                              int(self.H * 0.05)))

    def _draw_hint(self, text):
        t = self._fit(self.f_hint, text, DIM, (self.W - self._ox) * 0.9)
        self.surface.blit(t, (self._ox + int(self.W * 0.03 if self._ox
                                             else self.W * 0.06),
                              self.H - t.get_height() - 20))

    def _blit_center(self, surf, cy):
        self.surface.blit(surf, (self.W // 2 - surf.get_width() // 2, cy))

    # -- learn remote wizard drawing ------------------------------------
    def _draw_learn(self):
        self._draw_header("Set up a remote")
        total = len(ir.LEARN_BUTTONS_FULL)
        idx = min(self._learn_idx, total - 1)
        action, label, keycode = ir.LEARN_BUTTONS_FULL[idx]
        # progress
        prog = self.f_small.render("Button %d of %d" % (idx + 1, total),
                                   True, DIM)
        self._blit_center(prog, int(self.H * 0.26))
        # instruction
        instr = self.f_item.render("Point the remote at the box and press:",
                                   True, TEXT)
        self._blit_center(instr, int(self.H * 0.37))
        big = self.f_title.render(label, True, ACCENT)
        self._blit_center(big, int(self.H * 0.46))
        if self._learn_msg:
            m = self.f_small.render(self._learn_msg, True, (230, 170, 80))
            self._blit_center(m, int(self.H * 0.60))
        # learned-so-far ticks
        done = self.f_small.render(
            "Learned: %d    (remote lacks this button? press OK to skip it)"
            % len(self._learn_map), True, DIM)
        self._blit_center(done, int(self.H * 0.70))
        self._draw_hint("Press each button once and wait for the next prompt. "
                        "USB remotes need no setup: just press any button.")

    # -- wifi list drawing ----------------------------------------------
    def _draw_wifi_list(self):
        self._draw_header("Connect to Wi-Fi")
        if self._wifi_scanning:
            dots = "." * (1 + int(time.time() * 2) % 3)
            msg = self.f_item.render("Searching for networks" + dots, True, TEXT)
            self._blit_center(msg, int(self.H * 0.45))
            self._draw_hint("Back to cancel")
            return
        items = []
        for n in self._wifi_networks:
            lock = "\U0001F512 " if n["secured"] else ""
            star = "  \u2713" if n.get("in_use") else ""
            saved = "  (saved)" if n.get("saved") else ""
            bars = self._signal_bars(n["signal"])
            items.append("%s%s%s%s   %s" % (lock, n["ssid"], saved, star, bars))
        items += list(self.WIFI_LIST_EXTRA)
        self._draw_simple_list(items, self._wifi_index, top=0.18)
        self._draw_hint("Up/Down to choose  -  OK to select  -  Back to exit")

    def _signal_bars(self, signal):
        n = 1 + min(4, max(0, signal // 20))
        return "\u2588" * n + "\u2581" * (5 - n)

    def _draw_simple_list(self, items, sel, top=0.18):
        if not items:
            msg = self.f_item.render("Nothing found.", True, DIM)
            self.surface.blit(msg, (int(self.W * 0.06), int(self.H * 0.4)))
            return
        y0 = int(self.H * top)
        row_h = int(self.H * 0.10)
        left = int(self.W * 0.06)
        w = int(self.W * 0.88)
        visible = max(1, int((self.H * 0.72) // row_h))
        start = max(0, min(sel - visible // 2, max(0, len(items) - visible)))
        for i in range(start, min(start + visible, len(items))):
            y = y0 + (i - start) * row_h
            selected = (i == sel)
            if selected:
                pygame.draw.rect(self.surface, SELECT, (left, y, w, row_h - 8),
                                 border_radius=12)
            col = SELECT_TEXT if selected else TEXT
            t = self._fit(self.f_item, items[i], col, w - 48)
            self.surface.blit(t, (left + 24, y + (row_h - 8) // 2
                                  - t.get_height() // 2))

    # -- wifi keyboard drawing ------------------------------------------
    def _draw_wifi_keyboard(self):
        self._draw_header("Enter Wi-Fi password")
        ssid = self.f_small.render("Network: %s" % self._wifi_ssid, True, DIM)
        self.surface.blit(ssid, (int(self.W * 0.06), int(self.H * 0.17)))
        # password field
        shown = self._wifi_password if self._kb_show \
            else "\u2022" * len(self._wifi_password)
        fld_y = int(self.H * 0.24)
        pygame.draw.rect(self.surface, PANEL,
                         (int(self.W * 0.06), fld_y, int(self.W * 0.88),
                          int(self.H * 0.09)), border_radius=10)
        pw = self.f_item.render(shown + "_", True, TEXT)
        self.surface.blit(pw, (int(self.W * 0.08), fld_y + int(self.H * 0.015)))
        # keyboard grid
        self._draw_kb_grid(self._kb_layout(), int(self.W * 0.06),
                           int(self.H * 0.38), int(self.W * 0.88),
                           int(self.H * 0.11), self.f_item)
        self._draw_hint("Arrows to move  -  OK to type  -  Back to delete  -  "
                        "pick Done to connect")

    # -- wifi connecting drawing ----------------------------------------
    def _draw_wifi_connect(self):
        self._draw_header("Wi-Fi")
        if self._wifi_connecting:
            dots = "." * (1 + int(time.time() * 2) % 3)
            msg = self.f_item.render(self._wifi_status + dots, True, TEXT)
            self._blit_center(msg, int(self.H * 0.45))
            return
        status = getattr(self, "_wifi_status", "")
        ok = status.lower().startswith("connected")
        col = ACCENT if ok else (230, 120, 110)
        msg = self.f_title.render(status, True, col)
        self._blit_center(msg, int(self.H * 0.42))
        if not ok:
            hint = self.f_small.render("Press OK to try again", True, DIM)
            self._blit_center(hint, int(self.H * 0.56))


    def _start_url_sig(self):
        """Current web-app URL, but only on the start page (where the QR is
        shown) and refreshed at most once every few seconds. Included in the
        redraw signature so a changed IP re-renders the QR promptly."""
        if self.screen_state not in MENU_SCREENS:
            return ""
        now = time.time()
        if now - getattr(self, "_url_sig_checked", 0) > 3:
            self._url_sig_checked = now
            self._url_sig = web_app_url()
        return getattr(self, "_url_sig", "")

    def _qr_surface(self, target_px):
        """Return a cached pygame surface with a QR code for the web app URL."""
        url = web_app_url()
        cache = getattr(self, "_qr_cache", None)
        dark = (self.cfg.theme not in ("light", "pink"))
        if (cache and cache[0] == url and abs(cache[1] - target_px) < 4
                and cache[3] == dark):
            return cache[2]
        bg, fg = (MENU_BG, TEXT) if dark else ((255, 255, 255), (0, 0, 0))
        try:
            import qrcode
            q = qrcode.QRCode(border=2, box_size=1,
                              error_correction=qrcode.constants.ERROR_CORRECT_M)
            q.add_data(url)
            q.make(fit=True)
            matrix = q.get_matrix()
        except Exception:
            return None
        n = len(matrix)
        scale = max(1, target_px // n)
        size = n * scale
        surf = pygame.Surface((size, size))
        surf.fill(bg)
        for r, rowvals in enumerate(matrix):
            for c, val in enumerate(rowvals):
                if val:
                    pygame.draw.rect(surf, fg,
                                     (c * scale, r * scale, scale, scale))
        self._qr_cache = (url, target_px, surf, dark)
        return surf

    def _menu_w(self):
        return int(self.W * 0.17)

    def _draw_menu(self):
        """Thin permanent menu on the left: Live / Movies / Series, QR below."""
        mw = self._menu_w()
        pygame.draw.rect(self.surface, MENU_BG, (0, 0, mw, self.H))
        pygame.draw.line(self.surface, PANEL, (mw - 1, 0), (mw - 1, self.H), 2)
        pad = int(self.W * 0.01)
        row_h = int(self.H * 0.115)
        y = int(self.H * 0.06)
        counts = {"live": "%d categories" % len(self._live_cats())}
        for sec in ("movies", "series"):
            pi = self._section_playlist(sec)
            if pi is None:
                counts[sec] = ""
                continue
            pl = self.cfg.playlists[pi]
            if sec == "movies" and pl.folders:
                counts[sec] = "%d folders, %d %s" % (len(pl.folders),
                                                     len(pl.channels), sec)
            else:
                k = len(pl.series) if sec == "series" else len(pl.channels)
                counts[sec] = "%d %s" % (k, sec) if k else "empty"
        for sec in SECTIONS:
            cur = (sec == self.section)
            focus = cur and self.menu_focus
            rect = (pad, y, mw - 2 * pad, row_h - 10)
            if focus:
                pygame.draw.rect(self.surface, SELECT, rect, border_radius=12)
            elif cur:
                pygame.draw.rect(self.surface, PANEL, rect, border_radius=12)
                pygame.draw.rect(self.surface, SELECT,
                                 (pad, y + 8, 6, row_h - 26), border_radius=3)
            tcol = SELECT_TEXT if focus else (TEXT if cur else DIM)
            t = self._fit(self.f_small, SECTION_LABELS[sec], tcol,
                          mw - 2 * pad - 36)
            self.surface.blit(t, (pad + 22, y + 8))
            c = self._fit(self.f_hint, counts[sec],
                          SELECT_TEXT if focus else DIM, mw - 2 * pad - 36)
            self.surface.blit(c, (pad + 22, y + 8 + t.get_height()))
            y += row_h
        # QR code at the bottom of the menu
        qr_px = mw - 4 * pad
        qy = self.H - 24 - qr_px - 6
        sh = int(self.H * 0.075)
        sy = qy - 14 - sh
        focus = self.menu_focus and self.menu_search
        pygame.draw.rect(self.surface, SELECT if focus else PANEL,
                         (pad, sy, mw - 2 * pad, sh - 6), border_radius=12)
        scol = SELECT_TEXT if focus else TEXT
        self._draw_search_icon(pad + 20 + sh // 4, sy + (sh - 6) // 2,
                               sh // 4, scol)
        st = self._fit(self.f_small, "Search", scol, mw - 2 * pad - sh - 30)
        self.surface.blit(st, (pad + 40 + sh // 2,
                               sy + (sh - 6) // 2 - st.get_height() // 2))
        self._draw_menu_profiles(pad, mw, y + int(self.H * 0.01), sy - 10)
        surf = self._qr_surface(qr_px)
        if surf is not None:
            qx = (mw - qr_px) // 2
            pygame.draw.rect(self.surface, (MENU_BG if self.cfg.theme not in ("light", "pink") else (255, 255, 255)),
                             (qx - 6, qy - 6, qr_px + 12, qr_px + 12),
                             border_radius=8)
            self.surface.blit(pygame.transform.scale(surf, (qr_px, qr_px)),
                              (qx, qy))
        self._ox = mw

    def _draw_avatar(self, cx, cy, r, p):
        """Round profile picture (or a colored circle with the initial)."""
        key = ("av", p["id"], r)
        path = iptv_profiles.avatar_path(p["id"])
        try:
            mt = os.path.getmtime(path) if p["has_pic"] else 0
        except OSError:
            mt = 0
        hit = self._poster_surfaces.get(key)
        if not hit or hit[0] != mt:
            d = 2 * r
            surf = pygame.Surface((d, d), pygame.SRCALPHA)
            img = None
            if mt:
                try:
                    img = pygame.transform.smoothscale(
                        pygame.image.load(path).convert(), (d, d))
                except Exception:
                    img = None
            if img is None:
                pygame.draw.circle(surf, iptv_profiles.initial_color(p["name"]),
                                   (r, r), r)
                ini = self.f_small.render(p["name"][:1].upper(), True,
                                          (255, 255, 255))
                surf.blit(ini, (r - ini.get_width() // 2,
                                r - ini.get_height() // 2))
            else:
                mask = pygame.Surface((d, d), pygame.SRCALPHA)
                pygame.draw.circle(mask, (255, 255, 255, 255), (r, r), r)
                img = img.convert_alpha()
                img.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
                surf = img
            hit = (mt, surf)
            self._poster_surfaces[key] = hit
        self.surface.blit(hit[1], (cx - r, cy - r))

    def _draw_menu_profiles(self, pad, mw, top, bottom):
        """One row just above the QR code: the current profile (picture and
        name). Select it and press OK to choose another profile."""
        profs = self._menu_profiles()
        if not profs:
            return
        act = next((p for p in profs if p["id"] == iptv_profiles.ACTIVE),
                   profs[0])
        ph = int(self.H * 0.105)
        y = bottom - ph
        focus = self.menu_focus and self.menu_prof is not None
        rect = (pad, y, mw - 2 * pad, ph - 6)
        pygame.draw.rect(self.surface, SELECT if focus else PANEL, rect,
                         border_radius=12)
        r = (ph - 6) // 2 - 6
        self._draw_avatar(pad + 20 + r, y + (ph - 6) // 2, r, act)
        cap = self._fit(self.f_hint, "Profile", SELECT_TEXT if focus else DIM,
                        mw - 2 * pad - 2 * r - 52)
        nm = self._fit(self.f_small, act["name"],
                       SELECT_TEXT if focus else TEXT, mw - 2 * pad - 2 * r - 52)
        tx = pad + 30 + 2 * r
        gap = (ph - 6 - cap.get_height() - nm.get_height()) // 2
        self.surface.blit(cap, (tx, y + max(2, gap)))
        self.surface.blit(nm, (tx, y + max(2, gap) + cap.get_height()))

    def _draw_profile_list(self):
        """Full-screen list of profiles to switch between."""
        profs = self._menu_profiles()
        self._draw_header("Choose a profile")
        top = int(self.H * 0.18)
        row_h = int(self.H * 0.11)
        visible = max(1, int((self.H * 0.7) // row_h))
        sel = min(self.prof_sel, max(0, len(profs) - 1))
        start = max(0, min(sel - visible // 2, max(0, len(profs) - visible)))
        left = int(self.W * 0.06)
        w = int(self.W * 0.88)
        act = iptv_profiles.ACTIVE
        for row, i in enumerate(range(start, min(start + visible, len(profs)))):
            p = profs[i]
            y = top + row * row_h
            is_sel = (i == sel)
            pygame.draw.rect(self.surface, SELECT if is_sel else PANEL,
                             (left, y, w, row_h - 12), border_radius=14)
            r = (row_h - 12) // 2 - 8
            self._draw_avatar(left + 24 + r, y + (row_h - 12) // 2, r, p)
            tcol = SELECT_TEXT if is_sel else TEXT
            label = p["name"] + ("   (in use)" if p["id"] == act else "") \
                + ("   PIN" if p["has_pin"] else "")
            s = self._fit(self.f_item, label, tcol, w - 2 * r - 90)
            self.surface.blit(s, (left + 48 + 2 * r,
                                  y + (row_h - 12) // 2 - s.get_height() // 2))
        self._draw_hint("OK to switch  -  Back to return")

    def _draw_pin(self):
        p = self._pin_target or {"id": "", "name": "", "has_pic": False}
        cx = self.W // 2
        self._draw_avatar(cx, int(self.H * 0.15), int(self.H * 0.07), p)
        t = self.f_item.render(p["name"], True, TEXT)
        self.surface.blit(t, (cx - t.get_width() // 2, int(self.H * 0.24)))
        # dots
        n = len(self._pin_buf)
        dot_r = int(self.H * 0.012)
        gap = dot_r * 4
        x0 = cx - (6 * gap) // 2 + gap // 2
        for k in range(6):
            pos = (x0 + k * gap, int(self.H * 0.345))
            if k < n:
                pygame.draw.circle(self.surface, TEXT, pos, dot_r)
            else:
                pygame.draw.circle(self.surface, DIM, pos, dot_r, 2)
        # keypad
        bw, bh = int(self.W * 0.075), int(self.H * 0.09)
        g = int(self.H * 0.015)
        left = cx - (3 * bw + 2 * g) // 2
        top = int(self.H * 0.39)
        for k, label in enumerate(self.PIN_KEYS):
            x = left + (k % 3) * (bw + g)
            y = top + (k // 3) * (bh + g)
            sel = (k == self._pin_idx)
            pygame.draw.rect(self.surface, SELECT if sel else PANEL,
                             (x, y, bw, bh), border_radius=12)
            lab = {"<": "<-"}.get(label, label)
            s = self.f_item.render(lab, True, SELECT_TEXT if sel else TEXT)
            self.surface.blit(s, (x + (bw - s.get_width()) // 2,
                                  y + (bh - s.get_height()) // 2))
        if self._pin_msg:
            m = self.f_small.render(self._pin_msg, True, (230, 120, 110))
            self.surface.blit(m, (cx - m.get_width() // 2, int(self.H * 0.88)))
        else:
            self._draw_hint("Arrows and OK to enter the PIN, then OK on OK  -  Back to cancel")

    def _draw_playlists(self):
        """Live section: tiles for the live categories."""
        cats = self._live_cats()
        pls = self.cfg.playlists

        vis = self._vis("live", [pls[i].display_name for i in cats])

        def get(k):
            pl = pls[cats[vis[k]]]
            pic = iptv_livepics.find(iptv_livepics.cat_key(pl.display_name))
            return (pl.display_name, pic or "", False)
        self._draw_poster_grid(
            "", len(vis), get, self.live_sel,
            "OK to open  -  Menu to search  -  Left for menu",
            cols=self.LIVE_COLS, rows=3,
            aspect=16 / 9, colored=True, cover=True,
            focused=not self.menu_focus and not self._flt_focus,
            empty=("Nothing matches the filter." if self._flt["live"] else
                   "No live categories configured (see Settings in the app)."),
            flt=self._flt["live"] if cats else None,
            flt_focus=self._flt_focus and not self.menu_focus)

    def _load_thumb_surface(self, url):
        """Return a cached pygame surface for a channel's thumbnail, or None.

        The surface is keyed by the file's modification time, so when a
        thumbnail is re-scanned (file overwritten) the new image is picked up
        instead of showing the stale cached surface.
        """
        path = iptv_thumbs.thumb_path(url)
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            return None
        cached = self._thumb_surfaces.get(url)
        if cached and cached[0] == mtime:
            return cached[1]
        try:
            surf = pygame.image.load(path).convert()
        except Exception:
            return None
        self._thumb_surfaces[url] = (mtime, surf)
        return surf

    def _draw_channels(self):
        if self.show_thumbs:
            self._draw_channels_grid()
        else:
            self._draw_channels_list()
        if self.scan_menu:
            self._draw_scan_menu()

    def _draw_scan_menu(self):
        # dim the background
        overlay = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.surface.blit(overlay, (0, 0))
        # centred panel
        title = self.f_item.render("Refresh channel pictures", True, TEXT)
        opts = self.SCAN_MENU
        pw = int(self.W * 0.62)
        row_h = int(self.H * 0.12)
        ph = int(self.H * 0.10) + row_h * len(opts) + int(self.H * 0.06)
        px = self.W // 2 - pw // 2
        py = self.H // 2 - ph // 2
        panel = pygame.Surface((pw, ph), pygame.SRCALPHA)
        panel.fill(POPUP_BG)
        self.surface.blit(panel, (px, py))
        self.surface.blit(title, (px + 30, py + 20))
        top = py + int(self.H * 0.10)
        for i, label in enumerate(opts):
            y = top + i * row_h
            sel = (i == self.sm_index)
            color = SELECT if sel else PANEL
            pygame.draw.rect(self.surface, color,
                             (px + 24, y, pw - 48, row_h - 14), border_radius=12)
            tcol = SELECT_TEXT if sel else TEXT
            t = self.f_item.render(label, True, tcol)
            self.surface.blit(t, (px + 48,
                                  y + (row_h - 14) // 2 - t.get_height() // 2))
        hint = self.f_hint.render("Up / Down  -  OK to choose  -  Back to cancel",
                                  True, DIM)
        self.surface.blit(hint, (px + 30, py + ph - hint.get_height() - 16))

    def _draw_channels_list(self):
        chans = self.current_playlist.channels
        if self.current_playlist.is_movies:
            pl = self.current_playlist
            inside = self.folder_root is not None
            folders = [] if inside else pl.folders
            nf = len(folders)
            if self._folder_loading:
                self._draw_header(self._folder_loading, font=self.f_grid_header)
                msg = self.f_item.render("Loading the movies...", True, DIM)
                self.surface.blit(msg, (self._ox + int(self.W * 0.03),
                                        int(self.H * 0.4)))
                self._draw_hint("Back to cancel")
                return

            names = [fo.get("name", "") for fo in folders] + \
                [c.name for c in chans]
            vis = list(range(len(names))) if inside else \
                self._vis("movies", names)

            def get(k):
                k = vis[k]
                if k < nf:
                    fo = folders[k]
                    info = self._folder_info.get(self._folder_key(fo), {})
                    return (fo.get("name", "Folder"), "", False,
                            {"folder": True, "count": info.get("count"),
                             "preview": info.get("preview") or []})
                c = chans[k - nf]
                return (c.name, c.logo, self.movies.is_watched(c.url))
            self._draw_poster_grid(
                pl.name if inside else "", len(vis), get,
                self.ch_index,
                "OK to watch  -  Back for the folders" if inside
                else "OK to watch  -  Menu to search  -  Left for menu",
                empty="No movies in this folder." if inside
                else ("Nothing matches the filter." if self._flt["movies"]
                      else "No movies added yet."),
                focused=not self.menu_focus and not self._flt_focus,
                flt=None if inside or not names else self._flt["movies"],
                flt_focus=self._flt_focus and not self.menu_focus)
            return
        self._draw_header(self.current_playlist.display_name)
        top = int(self.H * 0.18)
        row_h = int(self.H * 0.11)
        visible = max(1, int((self.H * 0.7) // row_h))
        start = max(0, min(self.ch_index - visible // 2,
                           max(0, len(chans) - visible)))
        left = int(self.W * 0.06)
        w = int(self.W * 0.88)
        for row, i in enumerate(range(start, min(start + visible, len(chans)))):
            y = top + row * row_h
            sel = (i == self.ch_index)
            color = SELECT if sel else PANEL
            pygame.draw.rect(self.surface, color, (left, y, w, row_h - 12),
                             border_radius=14)
            tcol = SELECT_TEXT if sel else TEXT
            name = chans[i].name
            cur, nxt = self.epg.now_next(chans[i].tvg_id, chans[i].name)
            name_w = (w - 56) * (0.55 if cur else 1.0)
            t = self._fit(self.f_item, name, tcol, name_w)
            self.surface.blit(t, (left + 28, y + (row_h - 12) // 2 - t.get_height() // 2))
            # now-playing EPG
            if cur:
                info = "Now: " + cur[2]
                s = self._fit(self.f_small, info, SELECT_TEXT if sel else DIM,
                              (w - 56) * 0.45 - 20)
                self.surface.blit(s, (left + w - s.get_width() - 28,
                                      y + (row_h - 12) // 2 - s.get_height() // 2))
        hint = "Up / Down to move  -  OK to watch  -  Back to lists"
        if self._is_live_category():
            hint += "  -  Menu for pictures"
        self._draw_hint(hint)

    def _draw_channels_grid(self):
        """Live category: picture grid of all channels (uploaded picture,
        grabbed frame, or a colored square)."""
        chans = self.current_playlist.channels
        sub = ""
        if self.thumbs.is_scanning():
            per = self._thumb_cols() * 3
            cur = getattr(self.thumbs, "current", None)
            idx = next((i for i, c in enumerate(chans) if c.url == cur), None)
            if idx is not None:
                sub = "Scanning pictures on page %d/%d" % (
                    idx // per + 1, max(1, (len(chans) + per - 1) // per))

        def get(k):
            c = chans[k]
            pic = iptv_livepics.find(iptv_livepics.chan_key(c.url))
            if not pic and iptv_thumbs.has_thumb(c.url):
                pic = iptv_thumbs.thumb_path(c.url)
            nm = c.name
            # drop a leading provider prefix like "NO: " to save space
            if len(nm) > 4 and nm[:4].upper().startswith(
                    ("NO:", "UK:", "DK:", "SE:", "US:", "DE:")):
                nm = nm.split(":", 1)[1].strip()
            return (nm, pic or "", False)
        self._draw_poster_grid(
            self.current_playlist.display_name, len(chans), get, self.ch_index,
            "OK to watch  -  Menu to refresh pictures  -  Back for categories",
            cols=self._thumb_cols(), rows=3, aspect=16 / 9, colored=True,
            cover=True, focused=not self.menu_focus, subtitle=sub,
            empty="No channels in this category.")

    def _draw_message(self):
        if time.time() > self.message_until or not self.message:
            return
        t = self.f_small.render(self.message, True, SELECT_TEXT)
        pad = 18
        w = t.get_width() + pad * 2
        h = t.get_height() + pad
        x = self.W // 2 - w // 2
        y = int(self.H * 0.08)
        box = pygame.Surface((w, h), pygame.SRCALPHA)
        box.fill((0, 0, 0, 190))
        self.surface.blit(box, (x, y))
        self.surface.blit(t, (x + pad, y + pad // 2))

    # -- main loop -------------------------------------------------------
    # -- best-network selection -----------------------------------------
    def _speed_test_url(self):
        """A provider URL to measure real-world throughput with. Prefer a movie
        file (fixed size, fast start); fall back to a live channel."""
        pls = getattr(self.cfg, "playlists", []) or []
        for want_movies in (True, False):
            for pl in pls:
                if bool(getattr(pl, "is_movies", False)) != want_movies:
                    continue
                if getattr(pl, "is_series", False):
                    continue
                for c in pl.channels:
                    if c.url:
                        return c.url
        return ""

    def start_network_optimizer_thread(self):
        """At start-up, connect to the best reachable saved Wi-Fi (by the last
        stored speed test) and route traffic over the faster of Ethernet /
        Wi-Fi. Speed tests only run when requested from the web app."""
        self.net_info = {"testing": False, "progress": "",
                         "tested": iptv_net.load_results().get("tested", 0)}

        def startup():
            time.sleep(15)
            try:
                self._apply_best_network()
            except Exception as e:
                print("network startup pick failed: %s" % e, flush=True)
        threading.Thread(target=startup, daemon=True).start()

    def _apply_best_network(self):
        res = iptv_net.load_results()
        visible = iptv_net.visible_ssids(rescan=True)
        ranked = iptv_net.ranked_wifi(visible)
        best = next((n for n in ranked if n["reachable"]), None)
        if best:
            names = [n["name"] for n in ranked]
            iptv_net.set_wifi_priority(best["name"], names)
            if iptv_net.current_wifi() != best["name"] and \
                    not self.player.is_running():
                iptv_net.activate_wifi(best["name"])
        devs = iptv_net.connected_interfaces()
        if "eth0" in devs and "wlan0" in devs:
            eth = res.get("eth0") or 0
            wifi = (best or {}).get("mbit") or 0
            # Ethernet is preferred unless a test showed Wi-Fi to be faster
            iptv_net.prefer_interface("wlan0" if wifi > eth > 0 else "eth0",
                                      ["eth0", "wlan0"])

    def start_network_test(self):
        """Measure every reachable saved Wi-Fi (switching between them) and
        Ethernet, store the results and use the best. Runs in the background;
        refused while something is playing."""
        if self.net_info.get("testing"):
            return False, "A test is already running"
        if self.player.is_running():
            return False, "Stop playback first"
        self.net_info["testing"] = True
        self.net_info["last_error"] = ""

        def worker():
            try:
                orig = iptv_net.current_wifi()
                visible = iptv_net.visible_ssids(rescan=True)
                res = iptv_net.load_results()
                wifi = dict(res.get("wifi", {}))
                saved = iptv_net.saved_wifi_profiles()
                for name, ssid in saved:
                    if ssid not in visible and name != orig:
                        continue
                    self.net_info["progress"] = "Testing %s ..." % name
                    if iptv_net.current_wifi() != name and \
                            not iptv_net.activate_wifi(name):
                        wifi[name] = 0.0
                        continue
                    wifi[name] = round(iptv_net.measure_speed("wlan0"), 1)
                # forget results for networks no longer saved
                wifi = {k: v for k, v in wifi.items()
                        if k in {n for n, _ in saved}}
                eth = None
                if "eth0" in iptv_net.connected_interfaces():
                    self.net_info["progress"] = "Testing Ethernet ..."
                    eth = round(iptv_net.measure_speed("eth0"), 1)
                res = {"tested": int(time.time()), "wifi": wifi, "eth0": eth}
                iptv_net.save_results(res)
                self.net_info["tested"] = res["tested"]
                self.net_info["progress"] = "Switching to the best network ..."
                self._apply_best_network()
                if not iptv_net.current_wifi() and orig:
                    iptv_net.activate_wifi(orig)
                print("network test: %s eth=%s" % (wifi, eth), flush=True)
            except Exception as e:
                print("network test failed: %s" % e, flush=True)
            finally:
                self.net_info["progress"] = ""
                self.net_info["testing"] = False
        threading.Thread(target=worker, daemon=True).start()
        return True, "Test started"

    def run(self):
        import signal
        self._stop = False
        def _on_term(signum, frame):
            self._stop = True
        signal.signal(signal.SIGTERM, _on_term)
        signal.signal(signal.SIGINT, _on_term)

        self.remote.start()
        self.start_epg_thread()
        threading.Timer(8.0, self._precache_folders).start()   # movie folder posters
        self.start_provider_refresh_thread()
        self.start_network_optimizer_thread()
        # streaming to other devices: stop the TV when a device starts, and
        # cache the start of added movies while idle
        iptv_stream.set_notify(lambda: self.remote.q.put("__remote_stream__"))
        iptv_stream.start_cacher(lambda: (
            self.screen_state != SCREEN_PLAYING
            and not self.player.is_running()
            and not self.thumbs.is_scanning()
            and not getattr(self, "net_info", {}).get("testing")))
        # First-run / relocation helper. Network can take a while to come up
        # after boot, so check in the background for up to ~30s. If there is
        # still no network: with no remote configured, open the remote setup
        # wizard (it continues to Wi-Fi setup when done); otherwise go straight
        # to Wi-Fi setup.
        def _first_run_check():
            for _ in range(15):
                if iptv_net.has_network():
                    return
                time.sleep(2)
            self.remote.q.put("__first_run__")
        threading.Thread(target=_first_run_check, daemon=True).start()
        if self.cfg.simple_mode:
            self._simple_set_msg("Starting...")       # simple mode: channel first
        elif not self.cfg.autoplay_first:
            self._enter_section()      # start on the last used section
        if self.cfg.autoplay_first and self.cfg.playlists \
                and self.screen_state == SCREEN_PLAYLISTS:
            self.open_playlist(0)
            if self.current_playlist.channels:
                self.play_channel(0)

        clock = pygame.time.Clock()
        running = True
        display_retry = 0
        while running and not self._stop:
            # If we're headless AND not playing video, keep checking whether a
            # TV got connected. (While playing, mpv owns the DRM display, so we
            # must NOT grab it back or the video output dies.)
            if not self._display_active and self.screen_state != SCREEN_PLAYING:
                now = time.time()
                if now >= display_retry:
                    display_retry = now + 3
                    self._init_display()
            # keyboard fallback (useful for testing over a monitor+keyboard)
            # NOTE: we intentionally do NOT translate pygame KEYDOWN events
            # into actions. All physical input (IR remote and any USB keyboard)
            # is read directly from evdev by RemoteInput. SDL/pygame also sees
            # those same devices as a keyboard, so handling KEYDOWN here would
            # deliver every remote press twice (moving the cursor two steps).
            # We still drain the pygame event queue so the window stays healthy.
            if self._display_active:
                for event in pygame.event.get():
                    pass
            # remote actions
            while True:
                a = self.remote.get(timeout=0)
                if not a:
                    break
                if a == "__reload_config_now__":
                    self.reload_config()
                elif a == "__reload_config__":
                    # settings autosave: don't interrupt what is being watched
                    if self.screen_state == SCREEN_PLAYING or \
                            self.player.is_running():
                        self._reload_pending = True
                    else:
                        self.reload_config()
                elif a == "__learn_remote__":
                    self.open_learn_remote()
                elif a == "__remote_stream__":
                    if self.player.is_running() or \
                            self.screen_state == SCREEN_PLAYING:
                        if self.is_movie_playing():
                            self._save_movie_position()
                        self.thumbs.stop()
                        self.player.stop()
                        self._movie_url = None
                        self.movie_menu = None
                        self._acquire_display()
                        self.screen_state = (SCREEN_CHANNELS
                                             if self.current_playlist
                                             else SCREEN_PLAYLISTS)
                    else:
                        self.thumbs.stop()
                    self.notify("Playing on another device", 8)
                elif a == "__folder_loaded__":
                    self._folder_loaded()
                elif a == "__scan_web__":
                    # the web app's Play tab shows a live category: scan its
                    # pictures, but only while the TV itself is idle
                    urls = list(self.web.pending_scan or [])
                    if (urls and self.screen_state not in (
                            SCREEN_PLAYING, SCREEN_STANDBY)
                            and not self.player.is_running()
                            and not iptv_stream.busy()
                            and not self.thumbs.is_scanning()):
                        self.thumbs.start(urls)
                elif a == "__play_tv__":
                    self._play_on_tv(self.web.pending_tv)
                elif a == "__remote_qr__":
                    # a device was just added in the web app: show its QR
                    if self.screen_state in (SCREEN_PLAYLISTS, SCREEN_CHANNELS,
                                             SCREEN_POWER, SCREEN_REMOTE):
                        self._open_remote_access()
                elif a == "__first_run__":
                    if self.screen_state in (SCREEN_PLAYLISTS, SCREEN_CHANNELS,
                                             SCREEN_SIMPLE_MSG):
                        has_remote = bool(ir.load_learned()) or any(
                            b.get("scancodes") for b in iptv_net.read_keymap())
                        if has_remote:
                            self.open_wifi_setup(reason="boot-no-network")
                        else:
                            self.open_learn_remote()
                elif a == "__net_retest__":
                    ok, msg = self.start_network_test()
                    if not ok:
                        self.net_info["progress"] = ""
                        self.net_info["last_error"] = msg
                elif a == "__reload_remotes__":
                    self.remote.reload_learned()
                elif a == "__wifi_setup__":
                    self.open_wifi_setup(reason="web")
                else:
                    self.act(a)

            # a series episode fetch finished in the background?
            if self.screen_state == SCREEN_LOADING and self._loading_result:
                result = self._loading_result
                self._loading_result = None
                if result[0] != "cancel":
                    self._finish_open_series(result)

            # IR learn wizard: pick up captured presses
            if self.screen_state == SCREEN_LEARN:
                self._learn_poll()
            # Wi-Fi wizard: pick up finished background scan/connect
            if self.screen_state in (SCREEN_WIFI_LIST, SCREEN_WIFI_CONNECT):
                self._wifi_poll()

            # keep the web UI's status in sync
            sel_name = ""
            if (self.screen_state == SCREEN_PLAYLISTS and self.cfg.playlists
                    and 0 <= self.pl_index < len(self.cfg.playlists)):
                sel_name = self.cfg.playlists[self.pl_index].display_name
            if time.time() - getattr(self, "_net_active_t", 0) > 10:
                self._net_active_t = time.time()
                self._net_active = iptv_net.default_interface()
            extra = {"network": dict(getattr(self, "net_info", {}),
                                     active=self._net_active)}
            if self.screen_state == SCREEN_LEARN:
                extra.update({"learn_idx": self._learn_idx,
                         "learn_total": len(ir.LEARN_BUTTONS_FULL),
                         "learn_got": len(self._learn_map)})
            self.web.set_status(
                self.screen_state,
                self.current_playlist.name if self.current_playlist else "",
                self.current_channel.name if self.current_channel else "",
                sel_name, extra)

            # periodically save a movie's position while it plays, so an
            # unexpected power loss still leaves a recent resume point
            # remember progress every ~5s (mpv can't be asked after it exits)
            if (self.screen_state == SCREEN_PLAYING and self._movie_url
                    and time.time() - getattr(self, "_last_prog_t", 0) > 5):
                self._last_prog_t = time.time()
                try:
                    pos, dur = self.player.time_pos(), self.player.duration()
                    if pos and dur:
                        self._last_progress = (self._movie_url, pos, dur)
                        if pos >= dur * 0.75:
                            self.movies.mark_watched(self._movie_url)
                except Exception:
                    pass
            if (self.screen_state == SCREEN_PLAYING and self.is_movie_playing()
                    and self.movie_menu is None
                    and time.time() - self._last_saved_pos > 30):
                self._save_movie_position()
                self._last_saved_pos = time.time()

            self.player.osd_tick()            # keep menus / banners drawn
            self._saver_tick()
            self._live_idle_tick()
            self._season_tick()
            if getattr(self, "_season_changed", False):
                self._season_changed = False
                self._season_apply()
            if self.cfg.simple_mode:
                self._simple_tick()
            if iptv_profiles.ACTIVE != self._loaded_profile and \
                    self.screen_state != SCREEN_PLAYING:
                self._apply_profile()

            if getattr(self, "_reload_pending", False) and \
                    self.screen_state not in (SCREEN_PLAYING, SCREEN_LEARN,
                                              SCREEN_WIFI_LIST,
                                              SCREEN_WIFI_KEYBOARD,
                                              SCREEN_WIFI_CONNECT,
                                              SCREEN_SEARCH, SCREEN_TEXT,
                                              SCREEN_ADDCAT) and \
                    not self.player.is_running():
                self._reload_pending = False
                self.reload_config()

            # Watchdog: mpv can hang (process alive but IPC frozen) after a
            # thermal stall - then buttons do nothing. Detect it and recover.
            if self.screen_state == SCREEN_PLAYING and self.player.is_running():
                now = time.time()
                if now - getattr(self, "_last_health_check", 0) > 5:
                    self._last_health_check = now
                    if self.player.is_responsive():
                        self._unresponsive_since = 0
                    else:
                        if not getattr(self, "_unresponsive_since", 0):
                            self._unresponsive_since = now
                        elif now - self._unresponsive_since > 10:
                            # Frozen for >10s. Restart the same stream; for a
                            # movie/episode resume from the last saved position.
                            self._unresponsive_since = 0
                            if self.is_movie_playing() and self._movie_url:
                                rec = self.movies.get_position(self._movie_url)
                                pos = int(rec.get("pos", 0)) if rec else 0
                                self.notify("Recovering playback...", 2)
                                self._start_movie(start=pos)
                            else:
                                self.notify("Recovering playback...", 2)
                                self._launch(self.current_channel.url, live=True)
                                self.screen_state = SCREEN_PLAYING

            # movies / episodes: subtitles by track name when the language code
            # does not match (once per video, after the tracks are known)
            if (self.screen_state == SCREEN_PLAYING and self.is_movie_playing()
                    and self.player.is_running()
                    and not getattr(self, "_subname_done", False)):
                now = time.time()
                if now - getattr(self, "_last_subname_try", 0) > 1.5:
                    self._last_subname_try = now
                    try:
                        langs = self.movies.sub_langs
                        if not langs or not self.player._tracks("sub"):
                            self._subname_done = not langs
                        else:
                            t_ = self.player.pick_sub_by_name(langs)
                            self._subname_done = True
                            if t_:
                                self.player.osd_message(
                                    "Subtitles: " + self._track_label(t_))
                    except Exception:
                        self._subname_done = True

            # movies / episodes: trim a padded bottom edge (thin green line)
            if (self.screen_state == SCREEN_PLAYING and self.is_movie_playing()
                    and self.player.is_running()
                    and not getattr(self, "_crop_done", False)):
                now = time.time()
                if now - getattr(self, "_last_crop_try", 0) > 1.5:
                    self._last_crop_try = now
                    self._crop_tries = getattr(self, "_crop_tries", 0) + 1
                    try:
                        self._crop_done = self.player.auto_crop()
                    except Exception:
                        self._crop_done = True
                    if self._crop_tries >= 25:      # ~40 s: stop trying
                        self._crop_done = True

            # Live stream that never started or ended while mpv stays alive
            # (--idle=yes): the screen would stay black. Retry, then give up.
            if (self.screen_state == SCREEN_PLAYING and self.player.is_running()
                    and not self.is_movie_playing() and self.current_channel):
                now = time.time()
                if now - getattr(self, "_last_idle_check", 0) > 2:
                    self._last_idle_check = now
                    if self.player.get_property("idle-active", False) is True:
                        since = getattr(self, "_idle_since", 0) or now
                        self._idle_since = since
                        if now - since > 12:
                            self._idle_since = 0
                            self._idle_tries = getattr(self, "_idle_tries", 0) + 1
                            if self._idle_tries <= (1 if self.cfg.simple_mode
                                                    else 3):
                                self.notify("Stream stopped - retrying...", 3)
                                self._launch(self.current_channel.url, live=True)
                                self.screen_state = SCREEN_PLAYING
                            elif self.cfg.simple_mode:
                                # dead channel: move on to the next one
                                self._idle_tries = 0
                                self._simple_fail += 1
                                if self._simple_fail >= len(self._simple_chans()):
                                    self._simple_fail = 0
                                    self._simple_set_msg(
                                        "No channel is working right now.\n"
                                        "Trying again in a moment...", retry=30)
                                else:
                                    self._simple_start(
                                        (self.ch_index + 1) %
                                        len(self._simple_chans()),
                                        keep_fail=True)
                            else:
                                self._idle_tries = 0
                                self.player.stop()
                                self._acquire_display()
                                self.screen_state = SCREEN_CHANNELS
                                self.notify("Stream not available", 5)
                                self._resume_scan()
                    else:
                        self._idle_since = 0
                        if getattr(self, "_idle_ok_since", 0) == 0:
                            self._idle_ok_since = now
                        elif now - self._idle_ok_since > 15:
                            self._idle_tries = 0
                            self._simple_fail = 0
            else:
                self._idle_since = 0
                self._idle_ok_since = 0

            # if video died unexpectedly, fall back to menu
            if (self.screen_state == SCREEN_PLAYING
                    and not self.player.is_running()
                    and not (self.cfg.simple_mode and self._simple_media_ended())):
                was_series = bool(self.current_playlist and getattr(
                    self.current_playlist, "is_series", False))
                if self.is_movie_playing():
                    # a movie/episode that ran to the end -> forget resume
                    if self._movie_url:
                        rec = self.movies.get_position(self._movie_url)
                        last = getattr(self, "_last_progress", None)
                        if (last and last[0] == self._movie_url and last[2]
                                and last[1] >= last[2] * 0.75) or \
                                (rec and rec.get("duration") and
                                 rec["pos"] >= rec["duration"] * 0.75):
                            self.movies.mark_watched(self._movie_url)
                        self.movies.clear_position(self._movie_url)
                    self._movie_url = None
                    self.movie_menu = None
                elif self.current_channel:
                    self.notify("Stream ended", 3)
                    if self.cfg.simple_mode:
                        self._simple_hold_until = time.time() + 3
                self._acquire_display()
                self.screen_state = (SCREEN_EPISODES if was_series
                                     else SCREEN_CHANNELS)
                if not was_series:
                    self._resume_scan()

            if self._display_active:
                # Only redraw when something actually changed (saves CPU on a
                # static menu). The clock's minute counts as a change.
                sig = (self.screen_state, self.pl_index, self.ch_index,
                       getattr(self, "power_index", 0),
                       getattr(self, "resume_index", 0),
                       self.series_index, self.season_index, self.episode_index,
                       self._info_ver, iptv_posters.version,
                       self.current_series["name"] if self.current_series else "",
                       self.current_playlist.name if self.current_playlist else "",
                       self.show_thumbs, iptv_posters.version,
                       self.section, self.menu_focus, self.live_sel,
                       self.simple_msg, self.cfg.simple_mode,
                       self.menu_prof, self.prof_sel, iptv_profiles.ACTIVE,
                       iptv_profiles.extra_count(), iptv_profiles.stamp(), self._pin_idx,
                       len(self._pin_buf), self._pin_msg,
                       iptv_livepics.dir_stamp(),
                       getattr(self, "_grid_index", 0),
                       self.scan_menu, self.sm_index,
                       self.thumbs.done if self.thumbs.is_scanning() else -1,
                       int(time.time() * 2) if self.screen_state == SCREEN_LOADING else 0,
                       time.strftime("%H:%M"),
                       self._start_url_sig(),
                       # learn/wifi wizard state
                       getattr(self, "_learn_idx", 0),
                       getattr(self, "_learn_msg", ""),
                       len(getattr(self, "_learn_map", {})),
                       getattr(self, "_wifi_index", 0),
                       getattr(self, "_wifi_scanning", False),
                       len(getattr(self, "_wifi_password", "")),
                       getattr(self, "_kb_row", 0), getattr(self, "_kb_col", 0),
                       getattr(self, "_kb_mode", ""),
                       getattr(self, "_wifi_status", ""),
                       (getattr(self.web, "last_vpn_conf", None) or ("",))[0],
                       (int(time.time() * 2) if self.screen_state in
                        (SCREEN_WIFI_LIST, SCREEN_WIFI_CONNECT)
                        and (getattr(self, "_wifi_scanning", False)
                             or getattr(self, "_wifi_connecting", False))
                        else 0),
                       self.message if time.time() < self.message_until else "",
                       self._anim_sig())
                if getattr(self, "_shutting_down", False):
                    sig = getattr(self, "_last_sig", None)   # keep shutdown image
                if sig != getattr(self, "_last_sig", None):
                    self._last_sig = sig
                    self._draw()
                    pygame.display.flip()
                # short sleep to yield the CPU while staying responsive
                time.sleep(0.05)
            else:
                # Headless (no TV): don't burn CPU. The web remote still works;
                # actions are handled above each iteration.
                time.sleep(0.1)

        self.player.stop()
        pygame.quit()

    def _key_to_action(self, key):
        return {
            pygame.K_UP: ir.UP,
            pygame.K_DOWN: ir.DOWN,
            pygame.K_LEFT: ir.LEFT,
            pygame.K_RIGHT: ir.RIGHT,
            pygame.K_RETURN: ir.OK,
            pygame.K_KP_ENTER: ir.OK,
            pygame.K_SPACE: ir.OK,
            pygame.K_BACKSPACE: ir.BACK,
            pygame.K_ESCAPE: ir.BACK,
            pygame.K_h: ir.HOME,
            pygame.K_m: ir.MENU,
            pygame.K_PLUS: ir.VOL_UP,
            pygame.K_EQUALS: ir.VOL_UP,
            pygame.K_MINUS: ir.VOL_DOWN,
            pygame.K_q: "quit",
        }.get(key)


def main():
    app = App()
    app.run()


if __name__ == "__main__":
    main()
