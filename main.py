import pandas as pd
import numpy as np

np.random.seed(42)
n = 50000

# --- Generate synthetic insurance claims dataset ---
raw = pd.DataFrame({
    "claim_id":        [f"CLM{str(i).zfill(6)}" for i in range(1, n+1)],
    "policy_id":       [f"POL{str(np.random.randint(10000,99999))}" for _ in range(n)],
    "claim_date":      pd.to_datetime(
                           np.random.choice(pd.date_range("2021-01-01", "2024-12-31"), n)
                       ).strftime("%d/%m/%Y"),           # messy format — intentional
    "dob":             pd.to_datetime(
                           np.random.choice(pd.date_range("1950-01-01", "2000-12-31"), n)
                       ).strftime("%Y%m%d"),             # messy format — intentional
    "gender":          np.random.choice(["M", "F", "m", "f", "Male", "Female", None], n),
    "region":          np.random.choice(["KL", "Selangor", "Penang", "Johor", "Sabah", None], n,
                                        p=[0.3, 0.25, 0.15, 0.15, 0.1, 0.05]),
    "claim_type":      np.random.choice(["Medical", "Motor", "Property", "Travel", "MEDICAL", None], n,
                                        p=[0.3, 0.3, 0.2, 0.15, 0.04, 0.01]),
    "claim_amt_myr":   np.where(
                           np.random.rand(n) < 0.02, -1,   # invalid negatives
                           np.round(np.random.exponential(3000, n), 2)
                       ),
    "approved":        np.random.choice(["Y", "N", "1", "0", None], n,
                                        p=[0.45, 0.35, 0.1, 0.08, 0.02]),
    "processing_days": np.where(
                           np.random.rand(n) < 0.03, np.nan,
                           np.random.randint(1, 90, n).astype(float)
                       ),
    "agent_id":        np.random.choice(
                           [f"AGT{str(i).zfill(4)}" for i in range(1, 201)] + [None], n
                       ),
})

raw.to_csv("insurance_claims_raw.csv", index=False)
print(f"Raw dataset saved: {raw.shape[0]} rows, {raw.shape[1]} columns")


# --- Step 1: Profile raw data (basis for data dictionary) ---
def profile(df):
    rows = []
    for col in df.columns:
        rows.append({
            "field":         col,
            "dtype":         str(df[col].dtype),
            "null_count":    int(df[col].isna().sum()),
            "null_pct":      round(df[col].isna().mean() * 100, 2),
            "unique_values": int(df[col].nunique(dropna=True)),
            "sample_values": str(df[col].dropna().unique()[:4].tolist()),
        })
    return pd.DataFrame(rows)

profile_df = profile(raw)
profile_df.to_csv("data_profile.csv", index=False)


# --- Step 2: Data dictionary (business definitions + rules) ---
dictionary = pd.DataFrame([
    {
        "field":            "claim_id",
        "data_type":        "string",
        "business_def":     "Unique identifier for each insurance claim submission",
        "format":           "CLM + 6-digit zero-padded integer (e.g. CLM000001)",
        "nullable":         "No",
        "validation_rule":  "Must match regex CLM\\d{6}; must be unique",
        "notes":            "Primary key; used to join to policy and payment tables",
    },
    {
        "field":            "policy_id",
        "data_type":        "string",
        "business_def":     "Identifier linking the claim to an active insurance policy",
        "format":           "POL + 5-digit integer",
        "nullable":         "No",
        "validation_rule":  "Must match regex POL\\d{5}; foreign key to policy table",
        "notes":            "One policy may have multiple claims",
    },
    {
        "field":            "claim_date",
        "data_type":        "date",
        "business_def":     "Date on which the claim was submitted by the policyholder",
        "format":           "Raw: DD/MM/YYYY → Standardised: YYYY-MM-DD",
        "nullable":         "No",
        "validation_rule":  "Must be a valid calendar date; cannot be a future date",
        "notes":            "Requires format normalisation before load",
    },
    {
        "field":            "dob",
        "data_type":        "date",
        "business_def":     "Date of birth of the primary policyholder",
        "format":           "Raw: YYYYMMDD → Standardised: YYYY-MM-DD",
        "nullable":         "No",
        "validation_rule":  "Derived age must be between 18 and 100",
        "notes":            "Used to compute policyholder_age in transformed layer",
    },
    {
        "field":            "gender",
        "data_type":        "string",
        "business_def":     "Self-reported gender of the policyholder",
        "format":           "Standardised to: Male | Female | Unknown",
        "nullable":         "Yes",
        "validation_rule":  "Raw values M/m/Male → Male; F/f/Female → Female; null → Unknown",
        "notes":            "Requires normalisation; nulls mapped to Unknown category",
    },
    {
        "field":            "region",
        "data_type":        "string",
        "business_def":     "Malaysian state or territory where the claim was filed",
        "format":           "Categorical: KL | Selangor | Penang | Johor | Sabah",
        "nullable":         "Yes",
        "validation_rule":  "Must be a valid Malaysian state; nulls retained as Unknown",
        "notes":            "Used for regional performance segmentation in dashboards",
    },
    {
        "field":            "claim_type",
        "data_type":        "string",
        "business_def":     "Product line under which the claim was submitted",
        "format":           "Standardised to: Medical | Motor | Property | Travel",
        "nullable":         "Yes",
        "validation_rule":  "Case-insensitive match to allowed values; nulls → Unknown",
        "notes":            "MEDICAL and Medical are normalised to Medical",
    },
    {
        "field":            "claim_amt_myr",
        "data_type":        "float",
        "business_def":     "Claimed amount in Malaysian Ringgit (MYR)",
        "format":           "Numeric, 2 decimal places",
        "nullable":         "No",
        "validation_rule":  "Must be > 0; negative values flagged as data errors",
        "notes":            "~2% of records contain invalid negative values; excluded from analysis",
    },
    {
        "field":            "approved",
        "data_type":        "boolean",
        "business_def":     "Indicates whether the claim was approved for payout",
        "format":           "Raw: Y/1 → True; N/0 → False",
        "nullable":         "Yes",
        "validation_rule":  "Standardised to boolean; nulls indicate pending review",
        "notes":            "Pending claims (~2%) are excluded from approval rate calculations",
    },
    {
        "field":            "processing_days",
        "data_type":        "integer",
        "business_def":     "Number of calendar days from claim submission to decision",
        "format":           "Integer ≥ 1",
        "nullable":         "Yes",
        "validation_rule":  "Must be positive integer; nulls indicate unresolved claims",
        "notes":            "KPI target: ≤ 30 days; used in SLA compliance reporting",
    },
    {
        "field":            "agent_id",
        "data_type":        "string",
        "business_def":     "Identifier of the agent who processed the claim",
        "format":           "AGT + 4-digit zero-padded integer",
        "nullable":         "Yes",
        "validation_rule":  "Must match regex AGT\\d{4} if present; nulls = direct submission",
        "notes":            "Null indicates policyholder submitted directly without agent",
    },
])

