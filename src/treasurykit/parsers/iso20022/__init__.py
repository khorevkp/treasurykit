import re
from typing import List, Dict, Any
from lxml import etree
import pandas as pd


class Pain001Parser:
    """
    Parses ISO 20022 Pain.001 XML files into structured dictionaries.
    Scalable design allows for easy addition of new XML tags.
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
        """Reads and cleans XML to handle namespaces and encoding."""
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
        """Helper to extract text from XPath or return empty string."""
        results = element.xpath(xpath)
        if not results:
            return ""

        # Handle attributes (which return strings) vs Elements
        values = [res.text if hasattr(res, 'text') else str(res) for res in results]

        if join_multiple:
            return " ".join(filter(None, values)).strip()
        return values[0] if values[0] else ""

    def _process_batch_header(self, batch_node: etree._Element) -> Dict[str, str]:
        """Extracts header info common to all payments in a batch."""
        return {
            key: self._get_text(batch_node, path)
            for key, path in self.BATCH_FIELDS.items()
        }

    def _process(self):
        """Main orchestrator for parsing the XML structure."""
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
        """Extracts specific payment info and handles complex joined fields."""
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
        return len(self.tree.xpath('.//PmtInf'))

    @property
    def total_payments_count(self) -> int:
        return len(self.all_payments)

    def __str__(self) -> str:
        return (f"Batches: {self.batches_count}\n"
                f"Total Payments: {self.total_payments_count}")

    def to_dataframe(self) -> pd.DataFrame:
        """Converts the processed payments into a Pandas DataFrame."""
        if not self.all_payments:
            return pd.DataFrame()
        return pd.DataFrame(self.all_payments)

__all__ = ["Pain001Parser"]
