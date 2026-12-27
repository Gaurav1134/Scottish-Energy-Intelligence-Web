import pandas as pd
import json
from pathlib import Path

# Locating the original cleaned EPC dataset
source = Path(
    r"D:\Scottish Energy Intelligence\data\processed\epc_q3_2025_cleaned.csv"
)

# Locating the website data folder
destination = Path(__file__).resolve().parents[1] / "data"

# Selecting only the variables required for the dashboard
columns = [
    "CURRENT_ENERGY_RATING",
    "CURRENT_ENERGY_EFFICIENCY",
    "POTENTIAL_ENERGY_EFFICIENCY",
    "PROPERTY_TYPE",
    "TOTAL_FLOOR_AREA",
    "ENERGY_CONSUMPTION_CURRENT",
    "CO2_EMISS_CURR_PER_FLOOR_AREA",
    "3_YR_ENERGY_SAVINGS_POTENTIAL"
]

# Loading the selected variables from the original dataset
df = pd.read_csv(source, usecols=columns, low_memory=False)

# Standardising the EPC rating values
df["CURRENT_ENERGY_RATING"] = (
    df["CURRENT_ENERGY_RATING"].str.strip().str.upper()
)

# Checking that all EPC ratings are valid
if not df["CURRENT_ENERGY_RATING"].isin(list("ABCDEFG")).all():
    raise ValueError("Unexpected EPC ratings found in the dataset.")

# Selecting the numerical variables
numerical_columns = [
    column for column in columns
    if column not in ["CURRENT_ENERGY_RATING", "PROPERTY_TYPE"]
]

# Ensuring numerical variables have the correct data type
for column in numerical_columns:
    df[column] = pd.to_numeric(df[column], errors="coerce")

# Identifying assessments rated below EPC band C
df["LOW_ENERGY_EFFICIENCY"] = (
    df["CURRENT_ENERGY_RATING"].isin(["D", "E", "F", "G"])
).astype(int)

# Calculating the main dashboard indicators
total = len(df)
inefficient = int(df["LOW_ENERGY_EFFICIENCY"].sum())
efficient = total - inefficient

summary = {
    "analysis_period": "Q3 2025",
    "total_assessments": total,
    "efficient_assessments": efficient,
    "inefficient_assessments": inefficient,
    "efficient_percentage": round(efficient / total * 100, 2),
    "inefficient_percentage": round(inefficient / total * 100, 2),
    "mean_current_epc": round(
        df["CURRENT_ENERGY_EFFICIENCY"].mean(), 2
    ),
    "mean_potential_epc": round(
        df["POTENTIAL_ENERGY_EFFICIENCY"].mean(), 2
    )
}

# Saving the main dashboard indicators
with open(destination / "overview.json", "w", encoding="utf-8") as file:
    json.dump(summary, file, indent=4, allow_nan=False)

# Calculating the distribution of individual EPC ratings
rating_distribution = (
    df["CURRENT_ENERGY_RATING"]
    .value_counts()
    .reindex(list("ABCDEFG"), fill_value=0)
    .rename_axis("EPC_Rating")
    .reset_index(name="Assessments")
)

# Saving the EPC rating distribution
rating_distribution.to_csv(
    destination / "epc_distribution.csv",
    index=False
)

# Summarising energy efficiency by property type
property_summary = df.groupby("PROPERTY_TYPE").agg(
    Assessments=("CURRENT_ENERGY_RATING", "size"),
    Mean_EPC=("CURRENT_ENERGY_EFFICIENCY", "mean"),
    Below_C_Percentage=("LOW_ENERGY_EFFICIENCY", "mean")
).reset_index()

# Excluding very small property groups from the website
property_summary = property_summary[
    property_summary["Assessments"] >= 10
].copy()

# Converting the proportion into a percentage
property_summary["Below_C_Percentage"] *= 100

# Saving the property type summary
property_summary.round(2).to_csv(
    destination / "property_summary.csv",
    index=False
)

# Summarising consumption, emissions and energy efficiency by EPC band
energy_summary = df.groupby("CURRENT_ENERGY_RATING").agg(
    Assessments=("CURRENT_ENERGY_RATING", "size"),
    Mean_Energy_Consumption=("ENERGY_CONSUMPTION_CURRENT", "mean"),
    Mean_CO2_Emissions=("CO2_EMISS_CURR_PER_FLOOR_AREA", "mean"),
    Mean_Current_EPC=("CURRENT_ENERGY_EFFICIENCY", "mean"),
    Mean_Potential_EPC=("POTENTIAL_ENERGY_EFFICIENCY", "mean"),
    Median_Potential_Savings=("3_YR_ENERGY_SAVINGS_POTENTIAL", "median")
).reset_index()

# Retaining groups with sufficient observations
energy_summary = energy_summary[energy_summary["Assessments"] >= 10]

# Saving the aggregated energy statistics
energy_summary.round(2).to_csv(
    destination / "energy_by_rating.csv",
    index=False
)

# Confirming the exported results
print(json.dumps(summary, indent=4))

print("\nDashboard data exported successfully.")