"""Unit tests for core EasyIPTVBox helpers (stdlib only, no hardware needed)."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

APP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app"))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import iptv_config
import iptv_epg
import iptv_input
import iptv_movies
import iptv_player
import iptv_stream


class TestStreamHelpers(unittest.TestCase):
    def test_parse_range(self):
        self.assertEqual(iptv_stream._parse_range("bytes=0-99", 1000), (0, 99))
        self.assertEqual(iptv_stream._parse_range("bytes=100-", 1000), (100, 999))
        self.assertEqual(iptv_stream._parse_range("bytes=-50", 1000), (950, 999))
        self.assertEqual(iptv_stream._parse_range("bytes=0-5000", 1000), (0, 999))
        self.assertIsNone(iptv_stream._parse_range("", 1000))
        self.assertIsNone(iptv_stream._parse_range("items=0-10", 1000))

    def test_extra_cache_bounded(self):
        with iptv_stream._extra_lock:
            iptv_stream._extra.clear()
        cap = iptv_stream.MAX_EXTRA_ITEMS
        for i in range(cap + 50):
            iptv_stream._extra_put({"id": "id%d" % i, "kind": "movie"})
        with iptv_stream._extra_lock:
            self.assertEqual(len(iptv_stream._extra), cap)
            self.assertNotIn("id0", iptv_stream._extra)
            self.assertIn("id%d" % (cap + 49), iptv_stream._extra)
            iptv_stream._extra.clear()

    def test_busy_thread_safe(self):
        self.assertIsInstance(iptv_stream.busy(grace=0), bool)

    def test_prune_cache_enforces_size_cap(self):
        with tempfile.TemporaryDirectory() as td:
            old_dir = iptv_stream.STREAM_DIR
            old_cap = iptv_stream.MAX_CACHE_BYTES
            try:
                iptv_stream.STREAM_DIR = td
                iptv_stream.MAX_CACHE_BYTES = 25
                for i in range(4):
                    bp = os.path.join(td, "m%d.bin" % i)
                    mp = os.path.join(td, "m%d.json" % i)
                    with open(bp, "wb") as f:
                        f.write(b"x" * 10)
                    with open(mp, "w") as f:
                        json.dump({"size": 100}, f)
                    os.utime(bp, (1000 + i, 1000 + i))
                iptv_stream.prune_cache({"m0", "m1", "m2", "m3"})
                bins = sorted(f for f in os.listdir(td) if f.endswith(".bin"))
                self.assertEqual(bins, ["m2.bin", "m3.bin"])
            finally:
                iptv_stream.STREAM_DIR = old_dir
                iptv_stream.MAX_CACHE_BYTES = old_cap

    def test_hls_cmd_low_probe_and_short_segments(self):
        cmd = iptv_stream._hls_cmd("http://example/live.ts", "/tmp/x")
        self.assertIn("-probesize", cmd)
        self.assertIn("-analyzeduration", cmd)
        self.assertIn("-hls_time", cmd)
        self.assertEqual(cmd[cmd.index("-hls_time") + 1], "2")


class TestInputDecoder(unittest.TestCase):
    def test_is_repeat_frame(self):
        self.assertTrue(iptv_input.is_repeat_frame("+9000 -2250 +560"))
        self.assertFalse(iptv_input.is_repeat_frame("+9000 -4500 +560 -560"))

    def test_decode_raw_frame_nec(self):
        # Leader (+9000 -4500) + 32 zero bits (+560 -560)
        parts = ["+9000", "-4500"] + ["+560", "-560"] * 32 + ["+560", "-40000"]
        code = iptv_input.decode_raw_frame(" ".join(parts))
        self.assertEqual(code, "nec:0x00000000")

    def test_decode_raw_frame_truncated(self):
        parts = ["+9000", "-4500"] + ["+560", "-560"] * 10
        self.assertIsNone(iptv_input.decode_raw_frame(" ".join(parts)))


class TestEpgMatching(unittest.TestCase):
    def test_norm_and_score(self):
        self.assertEqual(iptv_epg._norm("NO: NRK 1 FHD (Backup)"), "nrk 1")
        t1, n1 = iptv_epg._tokens("NRK1 HD"), iptv_epg._norm("NRK1 HD")
        t2, n2 = iptv_epg._tokens("NRK1.Norway.no"), iptv_epg._norm("NRK1.Norway.no")
        self.assertGreaterEqual(iptv_epg._score(t1, n1, t2, n2), 0.9)

    def test_match_channels_inverted_index(self):
        epg_norm = [
            ("NRK1.no", "nrk 1 norway", {"nrk", "1", "norway"}, "no"),
            ("BBC1.uk", "bbc one uk", {"bbc", "one", "uk"}, "uk"),
            ("SVT1.se", "svt 1 sweden", {"svt", "1", "sweden"}, "se"),
        ]
        mapping, wanted = iptv_epg._match_channels(
            [("nrk1.no", "NO: NRK 1 HD"), ("bbc1.uk", "UK: BBC One")],
            epg_norm, min_score=0.5)
        self.assertEqual(mapping["nrk1.no"], "NRK1.no")
        self.assertEqual(mapping["bbc1.uk"], "BBC1.uk")
        self.assertEqual(wanted, {"NRK1.no", "BBC1.uk"})


class TestConfigHelpers(unittest.TestCase):
    def test_stream_url_encodes_credentials(self):
        url = iptv_config._stream_url("http://host:80", "live", "u@1", "p#?&2", 42, "ts")
        self.assertEqual(url, "http://host:80/live/u%401/p%23%3F%262/42.ts")

    def test_write_json_atomic(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "sub", "data.json")
            iptv_config._write_json_atomic(p, {"ok": True, "n": 3})
            with open(p, "r", encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"ok": True, "n": 3})
            leftovers = [x for x in os.listdir(os.path.dirname(p)) if x.endswith(".tmp")]
            self.assertEqual(leftovers, [])

    def test_epg_parse_into_iterparse(self):
        xml = (b'<?xml version="1.0"?><tv>'
               b'<programme channel="c1" start="20261221120000 +0000" '
               b'stop="20261221130000 +0000"><title>News</title></programme>'
               b'<programme channel="c1" start="20261221100000 +0000" '
               b'stop="20261221110000 +0000"><title>Morning</title></programme>'
               b'</tv>')
        epg = iptv_config.EPG([])
        merged = {}
        epg._parse_into(xml, merged)
        self.assertEqual([t for _, _, t in merged["c1"]], ["Morning", "News"])


class TestMovieState(unittest.TestCase):
    def test_save_position_single_persist_and_lang_sync(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(iptv_movies.iptv_profiles, "state_dir", return_value=td):
                ms1 = iptv_movies.MovieState()
                ms2 = iptv_movies.MovieState()
                with mock.patch.object(ms1, "_persist", wraps=ms1._persist) as spy:
                    ms1.save_position("http://x/m.mp4", 900, 1000)
                    self.assertEqual(spy.call_count, 1)
                ms2._sync_t = 0.0
                self.assertTrue(ms2.is_watched("http://x/m.mp4"))
                ms1.set_audio_lang("nor")
                ms2._sync_t = 0.0
                self.assertEqual(ms2.audio_langs, ["nor"])


class TestPlayerIpc(unittest.TestCase):
    def test_unique_request_ids(self):
        p = iptv_player.Player()
        ids = {p._next_req_id() for _ in range(50)}
        self.assertEqual(len(ids), 50)

    def test_play_reuses_mpv_via_loadfile(self):
        p = iptv_player.Player()
        p.is_live = True
        with mock.patch.object(p, "is_running", return_value=True), \
                mock.patch.object(p, "_command", return_value=True) as cmd, \
                mock.patch.object(p, "stop") as stop:
            p.play("http://x/live/2.ts", live=True, audio_delay=0.1)
            stop.assert_not_called()
            calls = [c.args for c in cmd.call_args_list]
            self.assertTrue(any(c[0] == "loadfile" and c[1] == "http://x/live/2.ts"
                                for c in calls))


if __name__ == "__main__":
    unittest.main()
