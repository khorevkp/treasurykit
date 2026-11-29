"""treasurykit.excel.exporters
--------------------------------

Utilities for exporting pandas DataFrames to Microsoft Excel files using the
xlsxwriter engine. The helpers in this module focus on convenience and
presentation: auto-filters, sensible numeric formatting, and automatic column
widths based on content length.

Notes
-----
- These functions do not mutate the input DataFrames.
- Only docstrings and comments were added to improve clarity; core logic is
  intentionally unchanged.
"""

import pandas as pd
from typing import List

class ExcelWriteError(RuntimeError):
    """Raised when writing DataFrame(s) to an Excel file fails.

    This wraps lower-level exceptions (e.g., OSError, ValueError) with a more
    user-friendly message while preserving the original exception as context.
    """
    pass

def df_to_excel(file_name, df, worksheet_name="Sheet1", max_length=25):
    """Write a single DataFrame to an Excel worksheet with basic formatting.

    Parameters
    ----------
    file_name : str or path-like
        Target Excel file path (will be created or overwritten).
    df : pandas.DataFrame
        The DataFrame to export.
    worksheet_name : str, default "Sheet1"
        Name of the worksheet to create.
    max_length : int, default 25
        Maximum width for any auto-sized column.

    Raises
    ------
    ExcelWriteError
        If writing fails due to file system errors or invalid inputs.
    """
    try:
        if df is None:
            raise ValueError("df_to_excel: 'df' must not be None")
        with pd.ExcelWriter(file_name, engine='xlsxwriter', datetime_format='dd/mm/yyyy') as writer:

            df.to_excel(writer, sheet_name=worksheet_name, index=False)
            if (len(df)>0):
                workbook = writer.book
                worksheet = writer.sheets[worksheet_name]
                worksheet.autofilter(0, 0, df.shape[0], df.shape[1] - 1)
                # Predefine common formats
                format_num = workbook.add_format({'num_format': '#,##0.00'})
                format_date = workbook.add_format({'num_format': 'mm/dd/yyyy'})
                k = 0
                for column in list(df.columns):
                    series = df[column]
                    max_len = max((
                        series.map(lambda x: len(str(x))).max(),  # len of largest item
                        len(str(series.name))  # len of column name/header
                        )) + 1  # adding a little extra space
                    max_len = min(max_len, max_length)  # we want to limit still the length of the column with max_length
                    if df.dtypes[column] == 'float64':
                        worksheet.set_column(k, k, max_len, format_num)
                    else:
                        worksheet.set_column(k, k, max_len)
                    k = k + 1
    except (OSError, ValueError, KeyError, AttributeError) as e:
        raise ExcelWriteError(f"Failed to write DataFrame to Excel '{file_name}': {e}") from e

def dfs_to_excel(file_name, df_list: List[pd.DataFrame], max_length=25, sheet_names=[]):
    """Write multiple DataFrames to separate Excel worksheets.

    Parameters
    ----------
    file_name : str or path-like
        Target Excel file path (will be created or overwritten).
    df_list : list[pandas.DataFrame]
        Sequence of DataFrames to export, one per worksheet.
    max_length : int, default 25
        Maximum width for any auto-sized column.
    sheet_names : list[str], optional
        Names for the worksheets. If provided but shorter than ``df_list``,
        remaining sheets are named sequentially as "Sheet{n}".

    Raises
    ------
    ExcelWriteError
        If writing fails due to file system errors or invalid inputs.
    """
    try:
        if df_list is None:
            raise ValueError("dfs_to_excel: 'df_list' must not be None")
        with pd.ExcelWriter(file_name, engine='xlsxwriter', datetime_format='dd/mm/yyyy') as writer:

            s = 1
            workbook = writer.book
            # Predefine common formats once and reuse
            format_num = workbook.add_format({'num_format': '#,##0.00'})
            format_date = workbook.add_format({'num_format': 'mm/dd/yyyy'})

            for df in df_list:
                if sheet_names:
                    # Guard against missing sheet name
                    try:
                        worksheet_name = sheet_names[s-1]
                    except IndexError:
                        worksheet_name = f"Sheet{s}"
                else:
                    worksheet_name = "Sheet" + str(s)

                s = s + 1
                df.to_excel(writer, sheet_name=worksheet_name, index=False)
                worksheet = writer.sheets[worksheet_name]

                if len(df) > 0:
                    worksheet.autofilter(0, 0, df.shape[0], df.shape[1]-1)

                    k = 0
                    for column in list(df.columns):
                        series = df[column]

                        max_len = max(
                            series.map(lambda x: len(str(x))).max(),
                            len(str(series.name))
                        ) + 1

                        max_len = min(max_len, max_length)

                        if df.dtypes[column] == 'float64':
                            worksheet.set_column(k, k, max_len, format_num)
                        else:
                            worksheet.set_column(k, k, max_len)

                        k = k + 1
    except (OSError, ValueError, KeyError, AttributeError) as e:
        raise ExcelWriteError(f"Failed to write multiple DataFrames to Excel '{file_name}': {e}") from e
