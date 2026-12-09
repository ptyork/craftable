"""Regression tests for document exports and data adapters."""

import io
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from craftable import export_table
from craftable.adapters import from_dataframe, from_models, from_numpy, from_sql
from craftable.styles import (
    ASCIIStyle,
    BasicScreenStyle,
    DocxStyle,
    OdsStyle,
    OdtStyle,
    RtfStyle,
    XlsxStyle,
)


def xlsx_cell(value, **kwargs):
    openpyxl = pytest.importorskip("openpyxl")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "t.xlsx"
        export_table([[value]], style=XlsxStyle(), file=path, **kwargs)
        return openpyxl.load_workbook(path).active["A1"]


@pytest.mark.parametrize(
    "text", ["01234", "1_000", "1,2", "1234567890123456", "=1+1", "١٢", "", "."]
)
def test_xlsx_keeps_text(text):
    cell = xlsx_cell(text)
    assert (cell.value or "") == text
    assert cell.data_type != "f"


@pytest.mark.parametrize(
    ("value", "stored"),
    [
        ("1,234", 1234),
        ("-1,234.5", -1234.5),
        (".5", 0.5),
        ("0", 0),
        (Decimal("1.5"), 1.5),
    ],
)
def test_xlsx_numbers(value, stored):
    assert xlsx_cell(value).value == stored


def test_xlsx_values_that_excel_cannot_store():
    assert xlsx_cell(float("nan")).value == "nan"
    assert xlsx_cell(float("inf")).value == "inf"
    assert xlsx_cell("a\x00b").value == "ab"
    aware = datetime(2025, 1, 1, tzinfo=timezone.utc)
    assert xlsx_cell(aware).value == str(aware)


def test_xlsx_formats():
    assert xlsx_cell(None, none_text="-").value == "-"
    assert xlsx_cell(42, col_defs=["05d"]).number_format == "00000"
    assert xlsx_cell(1.5, col_defs=["08.2f"]).number_format == "00000.00"
    assert xlsx_cell(1.5, col_defs=["0.2f"]).number_format == "0.00"
    assert xlsx_cell(1.5, col_defs=["f"]).number_format == "0.000000"


@pytest.mark.parametrize("style", [XlsxStyle, DocxStyle, OdsStyle, OdtStyle, RtfStyle])
def test_all_documents(style):
    if style is XlsxStyle:
        pytest.importorskip("openpyxl")
    elif style is DocxStyle:
        pytest.importorskip("docx")
    elif style is not RtfStyle:
        pytest.importorskip("odf")
    file = io.BytesIO()
    rows = [["a\x00\ud800b\nc", None, float("nan"), 1]]
    export_table(
        rows,
        header_row=["H\x01", "é", "", "x"],
        col_defs=["", "$ (d)"],
        postprocessors=[None, None, None, lambda *args: 1 / 0],
        style=style(),
        file=file,
    )
    assert file.getvalue()
    with pytest.raises(ValueError):
        export_table([["x"]], col_defs=["5.2fS"], style=style(), file=io.BytesIO())
    with pytest.raises(ValueError, match="needs a file"):
        export_table(rows, style=style())


def odf_content(style, rows, **kwargs):
    pytest.importorskip("odf")
    file = io.BytesIO()
    export_table(rows, style=style(), file=file, **kwargs)
    return zipfile.ZipFile(file).read("content.xml").decode()


def test_odf_booleans_and_line_breaks():
    assert 'office:boolean-value="true"' in odf_content(OdsStyle, [[True]])
    for style in (OdsStyle, OdtStyle):
        content = odf_content(
            style, [["a\nb", None]], header_row=["A", "B"], col_defs=["", "$ (d)"]
        )
        assert "a<text:line-break/>b" in content
        assert "$" not in content
        assert content.count("<table:table-row>") == 2


def test_rtf_unicode():
    file = io.StringIO()
    export_table([["é日\U0001f680 {x}\ny"]], style=RtfStyle(), file=file)
    assert "\\u233?\\u26085?\\u-10179?\\u-8576? \\{x\\}\\line y" in file.getvalue()
    assert file.getvalue().isascii()


def test_text_export_targets():
    file = io.BytesIO()
    export_table([["é"]], style=BasicScreenStyle(), file=file)
    assert "é" in file.getvalue().decode()
    assert "No data" in export_table(None, style=ASCIIStyle())


def test_custom_renderer_gets_header_defs():
    class Custom(BasicScreenStyle):
        def render_table(self, value_rows, header_row, col_defs, header_defs):
            return f"{header_row} {header_defs[0].align}"

    table = export_table([[1]], header_row=["H"], header_defs=[">"], style=Custom())
    assert table == "['H'] >"


def test_from_dataframe_pandas():
    pd = pytest.importorskip("pandas")
    df = pd.DataFrame({"a": [1, 2], "b": [1.5, None], "c": ["x", None]})
    rows, headers = from_dataframe(df)
    assert rows == [[1, 1.5, "x"], [2, None, None]]
    assert isinstance(rows[0][0], int)
    assert headers == ["a", "b", "c"]
    rows, headers = from_dataframe(df, columns=["a"], include_index=True)
    assert (rows, headers) == ([[0, 1], [1, 2]], ["index", "a"])


def test_from_dataframe_polars():
    pl = pytest.importorskip("polars")
    df = pl.DataFrame({"a": [1, 2], "b": [3, 4]})
    rows, headers = from_dataframe(df, columns=["b", "missing"], include_index=True)
    assert (rows, headers) == ([[0, 3], [1, 4]], ["index", "b"])


def test_from_numpy_order_and_export():
    np = pytest.importorskip("numpy")
    rows, headers = from_numpy(np.array([[1, 2, 3]]), columns=["2", "0"])
    assert (rows, headers) == ([[3, 1]], ["2", "0"])
    assert xlsx_cell(np.int64(5)).value == 5


def test_from_sql_order():
    cursor = sqlite3.connect(":memory:").execute("SELECT 1 AS a, 2 AS b")
    assert from_sql(cursor, columns=["b", "a"]) == ([[2, 1]], ["b", "a"])


def test_from_models_with_attrs_slots():
    class Attribute:
        name = "x"

    class Model:  # What attrs.define() generates
        __slots__ = ("x",)
        __attrs_attrs__ = (Attribute,)

    model = Model()
    model.x = 1
    assert from_models([model]) == ([[1]], ["x"])
