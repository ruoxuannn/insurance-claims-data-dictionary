# Insurance Claims Data Dictionary & Mapping

A data documentation and pipeline project built around a synthetic Malaysian insurance claims dataset. The project covers data profiling, formal data dictionary construction, field-level transformation mapping, and data cleaning — core competencies in data engineering and analytics roles.

---

## Project Structure

```
insurance-claims-data-dictionary/
├── main.py                        # Full pipeline: generate → profile → clean → document
├── insurance_claims_raw.csv       # Synthetic raw dataset (50,000 records, 11 fields)
├── data_profile.csv               # Automated profile: nulls, dtypes, unique counts
├── data_dictionary.csv            # Business definitions, formats, validation rules
├── data_mapping.csv               # Raw-to-cleaned field transformation mapping
└── insurance_claims_cleaned.csv   # Cleaned, standardised output dataset
```

---

## Dataset Overview

The raw dataset simulates a realistic insurance claims submission feed with intentionally introduced data quality issues:

| Issue | Field | Detail |
|---|---|---|
| Inconsistent date formats | `claim_date`, `dob` | DD/MM/YYYY and YYYYMMDD mixed |
| Non-standard categoricals | `gender`, `claim_type` | Mixed case, abbreviations (M/Male/male) |
| Invalid numeric values | `claim_amt_myr` | ~2% negative values |
| Mixed boolean encoding | `approved` | Y/N and 1/0 used interchangeably |
| Nulls with business meaning | `agent_id`, `approved` | Null = direct submission / pending review |

---

## Data Dictionary (sample)

| Field | Type | Business Definition | Nullable | Validation Rule |
|---|---|---|---|---|
| `claim_id` | string | Unique claim identifier | No | Must match `CLM\d{6}`; primary key |
| `claim_amt_myr` | float | Claimed amount in MYR | No | Must be > 0 |
| `approved` | boolean | Whether claim was approved | Yes | Y/1 → True; N/0 → False; null = pending |
| `processing_days` | integer | Days from submission to decision | Yes | Must be positive; null = unresolved |

Full dictionary with all 11 fields in [`data_dictionary.csv`](data_dictionary.csv).

---

## Transformations Applied

| Source Field | Target Field | Transformation |
|---|---|---|
| `claim_date` (DD/MM/YYYY) | `claim_date` | Parsed to datetime, errors coerced |
| `dob` (YYYYMMDD) | `dob` + `policyholder_age` | Parsed + age derived in years |
| `gender` (M/m/Male/Female) | `gender` | Lowercased, mapped to Male/Female/Unknown |
| `claim_type` (MEDICAL/Medical) | `claim_type` | Title-cased; null → Unknown |
| `approved` (Y/N/1/0) | `approved` | Mapped to boolean; null = pending |

Full mapping in [`data_mapping.csv`](data_mapping.csv).

---

## Dataset Summary (post-cleaning)

- **Total claims:** 49,022
- **Approval rate:** 56.3%
- **Average claim amount:** MYR 2,987
- **Average processing time:** 44.6 days
- **Top claim types:** Motor, Medical, Property, Travel

---

## How to Run

```bash
pip install pandas numpy
python main.py
```

Outputs all five files into the working directory.

---

## Skills Demonstrated

- Data profiling and quality assessment
- Data dictionary authoring with business definitions and validation rules
- Field-level transformation mapping (raw → cleaned schema)
- Data cleaning and standardisation pipeline in Python (Pandas)