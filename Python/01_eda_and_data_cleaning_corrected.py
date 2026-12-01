"""
Global Logistics & Port Operations Analytics — OceanLink Global Logistics Pvt. Ltd.
Reusable Python Script: Exploratory Data Analysis (EDA), Data Validation, Cleaning,
KPI Computation, and SQLite Database Loading.
"""

import json
import os
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd


# Main project folder
PROJECT_DIR = Path(
    r"C:\Users\snsp1\OneDrive\Documents\Global Logistics & Port Operation Analytics"
)

# Raw Excel files
RAW_DIR = PROJECT_DIR / "data1"

# Output folders
BUNDLE_DIR = PROJECT_DIR / "Python_Data_Preparation_Output"
CLEAN_DIR = BUNDLE_DIR / "data" / "cleaned"
SQL_DIR = BUNDLE_DIR / "sql"
INTERMEDIATE_DIR = BUNDLE_DIR / "reports"


CLEAN_DIR.mkdir(parents=True, exist_ok=True)
SQL_DIR.mkdir(parents=True, exist_ok=True)
INTERMEDIATE_DIR.mkdir(parents=True, exist_ok=True)

TABLES = [
    "Carrier_Master",
    "Container_Master",
    "Customer_Master",
    "Port_Master",
    "Warehouse_Master",
    "Vessel_Schedule",
    "Shipment_Details",
    "Cost_Analysis",
    "Customs_Clearance",
    "Delivery_Tracking",
]


def load_raw_tables():
    """Load all source Excel workbooks from the configured raw-data folder."""
    missing_files = [
        str(RAW_DIR / f"{name}.xlsx")
        for name in TABLES
        if not (RAW_DIR / f"{name}.xlsx").is_file()
    ]
    if missing_files:
        missing_list = "\\n".join(f" - {file}" for file in missing_files)
        raise FileNotFoundError(
            "The following required Excel files were not found in the data1 folder:\\n"
            f"{missing_list}"
        )

    raw = {}
    for name in TABLES:
        path = RAW_DIR / f"{name}.xlsx"
        raw[name] = pd.read_excel(path)
    return raw


