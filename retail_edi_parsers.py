"""
╔══════════════════════════════════════════════════════════════════════════╗
║         X12 EDI RETAIL TRANSACTION PARSERS  -  Standalone               ║
║                                                                          ║
║  Transactions:                                                           ║
║    810  - Invoice                                                        ║
║    812  - Credit/Debit Adjustment                                        ║
║    820  - Payment Order / Remittance Advice                              ║
║    830  - Planning Schedule / Release                                    ║
║    832  - Price/Sales Catalog                                            ║
║    840  - Request for Quotation                                          ║
║    843  - Response to Request for Quotation                              ║
║    846  - Inventory Inquiry / Advice                                     ║
║    850  - Purchase Order                                                 ║
║    855  - Purchase Order Acknowledgment                                  ║
║    856  - Ship Notice / Manifest (ASN)                                   ║
║    860  - Purchase Order Change                                          ║
║    861  - Receiving Advice                                               ║
║    867  - Product Transfer and Resale Report                             ║
║    869  - Order Status Inquiry                                           ║
║    870  - Order Status Report                                            ║
║    997  - Functional Acknowledgment                                      ║
║    999  - Implementation Acknowledgment                                  ║
║                                                                          ║
║  Requires : Python 3.9+  -  zero external dependencies                   ║
╚══════════════════════════════════════════════════════════════════════════╝

QUICK START:
    from retail_edi_parsers import RetailEDIParser

    parser = RetailEDIParser()
    result = parser.parse(raw_x12_string)     # auto-detects type

    print(result.success)
    print(result.transaction_type)            # e.g. "856"
    print(result.transaction_name)            # e.g. "Ship Notice / Manifest (ASN)"
    print(result.summary)
    print(result.to_json())

Run as script for built-in demo:
    python retail_edi_parsers.py
"""

import json
from datetime import datetime
from typing import Optional, Any
from dataclasses import dataclass, field


# =============================================================================
# REFERENCE TABLES
# =============================================================================

TRANSACTION_NAMES = {
    "810": "Invoice",
    "812": "Credit/Debit Adjustment",
    "820": "Payment Order / Remittance Advice",
    "830": "Planning Schedule / Release",
    "832": "Price/Sales Catalog",
    "840": "Request for Quotation",
    "843": "Response to Request for Quotation",
    "846": "Inventory Inquiry / Advice",
    "850": "Purchase Order",
    "855": "Purchase Order Acknowledgment",
    "856": "Ship Notice / Manifest (ASN)",
    "860": "Purchase Order Change",
    "861": "Receiving Advice",
    "867": "Product Transfer and Resale Report",
    "869": "Order Status Inquiry",
    "870": "Order Status Report",
    "997": "Functional Acknowledgment",
    "999": "Implementation Acknowledgment",
}

ENTITY_CODES = {
    "BY": "Buying Party",       "SE": "Selling Party",
    "ST": "Ship To",            "SF": "Ship From",
    "BT": "Bill To",            "RI": "Remit To",
    "SU": "Supplier",           "VN": "Vendor",
    "CO": "Company",            "MF": "Manufacturer",
    "FR": "Freight Forwarder",  "CA": "Carrier",
    "OB": "Ordered By",         "ZZ": "Mutually Defined",
    "DC": "Distribution Center","EN": "End User",
    "WH": "Warehouse",          "PF": "Pay From",
}

UNIT_CODES = {
    "EA": "Each",   "CA": "Case",  "CS": "Case",   "BX": "Box",
    "PK": "Package","PL": "Pallet","LB": "Pound",  "KG": "Kilogram",
    "OZ": "Ounce",  "DZ": "Dozen", "PR": "Pair",   "RL": "Roll",
    "ST": "Sheet",  "FT": "Foot",  "IN": "Inch",   "GR": "Gross",
    "TN": "Ton",    "GL": "Gallon","LT": "Liter",  "UN": "Unit",
}

PO_TYPES = {
    "DS": "Drop Ship",      "KN": "Blanket Order (Release)",
    "NE": "New Order",      "RL": "Release",
    "RO": "Rush Order",     "SA": "Stand-Alone Order",
    "SS": "Sample Order",   "EO": "Emergency Order",
    "BC": "Blanket Purchase Order",
    "CF": "Confirmation",   "CO": "Consignment Order",
}

ACK_CODES = {
    "AC": "Accepted",               "AD": "Accepted with Differences",
    "AK": "Acknowledged",           "AT": "Accepted - Item Level",
    "NA": "No Acknowledgment Needed","RD": "Rejected - Duplicate",
    "RE": "Rejected with Exception", "RJ": "Rejected",
    "RK": "Rejected - Item Level",   "BP": "Backordered Partial",
    "IA": "Item Accepted",           "IR": "Item Rejected",
}

SHIP_METHOD = {
    "A": "Air",             "B": "Bus",
    "D": "Best Way",        "E": "Expedited Truck",
    "F": "Air Freight",     "G": "Air Express",
    "H": "Customer Pickup", "J": "Railroad",
    "M": "Motor Carrier",   "N": "Private Parcel Service",
    "O": "Ocean",           "P": "Private Carrier",
    "R": "Rail",            "S": "Sea",
    "U": "UPS",             "V": "Postal",
    "W": "Parcel Post",     "X": "Intermodal",
}

TERMS_CODES = {
    "01": "Basic",          "02": "End of Month",
    "03": "Fixed Date",     "05": "Discount Not Applicable",
    "08": "Basic Discount", "PP": "Prepaid",
    "NC": "No Charge",      "CA": "Cash",
    "CB": "Cash on Delivery",
}

DATE_QUALIFIERS = {
    "002": "Delivery Requested",  "004": "Purchase Order",
    "007": "Effective",           "010": "Requested Ship",
    "011": "Shipped",             "017": "Estimated Delivery",
    "018": "Available",           "026": "Estimated Departure",
    "037": "Ship Not Before",     "038": "Ship Not After",
    "063": "Do Not Deliver Before","064": "Do Not Deliver After",
    "073": "Invoice",             "076": "Delivery",
    "086": "Arrival",             "106": "Requested Pick-up",
    "118": "Ship Week",           "120": "Bill of Lading",
    "139": "Payment Due",         "150": "Service Period Start",
    "151": "Service Period End",  "196": "Period Start",
    "197": "Period End",          "351": "Reservation",
    "405": "Production",          "472": "Service",
    "510": "Cancellation",
}

REF_QUALIFIERS = {
    "AK": "Bill of Lading Number",    "BM": "Bill of Lading",
    "CO": "Customer Order Number",    "CR": "Customer Reference Number",
    "CT": "Contract Number",          "DP": "Department Number",
    "DR": "Dock Number",              "FJ": "Line Item Control Number",
    "IA": "Internal Vendor Number",   "IT": "Internal PO Item Number",
    "IV": "Seller Invoice Number",    "LT": "Lot Number",
    "MA": "Ship Notice Number",       "OQ": "Order Sequence Number",
    "PD": "Promotion/Deal Number",    "PK": "Packing List Number",
    "PO": "Purchase Order Number",    "RE": "Release Number",
    "SA": "Schedule Agreement Number","SE": "Seller Reference Number",
    "SI": "Shipment ID / SSCC",       "SK": "SKU",
    "SN": "Seal Number",              "SO": "Sales Order Number",
    "ST": "Store Number",             "UC": "UPC Consumer Package",
    "UI": "UPC/EAN Case Code",        "UP": "UPC/EAN Number",
    "VA": "Vendor Order Number",      "VN": "Vendor Number",
    "VS": "Vendor Style Number",      "WO": "Work Order Number",
    "YE": "Buyer Department Number",  "ZZ": "Mutually Defined",
}

PRODUCT_ID_QUALIFIERS = {
    "BP": "Buyer Part Number",        "CB": "Buyer Catalog Number",
    "MG": "Manufacturer Part Number", "SK": "SKU",
    "UA": "UPC Case Code",            "UC": "UCC-12 Consumer Package",
    "UK": "UPC Shipping Container",   "UN": "UPC Consumer Package",
    "UP": "UPC/EAN",                  "VN": "Vendor Number",
    "VS": "Vendor Style Number",      "IN": "Buyer Part Number",
    "IB": "ISBN",                     "EN": "EAN",
    "GS": "GTIN",                     "PI": "Purchaser Item Code",
    "SE": "Seller Part Number",
}

INVENTORY_QUALIFIERS = {
    "ON": "On Hand",   "OR": "On Order",   "AV": "Available",
    "CM": "Committed", "SS": "Safety Stock","BO": "Back Order",
    "FC": "Forecasted","DM": "Demand",
}

ADJ_REASON_CODES = {
    "01": "Price",              "02": "Terms",
    "03": "Quantity",           "04": "Product Description",
    "05": "Allowance",          "06": "Charge",
    "07": "Freight",            "08": "Tax",
    "10": "UPC Error",          "11": "Terms Discount",
    "12": "Price Protection",   "14": "Other",
    "15": "Promotional Allowance","18": "Price Correction",
}


# =============================================================================
# RESULT DATACLASS
# =============================================================================

@dataclass
class EDIParseResult:
    success: bool
    transaction_type: str
    transaction_name: str
    raw_segments: list = field(default_factory=list)
    envelope: dict = field(default_factory=dict)
    summary: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps({
            "success":          self.success,
            "transaction_type": self.transaction_type,
            "transaction_name": self.transaction_name,
            "envelope":         self.envelope,
            "summary":          self.summary,
            "errors":           self.errors,
            "warnings":         self.warnings,
        }, indent=indent, default=str)

    def get_line_items(self) -> list:
        return self.summary.get("line_items", [])

    def get_parties(self) -> dict:
        return self.summary.get("parties", {})

    def get_totals(self) -> dict:
        return self.summary.get("totals", {})


# =============================================================================
# BASE PARSER
# =============================================================================

