"""treasurykit.fx_rates.ecb
---------------------------------

Helpers for retrieving foreign exchange rates published by the European
Central Bank (ECB). This module provides two convenience functions:

- get_last_ecb_rates: fetches the latest available spot rates (daily) for
  all currencies quoted against EUR.
- get_ecb_rates: downloads a historical time series for selected currencies
  within a given date range, optionally filling non-business days with the
  most recent available observation for analysis convenience.

Notes
-----
- Rates follow the ECB convention: 1 EUR = rate units of the target currency.
- Network calls are performed using the public ECB Data API. Availability or
  format changes on the provider side may impact results.
"""

import pandas as pd
import requests
import xml.etree.ElementTree as ET
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def get_last_ecb_rates():
    """Fetch the latest available daily ECB spot rates against EUR.

    The function queries the ECB Data API for the most recent observations
    for all currencies quoted against EUR. The response is parsed from XML
    into a tidy pandas DataFrame.

    Returns
    -------
    pandas.DataFrame
        A DataFrame with the following columns:

        - currency: ISO 4217 currency code (e.g., USD, GBP)
        - date: pandas.Timestamp with the observation date
        - rate_value: numeric exchange rate value (1 EUR = rate_value units)

    Raises
    ------
    requests.HTTPError
        If the HTTP request fails with a non-200 status code.

    Notes
    -----
    - If the XML cannot be parsed, an empty DataFrame is returned and a brief
      diagnostic message is printed.
    - Network certificate verification is disabled to maintain backward
      compatibility with existing behavior in this repository context.
    """

    entrypoint = 'https://data-api.ecb.europa.eu/service/'
    resource = 'data'
    flowRef = 'EXR'
    key = 'D..EUR.SP00.A'
    parameters = {'lastNObservations': 1}

    request_url = entrypoint + resource + '/' + flowRef + '/' + key

    response = requests.get(request_url, params=parameters)

    if response.status_code != 200:
        print(f"ERROR: Request failed with status code {response.status_code}.")
        print(f"Server response text: {response.text[:200]}...") # Print first 200 chars of response
        response.raise_for_status() # Raise an HTTPError for clarity

    xml_data = response.text

    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError as e:
        print("ERROR: Failed to parse XML. The server may have returned malformed data.")
        print(f"Parsing error: {e}")
        return pd.DataFrame() # Return an empty DataFrame on failure

    rate_list = []

    for child in root[1]:
        rate_list.append((child[0][1].attrib['value'],
                          child[2][0].attrib['value'], child[2][1].attrib['value']))

    df = pd.DataFrame(rate_list)
    df.columns = ['currency', 'date', 'rate_value']

    df['rate_value'] = pd.to_numeric(df['rate_value'], errors='coerce')
    df['date'] = pd.to_datetime(df['date'], errors='coerce')

    return df

def get_ecb_rates(currency_codes, start_date, end_date, fill_gaps=False):
    """Get historical ECB exchange rates against EUR for selected currencies.

    Parameters
    ----------
    currency_codes : list[str]
        List of ISO 4217 currency codes, e.g. ["USD", "PLN", "GBP"].
    start_date : str or datetime-like
        Start date (inclusive), e.g. "2026-01-01".
    end_date : str or datetime-like
        End date (inclusive), e.g. "2026-01-31".
    fill_gaps : bool, default False
        - If True, include every calendar date in the output and forward-fill
          missing observations within each currency. This is useful for time
          series analysis where a regular daily index is desired.
        - If False, return only those dates for which the ECB provides rates
          (typically business days).

    Returns
    -------
    pandas.DataFrame
        A tidy DataFrame with columns:
        - date
        - currency_code
        - rate

        Rate convention: 1 EUR = rate units of currency_code.

    Raises
    ------
    ValueError
        If ``start_date`` is after ``end_date``.
    requests.HTTPError
        If the ECB API request fails.

    Examples
    --------
    >>> get_ecb_rates(["USD", "GBP"], "2026-01-01", "2026-01-07", fill_gaps=False)
    >>> get_ecb_rates(["USD"], "2026-01-01", "2026-01-07", fill_gaps=True)
    """

    # Normalize inputs
    currency_codes = [c.upper().strip() for c in currency_codes]

    start_date = pd.Timestamp(start_date).normalize()
    end_date = pd.Timestamp(end_date).normalize()

    if start_date > end_date:
        raise ValueError("start_date must be less than or equal to end_date")

    if not currency_codes:
        return pd.DataFrame(columns=["date", "currency_code", "rate"])

    # ECB Data API
    currencies = "+".join(currency_codes)

    url = (
        "https://data-api.ecb.europa.eu/service/data/"
        f"EXR/D.{currencies}.EUR.SP00.A"
    )

    params = {
        "startPeriod": start_date.strftime("%Y-%m-%d"),
        "endPeriod": end_date.strftime("%Y-%m-%d"),
        "format": "csvdata",
    }

    response = requests.get(
        url,
        params=params,
        timeout=30,
        verify=False
    )
    response.raise_for_status()

    # Read ECB CSV response
    from io import StringIO

    raw = pd.read_csv(StringIO(response.text))

    if raw.empty:
        return pd.DataFrame(columns=["date", "currency_code", "rate"])

    # Select and rename relevant ECB columns
    df = raw[["TIME_PERIOD", "CURRENCY", "OBS_VALUE"]].copy()

    df = df.rename(
        columns={
            "TIME_PERIOD": "date",
            "CURRENCY": "currency_code",
            "OBS_VALUE": "rate",
        }
    )

    df["date"] = pd.to_datetime(df["date"])
    df["rate"] = pd.to_numeric(df["rate"], errors="coerce")

    df = (
        df[["date", "currency_code", "rate"]]
        .sort_values(["currency_code", "date"])
        .reset_index(drop=True)
    )

    # -------------------------------------------------------
    # Fill weekends / holidays with previous available rate
    # -------------------------------------------------------
    if fill_gaps:
        all_dates = pd.date_range(
            start=start_date,
            end=end_date,
            freq="D"
        )

        combinations = pd.MultiIndex.from_product(
            [currency_codes, all_dates],
            names=["currency_code", "date"]
        ).to_frame(index=False)

        df = combinations.merge(
            df,
            on=["currency_code", "date"],
            how="left"
        )

        df = df.sort_values(
            ["currency_code", "date"]
        )

        df["rate"] = (
            df.groupby("currency_code")["rate"]
            .ffill()
        )

    # Final ordering
    df = (
        df.sort_values(["date", "currency_code"])
        .reset_index(drop=True)
    )

    return df



