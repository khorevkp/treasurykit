"""treasurykit.parsers.mt.mt940
---------------------------------

Lightweight utilities to parse SWIFT MT940 statement files into Python data
structures. The implementation is intentionally pragmatic to accommodate the
variety seen in bank exports and multi-page statements.

Notes
-----
- The parsing strategy focuses on common tags (e.g., 25, 28C, 60F/60M, 61, 86,
  62F/62M). Fields not required for typical reconciliation workflows are left
  as raw strings.
"""

import re
from typing import Dict, Any

def parse_fieldsMT940(raw_text: str) -> Dict[str, Any]:
    """Extract MT940 tag-value pairs from Block 4-like content.

    Parameters
    ----------
    raw_text : str
        Content of the MT940 block (usually the content of {4: ... -}).

    Returns
    -------
    list[tuple[str, str]]
        List of (tag, value) preserving order. Tags include repeats such as
        61 and 86 entries.
    """
    # Pattern looks for :TAG: and captures content until the next :TAG: or block end
    fields = re.findall(r'(?s)(:\d{2}[A-Z]*?:)(.*?)(?=\n:\d{2}[A-Z]*?:|$)', raw_text)

    parsed_list = []
    for tag, content in fields:
        parsed_list.append((tag.strip(':'), content.strip()))
    return parsed_list


def parse_mt940(file_content: str) -> Dict[str, Any]:
    """Parse a SWIFT MT940 statement into a structured dictionary.

    The function tolerates multi-page statements by iterating over all
    occurrences of Block 4 and merging the results. Transaction details (tag
    86) are attached to the preceding transaction line (tag 61) when present.

    Parameters
    ----------
    file_content : str
        Full text content of the MT940 file.

    Returns
    -------
    dict
        A dictionary with keys: account_iban, statement_number,
        opening_balance, closing_balance, transactions.
    """
    # 1. Extract all Block 4 contents (handles multiple {4:...} blocks in one file)
    blocks = re.findall(r'\{4:\s*(.*?)\s*\n-\}', file_content, re.DOTALL)

    if not blocks:
        # Fallback if block delimiters are missing
        blocks = [file_content]

    statement_data = {
        'account_iban': None,
        'statement_number': None,
        'opening_balance': {},
        'closing_balance': {},
        'transactions': []
    }

    # 2. Iterate through blocks (pages)
    for block in blocks:
        fields = parse_fieldsMT940(block)

        current_tx = None

        for tag, value in fields:
            # Account Identification
            if tag == '25':
                statement_data['account_iban'] = value

            # Statement Number / Sequence
            elif tag == '28C':
                statement_data['statement_number'] = value

            # Opening Balance (Only take the first one found or 60F)
            elif tag in ['60F', '60M'] and not statement_data['opening_balance']:
                statement_data['opening_balance'] = parse_balance(value)

            # Closing Balance (Keep updating so the last one found 62F/62M persists)
            elif tag in ['62F', '62M']:
                statement_data['closing_balance'] = parse_balance(value)

            # Transaction Line
            elif tag == '61':
                current_tx = parse_tag_61(value)
                statement_data['transactions'].append(current_tx)

            # Transaction Details (belongs to the last tag 61)
            elif tag == '86' and current_tx is not None:
                # Append to the most recent transaction
                current_tx['details'] = value
                current_tx = None  # Reset so next 86 doesn't double-assign if 61 is missing

    return statement_data


def parse_balance(value: str) -> Dict[str, Any]:
    """Parse an MT940 balance field (e.g., D260401EUR1788229,07).

    Parameters
    ----------
    value : str
        Raw content of tag 60F/60M/62F/62M.

    Returns
    -------
    dict
        Normalized dictionary with type, date, currency, amount; if the value
        does not match the expected pattern, returns {'raw': value}.
    """
    # Format: [D/C][Date:6][Currency:3][Amount]
    match = re.match(r'([DC])(\d{6})([A-Z]{3})([\d,]+)', value)
    if match:
        dc, date, curr, amt = match.groups()
        return {
            'type': 'Debit' if dc == 'D' else 'Credit',
            'date': f"20{date[:2]}-{date[2:4]}-{date[4:]}",
            'currency': curr,
            'amount': float(amt.replace(',', '.'))
        }
    return {'raw': value}


def parse_tag_61(value: str) -> Dict[str, Any]:
    """Parse the structured transaction line contained in Tag 61.

    Parameters
    ----------
    value : str
        Raw content of the 61 tag.

    Returns
    -------
    dict
        Dictionary with normalized fields value_date, amount, dc_mark,
        tx_type, reference, and a placeholder 'details' to be filled with tag
        86 if present. When parsing fails, includes the raw value.
    """
    # Simplified regex for Tag 61 components:
    # ValueDate[EntryDate]DebitCreditMark[FundCode]AmountTransactionTypeCustomerRef
    pattern = r'(\d{6})(\d{4})?([DC])([A-Z])?([\d,]+)([A-Z]{4})(.*)'
    match = re.match(pattern, value.replace('\n', ''))

    if match:
        v_date, e_date, dc, fund, amt, tx_type, ref = match.groups()
        return {
            'value_date': f"20{v_date[:2]}-{v_date[2:4]}-{v_date[4:]}",
            'amount': float(amt.replace(',', '.')),
            'dc_mark': 'Debit' if dc == 'D' else 'Credit',
            'tx_type': tx_type,
            'reference': ref.strip(),
            'details': ""  # Placeholder for Tag 86
        }
    return {'raw': value, 'details': ""}