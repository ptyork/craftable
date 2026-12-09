"""Regression tests for column sizing, header_defs, ColDef reuse and strict mode."""

import unittest

from craftable import ColDef, ColDefList, export_table, get_table, get_table_row
from craftable.styles import BasicScreenStyle, MarkdownStyle


class TestFirstRowSizing(unittest.TestCase):
    def test_first_row_without_header_is_measured_formatted(self):
        table = get_table([[1234567.5]], col_defs=["$(,.2f)"])
        self.assertEqual(table, " $1,234,567.50 ")

    def test_first_row_without_header_uses_preprocessor(self):
        table = get_table([["a"]], preprocessors=[lambda v, row, i: v * 10])
        self.assertEqual(table, " aaaaaaaaaa ")

    def test_get_table_row_is_measured_formatted(self):
        row = get_table_row([1234567.5], col_defs=["$(,.2f)"], lazy_end=False)
        self.assertEqual(row, " $1,234,567.50 ")

    def test_markdown_without_header(self):
        table = export_table([[1234567.5]], col_defs=["$(,.2f)"], style=MarkdownStyle())
        self.assertIn("| $1,234,567.50 |", table)

    def test_header_is_not_preprocessed(self):
        table = get_table(
            [["a"]], header_row=["H"], preprocessors=[lambda v, row, i: v * 3]
        )
        self.assertEqual(table.splitlines()[0], "  H  ")


class TestHeaderDefs(unittest.TestCase):
    def header(self, header_defs, **kwargs):
        table = get_table(
            [["a long value", "b" * 7]],
            header_row=["H", "I"],
            header_defs=header_defs,
            **kwargs,
        )
        self.assertEqual(len({len(line) for line in table.splitlines()}), 1, table)
        return table.splitlines()[0]

    def test_headers_use_data_column_widths(self):
        self.assertEqual(self.header([">", "<"]), "            H │ I       ")

    def test_only_alignment_has_effect(self):
        self.assertEqual(self.header([">30", "<A"]), self.header([">", "<"]))

    def test_missing_or_blank_defs_stay_centered(self):
        centered = self.header(None)
        self.assertEqual(self.header(["^"]), centered)
        self.assertEqual(self.header(["", ""]), centered)

    def test_aligned_with_fill_and_borders(self):
        self.header(
            ["<", ">"], col_defs=["A", ""], style=BasicScreenStyle(), table_width=50
        )
        self.header(["<", ">"], style=BasicScreenStyle(), table_width=15)


class TestColDefReuse(unittest.TestCase):
    def test_caller_col_defs_are_unchanged(self):
        for container in (list, ColDefList):
            for call in (get_table, export_table):
                with self.subTest(container=container, call=call):
                    defs = container([ColDef(), ColDef.parse("<$ (>10.2f)")])
                    before = repr(list(defs))
                    call(
                        [["x" * 200, 1.5]],
                        col_defs=defs,
                        preprocessors=[lambda v, row, i: v, None],
                        none_text="-",
                    )
                    self.assertEqual(repr(list(defs)), before)

    def test_second_table_is_sized_to_its_own_content(self):
        defs = [ColDef()]
        get_table([["a"]], col_defs=defs)
        self.assertEqual(get_table([["abcdef"]], col_defs=defs), " abcdef ")

    def test_get_table_row_leaves_col_defs_unchanged(self):
        col_def = ColDef()
        get_table_row(["abc"], col_defs=[col_def])
        self.assertEqual(col_def, ColDef())

    def test_export_accepts_generator_col_defs(self):
        table = export_table(
            [[1.5]], col_defs=(c for c in [">8.2f"]), style=MarkdownStyle()
        )
        self.assertIn("|     1.50 |", table)


class TestStrictFlag(unittest.TestCase):
    def test_flag_raises_on_unformattable_value(self):
        for spec in (".2fS", ">.2fAS", "$(.2fS)"):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                get_table([["text"]], col_defs=[spec])

    def test_callback_errors_raise_only_when_strict(self):
        def broken(*args):
            raise IndexError("broken callback")

        for kind in ("preprocessors", "postprocessors"):
            with self.subTest(kind=kind):
                callbacks = {kind: [broken]}
                table = get_table([[1.5]], col_defs=[".2f"], **callbacks)
                self.assertEqual(table, " 1.50 ")
                with self.assertRaises(IndexError):
                    get_table([[1.5]], col_defs=[".2fS"], **callbacks)
                get_table([[None]], col_defs=[".2fS"], **callbacks)

    def test_flag_allows_headers_and_missing_values(self):
        table = get_table(
            [[1, 2.5], [1, None], [1]],
            header_row=["A", "Price"],
            col_defs=["", ".2fS"],
            none_text="n/a",
        )
        self.assertIn("2.50", table)
        self.assertEqual(table.count("n/a"), 2)


if __name__ == "__main__":
    unittest.main()