def clean_all(raw):
    dq_log = []
    cleaned = {}

    # 1. Master tables: trim whitespace, verify PK uniqueness
    for name in ["Carrier_Master", "Container_Master", "Customer_Master", "Port_Master", "Warehouse_Master"]:
        df = raw[name].copy()
        for col in df.select_dtypes(include="object").columns:
            df[col] = df[col].astype(str).str.strip()
        pk = df.columns[0]
        before = len(df)
        df = df.drop_duplicates(subset=[pk], keep="first").reset_index(drop=True)
        dq_log.append({
            "table": name,
            "raw_rows": before,
            "clean_rows": len(df),
            "duplicates_removed": before - len(df),
            "notes": "Trimmed string whitespace; verified primary key uniqueness.",
        })
        cleaned[name] = df

    # 2. Vessel_Schedule
    vs = raw["Vessel_Schedule"].copy()
    for col in vs.select_dtypes(include="object").columns:
        vs[col] = vs[col].astype(str).str.strip()
    vs["Departure_Date"] = pd.to_datetime(vs["Departure_Date"], errors="coerce")
    vs["Arrival_Date"] = pd.to_datetime(vs["Arrival_Date"], errors="coerce")
    vs["Vessel_Status"] = vs["Vessel_Status"].str.title()
    dq_log.append({
        "table": "Vessel_Schedule",
        "raw_rows": len(vs),
        "clean_rows": len(vs),
        "duplicates_removed": 0,
        "notes": f"Parsed Departure_Date & Arrival_Date; {vs['Arrival_Date'].isna().sum()} Scheduled voyages have null Arrival_Date.",
    })
    cleaned["Vessel_Schedule"] = vs

    # 3. Shipment_Details
    sd = raw["Shipment_Details"].copy()
    sd_raw_len = len(sd)
    # Remove exact / PK duplicates (keep first occurrence of each Shipment_ID)
    sd = sd.drop_duplicates(subset=["Shipment_ID"], keep="first").reset_index(drop=True)
    sd_dups = sd_raw_len - len(sd)

    # Trim strings
    for col in ["Shipment_ID", "Customer_ID", "Container_ID", "Carrier_ID", "Origin_Port_ID", "Destination_Port_ID", "Vessel_ID"]:
        sd[col] = sd[col].astype(str).str.strip()

    # Standardize Shipment_Status
    status_map = {
        "delivered": "Delivered",
        "in transit": "In Transit",
        "booked": "Booked",
        "delayed": "Delayed",
        "cancelled": "Cancelled",
    }
    raw_status_nulls = int(sd["Shipment_Status"].isna().sum())
    sd["Shipment_Status_Clean"] = (
        sd["Shipment_Status"]
        .astype(str)
        .str.strip()
        .str.lower()
        .map(status_map)
    )
    # Infer missing Shipment_Status where possible from Actual_Delivery_Date
    missing_status_mask = sd["Shipment_Status_Clean"].isna()
    inferred_delivered = int((missing_status_mask & sd["Actual_Delivery_Date"].notna()).sum())
    sd.loc[missing_status_mask & sd["Actual_Delivery_Date"].notna(), "Shipment_Status_Clean"] = "Delivered"
    sd.loc[sd["Shipment_Status_Clean"].isna(), "Shipment_Status_Clean"] = "Unknown"
    sd["Shipment_Status"] = sd["Shipment_Status_Clean"]
    sd = sd.drop(columns=["Shipment_Status_Clean"])

    # Parse dates cleanly
    sd["Shipment_Date"] = pd.to_datetime(sd["Shipment_Date"], errors="coerce")
    invalid_ship_dates = int(sd["Shipment_Date"].isna().sum())
    sd["Expected_Delivery_Date"] = pd.to_datetime(sd["Expected_Delivery_Date"], errors="coerce")
    sd["Actual_Delivery_Date"] = pd.to_datetime(sd["Actual_Delivery_Date"], errors="coerce")

    # Impute missing Shipment_Weight with median by Container_Type (via Container_Master) or overall median
    cm_cap = cleaned["Container_Master"][["Container_ID", "Container_Type"]]
    sd = sd.merge(cm_cap, on="Container_ID", how="left")
    weight_nulls = int(sd["Shipment_Weight"].isna().sum())
    sd["Shipment_Weight"] = sd.groupby("Container_Type")["Shipment_Weight"].transform(
        lambda s: s.fillna(s.median())
    )
    # If a container type has no usable weights, fall back to the overall median.
    overall_weight_median = sd["Shipment_Weight"].median()
    sd["Shipment_Weight"] = sd["Shipment_Weight"].fillna(overall_weight_median).round(2)
    sd = sd.drop(columns=["Container_Type"])

    # Check port coverage against Port_Master
    pm_ids = set(cleaned["Port_Master"]["Port_ID"])
    orig_unmapped = int((~sd["Origin_Port_ID"].isin(pm_ids)).sum())
    dest_unmapped = int((~sd["Destination_Port_ID"].isin(pm_ids)).sum())
    unmapped_ports = sorted(
        set(sd.loc[~sd["Origin_Port_ID"].isin(pm_ids), "Origin_Port_ID"]).union(
            set(sd.loc[~sd["Destination_Port_ID"].isin(pm_ids), "Destination_Port_ID"])
        )
    )

    dq_log.append({
        "table": "Shipment_Details",
        "raw_rows": sd_raw_len,
        "clean_rows": len(sd),
        "duplicates_removed": sd_dups,
        "notes": (
            f"Removed {sd_dups} duplicate Shipment_IDs; standardized Shipment_Status casing & imputed {raw_status_nulls} nulls "
            f"({inferred_delivered} inferred as Delivered); flagged {invalid_ship_dates} invalid Shipment_Date strings as NaT; "
            f"imputed {weight_nulls} missing Shipment_Weight values via Container_Type median; "
            f"noted {len(unmapped_ports)} port codes ({orig_unmapped} origin / {dest_unmapped} dest rows) absent from Port_Master."
        ),
    })
    cleaned["Shipment_Details"] = sd

    # 4. Cost_Analysis
    ca = raw["Cost_Analysis"].copy()
    ca_raw_len = len(ca)
    ca["Shipment_ID"] = ca["Shipment_ID"].astype(str).str.strip()
    ca = ca.drop_duplicates(subset=["Shipment_ID"], keep="first").reset_index(drop=True)
    ca_dups = ca_raw_len - len(ca)
    zero_customs = int((ca["Customs_Cost"] == 0).sum())
    calculated_total = (
        ca["Transportation_Cost"] + ca["Warehouse_Cost"] + ca["Customs_Cost"]
    )
    cost_total_mismatches = int(
        (~np.isclose(ca["Total_Logistics_Cost"], calculated_total, rtol=1e-5, atol=0.01))
        .sum()
    )
    dq_log.append({
        "table": "Cost_Analysis",
        "raw_rows": ca_raw_len,
        "clean_rows": len(ca),
        "duplicates_removed": ca_dups,
        "notes": (
            f"Removed {ca_dups} duplicate Shipment_ID cost rows; found "
            f"{cost_total_mismatches} rows where Total_Logistics_Cost does not match "
            f"Transportation_Cost + Warehouse_Cost + Customs_Cost; "
            f"{zero_customs} rows have $0 Customs_Cost."
        ),
    })
    cleaned["Cost_Analysis"] = ca

    # 5. Customs_Clearance
    cc = raw["Customs_Clearance"].copy()
    cc_raw_len = len(cc)
    cc["Shipment_ID"] = cc["Shipment_ID"].astype(str).str.strip()
    cc = cc.drop_duplicates(subset=["Shipment_ID"], keep="first").reset_index(drop=True)
    cc_dups = cc_raw_len - len(cc)
    cc["Clearance_Status"] = cc["Clearance_Status"].astype(str).str.strip().str.title()
    cc["Clearance_Date"] = pd.to_datetime(cc["Clearance_Date"], errors="coerce")
    fee_nulls = int(cc["Customs_Fee"].isna().sum())
    # Impute missing Customs_Fee from Cost_Analysis.Customs_Cost if > 0, else leave NaN
    ca_fee_map = ca.set_index("Shipment_ID")["Customs_Cost"]
    cc["Customs_Fee"] = cc["Customs_Fee"].fillna(cc["Shipment_ID"].map(ca_fee_map))
    dq_log.append({
        "table": "Customs_Clearance",
        "raw_rows": cc_raw_len,
        "clean_rows": len(cc),
        "duplicates_removed": cc_dups,
        "notes": f"Removed {cc_dups} duplicate Shipment_ID clearance rows; standardized Clearance_Status; {fee_nulls} missing Customs_Fee entries reconciled against Cost_Analysis.",
    })
    cleaned["Customs_Clearance"] = cc

    
    # 6. Delivery_Tracking
    dt = raw["Delivery_Tracking"].copy()
    dt_raw_len = len(dt)
    dt["Shipment_ID"] = dt["Shipment_ID"].astype(str).str.strip()

    valid_shps = set(sd["Shipment_ID"])

    # Remove tracking rows that do not belong to valid shipments
    dt = dt[dt["Shipment_ID"].isin(valid_shps)].copy()
    invalid_shipment_rows = dt_raw_len - len(dt)

    # Remove duplicate tracking events
    before_dedup = len(dt)
    dt = dt.drop_duplicates(
        subset=[
            "Shipment_ID",
            "Current_Location",
            "Delivery_Status",
            "Delivery_Date"
        ],
        keep="first"
    ).reset_index(drop=True)

    dt_dups = before_dedup - len(dt)

    # Standardize status and parse dates
    dt["Delivery_Status"] = (
        dt["Delivery_Status"].astype(str).str.strip().str.title()
    )
    dt["Delivery_Date"] = pd.to_datetime(
        dt["Delivery_Date"], errors="coerce"
    )

    dq_log.append({
        "table": "Delivery_Tracking",
        "raw_rows": dt_raw_len,
        "clean_rows": len(dt),
        "duplicates_removed": dt_dups,
        "notes": (
            f"Removed {invalid_shipment_rows} tracking rows linked to invalid shipments "
            f"and {dt_dups} duplicate tracking events; standardized Delivery_Status."
        ),
    })

    cleaned["Delivery_Tracking"] = dt

    return cleaned, dq_log, unmapped_ports