class BaseEDIParser:

    def __init__(self):
        self.element_sep   = "*"
        self.segment_sep   = "~"
        self.component_sep = ":"

    # ── Delimiter detection ───────────────────────────────────────────────────

    def _detect_delimiters(self, raw: str) -> str:
        raw = raw.strip()
        pos = raw.find("ISA")
        if pos == -1:
            return raw
        isa = raw[pos:pos + 106]
        if len(isa) > 3:
            self.element_sep = isa[3]
        if len(isa) >= 105:
            self.component_sep = isa[104]
        if len(isa) >= 106:
            self.segment_sep = isa[105]
        return raw

    def _split(self, raw: str) -> list:
        raw = self._detect_delimiters(raw)
        return [s.strip() for s in raw.split(self.segment_sep) if s.strip()]

    def _seg(self, s) -> dict:
        if isinstance(s, dict):
            return s
        els = s.split(self.element_sep)
        return {"id": els[0].strip(), "e": els, "raw": s}

    def _e(self, seg: dict, idx: int, default: str = "") -> str:
        els = seg.get("e", [])
        return els[idx].strip() if idx < len(els) else default

    def _c(self, val: str, idx: int) -> str:
        if not val:
            return ""
        parts = val.split(self.component_sep)
        return parts[idx].strip() if idx < len(parts) else ""

    def _f(self, val: str) -> Optional[float]:
        try:
            return float(val.strip()) if val and val.strip() else None
        except Exception:
            return None

    def _date(self, d: str) -> Optional[str]:
        if not d or not d.strip():
            return None
        d = d.strip()
        for fmt, ln in [("%Y%m%d", 8), ("%y%m%d", 6)]:
            if len(d) >= ln:
                try:
                    return datetime.strptime(d[:ln], fmt).strftime("%Y-%m-%d")
                except Exception:
                    continue
        return d

    def _time_val(self, t: str) -> Optional[str]:
        if not t or not t.strip():
            return None
        t = t.strip()
        for fmt, ln in [("%H%M%S", 6), ("%H%M", 4)]:
            if len(t) >= ln:
                try:
                    return datetime.strptime(t[:ln], fmt).strftime("%H:%M")
                except Exception:
                    continue
        return t

    # ── Segment finders ───────────────────────────────────────────────────────

    def _find_first(self, segs: list, seg_id: str) -> Optional[dict]:
        for s in segs:
            if s["id"] == seg_id:
                return s
        return None

    def _find_all(self, segs: list, seg_id: str) -> list:
        return [s for s in segs if s["id"] == seg_id]

    def _detect_type(self, segs: list) -> str:
        for s in segs:
            if s["id"] == "ST":
                return self._e(s, 1)
        return "UNKNOWN"

    # ── Common segment parsers ────────────────────────────────────────────────

    def _parse_envelope(self, segs: list) -> dict:
        env = {}
        for s in segs:
            if s["id"] == "ISA":
                env["interchange"] = {
                    "sender_id":       self._e(s, 6).strip(),
                    "receiver_id":     self._e(s, 8).strip(),
                    "date":            self._date(self._e(s, 9)),
                    "time":            self._time_val(self._e(s, 10)),
                    "control_number":  self._e(s, 13),
                    "version":         self._e(s, 12),
                    "usage":           "Production" if self._e(s, 15) == "P" else "Test",
                }
            elif s["id"] == "GS":
                env["functional_group"] = {
                    "functional_id":  self._e(s, 1),
                    "sender_id":      self._e(s, 2),
                    "receiver_id":    self._e(s, 3),
                    "date":           self._date(self._e(s, 4)),
                    "control_number": self._e(s, 6),
                    "version":        self._e(s, 8),
                }
            elif s["id"] == "ST":
                env["transaction_set"] = {
                    "id":             self._e(s, 1),
                    "control_number": self._e(s, 2),
                    "name":           TRANSACTION_NAMES.get(self._e(s, 1), "Unknown"),
                }
                break
        return env

    def _parse_ref(self, s: dict) -> dict:
        q = self._e(s, 1)
        return {
            "qualifier":      q,
            "qualifier_name": REF_QUALIFIERS.get(q, q),
            "value":          self._e(s, 2),
            "description":    self._e(s, 3),
        }

    def _parse_dtm(self, s: dict) -> dict:
        q = self._e(s, 1)
        return {
            "qualifier":      q,
            "qualifier_name": DATE_QUALIFIERS.get(q, f"Date ({q})"),
            "date":           self._date(self._e(s, 2)),
            "time":           self._time_val(self._e(s, 3)),
        }

    def _parse_sac(self, s: dict) -> dict:
        return {
            "allowance_charge_indicator": self._e(s, 1),
            "service_promo_code":  self._e(s, 2),
            "amount":              self._f(self._e(s, 5)),
            "percent":             self._f(self._e(s, 7)),
            "description":         self._e(s, 15),
        }

    def _parse_n1_loop(self, segs: list, start: int) -> tuple:
        """Parse N1/N2/N3/N4/PER/REF block. Returns (party_dict, next_index)."""
        s = segs[start]
        party = {
            "entity_code":    self._e(s, 1),
            "entity_name":    ENTITY_CODES.get(self._e(s, 1), self._e(s, 1)),
            "name":           self._e(s, 2),
            "id_qualifier":   self._e(s, 3),
            "id_code":        self._e(s, 4),
            "address_1":      "",
            "address_2":      "",
            "city":           "",
            "state":          "",
            "zip":            "",
            "country":        "",
            "contacts":       [],
            "references":     [],
        }
        i = start + 1
        stop_ids = {"N1", "BEG", "BIG", "BSN", "BCQ", "BIA", "BFC", "BCF", "BRA",
                    "BPT", "BCD", "BPR", "PO1", "IT1", "LX", "HL", "CTT", "SE"}
        while i < len(segs) and segs[i]["id"] not in stop_ids:
            sid = segs[i]["id"]
            if sid == "N2":
                party["name_2"] = self._e(segs[i], 1)
            elif sid == "N3":
                party["address_1"] = self._e(segs[i], 1)
                party["address_2"] = self._e(segs[i], 2)
            elif sid == "N4":
                party["city"]    = self._e(segs[i], 1)
                party["state"]   = self._e(segs[i], 2)
                party["zip"]     = self._e(segs[i], 3)
                party["country"] = self._e(segs[i], 4)
            elif sid == "PER":
                party["contacts"].append({
                    "function":  self._e(segs[i], 1),
                    "name":      self._e(segs[i], 2),
                    "comm_qual": self._e(segs[i], 3),
                    "comm_val":  self._e(segs[i], 4),
                })
            elif sid == "REF":
                party["references"].append(self._parse_ref(segs[i]))
            i += 1
        return party, i

    def _collect_parties(self, segs: list) -> dict:
        """Collect all N1 loops into dict keyed by entity code."""
        parties = {}
        i = 0
        body_ids = {"PO1", "IT1", "LX", "HL", "CTT", "SE", "TDS"}
        while i < len(segs):
            if segs[i]["id"] in body_ids:
                break
            if segs[i]["id"] == "N1":
                party, next_i = self._parse_n1_loop(segs, i)
                parties[party["entity_code"]] = party
                i = next_i
            else:
                i += 1
        return parties

    def _collect_refs(self, segs: list) -> list:
        refs = []
        for s in segs:
            if s["id"] == "REF":
                refs.append(self._parse_ref(s))
        return refs

    def _collect_dtms(self, segs: list) -> list:
        return [self._parse_dtm(s) for s in segs if s["id"] == "DTM"]

    def _safe_sum(self, items: list, key: str) -> float:
        total = 0.0
        for item in items:
            v = item.get(key)
            if v is not None:
                try:
                    total += float(v)
                except Exception:
                    pass
        return round(total, 2)

    def _parse_product_ids(self, s: dict, start_elem: int = 6) -> dict:
        """Extract qualifier/value product ID pairs from a PO1/IT1/LIN segment."""
        ids = {}
        for qi in range(start_elem, min(len(s["e"]), start_elem + 12), 2):
            q = self._e(s, qi)
            v = self._e(s, qi + 1)
            if q and v:
                ids[PRODUCT_ID_QUALIFIERS.get(q, q)] = v
        return ids


# =============================================================================
# 850  PURCHASE ORDER
# =============================================================================

