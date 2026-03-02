# retail-edi-parsers

A **zero-dependency, pure-Python** library for parsing X12 EDI retail transactions.  
Auto-detects the transaction type, extracts all meaningful fields into clean Python dicts, and returns structured JSON.

---

## Supported Transactions

| Code | Name |
|------|------|
| **810** | Invoice |
| **812** | Credit / Debit Adjustment |
| **820** | Payment Order / Remittance Advice |
| **830** | Planning Schedule / Release |
| **832** | Price / Sales Catalog |
| **840** | Request for Quotation |
| **843** | Response to Request for Quotation |
| **846** | Inventory Inquiry / Advice |
| **850** | Purchase Order |
| **855** | Purchase Order Acknowledgment |
| **856** | Ship Notice / Manifest (ASN) |
| **860** | Purchase Order Change |
| **861** | Receiving Advice |
| **867** | Product Transfer and Resale Report |
| **869** | Order Status Inquiry |
| **870** | Order Status Report |
| **997** | Functional Acknowledgment |
| **999** | Implementation Acknowledgment |

---

## Requirements

- **Python 3.9 or higher**
- **Zero external dependencies** — only the Python standard library (`json`, `datetime`, `dataclasses`)

---

## Installation

### Option 1 — Copy the single file

```bash
# Drop the file directly into your project
curl -O https://raw.githubusercontent.com/your-username/retail-edi-parsers/main/retail_edi_parsers.py
```

### Option 2 — Clone the repo

```bash
git clone https://github.com/your-username/retail-edi-parsers.git
cd retail-edi-parsers
```

### Option 3 — Install via pip (if published to PyPI)

```bash
pip install retail-edi-parsers
```

---

## Quick Start

```python
from retail_edi_parsers import RetailEDIParser

parser = RetailEDIParser()

# Auto-detect transaction type and parse
result = parser.parse(raw_x12_string)

print(result.success)           # True / False
print(result.transaction_type)  # "850", "856", "810", etc.
print(result.transaction_name)  # "Purchase Order", "Ship Notice / Manifest (ASN)", etc.
print(result.to_json())         # Full structured JSON output

# Helper accessors
line_items = result.get_line_items()   # list of line item dicts
parties    = result.get_parties()      # dict of trading partners
totals     = result.get_totals()       # dict of total amounts / counts
```

---

## Parsing a Purchase Order (850)

```python
from retail_edi_parsers import RetailEDIParser

raw = (
    "ISA*00*          *00*          "
    "*ZZ*WALMART        *ZZ*SUPPLIER001    "
    "*240315*0900*^*00501*000000001*0*P*:~"
    "GS*PO*WALMART*SUPPLIER001*20240315*0900*1*X*004010~"
    "ST*850*0001~"
    "BEG*00*SA*PO-20240315-001**20240315~"
    "N1*BY*WALMART INC*UL*0078742000000~"
    "N3*702 SW 8TH STREET~"
    "N4*BENTONVILLE*AR*72716~"
    "N1*SE*BEST PRODUCTS LLC*1*SU-12345~"
    "PO1*0001*144*CA*18.50*PE*UP*012345678901*SK*SKU-WDGT-001~"
    "PID*F*08***DELUXE WIDGET 12-PACK~"
    "CTT*1~"
    "SE*11*0001~"
    "GE*1*1~"
    "IEA*1*000000001~"
)

parser = RetailEDIParser()
result = parser.parse(raw)

s = result.summary
print(f"PO Number : {s['po_number']}")
print(f"PO Date   : {s['po_date']}")
print(f"Currency  : {s['currency']}")

for item in s['line_items']:
    ids = item['product_ids']
    print(f"  Line {item['line_number']}: "
          f"UPC={ids.get('UPC/EAN','')} "
          f"SKU={ids.get('SKU','')} "
          f"Qty={item['quantity']} "
          f"Price=${item['unit_price']}")
```

---

## Parsing a Ship Notice (856 ASN)

```python
result = parser.parse(raw_856_string)
s = result.summary

print(f"Shipment ID : {s['shipment_id']}")
print(f"Ship Date   : {s['ship_date']}")
print(f"Tracking    : {s['shipment'].get('tracking', 'N/A')}")

for order in s['orders']:
    print(f"  PO: {order['po_number']}")
    for pallet in order['packs']:
        print(f"    Pallet SSCC: {pallet['sscc']}")
        for item in pallet['items']:
            print(f"      {item['description']} — qty {item['quantity_shipped']}")
```

---

## The `EDIParseResult` Object

Every call to `.parse()` returns an `EDIParseResult` dataclass:

| Attribute | Type | Description |
|-----------|------|-------------|
| `success` | `bool` | `True` if parsing succeeded without exceptions |
| `transaction_type` | `str` | X12 code — e.g. `"850"` |
| `transaction_name` | `str` | Human-readable name — e.g. `"Purchase Order"` |
| `envelope` | `dict` | ISA / GS / ST header data |
| `summary` | `dict` | All parsed content specific to the transaction type |
| `raw_segments` | `list[str]` | Original segments split by the segment terminator |
| `errors` | `list[str]` | Any exceptions caught during parsing |
| `warnings` | `list[str]` | Non-fatal notices |

