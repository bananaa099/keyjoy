# Run from the project folder:  python -m unittest discover -s tests -v
# Unit tests drive the Mapper's internal state directly and never start real keyboard/mouse
# listeners (that would both affect the real machine and pick up unrelated real input - see
# the module docstring in engine.py's development notes). The one exception, test_lifecycle,
# starts/stops a real session against the actual ViGEmBus driver and is skipped if that driver
# is not installed on the machine running the tests.
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import engine  # noqa: E402
import providers  # noqa: E402
import rules  # noqa: E402
import vgamepad as vg  # noqa: E402
from vault import ProfileStore, ProfileError  # noqa: E402


def driver_available() -> bool:
    try:
        vg.VX360Gamepad()
        return True
    except Exception:
        return False


HAS_DRIVER = driver_available()


class KeyNames(unittest.TestCase):
    def test_plain_character(self):
        class FakeKey:
            char = "W"
        self.assertEqual(engine.key_name(FakeKey()), "w")

    def test_special_keys(self):
        from pynput import keyboard
        self.assertEqual(engine.key_name(keyboard.Key.space), "space")
        self.assertEqual(engine.key_name(keyboard.Key.ctrl_l), "ctrl_l")
        self.assertEqual(engine.key_name(keyboard.Key.f8), "f8")

    def test_unmapped_key_returns_none(self):
        from pynput import keyboard
        self.assertIsNone(engine.key_name(keyboard.Key.media_volume_up))


class LeftStick(unittest.TestCase):
    def setUp(self):
        self.m = engine.Mapper()

    def test_single_direction(self):
        self.m._pressed_keys = {"w"}
        self.assertEqual(self.m._left_stick_vector(), (0.0, 1.0))

    def test_opposite_keys_cancel(self):
        self.m._pressed_keys = {"w", "s"}
        self.assertEqual(self.m._left_stick_vector(), (0.0, 0.0))

    def test_diagonal_is_normalized_to_unit_length(self):
        self.m._pressed_keys = {"w", "d"}
        x, y = self.m._left_stick_vector()
        self.assertAlmostEqual((x * x + y * y) ** 0.5, 1.0, places=6)
        self.assertAlmostEqual(x, y, places=6)

    def test_unbound_key_contributes_nothing(self):
        self.m._pressed_keys = {"z"}
        self.assertEqual(self.m._left_stick_vector(), (0.0, 0.0))


class MouseShaping(unittest.TestCase):
    def setUp(self):
        self.m = engine.Mapper()

    def test_deadzone_blocks_small_movement(self):
        # Sensitivity fixed at 1.0 so this test is about the deadzone alone, independent of
        # whatever the shipped default sensitivity happens to be.
        self.m.profile.update(mouse_deadzone=0.1, mouse_sensitivity=1.0)
        self.assertEqual(self.m._shape_axis(0.05), 0.0)

    def test_sign_is_preserved(self):
        self.m.profile.update(mouse_deadzone=0.0, mouse_curve=1.0, mouse_sensitivity=1.0)
        self.assertGreater(self.m._shape_axis(0.5), 0)
        self.assertLess(self.m._shape_axis(-0.5), 0)

    def test_curve_above_one_reduces_small_inputs_more_than_large(self):
        self.m.profile.update(mouse_deadzone=0.0, mouse_curve=2.0, mouse_sensitivity=1.0)
        small = self.m._shape_axis(0.2)
        large = self.m._shape_axis(0.8)
        self.assertLess(small, 0.2)        # curved down
        self.assertAlmostEqual(large, 0.64, places=6)

    def test_output_never_exceeds_unit_range(self):
        self.m.profile.update(mouse_sensitivity=5.0, mouse_deadzone=0.0, mouse_curve=1.0)
        self.assertLessEqual(abs(self.m._shape_axis(50.0)), 1.0)


