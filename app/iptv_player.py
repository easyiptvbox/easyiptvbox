"""Controls an mpv process that renders video directly on the screen (DRM)."""
import os
import json
import socket
import subprocess
import time

IPC_SOCKET = "/tmp/iptv-mpv.sock"


class Player:
    def __init__(self):
        self.proc = None
        self._sock = None
        self.is_live = False
        # Volume and mute belong to the box, not to one stream: every channel
        # or movie starts a new mpv, so they are remembered here (until the
        # box restarts) and handed to each new mpv.
        self.volume = 100
        self.muted = False
        # on-screen overlay (movie menu, channel banner): kept alive by
        # osd_tick() so a lost or un-redrawn first update never leaves it
        # invisible
        self._ov = {}              # id -> (ass text, (res_x, res_y)) currently shown
        self._ov_n = 0
        self._ov_at = 0.0
        self._req_id = 100
        self._last_ipc_ok = 0.0

    def _next_req_id(self):
        self._req_id = (self._req_id + 1) % 1000000 + 100
        return self._req_id

    def is_running(self):
        return self.proc is not None and self.proc.poll() is None

    def is_responsive(self):
        """True if mpv answers IPC. A frozen mpv (process alive but IPC hung,
        or the IPC listener gone) returns False so callers can recover.

        Uses a fresh short-lived connection so a wedged cached socket cannot
        mask the problem, and never blocks for more than ~0.6s."""
        if not self.is_running():
            return False
        s = None
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(0.6)
            s.connect(IPC_SOCKET)
            s.sendall((json.dumps({"command": ["get_property", "mpv-version"],
                                   "request_id": 99}) + "\n").encode())
            deadline = time.time() + 0.6
            buf = b""
            while time.time() < deadline:
                try:
                    chunk = s.recv(65536)
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk
                for line in buf.split(b"\n"):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        j = json.loads(line)
                    except ValueError:
                        continue
                    if j.get("request_id") == 99 and j.get("error") == "success":
                        return True
            return False
        except OSError:
            return False
        finally:
            if s is not None:
                try:
                    s.close()
                except OSError:
                    pass

    def _load_file(self, url, start=0, alang=None, slang=None, want_subs=True,
                   audio_delay=0.0):
        """Replace the current stream in an already-running mpv instance via
        IPC `loadfile` (avoids process respawn and DRM teardown on channel zap)."""
        opts = []
        if alang:
            opts.append("alang=" + str(alang))
        if want_subs and slang:
            opts.append("slang=" + str(slang))
            opts.append("sid=auto")
        else:
            opts.append("sid=no")
        if start and start > 0:
            opts.append("start=+%d" % int(start))
        if audio_delay:
            opts.append("audio-delay=%.3f" % float(audio_delay))
        else:
            opts.append("audio-delay=0")
        opts.append("volume=%d" % int(self.volume))
        opts.append("mute=%s" % ("yes" if self.muted else "no"))
        # Clear any active overlay before switching
        self.osd_clear()
        self._last_ipc_ok = time.time()
        if opts:
            return bool(self._command("loadfile", url, "replace", -1,
                                      ",".join(opts)))
        return bool(self._command("loadfile", url, "replace"))

    def play(self, url, start=0, alang=None, slang=None, want_subs=True,
             live=False, audio_delay=0.0, reuse=True):
        """Start (or replace) playback of a stream URL fullscreen.

        start:  seconds to seek to on load (resume).
        alang:  preferred audio language code (e.g. "eng", "nor").
        slang:  preferred subtitle language code, or None.
        want_subs: whether subtitles should be shown at all.
        live:   True for live TV -> keep a back-buffer so the user can pause
                and rewind (timeshift).
        audio_delay: seconds to shift audio vs video (negative = audio earlier).
        reuse:  True to switch streams via IPC `loadfile` when mpv is already
                running in the same mode (live vs movie).
        """
        want_live = bool(live)
        if reuse and self.is_running() and self.is_live == want_live:
            if self._load_file(url, start=start, alang=alang, slang=slang,
                               want_subs=want_subs, audio_delay=audio_delay):
                return
        self.stop()
        self.is_live = want_live
        try:
            if os.path.exists(IPC_SOCKET):
                os.remove(IPC_SOCKET)
        except OSError:
            pass
        cmd = [
            "mpv",
            "--fullscreen",
            "--gpu-context=drm",
            # Output 1080p and let mpv pick the refresh rate that matches the
            # video (so 50fps content uses a 50 Hz mode, 25/30fps uses 60 Hz)
            # instead of always 1080p60. This stops the constant frame dropping
            # that made high-framerate channels look laggy.
            "--drm-mode=1920x1080",
            "--hwdec=auto-safe",
            "--interpolation=no",
            # Cheap scalers - the vc4 GPU can't run the fancy ones at 4K/50.
            "--scale=bilinear",
            "--dscale=bilinear",
            "--cscale=bilinear",
            "--tone-mapping=clip",
            "--framedrop=vo",
            # Generous buffering for live streams so brief network hiccups
            # don't underrun the audio (which was cutting out after ~1 min).
            "--cache=yes",
            "--cache-secs=30",
            "--demuxer-max-bytes=150M",
            "--demuxer-readahead-secs=20",
            # Audio output: use ALSA straight to the connected HDMI with a
            # moderate buffer to keep zap/seek latency low without underruns.
            "--ao=alsa",
            "--audio-buffer=0.2",
            "--audio-fallback-to-null=yes",
            "--force-window=yes",
            "--idle=yes",
            "--no-osc",
            "--no-input-default-bindings",
            "--no-terminal",
            "--msg-level=all=error",
            "--input-ipc-server=" + IPC_SOCKET,
            "--network-timeout=30",
            "--user-agent=IPTVPlayer/1.0",
        ]
        if live:
            # Live TV has no on-screen menu, so we can use the classic gpu VO in
            # "dumb mode": the vc4 then downscales even 4K/50fps HDR with almost
            # no frame drops. Plus a rewindable back-buffer for pause/skip.
            cmd += [
                "--vo=gpu",
                "--gpu-dumb-mode=yes",
                # Use audio as the master clock (don't resample audio to the
                # display). This keeps A/V sync tight and avoids the subtle
                # audio artefacts that display-resample introduced, while the
                # dumb-mode gpu VO still plays 4K/50 smoothly.
                "--video-sync=audio",
                "--cache-secs=1800",              # keep up to 30 min buffered
                "--demuxer-max-bytes=400M",       # forward buffer cap
                "--demuxer-max-back-bytes=400M",  # rewindable back-buffer
                "--force-seekable=yes",           # allow seeking within cache
            ]
        else:
            # Movies / series need mpv's on-screen menus (audio/subtitles/etc).
            # The gpu-next (libplacebo) VO crashes on the Pi 5's vc4 after a
            # short while with "MESA: error: Export failed", so use the classic
            # gpu VO instead. We do NOT enable gpu-dumb-mode here so the OSD
            # menus still render. video-sync=display-resample keeps playback
            # smooth and judder-free.
            cmd += ["--vo=gpu", "--video-sync=display-resample",
                    # a jump in a movie sometimes hangs on the provider's side;
                    # give up on a silent connection sooner and ask again
                    "--network-timeout=10"]
        # Preferred languages: mpv picks the best matching track automatically.
        if alang:
            cmd.append("--alang=" + alang)
        if want_subs and slang:
            cmd.append("--slang=" + slang)
            cmd.append("--sid=auto")
        else:
            cmd.append("--sid=no")
        if start and start > 0:
            cmd.append("--start=+%d" % int(start))
        if audio_delay:
            cmd.append("--audio-delay=%.3f" % float(audio_delay))
        cmd.append("--volume=%d" % int(self.volume))
        cmd.append("--mute=%s" % ("yes" if self.muted else "no"))
        cmd.append(url)
        env = dict(os.environ)
        self.proc = subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
        # wait for the ipc socket to appear
        for _ in range(50):
            if os.path.exists(IPC_SOCKET):
                break
            time.sleep(0.1)

    def _connect(self):
        if self._sock:
            return self._sock
        if not os.path.exists(IPC_SOCKET):
            return None
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(1.0)
            s.connect(IPC_SOCKET)
            self._sock = s
            return s
        except OSError:
            return None

    @staticmethod
    def _drain(s):
        """Throw away what mpv has sent us (replies, events) so the socket
        never fills up."""
        try:
            s.setblocking(False)
            while True:
                if not s.recv(65536):
                    break
        except (BlockingIOError, InterruptedError):
            pass
        except OSError:
            pass
        finally:
            try:
                s.settimeout(1.0)
            except OSError:
                pass

    def _command(self, *args):
        """Send a command to mpv (no reply is waited for). A failed send is
        retried once on a fresh connection instead of being lost."""
        payload = (json.dumps({"command": list(args)}) + "\n").encode()
        for _attempt in (0, 1):
            s = self._connect()
            if not s:
                return None
            try:
                self._drain(s)
                s.sendall(payload)
                return True
            except OSError:
                try:
                    s.close()
                except OSError:
                    pass
                self._sock = None
        print("mpv command failed: %s" % (args[0] if args else "?"), flush=True)
        return None

    def get_property(self, name, default=None):
        """Query an mpv property and return its value (or default).

        Uses a unique request_id per call and drains stale replies first so a
        late reply from a timed-out query can never corrupt the next call.
        Bounded to ~1s total so a wedged mpv IPC can never stall the caller.
        On any error/timeout the cached socket is dropped so the next call
        reconnects fresh."""
        s = self._connect()
        if not s:
            return default
        rid = self._next_req_id()
        try:
            self._drain(s)
            req = json.dumps({"command": ["get_property", name],
                              "request_id": rid}) + "\n"
            s.sendall(req.encode())
            s.settimeout(0.4)
            deadline = time.time() + 1.0
            buf = b""
            while time.time() < deadline:
                try:
                    chunk = s.recv(65536)
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk
                # keep only whole lines; look for our reply
                *lines, buf = buf.split(b"\n")
                for line in lines:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        j = json.loads(line)
                    except ValueError:
                        continue
                    if j.get("request_id") == rid and "error" in j:
                        self._last_ipc_ok = time.time()
                        if j.get("error") == "success":
                            return j.get("data", default)
                        return default
            # timed out without our reply -> assume the socket is unhealthy
            self._sock = None
            return default
        except OSError:
            self._sock = None
            return default

    def set_property(self, name, value):
        self._command("set_property", name, value)

    def auto_crop(self):
        """Clean up the picture of movies / episodes with odd metadata.

        1. Padding rows: a decoded height that is not a multiple of 8 (for
           example 3840x1754) can show a thin green line at the bottom, so
           trim it to a multiple of 16 (1754 -> 1744). Normal heights such
           as 1080, 2160 or 800 are left alone.
        2. Wrong aspect ratio: some files store a wide picture (for example
           3840x1754, 2.19:1) but are tagged 16:9, which stretches the image
           vertically. HD/4K video has square pixels, so when the picture is
           clearly wider than the tagged shape, show it at its real shape.

        Returns True when this video has been handled (or nothing to do),
        False if the size is not known yet."""
        vp = self.get_property("video-params")
        dar = vp.get("aspect") if isinstance(vp, dict) else None
        # right after start mpv reports the size before the display shape:
        # wait until both are known, otherwise the aspect step would be skipped
        if (not isinstance(vp, dict) or not vp.get("w") or not vp.get("h")
                or not isinstance(dar, (int, float)) or dar <= 0
                or not vp.get("dh")):
            return False
        w, h = int(vp["w"]), int(vp["h"])
        want_crop, want_aspect = None, None
        if h > 64 and h % 8:        # odd height: the decoder pads the frame
            ch = h - h % 16         # trim to a multiple of 16 (8 was not enough)
            want_crop = "%dx%d+0+0" % (w, ch)
            h = ch
        if w >= 1280 and h > 64 and w / float(vp["h"]) > dar * 1.08:
            # keep the real shape of the picture after cropping
            want_aspect = round(w / float(h), 6)
        if want_crop:
            self.set_property("video-crop", want_crop)
        if want_aspect:
            self.set_property("video-aspect-override", want_aspect)
        # make sure mpv really took the values; otherwise try again
        if want_crop and self.get_property("video-crop") != want_crop:
            return False
        if want_aspect:
            got = self.get_property("video-aspect-override")
            if not isinstance(got, (int, float)) or abs(got - want_aspect) > 1e-3:
                return False
        return True

    # -- movie playback controls ----------------------------------------
    def toggle_pause(self):
        self._command("cycle", "pause")

    def is_paused(self):
        return bool(self.get_property("pause", False))

    def time_pos(self):
        v = self.get_property("time-pos", 0)
        return float(v) if v is not None else 0.0

    def duration(self):
        v = self.get_property("duration", 0)
        return float(v) if v is not None else 0.0

    def seek_to(self, seconds):
        self._command("seek", float(seconds), "absolute")

    def seek_relative(self, seconds):
        self._command("seek", float(seconds), "relative")

    def seek_to_live(self):
        """Jump to the live edge (end of the buffer) of a live stream."""
        # Seek to the end of the demuxer cache (the live edge).
        state = self.get_property("demuxer-cache-state", {}) or {}
        end = state.get("cache-end")
        if isinstance(end, (int, float)) and end > 0:
            self._command("seek", float(end) - 1.0, "absolute")
        else:
            # fallback: large forward seek clamps to the end
            self._command("seek", 100000, "relative")

    def audio_tracks(self):
        return self._tracks("audio")

    def sub_tracks(self):
        return self._tracks("sub")

    def _tracks(self, ttype):
        tl = self.get_property("track-list", []) or []
        out = []
        for t in tl:
            if t.get("type") == ttype:
                out.append({
                    "id": t.get("id"),
                    "lang": t.get("lang", ""),
                    "title": t.get("title", ""),
                    "selected": bool(t.get("selected")),
                    "default": bool(t.get("default")),
                })
        return out

    def current_aid(self):
        return self.get_property("aid", None)

    def current_sid(self):
        return self.get_property("sid", None)

    def set_audio(self, aid):
        self._command("set_property", "aid", aid)

    # language-name words per ISO code, for tracks tagged with an odd code
    _LANG_NAMES = {"nor": ("norw", "norsk", "bokm", "nynorsk"),
                   "nob": ("norw", "norsk", "bokm"),
                   "nno": ("nynorsk", "norw"),
                   "eng": ("english", "engelsk"), "swe": ("swed", "svensk"),
                   "dan": ("dan", "dansk"), "fin": ("finn", "fin", "suomi"),
                   "ger": ("german", "deutsch", "tysk"),
                   "fre": ("french", "fran"), "spa": ("span", "castil"),
                   "ita": ("ital",), "dut": ("dutch", "neder")}

    def pick_sub_by_name(self, langs):
        """When mpv's --slang found no track (odd language code), choose the
        first preferred language whose name appears in a track title.
        Returns the chosen track, or None. Never overrides a track mpv
        already selected."""
        subs = self._tracks("sub")
        if not subs or any(t["selected"] for t in subs):
            return None
        for lang in langs:
            low = lang.lower()
            if any((t.get("lang") or "").lower() == low for t in subs):
                return None            # a proper match exists: mpv handles it
        for lang in langs:
            words = self._LANG_NAMES.get(lang.lower(), ())
            for t in subs:
                title = (t.get("title") or "").lower()
                if title and any(w in title for w in words):
                    self.set_sub(t["id"])
                    return t
        return None

    def set_sub(self, sid):
        # sid can be an int id or "no"
        self._command("set_property", "sid", sid)

    # -- on-screen overlay (ASS) drawn over the video by mpv itself -----
    def osd_show(self, ass_text, overlay_id=1, res=None):
        """res=(w, h) gives the text its own coordinate space (for \\pos and
        drawings); without it mpv's default is used."""
        self._ov[overlay_id] = (ass_text, res)
        self._ov_n = 0
        self._ov_at = time.time() + 0.15
        self._send_overlay(overlay_id, ass_text, res)

    def _send_overlay(self, overlay_id, text, res):
        if res:
            self._command("osd-overlay", overlay_id, "ass-events", text,
                          res[0], res[1])
        else:
            self._command("osd-overlay", overlay_id, "ass-events", text)

    def osd_tick(self):
        """Re-send the overlays shortly after they were drawn and then now and
        then while they are shown: mpv sometimes does not draw the first update
        (for example right after pausing), and a lost update must not leave
        the menu invisible. The text gets a harmless changing comment so mpv
        treats it as new."""
        if not self._ov or time.time() < self._ov_at:
            return
        self._ov_n += 1
        self._ov_at = time.time() + (0.3 if self._ov_n < 4 else 2.0)
        for oid, (text, res) in list(self._ov.items()):
            self._send_overlay(oid, text + "{r%d}" % (self._ov_n % 1000), res)

    def osd_clear(self, overlay_id=None):
        """Remove one overlay, or all of them."""
        ids = list(self._ov) if overlay_id is None else [overlay_id]
        if overlay_id is None:
            ids = sorted(set(ids) | {1})
            self._ov = {}
        else:
            self._ov.pop(overlay_id, None)
        for oid in ids:
            self._command("osd-overlay", oid, "none", "")

    def osd_message(self, text, seconds=2.0):
        self._command("show-text", text, int(seconds * 1000))

    def volume_up(self):
        self.volume = min(130, self.volume + 10)
        self._command("set_property", "volume", self.volume)

    def volume_down(self):
        self.volume = max(0, self.volume - 10)
        self._command("set_property", "volume", self.volume)

    def toggle_mute(self):
        self.muted = not self.muted
        self._command("cycle", "mute")

    def _remember_audio(self):
        """Keep the volume / mute of the running mpv (best effort).
        Skipped if IPC has gone unresponsive so stop() never stalls."""
        if not self.is_running():
            return
        if self._last_ipc_ok and time.time() - self._last_ipc_ok > 15:
            return
        v = self.get_property("volume", None)
        if v is None:
            return
        m = self.get_property("mute", None)
        if isinstance(v, (int, float)):
            self.volume = max(0, min(130, int(round(v))))
        if isinstance(m, bool):
            self.muted = m

    def stop(self):
        self._ov = {}
        self._remember_audio()
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        if self.is_running():
            try:
                self._command("quit")
                self.proc.wait(timeout=2)
            except Exception:
                try:
                    self.proc.terminate()
                    self.proc.wait(timeout=2)
                except Exception:
                    self.proc.kill()
        self.proc = None