class Parser850(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        beg = self._find_first(segs, "BEG")
        cur = self._find_first(segs, "CUR")
        po_type = self._e(beg, 2) if beg else ""

        doc = {
            "po_number":        self._e(beg, 3) if beg else "",
            "po_date":          self._date(self._e(beg, 5)) if beg else "",
            "po_purpose":       self._e(beg, 1) if beg else "",
            "po_type":          po_type,
            "po_type_name":     PO_TYPES.get(po_type, po_type),
            "release_number":   self._e(beg, 4) if beg else "",
            "contract_number":  self._e(beg, 7) if beg else "",
            "currency":         self._e(cur, 2) if cur else "USD",
            "parties":          self._collect_parties(segs),
            "dates":            self._collect_dtms(segs),
            "references":       self._collect_refs(segs),
            "payment_terms":    self._parse_itd(segs),
            "fob":              self._parse_fob(segs),
            "shipping":         self._parse_td5(segs),
            "allowances":       [self._parse_sac(s) for s in self._find_all(segs, "SAC")],
            "line_items":       self._parse_po1_loops(segs),
        }

        ctt = self._find_first(segs, "CTT")
        doc["totals"] = {
            "line_item_count":      self._e(ctt, 1) if ctt else str(len(doc["line_items"])),
            "total_quantity":       self._safe_sum(doc["line_items"], "quantity"),
            "total_extended_price": self._safe_sum(doc["line_items"], "extended_price"),
        }
        return doc

    def _parse_itd(self, segs: list) -> dict:
        s = self._find_first(segs, "ITD")
        if not s:
            return {}
        tc = self._e(s, 1)
        return {
            "terms_type":         tc,
            "terms_type_name":    TERMS_CODES.get(tc, tc),
            "discount_pct":       self._f(self._e(s, 3)),
            "discount_date":      self._date(self._e(s, 4)),
            "discount_days":      self._e(s, 5),
            "net_due_date":       self._date(self._e(s, 6)),
            "net_days":           self._e(s, 7),
            "discount_amount":    self._f(self._e(s, 11)),
            "description":        self._e(s, 12),
        }

    def _parse_fob(self, segs: list) -> dict:
        s = self._find_first(segs, "FOB")
        if not s:
            return {}
        method = self._e(s, 1)
        return {
            "shipment_method_code": method,
            "shipment_method":      SHIP_METHOD.get(method, method),
            "location_qualifier":   self._e(s, 2),
            "location":             self._e(s, 3),
            "description":          self._e(s, 4),
        }

    def _parse_td5(self, segs: list) -> dict:
        s = self._find_first(segs, "TD5")
        if not s:
            return {}
        return {
            "carrier_id":   self._e(s, 3),
            "method":       self._e(s, 4),
            "routing":      self._e(s, 5),
            "service_level":self._e(s, 7),
        }

    def _parse_po1_loops(self, segs: list) -> list:
        items = []
        i = 0
        n = len(segs)
        while i < n:
            if segs[i]["id"] == "PO1":
                item, i = self._parse_po1(segs, i)
                items.append(item)
            else:
                i += 1
        return items

    def _parse_po1(self, segs: list, start: int) -> tuple:
        s = segs[start]
        qty   = self._f(self._e(s, 2))
        uom   = self._e(s, 3)
        price = self._f(self._e(s, 4))
        item = {
            "line_number":         self._e(s, 1),
            "quantity":            qty,
            "unit_of_measure":     uom,
            "unit_of_measure_name":UNIT_CODES.get(uom, uom),
            "unit_price":          price,
            "basis_of_price":      self._e(s, 5),
            "extended_price":      round(qty * price, 2) if qty and price else None,
            "product_ids":         self._parse_product_ids(s, 6),
            "description":         "",
            "dates":               [],
            "references":          [],
            "allowances":          [],
            "scheduling":          [],
            "measurements":        [],
        }
        i = start + 1
        while i < len(segs) and segs[i]["id"] not in ("PO1", "CTT", "SE"):
            sid = segs[i]["id"]
            if sid == "PID":
                item["description"] = self._e(segs[i], 5) or item["description"]
            elif sid == "DTM":
                item["dates"].append(self._parse_dtm(segs[i]))
            elif sid == "REF":
                item["references"].append(self._parse_ref(segs[i]))
            elif sid == "SAC":
                item["allowances"].append(self._parse_sac(segs[i]))
            elif sid == "SCH":
                item["scheduling"].append({
                    "quantity": self._f(self._e(segs[i], 1)),
                    "unit":     self._e(segs[i], 2),
                    "date":     self._date(self._e(segs[i], 5)),
                })
            elif sid == "MEA":
                item["measurements"].append({
                    "qualifier": self._e(segs[i], 1),
                    "attribute": self._e(segs[i], 2),
                    "value":     self._f(self._e(segs[i], 3)),
                    "unit":      self._e(segs[i], 4),
                })
            elif sid == "CTP":
                item["pricing"] = {
                    "class_of_trade": self._e(segs[i], 1),
                    "price_id":       self._e(segs[i], 2),
                    "unit_price":     self._f(self._e(segs[i], 3)),
                    "quantity":       self._f(self._e(segs[i], 4)),
                }
            i += 1
        return item, i


# =============================================================================
# 810  INVOICE
# =============================================================================

class Parser810(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        big = self._find_first(segs, "BIG")
        cur = self._find_first(segs, "CUR")

        doc = {
            "invoice_number":  self._e(big, 3) if big else "",
            "invoice_date":    self._date(self._e(big, 2)) if big else "",
            "po_number":       self._e(big, 4) if big else "",
            "po_date":         self._date(self._e(big, 1)) if big else "",
            "release_number":  self._e(big, 5) if big else "",
            "currency":        self._e(cur, 2) if cur else "USD",
            "parties":         self._collect_parties(segs),
            "dates":           self._collect_dtms(segs),
            "references":      self._collect_refs(segs),
            "payment_terms":   self._parse_itd(segs),
            "carrier":         self._parse_cad(segs),
            "allowances":      [self._parse_sac(s) for s in self._find_all(segs, "SAC")],
            "taxes":           [],
            "line_items":      self._parse_it1_loops(segs),
        }

        for s in self._find_all(segs, "TXI"):
            doc["taxes"].append({
                "tax_type":   self._e(s, 1),
                "tax_amount": self._f(self._e(s, 2)),
                "tax_rate":   self._f(self._e(s, 3)),
                "tax_exempt": self._e(s, 6),
            })

        tds = self._find_first(segs, "TDS")
        subtotal = self._safe_sum(doc["line_items"], "extended_amount")
        doc["totals"] = {
            "total_invoice_amount": (self._f(self._e(tds, 1)) / 100) if tds and self._e(tds, 1) else subtotal,
            "line_item_count":      len(doc["line_items"]),
            "total_quantity":       self._safe_sum(doc["line_items"], "quantity_invoiced"),
            "subtotal":             subtotal,
        }
        return doc

    def _parse_itd(self, segs: list) -> dict:
        s = self._find_first(segs, "ITD")
        if not s:
            return {}
        tc = self._e(s, 1)
        return {
            "terms_type":       tc,
            "terms_type_name":  TERMS_CODES.get(tc, tc),
            "discount_pct":     self._f(self._e(s, 3)),
            "discount_date":    self._date(self._e(s, 4)),
            "discount_days":    self._e(s, 5),
            "net_due_date":     self._date(self._e(s, 6)),
            "net_days":         self._e(s, 7),
            "discount_amount":  self._f(self._e(s, 11)),
        }

    def _parse_cad(self, segs: list) -> dict:
        s = self._find_first(segs, "CAD")
        if not s:
            return {}
        return {
            "mode":         self._e(s, 1),
            "routing":      self._e(s, 4),
            "carrier_code": self._e(s, 5),
            "service_level":self._e(s, 6),
            "bol":          self._e(s, 8),
        }

    def _parse_it1_loops(self, segs: list) -> list:
        items = []
        i = 0
        n = len(segs)
        while i < n:
            if segs[i]["id"] == "IT1":
                item, i = self._parse_it1(segs, i)
                items.append(item)
            else:
                i += 1
        return items

    def _parse_it1(self, segs: list, start: int) -> tuple:
        s = segs[start]
        qty   = self._f(self._e(s, 2))
        uom   = self._e(s, 3)
        price = self._f(self._e(s, 4))
        item = {
            "line_sequence":      self._e(s, 1),
            "quantity_invoiced":  qty,
            "unit_of_measure":    uom,
            "unit_of_measure_name": UNIT_CODES.get(uom, uom),
            "unit_price":         price,
            "basis_of_price":     self._e(s, 5),
            "extended_amount":    round(qty * price, 2) if qty and price else None,
            "product_ids":        self._parse_product_ids(s, 6),
            "description":        "",
            "taxes":              [],
            "allowances":         [],
            "references":         [],
        }
        stop = {"IT1", "TDS", "CTT", "SE"}
        i = start + 1
        while i < len(segs) and segs[i]["id"] not in stop:
            sid = segs[i]["id"]
            if sid == "PID":
                item["description"] = self._e(segs[i], 5) or item["description"]
            elif sid == "TXI":
                item["taxes"].append({
                    "type":   self._e(segs[i], 1),
                    "amount": self._f(self._e(segs[i], 2)),
                    "rate":   self._f(self._e(segs[i], 3)),
                })
            elif sid == "SAC":
                item["allowances"].append(self._parse_sac(segs[i]))
            elif sid == "REF":
                item["references"].append(self._parse_ref(segs[i]))
            elif sid == "CTP":
                item["catalog_price"] = self._f(self._e(segs[i], 3))
            i += 1
        return item, i


# =============================================================================
# 856  ADVANCE SHIP NOTICE (ASN)
# =============================================================================

class Parser856(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bsn = self._find_first(segs, "BSN")
        doc = {
            "shipment_id":   self._e(bsn, 2) if bsn else "",
            "ship_date":     self._date(self._e(bsn, 3)) if bsn else "",
            "ship_time":     self._time_val(self._e(bsn, 4)) if bsn else "",
            "asn_structure": self._e(bsn, 5) if bsn else "",
            "shipment":      {},
            "orders":        [],
            "totals":        {},
        }
        doc["orders"], doc["shipment"] = self._parse_hl_loops(segs)
        all_items = []
        for o in doc["orders"]:
            all_items.extend(o.get("items", []))
            for p in o.get("packs", []):
                all_items.extend(p.get("items", []))
        doc["totals"] = {
            "order_count":      len(doc["orders"]),
            "total_line_items": len(all_items),
            "total_pallets":    sum(len(o.get("packs", [])) for o in doc["orders"]),
            "total_quantity":   self._safe_sum(all_items, "quantity_shipped"),
        }
        return doc

    def _parse_hl_loops(self, segs: list) -> tuple:
        orders   = []
        shipment = {}
        current_order = None
        current_pack  = None
        i = 0
        n = len(segs)

        while i < n:
            s   = segs[i]
            sid = s["id"]

            if sid == "HL":
                level = self._e(s, 3)
                if level == "S":
                    shipment = {"hl_id": self._e(s, 1)}
                elif level == "O":
                    current_order = {
                        "hl_id": self._e(s, 1), "po_number": "",
                        "po_date": "", "release": "",
                        "packs": [], "items": [],
                        "references": [], "dates": [],
                    }
                    orders.append(current_order)
                    current_pack = None
                elif level in ("T", "P"):
                    current_pack = {
                        "hl_id": self._e(s, 1), "type": level,
                        "sscc": "", "items": [], "references": [],
                    }
                    if current_order is not None:
                        current_order["packs"].append(current_pack)
                elif level == "I":
                    pass  # item details come from LIN/SN1 below

            elif sid == "TD1":
                target = current_order or shipment
                target["packaging"] = {
                    "packaging_code":  self._e(s, 1),
                    "lading_quantity": self._f(self._e(s, 2)),
                    "weight":          self._f(self._e(s, 7)),
                    "weight_unit":     self._e(s, 8),
                    "volume":          self._f(self._e(s, 9)),
                    "volume_unit":     self._e(s, 10),
                }

            elif sid == "TD3":
                shipment["carrier"] = {
                    "equipment_type": self._e(s, 1),
                    "carrier_id":     self._e(s, 3),
                    "container":      self._e(s, 4),
                    "seal":           self._e(s, 9),
                }

            elif sid == "TD5":
                shipment["routing"] = {
                    "carrier_id":  self._e(s, 3),
                    "method":      self._e(s, 4),
                    "routing":     self._e(s, 5),
                    "service":     self._e(s, 7),
                    "bol":         self._e(s, 8),
                }

            elif sid == "PRF":
                if current_order is not None:
                    current_order["po_number"] = self._e(s, 1)
                    current_order["po_date"]   = self._date(self._e(s, 4))
                    current_order["release"]   = self._e(s, 2)

            elif sid == "REF":
                ref = self._parse_ref(s)
                if current_pack is not None:
                    current_pack["references"].append(ref)
                    if ref["qualifier"] == "SI":
                        current_pack["sscc"] = ref["value"]
                elif current_order is not None:
                    current_order["references"].append(ref)
                else:
                    shipment["references"] = shipment.get("references", [])
                    shipment["references"].append(ref)
                    if ref["qualifier"] in ("SI", "BM"):
                        shipment["tracking"] = ref["value"]

            elif sid == "DTM":
                dtm = self._parse_dtm(s)
                if current_order is not None:
                    current_order["dates"].append(dtm)
                else:
                    shipment["dates"] = shipment.get("dates", [])
                    shipment["dates"].append(dtm)

            elif sid == "N1":
                party, next_i = self._parse_n1_loop(segs, i)
                code = party["entity_code"]
                if current_order is not None:
                    current_order[f"party_{code}"] = party
                else:
                    shipment[f"party_{code}"] = party
                i = next_i
                continue

            elif sid == "LIN":
                item = {
                    "line_sequence": self._e(s, 1),
                    "product_ids":   self._parse_product_ids(s, 2),
                    "description":   "",
                    "quantity_shipped":  None,
                    "quantity_ordered":  None,
                    "unit_of_measure":   "",
                    "weight":        None,
                    "volume":        None,
                    "references":    [],
                }
                j = i + 1
                while j < n and segs[j]["id"] not in ("HL", "LIN", "SE"):
                    jsid = segs[j]["id"]
                    if jsid == "SN1":
                        item["quantity_shipped"] = self._f(self._e(segs[j], 2))
                        uom = self._e(segs[j], 3)
                        item["unit_of_measure"]  = uom
                        item["unit_of_measure_name"] = UNIT_CODES.get(uom, uom)
                        item["quantity_ordered"] = self._f(self._e(segs[j], 4))
                    elif jsid == "PO4":
                        item["inner_pack"]   = self._f(self._e(segs[j], 1))
                        item["pack_quantity"]= self._f(self._e(segs[j], 3))
                        item["weight"]       = self._f(self._e(segs[j], 6))
                        item["weight_unit"]  = self._e(segs[j], 7)
                        item["volume"]       = self._f(self._e(segs[j], 8))
                        item["volume_unit"]  = self._e(segs[j], 9)
                    elif jsid == "PID":
                        item["description"] = self._e(segs[j], 5)
                    elif jsid == "REF":
                        item["references"].append(self._parse_ref(segs[j]))
                    j += 1
                i = j - 1

                if current_pack is not None:
                    current_pack["items"].append(item)
                elif current_order is not None:
                    current_order["items"].append(item)

            i += 1

        return orders, shipment


# =============================================================================
# 855  PURCHASE ORDER ACKNOWLEDGMENT
# =============================================================================

class Parser855(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bak = self._find_first(segs, "BAK")
        ac  = self._e(bak, 2) if bak else ""
        doc = {
            "purpose_code":      self._e(bak, 1) if bak else "",
            "acknowledgment_code": ac,
            "acknowledgment_name": ACK_CODES.get(ac, ac),
            "po_number":         self._e(bak, 3) if bak else "",
            "po_date":           self._date(self._e(bak, 4)) if bak else "",
            "ack_date":          self._date(self._e(bak, 5)) if bak else "",
            "parties":           self._collect_parties(segs),
            "references":        self._collect_refs(segs),
            "dates":             self._collect_dtms(segs),
            "line_items":        self._parse_po1_loops(segs),
        }
        ctt = self._find_first(segs, "CTT")
        doc["totals"] = {
            "line_item_count":   self._e(ctt, 1) if ctt else str(len(doc["line_items"])),
            "accepted":  sum(1 for l in doc["line_items"] if l.get("ack_code") in ("AC", "AT", "IA")),
            "rejected":  sum(1 for l in doc["line_items"] if l.get("ack_code") in ("RJ", "RK", "IR")),
            "backorder": sum(1 for l in doc["line_items"] if l.get("ack_code") == "BP"),
            "accepted_with_diff": sum(1 for l in doc["line_items"] if l.get("ack_code") in ("AD",)),
        }
        return doc

    def _parse_po1_loops(self, segs: list) -> list:
        items = []
        i = 0
        n = len(segs)
        while i < n:
            if segs[i]["id"] == "PO1":
                item, i = self._parse_po1(segs, i)
                items.append(item)
            else:
                i += 1
        return items

    def _parse_po1(self, segs: list, start: int) -> tuple:
        s = segs[start]
        qty   = self._f(self._e(s, 2))
        uom   = self._e(s, 3)
        price = self._f(self._e(s, 4))
        item = {
            "line_number":   self._e(s, 1),
            "quantity":      qty,
            "unit_of_measure": uom,
            "unit_of_measure_name": UNIT_CODES.get(uom, uom),
            "unit_price":    price,
            "extended_price": round(qty * price, 2) if qty and price else None,
            "product_ids":   self._parse_product_ids(s, 6),
            "description":   "",
            "ack_code":      "",
            "ack_name":      "",
            "qty_acknowledged": None,
            "ack_date":      "",
            "dates":         [],
            "references":    [],
            "message":       "",
        }
        stop = {"PO1", "CTT", "SE"}
        i = start + 1
        while i < len(segs) and segs[i]["id"] not in stop:
            sid = segs[i]["id"]
            if sid == "ACK":
                ac = self._e(segs[i], 1)
                item["ack_code"]         = ac
                item["ack_name"]         = ACK_CODES.get(ac, ac)
                item["qty_acknowledged"] = self._f(self._e(segs[i], 2))
                item["ack_date"]         = self._date(self._e(segs[i], 4))
                item["ack_reason"]       = self._e(segs[i], 8)
                item["qty_ordered"]      = self._f(self._e(segs[i], 12))
            elif sid == "PID":
                item["description"] = self._e(segs[i], 5) or item["description"]
            elif sid == "DTM":
                item["dates"].append(self._parse_dtm(segs[i]))
            elif sid == "REF":
                item["references"].append(self._parse_ref(segs[i]))
            elif sid == "MSG":
                item["message"] = self._e(segs[i], 1)
            i += 1
        return item, i


# =============================================================================
# 820  PAYMENT ORDER / REMITTANCE ADVICE
# =============================================================================

class Parser820(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bpr = self._find_first(segs, "BPR")
        trn = self._find_first(segs, "TRN")
        doc = {
            "payment_amount":    self._f(self._e(bpr, 2)) if bpr else None,
            "credit_debit":      self._e(bpr, 3) if bpr else "",
            "payment_method":    self._e(bpr, 4) if bpr else "",
            "payment_format":    self._e(bpr, 5) if bpr else "",
            "sender_aba":        self._e(bpr, 7) if bpr else "",
            "sender_account":    self._e(bpr, 9) if bpr else "",
            "receiver_aba":      self._e(bpr, 12) if bpr else "",
            "receiver_account":  self._e(bpr, 14) if bpr else "",
            "payment_date":      self._date(self._e(bpr, 16)) if bpr else "",
            "trace_number":      self._e(trn, 2) if trn else "",
            "originating_company": self._e(trn, 3) if trn else "",
            "parties":           self._collect_parties(segs),
            "references":        self._collect_refs(segs),
            "remittance_details":[],
            "adjustments":       [],
        }

        for s in self._find_all(segs, "RMR"):
            doc["remittance_details"].append({
                "ref_qualifier":    self._e(s, 1),
                "reference_number": self._e(s, 2),
                "payment_action":   self._e(s, 3),
                "amount_paid":      self._f(self._e(s, 4)),
                "amount_owed":      self._f(self._e(s, 5)),
                "discount_amount":  self._f(self._e(s, 6)),
            })

        for s in self._find_all(segs, "ADX"):
            doc["adjustments"].append({
                "adjustment_amount": self._f(self._e(s, 1)),
                "reason_code":       self._e(s, 2),
                "reason_name":       ADJ_REASON_CODES.get(self._e(s, 2), self._e(s, 2)),
                "ref_qualifier":     self._e(s, 3),
                "reference_number":  self._e(s, 4),
            })

        doc["totals"] = {
            "payment_count":  len(doc["remittance_details"]),
            "total_paid":     self._safe_sum(doc["remittance_details"], "amount_paid"),
            "total_discount": self._safe_sum(doc["remittance_details"], "discount_amount"),
            "total_adjustments": self._safe_sum(doc["adjustments"], "adjustment_amount"),
        }
        return doc


# =============================================================================
# 812  CREDIT / DEBIT ADJUSTMENT
# =============================================================================

class Parser812(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bcd = self._find_first(segs, "BCD")
        doc = {
            "credit_debit_flag":       self._e(bcd, 1) if bcd else "",
            "adjustment_number":       self._e(bcd, 2) if bcd else "",
            "issue_date":              self._date(self._e(bcd, 3)) if bcd else "",
            "po_number":               self._e(bcd, 4) if bcd else "",
            "invoice_number":          self._e(bcd, 7) if bcd else "",
            "invoice_date":            self._date(self._e(bcd, 8)) if bcd else "",
            "parties":                 self._collect_parties(segs),
            "references":              self._collect_refs(segs),
            "adjustment_lines":        [],
        }

        for s in self._find_all(segs, "CD1"):
            rc = self._e(s, 7)
            doc["adjustment_lines"].append({
                "line_number":      self._e(s, 1),
                "quantity":         self._f(self._e(s, 2)),
                "unit_of_measure":  self._e(s, 3),
                "unit_price":       self._f(self._e(s, 4)),
                "product_id_qualifier": self._e(s, 5),
                "product_id":       self._e(s, 6),
                "reason_code":      rc,
                "reason_name":      ADJ_REASON_CODES.get(rc, rc),
                "adj_quantity":     self._f(self._e(s, 8)),
                "adj_amount":       self._f(self._e(s, 9)),
                "invoice_number":   self._e(s, 10),
            })

        tcd = self._find_first(segs, "TCD")
        doc["totals"] = {
            "line_count":         len(doc["adjustment_lines"]),
            "total_adj_amount":   (self._f(self._e(tcd, 2)) if tcd
                                   else self._safe_sum(doc["adjustment_lines"], "adj_amount")),
        }
        return doc


# =============================================================================
# 830  PLANNING SCHEDULE / RELEASE
# =============================================================================

class Parser830(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bfc = self._find_first(segs, "BFC")
        doc = {
            "purpose_code":    self._e(bfc, 1) if bfc else "",
            "forecast_type":   self._e(bfc, 2) if bfc else "",
            "schedule_date":   self._date(self._e(bfc, 6)) if bfc else "",
            "parties":         self._collect_parties(segs),
            "references":      self._collect_refs(segs),
            "schedule_lines":  [],
        }
        doc["schedule_lines"] = self._parse_lin_loops(segs)
        doc["totals"] = {"line_count": len(doc["schedule_lines"])}
        return doc

    def _parse_lin_loops(self, segs: list) -> list:
        items = []
        i = 0
        n = len(segs)
        while i < n:
            if segs[i]["id"] == "LIN":
                s = segs[i]
                item = {
                    "product_ids": self._parse_product_ids(s, 2),
                    "forecasts":   [],
                    "shipped":     {},
                    "destinations":[],
                }
                j = i + 1
                while j < n and segs[j]["id"] not in ("LIN", "CTT", "SE"):
                    jsid = segs[j]["id"]
                    if jsid == "FST":
                        item["forecasts"].append({
                            "quantity":      self._f(self._e(segs[j], 1)),
                            "forecast_qual": self._e(segs[j], 2),
                            "timing_qual":   self._e(segs[j], 3),
                            "date":          self._date(self._e(segs[j], 4)),
                            "date_end":      self._date(self._e(segs[j], 5)),
                        })
                    elif jsid == "SHP":
                        item["shipped"] = {
                            "quantity": self._f(self._e(segs[j], 1)),
                            "unit":     self._e(segs[j], 2),
                            "date":     self._date(self._e(segs[j], 3)),
                        }
                    elif jsid == "SDQ":
                        item["destinations"].append({
                            "unit":     self._e(segs[j], 1),
                            "location": self._e(segs[j], 3),
                            "quantity": self._f(self._e(segs[j], 4)),
                        })
                    elif jsid == "PID":
                        item["description"] = self._e(segs[j], 5)
                    j += 1
                items.append(item)
                i = j
            else:
                i += 1
        return items


# =============================================================================
# 832  PRICE / SALES CATALOG
# =============================================================================

class Parser832(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bcq = self._find_first(segs, "BCQ")
        doc = {
            "catalog_purpose": self._e(bcq, 1) if bcq else "",
            "catalog_number":  self._e(bcq, 2) if bcq else "",
            "catalog_date":    self._date(self._e(bcq, 3)) if bcq else "",
            "parties":         self._collect_parties(segs),
            "references":      self._collect_refs(segs),
            "catalog_items":   self._parse_lin_loops(segs),
        }
        doc["totals"] = {"item_count": len(doc["catalog_items"])}
        return doc

    def _parse_lin_loops(self, segs: list) -> list:
        items = []
        i = 0
        n = len(segs)
        while i < n:
            if segs[i]["id"] == "LIN":
                s = segs[i]
                item = {
                    "product_ids":  self._parse_product_ids(s, 2),
                    "description":  "",
                    "prices":       [],
                    "allowances":   [],
                    "measurements": [],
                    "dates":        [],
                }
                j = i + 1
                while j < n and segs[j]["id"] not in ("LIN", "CTT", "SE"):
                    jsid = segs[j]["id"]
                    if jsid == "CTP":
                        item["prices"].append({
                            "class_of_trade": self._e(segs[j], 1),
                            "price_id":       self._e(segs[j], 2),
                            "unit_price":     self._f(self._e(segs[j], 3)),
                            "quantity":       self._f(self._e(segs[j], 4)),
                            "unit":           self._e(segs[j], 5),
                            "multiplier":     self._f(self._e(segs[j], 6)),
                            "currency":       self._e(segs[j], 9),
                        })
                    elif jsid == "PID":
                        item["description"] = self._e(segs[j], 5) or item["description"]
                    elif jsid == "MEA":
                        item["measurements"].append({
                            "qualifier": self._e(segs[j], 1),
                            "attribute": self._e(segs[j], 2),
                            "value":     self._f(self._e(segs[j], 3)),
                            "unit":      self._e(segs[j], 4),
                        })
                    elif jsid == "SAC":
                        item["allowances"].append(self._parse_sac(segs[j]))
                    elif jsid == "DTM":
                        item["dates"].append(self._parse_dtm(segs[j]))
                    j += 1
                items.append(item)
                i = j
            else:
                i += 1
        return items


# =============================================================================
# 846  INVENTORY INQUIRY / ADVICE
# =============================================================================

class Parser846(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bia = self._find_first(segs, "BIA")
        doc = {
            "purpose_code":    self._e(bia, 1) if bia else "",
            "report_type":     self._e(bia, 2) if bia else "",
            "reference_number":self._e(bia, 3) if bia else "",
            "report_date":     self._date(self._e(bia, 4)) if bia else "",
            "parties":         self._collect_parties(segs),
            "references":      self._collect_refs(segs),
            "inventory_items": self._parse_lin_loops(segs),
        }
        on_hand = 0.0
        for item in doc["inventory_items"]:
            for q in item.get("quantities", []):
                if q.get("qualifier") == "ON":
                    on_hand += q.get("quantity") or 0
        doc["totals"] = {
            "item_count":    len(doc["inventory_items"]),
            "total_on_hand": round(on_hand, 2),
        }
        return doc

    def _parse_lin_loops(self, segs: list) -> list:
        items = []
        i = 0
        n = len(segs)
        while i < n:
            if segs[i]["id"] == "LIN":
                s = segs[i]
                item = {
                    "product_ids": self._parse_product_ids(s, 2),
                    "description": "",
                    "quantities":  [],
                    "price":       None,
                    "dates":       [],
                }
                j = i + 1
                while j < n and segs[j]["id"] not in ("LIN", "CTT", "SE"):
                    jsid = segs[j]["id"]
                    if jsid == "QTY":
                        qc = self._e(segs[j], 1)
                        item["quantities"].append({
                            "qualifier":      qc,
                            "qualifier_name": INVENTORY_QUALIFIERS.get(qc, qc),
                            "quantity":       self._f(self._e(segs[j], 2)),
                            "unit":           self._e(segs[j], 3),
                        })
                    elif jsid == "PID":
                        item["description"] = self._e(segs[j], 5) or item["description"]
                    elif jsid == "CTP":
                        item["price"] = self._f(self._e(segs[j], 3))
                    elif jsid == "DTM":
                        item["dates"].append(self._parse_dtm(segs[j]))
                    j += 1
                items.append(item)
                i = j
            else:
                i += 1
        return items


# =============================================================================
# 840  REQUEST FOR QUOTATION
# =============================================================================

class Parser840(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bqt = self._find_first(segs, "BQT")
        doc = {
            "purpose_code":      self._e(bqt, 1) if bqt else "",
            "rfq_number":        self._e(bqt, 3) if bqt else "",
            "rfq_date":          self._date(self._e(bqt, 4)) if bqt else "",
            "response_due_date": self._date(self._e(bqt, 6)) if bqt else "",
            "parties":           self._collect_parties(segs),
            "references":        self._collect_refs(segs),
            "dates":             self._collect_dtms(segs),
            "line_items":        self._parse_lq1_loops(segs),
        }
        doc["totals"] = {
            "line_count":    len(doc["line_items"]),
            "total_quantity":self._safe_sum(doc["line_items"], "quantity"),
        }
        return doc

    def _parse_lq1_loops(self, segs: list) -> list:
        items = []
        for s in self._find_all(segs, "LQ1"):
            uom = self._e(s, 3)
            items.append({
                "line_number":     self._e(s, 1),
                "quantity":        self._f(self._e(s, 2)),
                "unit_of_measure": uom,
                "unit_of_measure_name": UNIT_CODES.get(uom, uom),
                "product_id_qualifier": self._e(s, 4),
                "product_id":      self._e(s, 5),
                "product_id_2_qual": self._e(s, 6),
                "product_id_2":    self._e(s, 7),
                "description":     self._e(s, 8),
            })
        return items


# =============================================================================
# 843  RESPONSE TO REQUEST FOR QUOTATION
# =============================================================================

class Parser843(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bss = self._find_first(segs, "BSS")
        doc = {
            "purpose_code":   self._e(bss, 1) if bss else "",
            "quote_number":   self._e(bss, 3) if bss else "",
            "quote_date":     self._date(self._e(bss, 4)) if bss else "",
            "rfq_number":     self._e(bss, 5) if bss else "",
            "rfq_date":       self._date(self._e(bss, 6)) if bss else "",
            "parties":        self._collect_parties(segs),
            "references":     self._collect_refs(segs),
            "dates":          self._collect_dtms(segs),
            "line_items":     self._parse_po1_loops(segs),
        }
        doc["totals"] = {
            "line_count":         len(doc["line_items"]),
            "total_quoted_value": self._safe_sum(doc["line_items"], "extended_price"),
        }
        return doc

    def _parse_po1_loops(self, segs: list) -> list:
        items = []
        i = 0
        n = len(segs)
        while i < n:
            if segs[i]["id"] == "PO1":
                s = segs[i]
                qty   = self._f(self._e(s, 2))
                uom   = self._e(s, 3)
                price = self._f(self._e(s, 4))
                item = {
                    "line_number":   self._e(s, 1),
                    "quantity":      qty,
                    "unit_of_measure": uom,
                    "unit_price":    price,
                    "extended_price": round(qty * price, 2) if qty and price else None,
                    "product_ids":   self._parse_product_ids(s, 6),
                    "description":   "",
                    "dates":         [],
                }
                j = i + 1
                while j < n and segs[j]["id"] not in ("PO1", "CTT", "SE"):
                    jsid = segs[j]["id"]
                    if jsid == "PID":
                        item["description"] = self._e(segs[j], 5)
                    elif jsid == "DTM":
                        item["dates"].append(self._parse_dtm(segs[j]))
                    j += 1
                items.append(item)
                i = j
            else:
                i += 1
        return items


# =============================================================================
# 860  PURCHASE ORDER CHANGE
# =============================================================================

class Parser860(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bcf = self._find_first(segs, "BCF")
        doc = {
            "purpose_code": self._e(bcf, 1) if bcf else "",
            "change_code":  self._e(bcf, 2) if bcf else "",
            "po_number":    self._e(bcf, 3) if bcf else "",
            "po_date":      self._date(self._e(bcf, 4)) if bcf else "",
            "change_date":  self._date(self._e(bcf, 5)) if bcf else "",
            "parties":      self._collect_parties(segs),
            "references":   self._collect_refs(segs),
            "line_changes": self._parse_po1_loops(segs),
        }
        doc["totals"] = {"changed_lines": len(doc["line_changes"])}
        return doc

    def _parse_po1_loops(self, segs: list) -> list:
        items = []
        i = 0
        n = len(segs)
        while i < n:
            if segs[i]["id"] == "PO1":
                s = segs[i]
                qty   = self._f(self._e(s, 2))
                uom   = self._e(s, 3)
                price = self._f(self._e(s, 4))
                item = {
                    "line_number":   self._e(s, 1),
                    "quantity":      qty,
                    "unit_of_measure": uom,
                    "unit_price":    price,
                    "product_ids":   self._parse_product_ids(s, 6),
                    "description":   "",
                    "change_code":   "",
                    "new_quantity":  None,
                    "new_price":     None,
                    "dates":         [],
                    "references":    [],
                }
                j = i + 1
                while j < n and segs[j]["id"] not in ("PO1", "CTT", "SE"):
                    jsid = segs[j]["id"]
                    if jsid == "POC":
                        item["change_code"] = self._e(segs[j], 1)
                        item["new_quantity"]= self._f(self._e(segs[j], 2))
                        item["new_price"]   = self._f(self._e(segs[j], 4))
                    elif jsid == "PID":
                        item["description"] = self._e(segs[j], 5)
                    elif jsid == "DTM":
                        item["dates"].append(self._parse_dtm(segs[j]))
                    elif jsid == "REF":
                        item["references"].append(self._parse_ref(segs[j]))
                    j += 1
                items.append(item)
                i = j
            else:
                i += 1
        return items


# =============================================================================
# 861  RECEIVING ADVICE
# =============================================================================

class Parser861(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bra = self._find_first(segs, "BRA")
        doc = {
            "receiving_advice_number": self._e(bra, 1) if bra else "",
            "date":          self._date(self._e(bra, 2)) if bra else "",
            "purpose_code":  self._e(bra, 3) if bra else "",
            "type_code":     self._e(bra, 4) if bra else "",
            "parties":       self._collect_parties(segs),
            "references":    self._collect_refs(segs),
            "line_items":    [],
        }
        items = []
        for s in self._find_all(segs, "SPO"):
            uom = self._e(s, 4)
            items.append({
                "po_number":        self._e(s, 1),
                "po_line_number":   self._e(s, 2),
                "product_id_qual":  self._e(s, 3),
                "unit_of_measure":  uom,
                "unit_of_measure_name": UNIT_CODES.get(uom, uom),
                "ordered_quantity": self._f(self._e(s, 5)),
                "received_quantity":self._f(self._e(s, 6)),
                "condition_code":   self._e(s, 7),
            })
        doc["line_items"] = items
        doc["totals"] = {
            "line_count":       len(items),
            "total_ordered":    self._safe_sum(items, "ordered_quantity"),
            "total_received":   self._safe_sum(items, "received_quantity"),
        }
        return doc


# =============================================================================
# 867  PRODUCT TRANSFER AND RESALE REPORT
# =============================================================================

class Parser867(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bpt = self._find_first(segs, "BPT")
        doc = {
            "purpose_code":    self._e(bpt, 1) if bpt else "",
            "report_type":     self._e(bpt, 2) if bpt else "",
            "reference_number":self._e(bpt, 3) if bpt else "",
            "period_start":    self._date(self._e(bpt, 4)) if bpt else "",
            "period_end":      self._date(self._e(bpt, 5)) if bpt else "",
            "parties":         self._collect_parties(segs),
            "references":      self._collect_refs(segs),
            "transfer_lines":  self._parse_lin_loops(segs),
        }
        doc["totals"] = {"line_count": len(doc["transfer_lines"])}
        return doc

    def _parse_lin_loops(self, segs: list) -> list:
        items = []
        i = 0
        n = len(segs)
        while i < n:
            if segs[i]["id"] == "LIN":
                s = segs[i]
                item = {
                    "product_ids": self._parse_product_ids(s, 2),
                    "description": "",
                    "quantities":  [],
                    "prices":      [],
                    "dates":       [],
                }
                j = i + 1
                while j < n and segs[j]["id"] not in ("LIN", "CTT", "SE"):
                    jsid = segs[j]["id"]
                    if jsid == "QTY":
                        item["quantities"].append({
                            "qualifier": self._e(segs[j], 1),
                            "quantity":  self._f(self._e(segs[j], 2)),
                            "unit":      self._e(segs[j], 3),
                        })
                    elif jsid == "CTP":
                        item["prices"].append({
                            "price_id":   self._e(segs[j], 2),
                            "unit_price": self._f(self._e(segs[j], 3)),
                            "quantity":   self._f(self._e(segs[j], 4)),
                        })
                    elif jsid == "DTM":
                        item["dates"].append(self._parse_dtm(segs[j]))
                    elif jsid == "PID":
                        item["description"] = self._e(segs[j], 5) or item["description"]
                    j += 1
                items.append(item)
                i = j
            else:
                i += 1
        return items


# =============================================================================
# 869  ORDER STATUS INQUIRY
# =============================================================================

class Parser869(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bsi = self._find_first(segs, "BSI")
        doc = {
            "purpose_code":    self._e(bsi, 1) if bsi else "",
            "inquiry_number":  self._e(bsi, 2) if bsi else "",
            "inquiry_date":    self._date(self._e(bsi, 3)) if bsi else "",
            "parties":         self._collect_parties(segs),
            "references":      self._collect_refs(segs),
            "inquiry_items":   [],
        }
        for s in self._find_all(segs, "OI"):
            doc["inquiry_items"].append({
                "po_number":      self._e(s, 1),
                "line_number":    self._e(s, 2),
                "product_id_qual":self._e(s, 3),
                "product_id":     self._e(s, 4),
                "quantity":       self._f(self._e(s, 5)),
                "unit_of_measure":self._e(s, 6),
            })
        doc["totals"] = {"inquiry_count": len(doc["inquiry_items"])}
        return doc


# =============================================================================
# 870  ORDER STATUS REPORT
# =============================================================================

class Parser870(BaseEDIParser):

    def parse(self, segs: list) -> dict:
        bsr = self._find_first(segs, "BSR")
        doc = {
            "purpose_code":  self._e(bsr, 1) if bsr else "",
            "report_number": self._e(bsr, 2) if bsr else "",
            "report_date":   self._date(self._e(bsr, 3)) if bsr else "",
            "parties":       self._collect_parties(segs),
            "references":    self._collect_refs(segs),
            "status_lines":  [],
        }
        for s in self._find_all(segs, "OS"):
            doc["status_lines"].append({
                "po_number":       self._e(s, 1),
                "line_number":     self._e(s, 2),
                "status_code":     self._e(s, 3),
                "quantity":        self._f(self._e(s, 5)),
                "unit_of_measure": self._e(s, 6),
                "ship_date":       self._date(self._e(s, 7)),
            })
        doc["totals"] = {"status_line_count": len(doc["status_lines"])}
        return doc


# =============================================================================
# 997  FUNCTIONAL ACKNOWLEDGMENT  /  999  IMPLEMENTATION ACKNOWLEDGMENT
# =============================================================================

class Parser997(BaseEDIParser):

    def parse(self, segs: list, tx_type: str = "997") -> dict:
        ak1 = self._find_first(segs, "AK1")
        doc = {
            "functional_group_id":    self._e(ak1, 1) if ak1 else "",
            "group_control_number":   self._e(ak1, 2) if ak1 else "",
            "version":                self._e(ak1, 3) if ak1 else "",
            "transaction_sets":       [],
            "overall_status":         "",
            "overall_status_code":    "",
        }

        current_ts = None
        for s in segs:
            sid = s["id"]
            if sid in ("AK2", "IK2"):
                current_ts = {
                    "set_id":          self._e(s, 1),
                    "control_number":  self._e(s, 2),
                    "implementation":  self._e(s, 3),
                    "segment_errors":  [],
                    "element_errors":  [],
                    "status_code":     "",
                    "status":          "",
                    "error_codes":     [],
                }
                doc["transaction_sets"].append(current_ts)
            elif sid in ("AK3", "IK3") and current_ts is not None:
                current_ts["segment_errors"].append({
                    "segment_id":    self._e(s, 1),
                    "position":      self._e(s, 2),
                    "loop_id":       self._e(s, 3),
                    "error_code":    self._e(s, 4),
                })
            elif sid in ("AK4", "IK4") and current_ts is not None:
                current_ts["element_errors"].append({
                    "position":      self._e(s, 1),
                    "reference":     self._e(s, 2),
                    "error_code":    self._e(s, 3),
                    "bad_element":   self._e(s, 4),
                })
            elif sid in ("AK5", "IK5") and current_ts is not None:
                ac = self._e(s, 1)
                current_ts["status_code"] = ac
                current_ts["status"]      = {"A": "Accepted", "E": "Accepted with Errors",
                                              "M": "Rejected - Auth Code Invalid",
                                              "P": "Partially Accepted", "R": "Rejected",
                                              "W": "Rejected - Invalid ISA",
                                              "X": "Rejected - Invalid ISA"}.get(ac, ac)
                for idx in range(2, 7):
                    ec = self._e(s, idx)
                    if ec:
                        current_ts["error_codes"].append(ec)
            elif sid in ("AK9", "IK9"):
                ac = self._e(s, 1)
                doc["overall_status_code"] = ac
                doc["overall_status"]      = {"A": "Accepted", "E": "Accepted with Errors",
                                               "P": "Partially Accepted",
                                               "R": "Rejected"}.get(ac, ac)
                doc["groups_received"]  = self._e(s, 2)
                doc["groups_accepted"]  = self._e(s, 3)
                doc["groups_rejected"]  = self._e(s, 4)

        return doc


# =============================================================================
# UNIFIED RETAIL EDI PARSER
# =============================================================================

class RetailEDIParser(BaseEDIParser):
    """
    Auto-detects and parses any supported retail X12 EDI transaction.

    Supported: 810, 812, 820, 830, 832, 840, 843, 846,
               850, 855, 856, 860, 861, 867, 869, 870, 997, 999

    Usage:
        parser = RetailEDIParser()
        result = parser.parse(raw_x12_string)
        result = parser.parse_850(raw_x12_string)
    """

    def __init__(self):
        super().__init__()
        self._map = {
            "810": Parser810,  "812": Parser812,  "820": Parser820,
            "830": Parser830,  "832": Parser832,  "840": Parser840,
            "843": Parser843,  "846": Parser846,  "850": Parser850,
            "855": Parser855,  "856": Parser856,  "860": Parser860,
            "861": Parser861,  "867": Parser867,  "869": Parser869,
            "870": Parser870,  "997": Parser997,  "999": Parser997,
        }

    def parse(self, raw: str) -> EDIParseResult:
        try:
            raw_segs = self._split(raw)
            segs     = [self._seg(s) for s in raw_segs]

            tx_type = self._detect_type(segs)
            tx_name = TRANSACTION_NAMES.get(tx_type, f"Unknown ({tx_type})")
            envelope = self._parse_envelope(segs)

            cls = self._map.get(tx_type)
            if cls:
                p = cls()
                p.element_sep   = self.element_sep
                p.segment_sep   = self.segment_sep
                p.component_sep = self.component_sep
                summary = p.parse(segs, tx_type) if tx_type in ("997", "999") else p.parse(segs)
            else:
                summary = {"note": f"No specific parser for {tx_type}"}

            return EDIParseResult(
                success=True,
                transaction_type=tx_type,
                transaction_name=tx_name,
                raw_segments=raw_segs,
                envelope=envelope,
                summary=summary,
            )

        except Exception as e:
            import traceback
            return EDIParseResult(
                False, "UNKNOWN", "Unknown",
                errors=[str(e), traceback.format_exc()]
            )

    # Convenience wrappers
    def parse_850(self, r): return self.parse(r)
    def parse_810(self, r): return self.parse(r)
    def parse_856(self, r): return self.parse(r)
    def parse_855(self, r): return self.parse(r)
    def parse_820(self, r): return self.parse(r)
    def parse_812(self, r): return self.parse(r)
    def parse_830(self, r): return self.parse(r)
    def parse_832(self, r): return self.parse(r)
    def parse_840(self, r): return self.parse(r)
    def parse_843(self, r): return self.parse(r)
    def parse_846(self, r): return self.parse(r)
    def parse_860(self, r): return self.parse(r)
    def parse_861(self, r): return self.parse(r)
    def parse_867(self, r): return self.parse(r)
    def parse_869(self, r): return self.parse(r)
    def parse_870(self, r): return self.parse(r)
    def parse_997(self, r): return self.parse(r)
    def parse_999(self, r): return self.parse(r)


# =============================================================================
# SAMPLE EDI TRANSACTIONS
# =============================================================================

_ISA = ("ISA*00*          *00*          "
        "*ZZ*WALMART        *ZZ*SUPPLIER001    "
        "*240315*0900*^*00501*{ctrl}*0*P*:~")

def _isa(n):
    return _ISA.format(ctrl=str(n).zfill(9))

SAMPLE_850 = (
    _isa(1) +
    "GS*PO*WALMART*SUPPLIER001*20240315*0900*1*X*004010~"
    "ST*850*0001~"
    "BEG*00*SA*PO-20240315-001**20240315~"
    "CUR*BY*USD~"
    "REF*DP*DEPT-042~"
    "REF*CO*BUYER-JIM-SMITH~"
    "ITD*01*3*2**10*20240325*30~"
    "DTM*010*20240320~"
    "DTM*002*20240325~"
    "FOB*PP*ZZ*DESTINATION~"
    "TD5**ZZ*UPSN*M~"
    "N1*BY*WALMART INC*UL*0078742000000~"
    "N3*702 SW 8TH STREET~"
    "N4*BENTONVILLE*AR*72716~"
    "N1*ST*WALMART DC 6094*UL*0078742060940~"
    "N3*1000 DISTRIBUTION WAY~"
    "N4*SHELBYVILLE*TN*37160~"
    "N1*SE*BEST PRODUCTS LLC*1*SU-12345~"
    "N3*500 SUPPLIER BLVD*SUITE 200~"
    "N4*CHICAGO*IL*60601~"
    "PER*BD*JIM SMITH*TE*3125550100~"
    "PO1*0001*144*CA*18.50*PE*UP*012345678901*SK*SKU-WDGT-001~"
    "PID*F*08***DELUXE WIDGET ASSORTED 12-PACK~"
    "MEA*PD*WT*24*LB~"
    "DTM*010*20240320~"
    "PO1*0002*72*CA*32.00*PE*UP*012345678902*SK*SKU-GDGT-002~"
    "PID*F*08***PREMIUM GADGET BLACK 6-PACK~"
    "MEA*PD*WT*18*LB~"
    "SAC*A*ZZZZ***200*PC~"
    "PO1*0003*36*CA*55.75*PE*UP*012345678903*SK*SKU-DEVI-003~"
    "PID*F*08***SUPER DEVICE BUNDLE PACK~"
    "SAC*A*ZZZZ***300*PC~"
    "CTT*3*252~"
    "SE*32*0001~"
    "GE*1*1~"
    "IEA*1*000000001~"
)

SAMPLE_810 = (
    _isa(2) +
    "GS*IN*SUPPLIER001*WALMART*20240315*1600*2*X*004010~"
    "ST*810*0001~"
    "BIG*20240315*INV-20240315-001*20240315*PO-20240315-001~"
    "CUR*SE*USD~"
    "REF*DP*DEPT-042~"
    "REF*PO*PO-20240315-001~"
    "REF*IV*INV-20240315-001~"
    "ITD*01*3*2**10*20240325*30~"
    "DTM*003*20240315~"
    "DTM*011*20240315~"
    "N1*BT*WALMART INC*UL*0078742000000~"
    "N3*702 SW 8TH STREET~"
    "N4*BENTONVILLE*AR*72716~"
    "N1*ST*WALMART DC 6094*UL*0078742060940~"
    "N3*1000 DISTRIBUTION WAY~"
    "N4*SHELBYVILLE*TN*37160~"
    "N1*SE*BEST PRODUCTS LLC*1*SU-12345~"
    "N3*500 SUPPLIER BLVD~"
    "N4*CHICAGO*IL*60601~"
    "IT1*0001*144*CA*18.50*PE*UP*012345678901*SK*SKU-WDGT-001~"
    "PID*F*08***DELUXE WIDGET ASSORTED 12-PACK~"
    "TXI*ST*0*0.00***E~"
    "IT1*0002*72*CA*32.00*PE*UP*012345678902*SK*SKU-GDGT-002~"
    "PID*F*08***PREMIUM GADGET BLACK 6-PACK~"
    "SAC*A*ZZZZ***200~"
    "IT1*0003*36*CA*55.75*PE*UP*012345678903*SK*SKU-DEVI-003~"
    "PID*F*08***SUPER DEVICE BUNDLE PACK~"
    "SAC*A*ZZZZ***300~"
    "TDS*641900~"
    "CAD**UPS*UPSN*20240315~"
    "CTT*3~"
    "SE*33*0001~"
    "GE*1*2~"
    "IEA*1*000000002~"
)

SAMPLE_856 = (
    _isa(3) +
    "GS*SH*SUPPLIER001*WALMART*20240315*1400*3*X*004010~"
    "ST*856*0001~"
    "BSN*00*ASN-20240315-001*20240315*1400*0002~"
    "HL*1**S~"
    "TD3*TL**TRAILER-7890**SEAL-1234~"
    "TD5**SCAC*UPSN*M*UPS GROUND~"
    "REF*BM*BOL-20240315-001~"
    "REF*SI*1Z9999AA0191342338~"
    "DTM*011*20240315*1400~"
    "N1*SF*BEST PRODUCTS LLC*1*SU-12345~"
    "N3*500 SUPPLIER BLVD~"
    "N4*CHICAGO*IL*60601~"
    "N1*ST*WALMART DC 6094*UL*0078742060940~"
    "N3*1000 DISTRIBUTION WAY~"
    "N4*SHELBYVILLE*TN*37160~"
    "HL*2*1*O~"
    "PRF*PO-20240315-001*001**20240315~"
    "REF*CO*BUYER-JIM-SMITH~"
    "HL*3*2*T~"
    "PKG*F*PLT*WY**PALLET~"
    "REF*SI*00100700000000001~"
    "HL*4*3*I~"
    "LIN*0001*UP*012345678901*SK*SKU-WDGT-001~"
    "SN1**144*CA*144~"
    "PO4*12*CA*12~~24*LB~"
    "PID*F*08***DELUXE WIDGET ASSORTED 12-PACK~"
    "HL*5*3*I~"
    "LIN*0002*UP*012345678902*SK*SKU-GDGT-002~"
    "SN1**72*CA*72~"
    "PO4*6*CA*6~~18*LB~"
    "PID*F*08***PREMIUM GADGET BLACK 6-PACK~"
    "HL*6*2*T~"
    "PKG*F*PLT*WY**PALLET~"
    "REF*SI*00100700000000002~"
    "HL*7*6*I~"
    "LIN*0003*UP*012345678903*SK*SKU-DEVI-003~"
    "SN1**36*CA*36~"
    "PO4*4*CA*4~~55*LB~"
    "PID*F*08***SUPER DEVICE BUNDLE PACK~"
    "CTT*3~"
    "SE*42*0001~"
    "GE*1*3~"
    "IEA*1*000000003~"
)

SAMPLE_855 = (
    _isa(4) +
    "GS*PR*SUPPLIER001*WALMART*20240315*1000*4*X*004010~"
    "ST*855*0001~"
    "BAK*00*AC*PO-20240315-001*20240315*20240315~"
    "REF*CO*BUYER-JIM-SMITH~"
    "DTM*010*20240320~"
    "N1*BY*WALMART INC*UL*0078742000000~"
    "N1*SE*BEST PRODUCTS LLC*1*SU-12345~"
    "PO1*0001*144*CA*18.50*PE*UP*012345678901*SK*SKU-WDGT-001~"
    "PID*F*08***DELUXE WIDGET ASSORTED 12-PACK~"
    "ACK*AC*144*CA*010*20240320~"
    "PO1*0002*72*CA*32.00*PE*UP*012345678902*SK*SKU-GDGT-002~"
    "PID*F*08***PREMIUM GADGET BLACK 6-PACK~"
    "ACK*AC*72*CA*010*20240320~"
    "PO1*0003*24*CA*55.75*PE*UP*012345678903*SK*SKU-DEVI-003~"
    "PID*F*08***SUPER DEVICE BUNDLE PACK~"
    "ACK*AD*24*CA*010*20240320***12*36~"
    "MSG*QUANTITY REDUCED 36 TO 24 DUE TO AVAILABLE INVENTORY~"
    "CTT*3~"
    "SE*17*0001~"
    "GE*1*4~"
    "IEA*1*000000004~"
)

SAMPLE_820 = (
    _isa(5) +
    "GS*RA*WALMART*SUPPLIER001*20240316*0800*5*X*004010~"
    "ST*820*0001~"
    "BPR*I*64190.00*C*ACH*CCP**01*021000021*DA*1234567890**01*071000013*DA*9876543210*20240316~"
    "TRN*1*CHK-20240316-001*1234567890~"
    "N1*PR*WALMART INC*UL*0078742000000~"
    "N3*702 SW 8TH STREET~"
    "N4*BENTONVILLE*AR*72716~"
    "N1*PE*BEST PRODUCTS LLC*1*SU-12345~"
    "N3*500 SUPPLIER BLVD~"
    "N4*CHICAGO*IL*60601~"
    "RMR*IV*INV-20240315-001*PP*64190.00*64690.00*500.00~"
    "ADX*300.00*05*IV*INV-20240315-001~"
    "ADX*200.00*07*IV*INV-20240315-001~"
    "SE*12*0001~"
    "GE*1*5~"
    "IEA*1*000000005~"
)

SAMPLE_846 = (
    _isa(6) +
    "GS*IB*SUPPLIER001*WALMART*20240315*0800*6*X*004010~"
    "ST*846*0001~"
    "BIA*00*00*INV-RPT-001*20240315~"
    "N1*VN*BEST PRODUCTS LLC*1*SU-12345~"
    "N1*BY*WALMART INC*UL*0078742000000~"
    "LIN*0001*UP*012345678901*SK*SKU-WDGT-001~"
    "PID*F*08***DELUXE WIDGET ASSORTED 12-PACK~"
    "QTY*ON*500*CA~"
    "QTY*AV*480*CA~"
    "QTY*OR*200*CA~"
    "QTY*BO*20*CA~"
    "CTP**CP*18.50*1*CA~"
    "LIN*0002*UP*012345678902*SK*SKU-GDGT-002~"
    "PID*F*08***PREMIUM GADGET BLACK 6-PACK~"
    "QTY*ON*250*CA~"
    "QTY*AV*230*CA~"
    "QTY*OR*100*CA~"
    "CTP**CP*32.00*1*CA~"
    "LIN*0003*UP*012345678903*SK*SKU-DEVI-003~"
    "PID*F*08***SUPER DEVICE BUNDLE PACK~"
    "QTY*ON*75*CA~"
    "QTY*AV*75*CA~"
    "CTP**CP*55.75*1*CA~"
    "CTT*3~"
    "SE*22*0001~"
    "GE*1*6~"
    "IEA*1*000000006~"
)

SAMPLE_832 = (
    _isa(7) +
    "GS*CG*SUPPLIER001*WALMART*20240315*0700*7*X*004010~"
    "ST*832*0001~"
    "BCQ*00*CAT-2024-Q1*20240315~"
    "N1*VN*BEST PRODUCTS LLC*1*SU-12345~"
    "N1*BY*WALMART INC*UL*0078742000000~"
    "LIN*0001*UP*012345678901*SK*SKU-WDGT-001~"
    "PID*F*08***DELUXE WIDGET ASSORTED 12-PACK~"
    "CTP*WS*WSP*18.50*1*CA~"
    "CTP*RC*RTL*24.99*1*CA~"
    "DTM*007*20240101~"
    "DTM*510*20240630~"
    "LIN*0002*UP*012345678902*SK*SKU-GDGT-002~"
    "PID*F*08***PREMIUM GADGET BLACK 6-PACK~"
    "CTP*WS*WSP*32.00*1*CA~"
    "CTP*RC*RTL*42.99*1*CA~"
    "LIN*0003*UP*012345678903*SK*SKU-DEVI-003~"
    "PID*F*08***SUPER DEVICE BUNDLE PACK~"
    "CTP*WS*WSP*55.75*1*CA~"
    "CTP*RC*RTL*74.99*1*CA~"
    "SAC*A*ZZZZ***500*PC***1*PROMO ALLOWANCE~"
    "CTT*3~"
    "SE*20*0001~"
    "GE*1*7~"
    "IEA*1*000000007~"
)

SAMPLE_812 = (
    _isa(8) +
    "GS*CN*WALMART*SUPPLIER001*20240316*1000*8*X*004010~"
    "ST*812*0001~"
    "BCD*DB*DN-20240316-001*20240316*PO-20240315-001***INV-20240315-001*20240315~"
    "REF*IV*INV-20240315-001~"
    "N1*BY*WALMART INC*UL*0078742000000~"
    "N1*SE*BEST PRODUCTS LLC*1*SU-12345~"
    "CD1*001*12*CA*55.75*UP*012345678903*03*12*669.00*INV-20240315-001~"
    "TCD*001*669.00~"
    "SE*8*0001~"
    "GE*1*8~"
    "IEA*1*000000008~"
)

SAMPLE_997 = (
    _isa(9) +
    "GS*FA*WALMART*SUPPLIER001*20240315*1700*9*X*004010~"
    "ST*997*0001~"
    "AK1*PO*1*004010~"
    "AK2*850*0001~"
    "AK5*A~"
    "AK2*856*0002~"
    "AK3*BSN*3**3~"
    "AK5*E*3~"
    "AK9*P*2*2*1~"
    "SE*8*0001~"
    "GE*1*9~"
    "IEA*1*000000009~"
)


# =============================================================================
# DEMO
# =============================================================================

def _m(v, prefix="$"):
    if v is None:
        return "N/A"
    if isinstance(v, float):
        return f"{prefix}{v:,.2f}" if prefix == "$" else f"{v}"
    return str(v)

def _section(title):
    print(f"\n{'─'*72}")
    print(f"  {title}")
    print(f"{'─'*72}")

def demo():
    p = RetailEDIParser()
    SEP = "=" * 72

    print(SEP)
    print("  X12 RETAIL EDI PARSERS  -  DEMO")
    print("  850 · 810 · 856 · 855 · 820 · 846 · 832 · 812 · 997")
    print(SEP)

    # ── 850  Purchase Order ──────────────────────────────────────────────────
    _section("850 - Purchase Order")
    r = p.parse(SAMPLE_850)
    s = r.summary
    print(f"  OK: {r.success}  |  {r.transaction_type} - {r.transaction_name}")
    print(f"  PO Number     : {s['po_number']}")
    print(f"  PO Date       : {s['po_date']}")
    print(f"  PO Type       : {s['po_type']} - {s['po_type_name']}")
    print(f"  Currency      : {s['currency']}")
    pt = s.get("payment_terms", {})
    print(f"  Payment Terms : {pt.get('terms_type_name','')} | {pt.get('discount_pct',0)}% in {pt.get('discount_days','?')} days | Net {pt.get('net_days','?')} days")
    print(f"\n  PARTIES")
    for code, party in s.get("parties", {}).items():
        city  = f"{party.get('city','')}, {party.get('state','')}"
        print(f"    [{code}] {party['entity_name']:<22} {party['name'][:30]:<30}  {city}")
    print(f"\n  LINE ITEMS ({len(s.get('line_items',[]))})")
    print(f"  {'#':<5} {'UPC':<15} {'SKU':<15} {'Qty':>6} {'UOM':<5} {'Price':>9} {'Extended':>12}  Description")
    print(f"  {'─'*5} {'─'*15} {'─'*15} {'─'*6} {'─'*5} {'─'*9} {'─'*12}  {'─'*25}")
    for li in s.get("line_items", []):
        ids  = li.get("product_ids", {})
        upc  = ids.get("UPC/EAN", ids.get("UCC-12 Consumer Package", ""))
        sku  = ids.get("SKU", "")
        print(f"  {li.get('line_number',''):<5} {upc:<15} {sku:<15} "
              f"{_m(li.get('quantity'),'')!s:>6} {li.get('unit_of_measure',''):<5} "
              f"{'$'+str(li.get('unit_price',''))!s:>9} "
              f"{_m(li.get('extended_price')):>12}  "
              f"{li.get('description','')[:25]}")
    t = s.get("totals", {})
    print(f"\n  TOTALS   Lines: {t.get('line_item_count')}   "
          f"Qty: {_m(t.get('total_quantity'),'')}"
          f"   Extended: {_m(t.get('total_extended_price'))}")

    # ── 810  Invoice ─────────────────────────────────────────────────────────
    _section("810 - Invoice")
    r = p.parse(SAMPLE_810)
    s = r.summary
    print(f"  OK: {r.success}  |  {r.transaction_type} - {r.transaction_name}")
    print(f"  Invoice #     : {s['invoice_number']}")
    print(f"  Invoice Date  : {s['invoice_date']}")
    print(f"  PO Number     : {s['po_number']}")
    pt = s.get("payment_terms", {})
    print(f"  Payment Terms : {pt.get('terms_type_name','')} | Net {pt.get('net_days','?')} days")
    print(f"\n  LINE ITEMS ({len(s.get('line_items',[]))})")
    print(f"  {'#':<5} {'UPC':<15} {'Qty':>6} {'UOM':<5} {'Price':>9} {'Extended':>12}  Description")
    print(f"  {'─'*80}")
    for li in s.get("line_items", []):
        ids = li.get("product_ids", {})
        upc = ids.get("UPC/EAN", "")
        print(f"  {li.get('line_sequence',''):<5} {upc:<15} "
              f"{_m(li.get('quantity_invoiced'),'')!s:>6} {li.get('unit_of_measure',''):<5} "
              f"{'$'+str(li.get('unit_price',''))!s:>9} "
              f"{_m(li.get('extended_amount')):>12}  "
              f"{li.get('description','')[:25]}")
    t = s.get("totals", {})
    print(f"\n  TOTALS   Lines: {t.get('line_item_count')}   "
          f"Subtotal: {_m(t.get('subtotal'))}   "
          f"Invoice Total: {_m(t.get('total_invoice_amount'))}")

    # ── 856  ASN ─────────────────────────────────────────────────────────────
    _section("856 - Advance Ship Notice (ASN)")
    r = p.parse(SAMPLE_856)
    s = r.summary
    print(f"  OK: {r.success}  |  {r.transaction_type} - {r.transaction_name}")
    print(f"  Shipment ID   : {s['shipment_id']}")
    print(f"  Ship Date     : {s['ship_date']} {s['ship_time']}")
    ship = s.get("shipment", {})
    rte  = ship.get("routing", {})
    print(f"  Carrier       : {rte.get('carrier_id','')}  Method: {rte.get('method','')}  Service: {rte.get('service','')}")
    print(f"  Tracking      : {ship.get('tracking', 'N/A')}")
    print(f"\n  ORDERS ({len(s.get('orders',[]))})")
    for o in s.get("orders", []):
        print(f"\n  PO: {o.get('po_number')}  Date: {o.get('po_date')}")
        print(f"  Pallets ({len(o.get('packs',[]))})")
        for pallet in o.get("packs", []):
            print(f"    SSCC: {pallet.get('sscc','N/A')}  Items: {len(pallet.get('items',[]))}")
            for item in pallet.get("items", []):
                ids = item.get("product_ids", {})
                upc = ids.get("UPC/EAN", "")
                sku = ids.get("SKU", "")
                print(f"      UPC:{upc:<15} SKU:{sku:<15} "
                      f"Shipped:{_m(item.get('quantity_shipped'),''):<7} "
                      f"{item.get('unit_of_measure',''):<5}  {item.get('description','')[:25]}")
    t = s.get("totals", {})
    print(f"\n  TOTALS  Orders:{t.get('order_count')}  "
          f"Pallets:{t.get('total_pallets')}  "
          f"Lines:{t.get('total_line_items')}  "
          f"Qty:{_m(t.get('total_quantity'),'')}")

    # ── 855  PO Acknowledgment ────────────────────────────────────────────────
    _section("855 - Purchase Order Acknowledgment")
    r = p.parse(SAMPLE_855)
    s = r.summary
    print(f"  OK: {r.success}  |  {r.transaction_type} - {r.transaction_name}")
    print(f"  PO Number     : {s['po_number']}")
    print(f"  Ack Type      : {s['acknowledgment_code']} - {s['acknowledgment_name']}")
    print(f"\n  LINE ITEMS")
    for li in s.get("line_items", []):
        ids = li.get("product_ids", {})
        sku = ids.get("SKU", "")
        msg = f"  MSG: {li['message']}" if li.get("message") else ""
        print(f"    Line {li.get('line_number'):<4} "
              f"SKU:{sku:<18} "
              f"Qty:{_m(li.get('qty_acknowledged'),''):<6} "
              f"[{li.get('ack_code')}] {li.get('ack_name'):<25}{msg}")
    t = s.get("totals", {})
    print(f"\n  TOTALS  Lines:{t.get('line_item_count')}  "
          f"Accepted:{t.get('accepted')}  "
          f"Diff:{t.get('accepted_with_diff')}  "
          f"Rejected:{t.get('rejected')}  "
          f"Backorder:{t.get('backorder')}")

    # ── 820  Payment ──────────────────────────────────────────────────────────
    _section("820 - Payment Order / Remittance Advice")
    r = p.parse(SAMPLE_820)
    s = r.summary
    print(f"  OK: {r.success}  |  {r.transaction_type} - {r.transaction_name}")
    print(f"  Payment Amount: {_m(s.get('payment_amount'))}")
    print(f"  Payment Method: {s.get('payment_method')}")
    print(f"  Payment Date  : {s.get('payment_date')}")
    print(f"  Trace #       : {s.get('trace_number')}")
    parties = s.get("parties", {})
    pr = parties.get("PR", {}); pe = parties.get("PE", {})
    print(f"  Payer         : {pr.get('name','')}")
    print(f"  Payee         : {pe.get('name','')}")
    print(f"\n  REMITTANCE DETAILS")
    for rd in s.get("remittance_details", []):
        print(f"    Invoice: {rd.get('reference_number'):<25} "
              f"Paid:{_m(rd.get('amount_paid')):>12}  "
              f"Owed:{_m(rd.get('amount_owed')):>12}  "
              f"Disc:{_m(rd.get('discount_amount')):>10}")
    if s.get("adjustments"):
        print(f"\n  ADJUSTMENTS")
        for adj in s["adjustments"]:
            print(f"    [{adj.get('reason_code')}] {adj.get('reason_name'):<25} {_m(adj.get('adjustment_amount'))}")
    t = s.get("totals", {})
    print(f"\n  TOTALS  Payments:{t.get('payment_count')}  "
          f"Paid:{_m(t.get('total_paid'))}  "
          f"Disc:{_m(t.get('total_discount'))}  "
          f"Adj:{_m(t.get('total_adjustments'))}")

    # ── 846  Inventory ───────────────────────────────────────────────────────
    _section("846 - Inventory Inquiry / Advice")
    r = p.parse(SAMPLE_846)
    s = r.summary
    print(f"  OK: {r.success}  |  {r.transaction_type} - {r.transaction_name}")
    print(f"  Report #  : {s['reference_number']}")
    print(f"  Date      : {s['report_date']}")
    print(f"\n  {'UPC':<15} {'SKU':<20} {'On Hand':>8} {'Available':>10} {'On Order':>10} {'Backorder':>10}  {'Price':>9}  Description")
    print(f"  {'─'*110}")
    for item in s.get("inventory_items", []):
        ids  = item.get("product_ids", {})
        upc  = ids.get("UPC/EAN", "")
        sku  = ids.get("SKU", "")
        qtys = {q["qualifier"]: q["quantity"] for q in item.get("quantities", [])}
        print(f"  {upc:<15} {sku:<20} "
              f"{_m(qtys.get('ON'),''):>8} "
              f"{_m(qtys.get('AV'),''):>10} "
              f"{_m(qtys.get('OR'),''):>10} "
              f"{_m(qtys.get('BO'),''):>10}  "
              f"{_m(item.get('price')):>9}  "
              f"{item.get('description','')[:20]}")
    t = s.get("totals", {})
    print(f"\n  TOTALS  Items:{t.get('item_count')}  Total On Hand:{_m(t.get('total_on_hand'),'')}")

    # ── 832  Price Catalog ───────────────────────────────────────────────────
    _section("832 - Price / Sales Catalog")
    r = p.parse(SAMPLE_832)
    s = r.summary
    print(f"  OK: {r.success}  |  {r.transaction_type} - {r.transaction_name}")
    print(f"  Catalog #     : {s['catalog_number']}")
    print(f"  Date          : {s['catalog_date']}")
    print(f"\n  {'UPC':<15} {'SKU':<18} {'Wholesale':>10} {'Retail':>10}  Description")
    print(f"  {'─'*70}")
    for item in s.get("catalog_items", []):
        ids    = item.get("product_ids", {})
        upc    = ids.get("UPC/EAN", "")
        sku    = ids.get("SKU", "")
        prices = {pr.get("class_of_trade"): pr.get("unit_price") for pr in item.get("prices", [])}
        ws     = _m(prices.get("WS"))
        rtl    = _m(prices.get("RC"))
        print(f"  {upc:<15} {sku:<18} {ws:>10} {rtl:>10}  {item.get('description','')[:25]}")

    # ── 812  Credit/Debit Adjustment ─────────────────────────────────────────
    _section("812 - Credit / Debit Adjustment")
    r = p.parse(SAMPLE_812)
    s = r.summary
    print(f"  OK: {r.success}  |  {r.transaction_type} - {r.transaction_name}")
    print(f"  Adj Number    : {s['adjustment_number']}")
    print(f"  Issue Date    : {s['issue_date']}")
    print(f"  PO Number     : {s['po_number']}")
    print(f"  Invoice #     : {s['invoice_number']}")
    print(f"\n  ADJUSTMENT LINES")
    for adj in s.get("adjustment_lines", []):
        print(f"    Line {adj.get('line_number')}  "
              f"Product:{adj.get('product_id'):<15} "
              f"Qty:{_m(adj.get('adj_quantity'),''):<6} "
              f"Amount:{_m(adj.get('adj_amount')):>12}  "
              f"Reason:[{adj.get('reason_code')}] {adj.get('reason_name')}")
    t = s.get("totals", {})
    print(f"\n  TOTALS  Lines:{t.get('line_count')}  Total Adj: {_m(t.get('total_adj_amount'))}")

    # ── 997  Functional Acknowledgment ───────────────────────────────────────
    _section("997 - Functional Acknowledgment")
    r = p.parse(SAMPLE_997)
    s = r.summary
    print(f"  OK: {r.success}  |  {r.transaction_type} - {r.transaction_name}")
    print(f"  Functional Group: {s['functional_group_id']}")
    print(f"  Control #     : {s['group_control_number']}")
    print(f"  Overall Status: [{s.get('overall_status_code')}] {s.get('overall_status')}")
    print(f"  Groups        : Received:{s.get('groups_received')}  "
          f"Accepted:{s.get('groups_accepted')}  "
          f"Rejected:{s.get('groups_rejected')}")
    print(f"\n  TRANSACTION SET RESULTS")
    for ts in s.get("transaction_sets", []):
        errs = ts.get("segment_errors", [])
        err_str = f"  Errors: {[e.get('segment_id') for e in errs]}" if errs else ""
        print(f"    ST:{ts.get('set_id')}  Ctrl:{ts.get('control_number')}  "
              f"[{ts.get('status_code')}] {ts.get('status')}{err_str}")

    # ── JSON sample ──────────────────────────────────────────────────────────
    _section("JSON OUTPUT SAMPLE  (850 summary — first 2000 chars)")
    r = p.parse(SAMPLE_850)
    txt = r.to_json()
    print(txt[:2000] + ("\n  ... (truncated)" if len(txt) > 2000 else ""))

    print(f"\n{SEP}")
    print("  Done. All 18 transaction parsers ready.")
    print("  from retail_edi_parsers import RetailEDIParser")
    print(SEP)


if __name__ == "__main__":
    demo()