dictionary.to_csv("data_dictionary.csv", index=False)
print("Data dictionary saved: data_dictionary.csv")


# --- Step 3: Clean and transform (the mapping) ---
def clean(df):
    df = df.copy()

    # Dates
    df["claim_date"]      = pd.to_datetime(df["claim_date"], dayfirst=True, errors="coerce")
    df["dob"]             = pd.to_datetime(df["dob"], format="%Y%m%d", errors="coerce")
    df["policyholder_age"] = ((df["claim_date"] - df["dob"]).dt.days / 365.25).round(1)

    # Gender normalisation
    df["gender"] = df["gender"].str.strip().str.lower().map(
        {"m": "Male", "male": "Male", "f": "Female", "female": "Female"}
    ).fillna("Unknown")

    # Claim type normalisation
    df["claim_type"] = df["claim_type"].str.strip().str.title().fillna("Unknown")

    # Region nulls
    df["region"] = df["region"].fillna("Unknown")

    # Remove invalid claim amounts
    df = df[df["claim_amt_myr"] > 0]

    # Approved standardisation
    df["approved"] = df["approved"].map(
        {"Y": True, "1": True, "N": False, "0": False}
    )  # nulls (pending) remain NaN

    return df

cleaned = clean(raw)
cleaned.to_csv("insurance_claims_cleaned.csv", index=False)
print(f"Cleaned dataset saved: {cleaned.shape[0]} rows")


# --- Step 4: Data mapping document ---
mapping = pd.DataFrame([
    {"source_field": "claim_id",        "source_type": "string",  "target_field": "claim_id",          "target_type": "string",  "transformation": "None — pass through as-is"},
    {"source_field": "policy_id",       "source_type": "string",  "target_field": "policy_id",         "target_type": "string",  "transformation": "None — pass through as-is"},
    {"source_field": "claim_date",      "source_type": "string",  "target_field": "claim_date",        "target_type": "date",    "transformation": "pd.to_datetime(dayfirst=True); coerce errors to NaT"},
    {"source_field": "dob",             "source_type": "string",  "target_field": "dob",               "target_type": "date",    "transformation": "pd.to_datetime(format='%Y%m%d'); coerce errors to NaT"},
    {"source_field": "dob + claim_date","source_type": "derived", "target_field": "policyholder_age",  "target_type": "float",   "transformation": "(claim_date - dob).days / 365.25"},
    {"source_field": "gender",          "source_type": "string",  "target_field": "gender",            "target_type": "string",  "transformation": "Lowercase + map: m/male→Male, f/female→Female; null→Unknown"},
    {"source_field": "region",          "source_type": "string",  "target_field": "region",            "target_type": "string",  "transformation": "fillna('Unknown')"},
    {"source_field": "claim_type",      "source_type": "string",  "target_field": "claim_type",        "target_type": "string",  "transformation": "str.title() to normalise case; null→Unknown"},
    {"source_field": "claim_amt_myr",   "source_type": "float",   "target_field": "claim_amt_myr",     "target_type": "float",   "transformation": "Filter rows where value <= 0 (invalid)"},
    {"source_field": "approved",        "source_type": "string",  "target_field": "approved",          "target_type": "boolean", "transformation": "Map Y/1→True, N/0→False; null = pending (retain as NaN)"},
    {"source_field": "processing_days", "source_type": "float",   "target_field": "processing_days",   "target_type": "integer", "transformation": "Cast to Int64 (nullable integer); null = unresolved"},
    {"source_field": "agent_id",        "source_type": "string",  "target_field": "agent_id",          "target_type": "string",  "transformation": "None — null indicates direct submission"},
])

mapping.to_csv("data_mapping.csv", index=False)
print("Data mapping saved: data_mapping.csv")


# --- Step 5: Summary stats for README ---
print("\n--- Dataset Summary ---")
print(f"Total claims:        {len(cleaned):,}")
print(f"Approval rate:       {cleaned['approved'].mean():.1%}")
print(f"Avg claim amount:    MYR {cleaned['claim_amt_myr'].mean():,.2f}")
print(f"Avg processing days: {cleaned['processing_days'].mean():.1f}")
print(f"Claims by type:\n{cleaned['claim_type'].value_counts()}")
print(f"Claims by region:\n{cleaned['region'].value_counts()}")
