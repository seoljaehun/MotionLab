"""T056: 화면 갱신과 물리 계산의 독립성 (specs/003-windows-integration/spec.md FR-013, SC-009)."""

import unittest

from _app import spin, viewer, wait_live, wait_until

PATH = "single-obstacle_arc-detour-high_ref"  # 4.5 s: long enough to restore the window before the end
MODES = ("KINEMATIC", "PHYSICS")
SLOW_FPS, NORMAL_FPS = 10, 60  # below and above the 30 states that Core publishes each second
MINIMIZED_S = 1.0


class RefreshTest(unittest.TestCase):
    def start(self, window, mode):
        scene = next(item for item in window.connection.welcome["catalog"]["scenes"] if PATH in item["path_ids"])
        if window.connection.scene["scene_key"] != scene["key"]:
            window.commands.select_scene(scene["key"])
            wait_until(lambda: window.connection.scene["scene_key"] == scene["key"])
            wait_live(window)
        window.commands.start(PATH, mode)
        wait_until(lambda: self.running(window) and window.connection.snapshot["execution"]["tick"] > 0)

    @staticmethod
    def running(window):
        execution = window.connection.snapshot["execution"]
        return execution is not None and execution["status"] == "RUNNING"

    def finish(self, window):
        """Wait for the end and return what the run computed and how often it was drawn."""
        wait_until(lambda: window.connection.result is not None, 60)
        wait_live(window)
        self.assertEqual(window.connection.attempt, 1)  # never reconnected
        execution, meter = window.connection.snapshot["execution"], window.view.meter
        self.assertEqual(window.connection.result["run_id"], execution["run_id"])
        return dict(result=window.connection.result, steps=(execution["tick"], execution["total_ticks"]),
                    updates=meter.updates, rate=meter.average_hz)

    def run_at(self, port, mode, max_fps):
        with viewer(port, max_fps=max_fps) as window:
            wait_live(window)
            self.start(window, mode)
            return self.finish(window)

    def run_minimized(self, port, mode):
        with viewer(port) as window:
            wait_live(window)
            self.start(window, mode)
            window.showMinimized()
            spin(0.2)  # a frame that was already on its way may still arrive
            self.assertTrue(window.isMinimized())
            drawn = []
            window.view.state_drawn.connect(lambda: drawn.append(window.view.drawn_seq))
            before = window.connection.snapshot
            spin(MINIMIZED_S)
            hidden = window.connection.snapshot
            self.assertEqual(drawn, [])
            self.assertGreater(hidden["seq"], before["seq"])
            self.assertGreater(hidden["execution"]["tick"], before["execution"]["tick"])
            self.assertTrue(self.running(window), "the run ended before the window was restored")
            window.showNormal()
            wait_until(lambda: drawn)
            self.assertGreaterEqual(drawn[0], hidden["seq"])  # not a state from before or during the break
            self.assertTrue(self.running(window), "the run ended before the window was drawn again")
            return self.finish(window)

    def test_drawing_never_changes_the_run(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                # One Core for each run: the result of an earlier run would otherwise arrive on connection.
                runs = {}
                for name, run in (("slow", lambda port: self.run_at(port, mode, SLOW_FPS)),
                                  ("normal", lambda port: self.run_at(port, mode, NORMAL_FPS)),
                                  ("minimized", lambda port: self.run_minimized(port, mode))):
                    with self.windows.start_core("scene/default") as port:
                        runs[name] = run(port)
                for name, run in runs.items():
                    self.windows.measure(self.id(), f"display_updates[{mode},{name}]", run["updates"], "count")
                    self.windows.measure(self.id(), f"update_rate[{mode},{name}]", run["rate"], "Hz")
                    unit = "physics steps" if mode == "PHYSICS" else "ticks"
                    self.windows.measure(self.id(), f"steps[{mode},{name}]", run["steps"][0], unit)

                self.assertLess(runs["slow"]["updates"], runs["normal"]["updates"])
                self.assertLess(runs["minimized"]["updates"], runs["normal"]["updates"])
                self.assertLessEqual(runs["slow"]["rate"], SLOW_FPS * 1.05)  # timers round to 1 ms
                judgement = "verdict" if mode == "KINEMATIC" else "acceptance"
                for name, run in runs.items():
                    with self.subTest(run=name):
                        self.assertEqual(run["steps"], runs["normal"]["steps"])
                        self.assertEqual(run["steps"][0], run["steps"][1])
                        for field in ("outcome", "stop_reason", judgement):
                            self.assertEqual(run["result"][field], runs["normal"]["result"][field], field)
                        self.assertIsNone(run["result"]["record_error"])
                        # Equal tables to the same headless run mean equal tables to each other.
                        compared = self.windows.compare_with_headless(run["result"]["record_dir"])
                        self.assertEqual(compared["recorded"], compared["headless"])
                        self.assertEqual(compared["different_tables"], [])


if __name__ == "__main__":
    unittest.main()
