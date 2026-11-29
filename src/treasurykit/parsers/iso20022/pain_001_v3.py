"""treasurykit.parsers.iso20022.pain_001_v3
------------------------------------------------

Parser utilities for ISO 20022 Customer Credit Transfer Initiation messages
(Pain.001). The module exposes a high-level class, Pain001Parser, that reads a
Pain.001 XML file and transforms it into a list of python dictionaries or a
pandas DataFrame suitable for further analysis.

Design goals
------------
- Resilience to minor namespace/encoding irregularities commonly found in
  real-world bank exports.
- Clear separation between batch-level fields (PmtInf) and individual payment
  records (CdtTrfTxInf).
- Ease of extension by using attribute maps for XPaths.

"""

import re
from typing import List, Dict, Any, Optional
from lxml import etree
import pandas as pd


class Pain001Parser:
    """Parser for ISO 20022 Pain.001 XML files.

    Instances of this class load the provided XML file, extract batch headers
    and payment details, and expose the results via properties and helper
    methods.

    Parameters
    ----------
    file_path : str
        Path to the Pain.001 XML file to parse.

    Attributes
    ----------
    all_payments : list[dict]
        The list of parsed payment dictionaries.
    tree : lxml.etree._Element
        Root element of the parsed XML document.

    Examples
    --------
    >>> parser = Pain001Parser('pain001.xml')
    >>> parser.batches_count
    1
    >>> df = parser.to_dataframe()
    """

    # Mapping of field names to XPath expressions
    # This allows for easy maintenance and scaling
    BATCH_FIELDS = {
        'pmt_inf_id': './/PmtInfId',
        'debtor_name': './/Dbtr/Nm',
        'debtor_account': './/DbtrAcct/Id/IBAN|.//DbtrAcct/Id/Othr/Id',
        'execution_date': './/ReqdExctnDt/Dt'
    }

    PAYMENT_FIELDS = {
        'name': './/Cdtr/Nm',
        'amount': './/InstdAmt',
        'currency': './/InstdAmt/@Ccy',
        'creditor_account': './/CdtrAcct/Id/IBAN|.//CdtrAcct/Id/Othr/Id',
        'country': './/Ctry',
        'town': './/TwnNm',
        'instr_id': './/InstrId',
        'end_to_end': './/EndToEndId',
        'bic': './/BIC|.//BICFI'
    }

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.tree = self._load_xml()
        self.all_payments: List[Dict[str, Any]] = []
        self._process()

    def _load_xml(self) -> etree._Element:
        """Read and normalize the XML document handling namespaces/encoding.

        Returns
        -------
        lxml.etree._Element
            The parsed root element.

        Raises
        ------
        ValueError
            If the file cannot be found or the XML has unrecoverable syntax
            errors.
        """
        try:
            with open(self.file_path, 'r', encoding='utf-8-sig') as file:
                content = file.read()

            # Remove namespace issues by simplifying the root tag if necessary
            content = re.sub(r'<Document[\S\s]*?>', '<Document>', content)
            parser = etree.XMLParser(recover=True, encoding='utf-8')
            return etree.fromstring(content.encode('utf-8'), parser)
        except (FileNotFoundError, etree.XMLSyntaxError) as e:
            raise ValueError(f"Error loading XML file: {e}")

    def _get_text(self, element: etree._Element, xpath: str, join_multiple: bool = False) -> str:
        """Extract text or attribute values at the given XPath.

        Parameters
        ----------
        element : lxml.etree._Element
            Context node to evaluate the XPath against.
        xpath : str
            XPath expression to evaluate.
        join_multiple : bool, default False
            If True, concatenates multiple matches with a single space.

        Returns
        -------
        str
            Extracted text or an empty string when no matches are found.
        """
        results = element.xpath(xpath)
        if not results:
            return ""

        # Handle attributes (which return strings) vs Elements
        values = [res.text if hasattr(res, 'text') else str(res) for res in results]

        if join_multiple:
            return " ".join(filter(None, values)).strip()
        return values[0] if values[0] else ""

    def _process_batch_header(self, batch_node: etree._Element) -> Dict[str, str]:
        """Extract header information common to all payments in a batch."""
        return {
            key: self._get_text(batch_node, path)
            for key, path in self.BATCH_FIELDS.items()
        }

    def _process(self):
        """Main routine orchestrating the XML traversal and extraction."""
        batches = self.tree.xpath('.//PmtInf')

        for batch in batches:
            header = self._process_batch_header(batch)
            payment_nodes = batch.xpath('.//CdtTrfTxInf')

            for p_node in payment_nodes:
                payment_data = self._extract_payment_details(p_node)
                # Merge header data into individual payment records
                payment_data.update(header)
                self.all_payments.append(payment_data)

    def _extract_payment_details(self, p_node: etree._Element) -> Dict[str, Any]:
        """Extract specific payment information from a payment node.

        Returns
        -------
        dict
            Dictionary with normalized payment fields such as name, amount,
            currency, and address. Custom fields like 'reference' and
            'address' are flattened as space-joined strings.
        """
        # Extract standard fields via the map
        data = {
            key: self._get_text(p_node, path)
            for key, path in self.PAYMENT_FIELDS.items()
        }

        # Handle custom joined fields like Reference and Address
        data['reference'] = self._get_text(p_node, './/RmtInf/Ustrd', join_multiple=True)
        data['address'] = self._get_text(p_node, './/AdrLine', join_multiple=True)

        # Cast numerical values
        try:
            data['amount'] = float(data['amount']) if data['amount'] else 0.0
        except ValueError:
            data['amount'] = 0.0

        return data

    @property
    def batches_count(self) -> int:
        """Number of payment information batches (PmtInf) in the document."""
        return len(self.tree.xpath('.//PmtInf'))

    @property
    def total_payments_count(self) -> int:
        """Total number of individual payments extracted from the document."""
        return len(self.all_payments)

    def __str__(self) -> str:
        """Human-readable summary showing batch and payment counts."""
        return (f"Batches: {self.batches_count}\n"
                f"Total Payments: {self.total_payments_count}")

    def to_dataframe(self) -> pd.DataFrame:
        """Convert the processed payments into a pandas DataFrame.

        Returns
        -------
        pandas.DataFrame
            Empty DataFrame if no payments present; otherwise a table with
            columns derived from extracted fields.
        """
        if not self.all_payments:
            return pd.DataFrame()
        return pd.DataFrame(self.all_payments)