import pandas as pd
import requests
import xml.etree.ElementTree as ET


def get_last_ecb_rates():
    entrypoint = 'https://data-api.ecb.europa.eu/service/'
    resource = 'data'
    flowRef = 'EXR'
    key = 'D..EUR.SP00.A'
    parameters = {'lastNObservations': 1}

    request_url = entrypoint + resource + '/' + flowRef + '/' + key

    response = requests.get(request_url, params=parameters)

    if response.status_code != 200:
        print(f"ERROR: Request failed with status code {response.status_code}.")
        print(f"Server response text: {response.text[:200]}...")  # Print first 200 chars of response
        response.raise_for_status()  # Raise an HTTPError for clarity

    xml_data = response.text

    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError as e:
        print("ERROR: Failed to parse XML. The server may have returned malformed data.")
        print(f"Parsing error: {e}")
        return pd.DataFrame()  # Return an empty DataFrame on failure

    rate_list = []

    for child in root[1]:
        rate_list.append((child[0][1].attrib['value'],
                          child[2][0].attrib['value'], child[2][1].attrib['value']))

    df = pd.DataFrame(rate_list)
    df.columns = ['currency', 'date', 'rate_value']

    df['rate_value'] = pd.to_numeric(df['rate_value'], errors='coerce')
    df['date'] = pd.to_datetime(df['date'], errors='coerce')

    return df

__all__ = ["get_last_ecb_rates"]
