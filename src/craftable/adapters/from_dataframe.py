"""Adapter for converting Pandas/Polars DataFrames to table format."""

from typing import Any


###############################################################################
# from_dataframe
###############################################################################


def from_dataframe(
    df: Any, columns: list[str] | None = None, include_index: bool = False
) -> tuple[list[list[Any]], list[str]]:
    """
    Convert a Pandas/Polars DataFrame to table format.

    Args:
        df: Pandas or Polars DataFrame
        columns: Optional list of column names to filter
        include_index: If True, include the DataFrame index as first column.
            Polars has no index, so rows are numbered from 0.

    Returns:
        (rows, headers) tuple

    Example:
        >>> import pandas as pd
        >>> df = pd.DataFrame({"name": ["Alice", "Bob"], "age": [30, 25]})
        >>> rows, headers = from_dataframe(df)
        >>> # headers: ["name", "age"]
        >>> # rows: [["Alice", 30], ["Bob", 25]]
    """
    # Import here to avoid circular dependency
    from .from_dicts import from_dicts

    # Detect DataFrame type
    df_type = type(df).__name__

    if "DataFrame" not in df_type:
        raise TypeError(f"Expected DataFrame, got {df_type}")

    # Polars (check first since Polars also has to_dict)
    if hasattr(df, "to_dicts"):
        dicts = df.to_dicts()

        if columns:
            columns = [c for c in columns if c in df.columns]

        rows, headers = from_dicts(dicts, columns=columns)

        if include_index:
            headers = ["index", *headers]
            rows = [[idx, *row] for idx, row in enumerate(rows)]

        return rows, headers

    # Pandas
    elif hasattr(df, "to_dict"):
        # Filter columns if specified
        if columns:
            df = df[[c for c in columns if c in df.columns]]

        headers = list(df.columns)

        # Go column by column, since a row as a whole would be converted to one type,
        # such as int to float. Missing values (NaN, NaT, NA) become None.
        rows = [
            [None if missing else value for value, missing in zip(row, row_missing)]
            for row, row_missing in zip(
                df.itertuples(index=False, name=None),
                df.isna().itertuples(index=False, name=None),
            )
        ]

        if include_index:
            headers = [df.index.name or "index", *headers]
            rows = [[idx, *row] for idx, row in zip(df.index, rows)]

        return rows, headers

    else:
        raise TypeError(f"Unsupported DataFrame type: {df_type}")
