"""Display width of wide characters, and validation of format strings."""

import random
import unittest

from craftable import ColDef, InvalidColDefError, get_table
from craftable.styles import ASCIIStyle, MarkdownStyle, RoundedBorderScreenStyle
from craftable.text_width import cut_text, text_width, wrap_text

FAMILY = "\U0001f468\u200d\U0001f469\u200d\U0001f467"
THUMB = "\U0001f44d\U0001f3fd"  # with skin tone
FLAGS = "\U0001f1fa\U0001f1f8\U0001f1ef\U0001f1f5"  # two flags
WARNING = "\u26a0\ufe0f"


class TestTextWidth(unittest.TestCase):
    def test_widths(self):
        for text, width in {
            "": 0,
            "abc": 3,
            "café": 4,
            "cafe\u0301": 4,
            "日本語": 6,
            "한글": 4,
            "✅ ok": 5,
            "✓ ✗ ● … │": 9,
            FAMILY: 2,
            THUMB: 2,
            FLAGS: 4,
            WARNING: 2,
            "1\ufe0f\u20e3": 2,
        }.items():
            with self.subTest(text=text):
                self.assertEqual(text_width(text), width)

    def test_cut_never_splits_a_character(self):
        self.assertEqual(cut_text("日本語", 3), "日")
        self.assertEqual(cut_text(FAMILY + "x", 1), "")
        self.assertEqual(cut_text(FAMILY + "x", 2), FAMILY)
        self.assertEqual(cut_text("abc", -1), "")

    def test_wrap(self):
        self.assertEqual(wrap_text("日本語", 4), ["日本", "語"])
        self.assertEqual(wrap_text("ok 日本 語", 5), ["ok", "日本", "語"])
        self.assertEqual(wrap_text("日本", 1), ["日", "本"])  # overflows, loses nothing

    def test_random_wrapping_fits_and_keeps_everything(self):
        rng = random.Random(0)
        parts = ["日本語", FAMILY, THUMB, FLAGS, WARNING, "word", "e\u0301", "-", " "]
        for _ in range(3000):
            text = "".join(rng.choice(parts) for _ in range(rng.randint(1, 12)))
            width = rng.randint(2, 12)
            lines = wrap_text(text, width)
            self.assertLessEqual(max(map(text_width, lines), default=0), width)
            self.assertEqual("".join(lines).replace(" ", ""), text.replace(" ", ""))


class TestWideTables(unittest.TestCase):
    def test_columns_line_up(self):
        table = get_table([["日本語", "b"], ["abc", "c"]], header_row=["H", "I"])
        self.assertEqual(table.splitlines()[2:], [" 日本語 │ b ", " abc    │ c "])

    def test_alignment_and_truncation(self):
        self.assertEqual(ColDef.parse(">8").format("日本"), "    日本")
        self.assertEqual(ColDef.parse("^8").format("日本"), "  日本  ")
        self.assertEqual(ColDef.parse("5T").format("日本語"), "日本…")
        self.assertEqual(ColDef.parse("4T").format("日本語"), "日… ")

    def test_inner_padding_with_prefix(self):
        for value in ("ab", "日本"):
            text = ColDef.parse("<$(>10s)").format(value)
            self.assertEqual(text_width(text), 10, text)
            self.assertTrue(text.startswith("$ "), text)

    def test_random_tables_stay_aligned(self):
        rng = random.Random(0)
        values = [
            "日本語 テキスト",
            FAMILY,
            THUMB + " ok",
            FLAGS,
            "word " * 5,
            3,
            None,
            "é\n日",
        ]
        for _ in range(1000):
            cols = rng.randint(1, 4)
            # Keep every column at least two wide. Auto-fill columns shrink first, so
            # only use them where everything fits.
            table_width = rng.choice([45, 60, 120])
            specs = ["", "8", ">9", "^5T", "<日(>10)"]
            if table_width == 120:
                specs.append("A")
            table = get_table(
                [[rng.choice(values) for _ in range(cols)] for _ in range(3)],
                header_row=["名前"] * cols if rng.random() < 0.5 else None,
                col_defs=[rng.choice(specs) for _ in range(cols)],
                style=rng.choice(
                    [ASCIIStyle, MarkdownStyle, RoundedBorderScreenStyle]
                )(),
                table_width=table_width,
            )
            self.assertEqual(len(set(map(text_width, table.splitlines()))), 1, table)


class TestInvalidFormatStrings(unittest.TestCase):
    def test_invalid_specs_raise(self):
        for spec in ("bogus!", ".2q", "10.2ff", ">,15.2f", "20 T", "name:20"):
            with self.subTest(spec=spec), self.assertRaises(InvalidColDefError):
                get_table([[5]], col_defs=[spec])

    def test_valid_specs_parse(self):
        for spec in (
            "",
            "20",
            ">10.2f",
            "*^20",
            "20T",
            "^AT",
            ">.2fAS",
            "$ (8.0f)",
            "<$ (,)",
            "(.1f) kg",
            "(.1f)> kg",
            "+,d",
            "#x",
            "08.2f",
            ".2%",
        ):
            with self.subTest(spec=spec):
                ColDef.parse(spec)


if __name__ == "__main__":
    unittest.main()
