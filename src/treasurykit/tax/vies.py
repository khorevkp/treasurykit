"""treasurykit.tax.vies
------------------------

Simple wrapper around the European Commission's VIES service for validating EU
VAT numbers. This module provides a convenience function that invokes the SOAP
endpoint and returns a lightweight dictionary with the validation outcome.

Notes
-----
- Requires the 'zeep' package for SOAP communication.
- Network availability and VIES service uptime impact responses.
"""

from zeep import Client

def check_vat_rate(country_code, vat_number):
    """Validate a VAT number using the EU VIES service.

    Parameters
    ----------
    country_code : str
        Two-letter ISO country code, e.g., 'DE', 'FR'.
    vat_number : str
        VAT number without the country code.

    Returns
    -------
    dict | None
        Dictionary with keys: countryCode, vatNumber, valid, name, address; or
        None if an error occurs while contacting the service.

    Notes
    -----
    - The VIES service may throttle or be temporarily unavailable; callers
      should plan for transient failures and consider retry policies.
    """
    wsdl_url = "https://ec.europa.eu/taxation_customs/vies/services/checkVatService.wsdl"
    try:
        client = Client(wsdl_url)
        response = client.service.checkVat(countryCode=country_code, vatNumber=vat_number)
        return {
            "countryCode": response.countryCode,
            "vatNumber": response.vatNumber,
            "valid": response.valid,
            "name": response.name,
            "address": response.address
        }
    except Exception as e:
        print(f"An error occurred: {e}")
        return None