class StickDecay(unittest.TestCase):
    def test_decays_toward_zero_when_target_is_zero(self):
        m = engine.Mapper()
        m._right_stick = [0.0, 0.0]
        m._right_stick_out = [1.0, -1.0]
        for _ in range(60):
            m._decay_step(1 / 90)
        self.assertAlmostEqual(m._right_stick_out[0], 0.0, places=2)
        self.assertAlmostEqual(m._right_stick_out[1], 0.0, places=2)

    def test_faster_decay_setting_converges_quicker(self):
        slow, fast = engine.Mapper(), engine.Mapper()
        for m, ms in ((slow, 300), (fast, 30)):
            m.profile["stick_decay_ms"] = ms
            m._right_stick = [0.0, 0.0]
            m._right_stick_out = [1.0, 0.0]
            for _ in range(5):
                m._decay_step(1 / 90)
        self.assertLess(fast._right_stick_out[0], slow._right_stick_out[0])

    def test_never_leaves_minus_one_to_one(self):
        m = engine.Mapper()
        m._right_stick = [1.0, 1.0]
        m._right_stick_out = [0.0, 0.0]
        for _ in range(500):
            m._decay_step(1 / 90)
            self.assertLessEqual(abs(m._right_stick_out[0]), 1.0001)
            self.assertLessEqual(abs(m._right_stick_out[1]), 1.0001)


class ButtonsAndTriggers(unittest.TestCase):
    """Uses the real ViGEmBus session so press/release actually reaches a virtual pad."""

    def setUp(self):
        if not HAS_DRIVER:
            self.skipTest("ViGEmBus driver not installed on this machine")
        self.m = engine.Mapper()
        ok, msg = self.m.start()
        self.assertTrue(ok, msg)

    def tearDown(self):
        self.m.stop()

    def test_button_tracked_while_held(self):
        self.m._apply_button("A", True)
        self.assertIn("A", self.m.get_state()["pressed_buttons"])
        self.m._apply_button("A", False)
        self.assertNotIn("A", self.m.get_state()["pressed_buttons"])

    def test_trigger_is_tracked_like_a_button(self):
        self.m._apply_button("RT", True)
        self.assertIn("RT", self.m.get_state()["pressed_buttons"])
        self.m._apply_button("RT", False)
        self.assertNotIn("RT", self.m.get_state()["pressed_buttons"])

    def test_disabling_blocks_new_button_presses(self):
        self.m.set_enabled(False)
        self.m._apply_button("A", True)
        self.assertNotIn("A", self.m.get_state()["pressed_buttons"])
        self.m.set_enabled(True)

    def test_toggle_engine_action_flips_enabled_without_touching_pad(self):
        before = self.m.is_enabled()
        self.m._apply_button("TOGGLE_ENABLED", True)
        self.assertEqual(self.m.is_enabled(), not before)
        self.assertEqual(self.m.get_state()["pressed_buttons"], [])

    def test_stop_releases_everything(self):
        self.m._apply_button("A", True)
        self.m._apply_button("RT", True)
        self.m.stop()
        self.assertEqual(self.m.get_state()["pressed_buttons"], [])
        self.assertFalse(self.m.is_running())


class Lifecycle(unittest.TestCase):
    def test_start_stop_start_again(self):
        if not HAS_DRIVER:
            self.skipTest("ViGEmBus driver not installed on this machine")
        m = engine.Mapper()
        ok, _ = m.start()
        self.assertTrue(ok)
        self.assertTrue(m.is_running())
        m.stop()
        self.assertFalse(m.is_running())
        ok2, _ = m.start()
        self.assertTrue(ok2)
        m.stop()

    def test_double_start_is_refused(self):
        if not HAS_DRIVER:
            self.skipTest("ViGEmBus driver not installed on this machine")
        m = engine.Mapper()
        m.start()
        ok, msg = m.start()
        self.assertFalse(ok)
        m.stop()

    def test_missing_driver_reports_a_clear_error(self):
        # Simulate "no driver": vgamepad raises whenever it can't reach ViGEmBus.
        m = engine.Mapper()
        real_cls = engine.vg.VX360Gamepad
        engine.vg.VX360Gamepad = lambda: (_ for _ in ()).throw(RuntimeError("no bus"))
        try:
            ok, msg = m.start()
            self.assertFalse(ok)
            self.assertIn("ViGEmBus", msg)
        finally:
            engine.vg.VX360Gamepad = real_cls