def compute_kpis_and_aggregates(cleaned, dq_log, unmapped_ports):
    sd = cleaned["Shipment_Details"]
    ca = cleaned["Cost_Analysis"]
    cc = cleaned["Customs_Clearance"]
    cm = cleaned["Container_Master"]
    car = cleaned["Carrier_Master"]
    pm = cleaned["Port_Master"]
    wm = cleaned["Warehouse_Master"]
    vs = cleaned["Vessel_Schedule"]
    cust = cleaned["Customer_Master"]

    # Merge master analytical frame
    df = sd.merge(ca[["Shipment_ID", "Transportation_Cost", "Warehouse_Cost", "Customs_Cost", "Total_Logistics_Cost"]], on="Shipment_ID", how="left")
    df = df.merge(cc[["Shipment_ID", "Clearance_Status", "Clearance_Date", "Customs_Fee"]], on="Shipment_ID", how="left")
    df = df.merge(car[["Carrier_ID", "Carrier_Name", "Carrier_Type", "Service_Status"]], on="Carrier_ID", how="left")
    df = df.merge(cm[["Container_ID", "Container_Type", "Capacity", "Container_Status"]], on="Container_ID", how="left")
    df = df.merge(pm[["Port_ID", "Port_Name", "Country"]].rename(columns={"Port_ID": "Origin_Port_ID", "Port_Name": "Origin_Port_Name", "Country": "Origin_Country"}), on="Origin_Port_ID", how="left")
    df = df.merge(pm[["Port_ID", "Port_Name", "Country"]].rename(columns={"Port_ID": "Destination_Port_ID", "Port_Name": "Destination_Port_Name", "Country": "Destination_Country"}), on="Destination_Port_ID", how="left")

    df["Origin_Port_Label"] = df["Origin_Port_Name"].fillna(df["Origin_Port_ID"])
    df["Destination_Port_Label"] = df["Destination_Port_Name"].fillna(df["Destination_Port_ID"])

    # Transit time & On-time delivery
    completed = df[
        df["Actual_Delivery_Date"].notna() & df["Shipment_Date"].notna()
    ].copy()
    completed["Transit_Days"] = (
        completed["Actual_Delivery_Date"] - completed["Shipment_Date"]
    ).dt.days

    # On-time performance can only be assessed when both actual and expected dates exist.
    on_time_sample = completed[completed["Expected_Delivery_Date"].notna()].copy()
    on_time_sample["Is_On_Time"] = (
        on_time_sample["Actual_Delivery_Date"] <= on_time_sample["Expected_Delivery_Date"]
    )

    total_shipments = int(len(df))
    delivered_count = int((df["Shipment_Status"] == "Delivered").sum())
    delayed_count = int((df["Shipment_Status"] == "Delayed").sum())
    in_transit_count = int((df["Shipment_Status"] == "In Transit").sum())
    booked_count = int((df["Shipment_Status"] == "Booked").sum())
    cancelled_count = int((df["Shipment_Status"] == "Cancelled").sum())

    on_time_pct = (
        round(float(on_time_sample["Is_On_Time"].mean() * 100), 2)
        if not on_time_sample.empty else 0.0
    )
    shipment_delay_pct = round(float(delayed_count / total_shipments * 100), 2)
    avg_transit_days = round(float(completed["Transit_Days"].mean()), 2)
    delivery_success_pct = round(float(delivered_count / (total_shipments - cancelled_count) * 100), 2)

    # Proxy metric: percentage of non-cancelled vessel voyages marked Delayed.
    # This is not a direct measurement of physical port congestion.
    vs_active = vs[vs["Vessel_Status"] != "Cancelled"]
    port_congestion_pct = round(float((vs_active["Vessel_Status"] == "Delayed").mean() * 100), 2)

    # Active-container rate: share of containers with status Loaded, In Transit, or Reserved.
    # This is a status-based proxy, not a physical capacity utilization measurement.
    active_ctn = cm["Container_Status"].isin(["Loaded", "In Transit", "Reserved"]).sum()
    container_util_pct = round(float(active_ctn / len(cm) * 100), 2)

    # Warehouse_Master has storage capacity but no inventory-volume/occupancy field.
    # Report total recorded capacity; do not calculate warehouse utilization.
    total_wh_capacity = int(wm["Storage_Capacity"].sum())

    # Carrier SLA proxy: share of completed shipments with an expected date delivered on/before it.
    carrier_sla_pct = on_time_pct

    # Costs
    total_logistics_cost = round(float(df["Total_Logistics_Cost"].sum()), 2)
    avg_transport_cost = round(float(df["Transportation_Cost"].mean()), 2)
    avg_warehouse_cost = round(float(df["Warehouse_Cost"].mean()), 2)
    avg_customs_cost = round(float(df["Customs_Cost"].mean()), 2)
    avg_total_cost = round(float(df["Total_Logistics_Cost"].mean()), 2)

    # Customs Clearance Time: Clearance_Date - Shipment_Date for cleared shipments
    cleared = df[(df["Clearance_Status"] == "Cleared") & df["Clearance_Date"].notna() & df["Shipment_Date"].notna()].copy()
    cleared["Clearance_Days"] = (cleared["Clearance_Date"] - cleared["Shipment_Date"]).dt.days
    avg_clearance_days = round(float(cleared["Clearance_Days"].mean()), 2)

    # Monthly trend
    df["YearMonth"] = df["Shipment_Date"].dt.to_period("M").astype(str)
    monthly = (
        df[df["YearMonth"] != "NaT"]
        .groupby("YearMonth")
        .agg(
            shipments=("Shipment_ID", "count"),
            total_cost=("Total_Logistics_Cost", "sum"),
            delayed=("Shipment_Status", lambda s: int((s == "Delayed").sum())),
            delivered=("Shipment_Status", lambda s: int((s == "Delivered").sum())),
        )
        .reset_index()
        .sort_values("YearMonth")
    )
    monthly["total_cost"] = monthly["total_cost"].round(2)

    # Status breakdown
    status_breakdown = df["Shipment_Status"].value_counts().reset_index()
    status_breakdown.columns = ["status", "count"]

    # Customs breakdown
    customs_breakdown = cc["Clearance_Status"].value_counts().reset_index()
    customs_breakdown.columns = ["status", "count"]

    # Carrier performance (top 15 by volume)
    carrier_perf = (
        df.groupby(["Carrier_ID", "Carrier_Name", "Carrier_Type", "Service_Status"])
        .agg(
            shipments=("Shipment_ID", "count"),
            avg_cost=("Total_Logistics_Cost", "mean"),
            delayed=("Shipment_Status", lambda s: int((s == "Delayed").sum())),
            delivered=("Shipment_Status", lambda s: int((s == "Delivered").sum())),
        )
        .reset_index()
    )
    comp_carrier = (
        completed.groupby("Carrier_ID")
        .agg(avg_transit=("Transit_Days", "mean"))
        .reset_index()
    )
    carrier_ontime = (
        on_time_sample.groupby("Carrier_ID")
        .agg(on_time=("Is_On_Time", "mean"))
        .reset_index()
    )
    comp_carrier = comp_carrier.merge(carrier_ontime, on="Carrier_ID", how="left")
    carrier_perf = carrier_perf.merge(comp_carrier, on="Carrier_ID", how="left")
    carrier_perf["on_time_pct"] = (carrier_perf["on_time"] * 100).round(1)
    carrier_perf["delay_pct"] = (carrier_perf["delayed"] / carrier_perf["shipments"] * 100).round(1)
    carrier_perf["avg_cost"] = carrier_perf["avg_cost"].round(2)
    carrier_perf["avg_transit"] = carrier_perf["avg_transit"].round(1)
    carrier_perf = carrier_perf.sort_values("shipments", ascending=False)

    # Port performance (Origin ports)
    port_perf = (
        df.groupby(["Origin_Port_ID", "Origin_Port_Label"])
        .agg(
            outbound_shipments=("Shipment_ID", "count"),
            delayed=("Shipment_Status", lambda s: int((s == "Delayed").sum())),
            avg_cost=("Total_Logistics_Cost", "mean"),
            in_port_master=("Origin_Port_Name", lambda s: bool(s.notna().any())),
        )
        .reset_index()
        .sort_values("outbound_shipments", ascending=False)
    )
    port_perf["delay_pct"] = (port_perf["delayed"] / port_perf["outbound_shipments"] * 100).round(1)
    port_perf["avg_cost"] = port_perf["avg_cost"].round(2)

    # Top routes
    route_perf = (
        df.groupby(["Origin_Port_ID", "Origin_Port_Label", "Destination_Port_ID", "Destination_Port_Label"])
        .agg(
            shipments=("Shipment_ID", "count"),
            avg_cost=("Total_Logistics_Cost", "mean"),
            delayed=("Shipment_Status", lambda s: int((s == "Delayed").sum())),
        )
        .reset_index()
        .sort_values("shipments", ascending=False)
        .head(15)
    )
    route_perf["delay_pct"] = (route_perf["delayed"] / route_perf["shipments"] * 100).round(1)
    route_perf["avg_cost"] = route_perf["avg_cost"].round(2)

    # Warehouse breakdown
    wh_summary = (
        wm.groupby("Warehouse_Type")
        .agg(count=("Warehouse_ID", "count"), total_capacity=("Storage_Capacity", "sum"), avg_capacity=("Storage_Capacity", "mean"))
        .reset_index()
        .sort_values("total_capacity", ascending=False)
    )
    wh_summary["avg_capacity"] = wh_summary["avg_capacity"].round(0)

    # Container breakdown
    ctn_summary = (
        cm.groupby("Container_Type")
        .agg(count=("Container_ID", "count"), active=("Container_Status", lambda s: int(s.isin(["Loaded", "In Transit", "Reserved"]).sum())))
        .reset_index()
        .sort_values("count", ascending=False)
    )
    ctn_summary["utilization_pct"] = (ctn_summary["active"] / ctn_summary["count"] * 100).round(1)

    # Customer type breakdown
    cust_perf = (
        df.merge(cust[["Customer_ID", "Customer_Type"]], on="Customer_ID", how="left")
        .groupby("Customer_Type")
        .agg(shipments=("Shipment_ID", "count"), total_cost=("Total_Logistics_Cost", "sum"), avg_cost=("Total_Logistics_Cost", "mean"))
        .reset_index()
        .sort_values("shipments", ascending=False)
    )
    cust_perf["total_cost"] = cust_perf["total_cost"].round(2)
    cust_perf["avg_cost"] = cust_perf["avg_cost"].round(2)

    summary = {
        "kpis": {
            "total_shipments": total_shipments,
            "delivered_shipments": delivered_count,
            "delayed_shipments": delayed_count,
            "in_transit_shipments": in_transit_count,
            "booked_shipments": booked_count,
            "cancelled_shipments": cancelled_count,
            "on_time_delivery_pct": on_time_pct,
            "shipment_delay_pct": shipment_delay_pct,
            "avg_transit_days": avg_transit_days,
            "port_congestion_pct": port_congestion_pct,
            "container_utilization_pct": container_util_pct,
            "total_warehouse_capacity_teu_sqft": total_wh_capacity,
            "warehouse_count": int(len(wm)),
            "carrier_sla_compliance_pct": carrier_sla_pct,
            "avg_transport_cost_per_shipment": avg_transport_cost,
            "avg_warehouse_cost_per_shipment": avg_warehouse_cost,
            "avg_customs_cost_per_shipment": avg_customs_cost,
            "avg_total_cost_per_shipment": avg_total_cost,
            "total_logistics_cost": total_logistics_cost,
            "total_transport_cost": round(float(df["Transportation_Cost"].sum()), 2),
            "total_warehouse_cost": round(float(df["Warehouse_Cost"].sum()), 2),
            "total_customs_cost": round(float(df["Customs_Cost"].sum()), 2),
            "avg_customs_clearance_days": avg_clearance_days,
            "delivery_success_rate_pct": delivery_success_pct,
        },
        "data_quality": dq_log,
        "unmapped_port_codes": unmapped_ports,
        "monthly_trend": monthly.to_dict(orient="records"),
        "status_breakdown": status_breakdown.to_dict(orient="records"),
        "customs_breakdown": customs_breakdown.to_dict(orient="records"),
        "carrier_performance": carrier_perf.drop(columns=["on_time"]).to_dict(orient="records"),
        "port_performance": port_perf.to_dict(orient="records"),
        "top_routes": route_perf.to_dict(orient="records"),
        "warehouse_summary": wh_summary.to_dict(orient="records"),
        "container_summary": ctn_summary.to_dict(orient="records"),
        "customer_type_summary": cust_perf.to_dict(orient="records"),
    }
    return summary


