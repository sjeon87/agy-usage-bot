import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot import (  # noqa: E402
    BAR_WIDTH,
    Bot,
    format_usage,
    humanize_remaining,
    parse_time,
    progress_bar,
)

KST = timezone(timedelta(hours=9))

SAMPLE = {
    "conversation_id": "",
    "status": "SUCCESS",
    "response": "...",
    "command": {
        "name": "usage",
        "data": {
            "groups": [
                {
                    "name": "Gemini Models",
                    "description": "Models within this group: Gemini 4 Neon, Gemini 4 Carbon",
                    "buckets": [
                        {"id": "gemini-weekly", "name": "Weekly Limit Remaining",
                         "window": "weekly", "remaining_fraction": 0.824579656124115,
                         "reset_time": "2026-12-08T07:22:23Z"},
                        {"id": "gemini-5h", "name": "Five Hour Limit Remaining",
                         "window": "5h", "remaining_fraction": 0.939713180065155,
                         "reset_time": "2026-12-02T19:44:41Z"},
                    ],
                },
                {
                    "name": "Claude and GPT models",
                    "description": "Models within this group: Claude Opus 5.5, Claude Sonnet 5.5",
                    "buckets": [
                        {"id": "3p-5h", "name": "Five Hour Limit Remaining",
                         "window": "5h", "remaining_fraction": 0,
                         "reset_time": "2026-12-02T17:16:08Z"},
                    ],
                },
            ]
        },
    },
}


class ProgressBarTest(unittest.TestCase):
    def test_width_is_constant(self):
        for i in range(0, 1001):
            self.assertEqual(len(progress_bar(i / 1000)), BAR_WIDTH)

    def test_limits(self):
        self.assertEqual(progress_bar(0), "░" * BAR_WIDTH)
        self.assertEqual(progress_bar(1), "█" * BAR_WIDTH)
        self.assertEqual(progress_bar(-1), "░" * BAR_WIDTH)
        self.assertEqual(progress_bar(2), "█" * BAR_WIDTH)

    def test_half(self):
        self.assertEqual(progress_bar(0.5, 10), "█████░░░░░")

    def test_partial_block(self):
        # 0.825 * 20 = 16.5 cells -> 16 full cells and one half cell.
        self.assertEqual(progress_bar(0.825), "█" * 16 + "▌" + "░" * 3)


class TimeTest(unittest.TestCase):
    def test_parse_nanoseconds(self):
        dt = parse_time("2026-12-08T07:22:23.123456789Z")
        self.assertEqual(dt, datetime(2026, 12, 8, 7, 22, 23, 123456, tzinfo=timezone.utc))

    def test_parse_invalid(self):
        self.assertIsNone(parse_time("not a time"))
        self.assertIsNone(parse_time(""))

    def test_humanize(self):
        self.assertEqual(humanize_remaining(30), "<1m")
        self.assertEqual(humanize_remaining(49 * 60), "49m")
        self.assertEqual(humanize_remaining(3 * 3600 + 49 * 60), "3h 49m")
        self.assertEqual(humanize_remaining(5 * 86400 + 15 * 3600 + 7 * 60), "5d 15h")


class FormatTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 3, 0, 55, 18, tzinfo=KST)
        self.text = format_usage(SAMPLE, now=self.now)

    def test_contains_groups_and_models(self):
        self.assertIn("Gemini Models", self.text)
        self.assertIn("Claude and GPT models", self.text)
        self.assertIn("Gemini 4 Neon, Gemini 4 Carbon", self.text)

    def test_ends_with_support_link(self):
        self.assertTrue(self.text.endswith(
            '☕ If this bot helps you, please '
            '<a href="https://www.buymeacoffee.com/lungo">buy me a coffee</a>.'))

    def test_percent_and_bar(self):
        self.assertIn(f"<code>{progress_bar(0.824579656124115)}</code> 82% left", self.text)
        self.assertIn("94% left", self.text)

    def test_exhausted_bucket(self):
        self.assertIn("🔴 <b>5-hour limit</b> · exhausted", self.text)
        self.assertIn("0% left", self.text)

    def test_reset_in_local_time(self):
        # 2026-12-08T07:22:23Z is 12/08 16:22 in KST (Tuesday).
        self.assertIn("↻ Tue 12/08 16:22 · resets in 5d 15h", self.text)
        self.assertIn("↻ Thu 12/03 04:44 · resets in 3h 49m", self.text)

    def test_empty_payload(self):
        text = format_usage({"status": "SUCCESS", "response": "raw"}, now=self.now)
        self.assertIn("No quota data.", text)
        self.assertIn("<pre>raw</pre>", text)


class CommandParseTest(unittest.TestCase):
    def setUp(self):
        self.bot = Bot(tg=None, allowed=set(), agy_bin="agy", agy_timeout=1)
        self.bot.username = "my_bot"

    def test_parse(self):
        self.assertEqual(self.bot.parse_command("/usage"), "usage")
        self.assertEqual(self.bot.parse_command("/Usage@My_Bot extra"), "usage")
        self.assertIsNone(self.bot.parse_command("/usage@other_bot"))
        self.assertIsNone(self.bot.parse_command("hello"))


if __name__ == "__main__":
    unittest.main()