class Vault(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="keyjoy-test-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_default_profile_created_on_first_use(self):
        store = ProfileStore(self.tmp)
        names = store.list_profiles()
        self.assertIn(rules.DEFAULT_PROFILE["name"], names)

    def test_save_load_roundtrip(self):
        store = ProfileStore(self.tmp)
        profile = dict(rules.DEFAULT_PROFILE)
        profile["mouse_sensitivity"] = 2.5
        store.save("My Game", profile)
        loaded = store.load("My Game")
        self.assertEqual(loaded["mouse_sensitivity"], 2.5)
        self.assertIn("My Game", store.list_profiles())

    def test_missing_profile_raises(self):
        store = ProfileStore(self.tmp)
        with self.assertRaises(ProfileError):
            store.load("does not exist")

    def test_delete(self):
        store = ProfileStore(self.tmp)
        store.save("Temp", rules.DEFAULT_PROFILE)
        store.delete("Temp")
        self.assertNotIn("Temp", store.list_profiles())

    def test_name_with_odd_characters_is_slugified_safely(self):
        store = ProfileStore(self.tmp)
        store.save("GTA: Victory / Test?", rules.DEFAULT_PROFILE)
        self.assertIn("GTA: Victory / Test?", store.list_profiles())
        self.assertTrue(os.path.isfile(store._path("GTA: Victory / Test?")))


class ProvidersFlow(unittest.TestCase):
    def setUp(self):
        # providers.APP_DIR is computed once, at import time, from LOCALAPPDATA - setting the
        # env var here is too late to affect it, so without patching APP_DIR itself these tests
        # would silently read and overwrite the real user's profile data on this machine.
        self.appdata = tempfile.mkdtemp(prefix="keyjoy-test-appdata-")
        os.environ["LOCALAPPDATA"] = self.appdata
        self._real_app_dir = providers.APP_DIR
        providers.APP_DIR = os.path.join(self.appdata, "KeyJoy")
        providers._INIT_DONE = False
        providers._STORE = None
        providers._MAPPER = None

    def tearDown(self):
        try:
            providers.stop_mapping()
        except Exception:
            pass
        providers.APP_DIR = self._real_app_dir
        providers._INIT_DONE = False
        providers._STORE = None
        providers._MAPPER = None
        shutil.rmtree(self.appdata, ignore_errors=True)

    def test_isolation_never_touches_the_real_profile_directory(self):
        # Regression test for the bug above: importing providers fixes APP_DIR to the real
        # %LOCALAPPDATA%\KeyJoy once, at import time, so this asserts the patched value is what
        # _init() actually uses, and that nothing in this test class can write outside self.appdata.
        self.assertNotEqual(providers.APP_DIR, self._real_app_dir)
        self.assertTrue(providers.APP_DIR.startswith(self.appdata))
        providers._init()
        self.assertTrue(os.path.commonpath([providers._STORE.dir, self.appdata]) == os.path.normpath(self.appdata))

    def test_set_binding_is_one_key_per_target(self):
        providers._init()
        ok, _ = providers.set_binding("key", "j", "A")
        self.assertTrue(ok)
        ok, _ = providers.set_binding("key", "k", "A")
        self.assertTrue(ok)
        profile = providers.get_profile()
        a_keys = [k for k, v in profile["key_bindings"].items() if v == "A"]
        self.assertEqual(a_keys, ["k"])  # j's binding to A was replaced, not duplicated

    def test_unbind(self):
        providers._init()
        providers.set_binding("key", "j", "A")
        providers.set_binding("key", "j", "(unbound)")
        self.assertNotIn("j", providers.get_profile()["key_bindings"])

    def test_save_and_load_profile(self):
        providers._init()
        providers.set_setting("mouse_sensitivity", 3.0)
        ok, _ = providers.save_profile_as("Custom")
        self.assertTrue(ok)
        providers.set_setting("mouse_sensitivity", 1.0)
        ok, _ = providers.load_profile("Custom")
        self.assertTrue(ok)
        self.assertEqual(providers.get_profile()["mouse_sensitivity"], 3.0)

    def test_cannot_delete_last_profile(self):
        providers._init()
        for name in providers.list_profiles():
            if name != rules.DEFAULT_PROFILE["name"]:
                providers.delete_profile(name)
        ok, msg = providers.delete_profile(providers.list_profiles()[0])
        self.assertFalse(ok)

    @unittest.skipUnless(HAS_DRIVER, "ViGEmBus driver not installed on this machine")
    def test_start_stop_through_providers(self):
        ok, _ = providers.start_mapping()
        self.assertTrue(ok)
        self.assertTrue(providers.get_status()["running"])
        providers.stop_mapping()
        self.assertFalse(providers.get_status()["running"])


if __name__ == "__main__":
    unittest.main()