def save_cleaned_excel_and_sqlite(cleaned):
    # Save cleaned Excel files
    for name, df in cleaned.items():
        out_xlsx = CLEAN_DIR / f"{name}_Cleaned.xlsx"
        df.to_excel(out_xlsx, index=False)

    # Save SQLite DB
    db_path = SQL_DIR / "oceanlink_logistics.db"
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    try:
        for name, df in cleaned.items():
            df_sql = df.copy()

            # Convert all pandas datetime columns to ISO date strings for SQLite.
            for col in df_sql.columns:
                if pd.api.types.is_datetime64_any_dtype(df_sql[col]):
                    df_sql[col] = df_sql[col].dt.strftime("%Y-%m-%d")

            df_sql.to_sql(name, conn, if_exists="replace", index=False)
        conn.commit()
    finally:
        conn.close()

    return db_path


if __name__ == "__main__":
    raw = load_raw_tables()
    cleaned, dq_log, unmapped_ports = clean_all(raw)
    summary = compute_kpis_and_aggregates(cleaned, dq_log, unmapped_ports)
    db_path = save_cleaned_excel_and_sqlite(cleaned)

    with open(INTERMEDIATE_DIR / "kpi_summary.json", "w") as f:
        json.dump(summary, f, indent=2)

    print("KPI Summary:")
    print(json.dumps(summary["kpis"], indent=2))
    print("\nData Quality Summary:")
    for item in dq_log:
        print(f"  {item['table']}: {item['raw_rows']} -> {item['clean_rows']} (removed {item['duplicates_removed']})")
    print(f"\nSQLite DB saved to: {db_path}")
