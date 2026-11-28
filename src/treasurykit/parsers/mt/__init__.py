import re
from typing import Dict, Any


def parse_fieldsMT940(raw_text: str) -> Dict[str, Any]:
    """Extracts tag-value pairs. Optimized for MT940 where tags repeat (like 61/86)."""
    # Pattern looks for :TAG: and captures content until the next :TAG: or block end
    fields = re.findall(r'(?s)(:\d{2}[A-Z]*?:)(.*?)(?=\n:\d{2}[A-Z]*?:|$)', raw_text)

    parsed_list = []
    for tag, content in fields:
        parsed_list.append((tag.strip(':'), content.strip()))
    return parsed_list


def parse_mt940(file_content: str) -> Dict[str, Any]:
    """
    Parses a SWIFT MT940 statement file into a structured dictionary.
    Handles multi-page statements by consolidating transactions.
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
    """Parses MT940 balance strings like D260401EUR1788229,07"""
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
    """Parses the structured transaction line in Tag 61."""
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


__all__ = [
    'parse_mt940',
    'parse_fieldsMT940',
    'parse_balance',
    'parse_tag_61',
]
