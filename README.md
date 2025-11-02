# treasurykit


========

This library provides python tools for finance and treasury specialists.

## Installation

`pip install treasurykit`

## Realized Functionality
`get_last_ecb_rates()` - returns pandas dataframe with the latest valid ECB exchange rates for all published currencies.<br>
`check_vat_rate(country_code, vat_number)` - returns dictionary with information about requested VAT number (only works for EU VAT numbers)