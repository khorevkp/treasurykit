import pandas as pd
from typing import List

class ExcelWriteError(RuntimeError):
    pass

def df_to_excel(file_name, df, worksheet_name="Sheet1", max_length=25):
    try:
        if df is None:
            raise ValueError("df_to_excel: 'df' must not be None")
        with pd.ExcelWriter(file_name, engine='xlsxwriter', datetime_format='dd/mm/yyyy') as writer:

            df.to_excel(writer, sheet_name=worksheet_name, index=False)
            if (len(df)>0):
                workbook = writer.book
                worksheet = writer.sheets[worksheet_name]
                worksheet.autofilter(0, 0, df.shape[0], df.shape[1] - 1)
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
    try:
        if df_list is None:
            raise ValueError("dfs_to_excel: 'df_list' must not be None")
        with pd.ExcelWriter(file_name, engine='xlsxwriter', datetime_format='dd/mm/yyyy') as writer:

            s = 1
            workbook = writer.book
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