### Methods

```python
result.to_json(indent=2)    # Full JSON string (all fields)
result.get_line_items()     # Shortcut → result.summary["line_items"]
result.get_parties()        # Shortcut → result.summary["parties"]
result.get_totals()         # Shortcut → result.summary["totals"]
```

---

## Delimiter Auto-Detection

The parser reads the ISA header to detect whichever element, segment, and component separators were used — so it handles any compliant X12 file automatically.

```
ISA*...*...*:~     →  element_sep="*"   component_sep=":"   segment_sep="~"
ISA|...|...|^}     →  element_sep="|"   component_sep="^"   segment_sep="}"
```

---

## What Each Transaction Returns

### 850 — Purchase Order

```json
{
  "po_number":     "PO-20240315-001",
  "po_date":       "2024-03-15",
  "po_type":       "SA",
  "po_type_name":  "Stand-Alone Order",
  "currency":      "USD",
  "payment_terms": { "terms_type_name": "Basic", "discount_pct": 2.0, "net_days": "30" },
  "fob":           { "shipment_method": "Motor Carrier", "location": "DESTINATION" },
  "parties":       { "BY": { "name": "WALMART INC", "city": "BENTONVILLE", ... }, ... },
  "line_items": [
    {
      "line_number": "0001",
      "quantity": 144.0,
      "unit_of_measure": "CA",
      "unit_price": 18.50,
      "extended_price": 2664.00,
      "product_ids": { "UPC/EAN": "012345678901", "SKU": "SKU-WDGT-001" },
      "description": "DELUXE WIDGET ASSORTED 12-PACK"
    }
  ],
  "totals": { "line_item_count": "3", "total_quantity": 252.0, "total_extended_price": 6975.0 }
}
```

### 856 — Advance Ship Notice

```json
{
  "shipment_id":   "ASN-20240315-001",
  "ship_date":     "2024-03-15",
  "shipment": {
    "tracking":  "1Z9999AA0191342338",
    "routing":   { "carrier_id": "UPSN", "method": "M", "routing": "UPS GROUND" }
  },
  "orders": [
    {
      "po_number": "PO-20240315-001",
      "packs": [
        {
          "sscc": "00100700000000001",
          "items": [
            { "product_ids": { "UPC/EAN": "012345678901", "SKU": "SKU-WDGT-001" },
              "quantity_shipped": 144.0,
              "description": "DELUXE WIDGET ASSORTED 12-PACK" }
          ]
        }
      ]
    }
  ],
  "totals": { "order_count": 1, "total_pallets": 2, "total_line_items": 3, "total_quantity": 252.0 }
}
```

### 810 — Invoice

Key fields: `invoice_number`, `invoice_date`, `po_number`, `payment_terms`, `line_items` (with `quantity_invoiced`, `extended_amount`, `taxes`), `totals.total_invoice_amount`

### 820 — Payment / Remittance

Key fields: `payment_amount`, `payment_method`, `payment_date`, `trace_number`, `remittance_details` (one per invoice), `adjustments`

### 997 / 999 — Acknowledgments

Key fields: `overall_status`, `transaction_sets` (per-set accept/reject codes and error codes)

---

## Running the Built-in Demo

```bash
python retail_edi_parsers.py
```

This runs a self-contained demo that parses 9 sample transactions and prints formatted tabular output — no files or extra setup needed.

---

## Reference Tables

The library ships with lookup dictionaries you can import directly:

```python
from retail_edi_parsers import (
    TRANSACTION_NAMES,     # "850" → "Purchase Order"
    ENTITY_CODES,          # "BY" → "Buying Party"
    UNIT_CODES,            # "CA" → "Case"
    ACK_CODES,             # "AC" → "Accepted"
    DATE_QUALIFIERS,       # "010" → "Requested Ship"
    REF_QUALIFIERS,        # "PO" → "Purchase Order Number"
    PRODUCT_ID_QUALIFIERS, # "UP" → "UPC/EAN"
    INVENTORY_QUALIFIERS,  # "ON" → "On Hand"
    PO_TYPES,              # "SA" → "Stand-Alone Order"
    ADJ_REASON_CODES,      # "05" → "Allowance"
    SHIP_METHOD,           # "M" → "Motor Carrier"
    TERMS_CODES,           # "01" → "Basic"
)
```

---

## Project Structure

```
retail-edi-parsers/
├── retail_edi_parsers.py   # Main library (single file, zero dependencies)
└── README.md
```

---

## Contributing

1. Fork the repository
2. Add your parser improvement or a new transaction type
3. Open a pull request

When adding a new parser:
- Subclass `BaseEDIParser`
- Implement `parse(self, segs: list) -> dict`
- Register it in `RetailEDIParser._map`

---

## License

MIT License — free to use, modify, and distribute.

---

## Author

Created for the retail/supply-chain EDI community.  
Feedback and pull requests are welcome.
