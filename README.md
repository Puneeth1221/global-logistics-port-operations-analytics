# Global Logistics & Port Operations Analytics

An end-to-end data analytics project exploring shipment performance, carrier operations, logistics costs, port activity, and customs clearance.

## Project overview

This project analyses logistics and port operations data to identify delivery-performance patterns, compare carrier delays, understand logistics expenditure, and review customs-clearance statuses.

## Tools and technologies

- Microsoft Excel — initial data inspection and organisation
- Python and Pandas — data preparation, cleaning, and exploratory data analysis
- SQL Server — relational data storage and analytical queries
- Power BI — interactive dashboards
- Tableau — visual analysis and dashboarding

## Project workflow

1. Inspect the source datasets.
2. Prepare and clean the data with Python and Pandas.
3. Load structured data into SQL Server.
4. Run SQL queries to answer operational questions.
5. Build dashboards in Power BI and Tableau.
6. Communicate findings and recommendations.

## Dataset scope

The project uses 10 related datasets covering shipment details, customers, carriers, ports, containers, vessels, delivery tracking, cost analysis, customs clearance, and warehouse information.

## Selected findings

- 20,000 shipment records were analysed.
- 12,967 shipments had actual delivery dates.
- 8,219 completed shipments were late (63.38% of completed shipments).
- Average delivery delay among completed shipments was 2.12 days.
- Customs costs represented approximately 76.5% of recorded logistics costs.

**Metric note:** The late-delivery rate is calculated using completed shipments with actual delivery dates as the denominator, not all 20,000 records. The source data did not specify a currency for cost values.

## Repository structure

- `Python/` — Python scripts and Jupyter notebooks
- `SQL/` — SQL Server setup and analytical queries
- `PowerBI/` — Power BI report file and screenshots
- `Tableau/` — Tableau packaged workbook and screenshots
- `Documentation/` — project documentation
- `Presentation/` — project presentation

## How to explore

Start with the Python notebook for data preparation and EDA, then review the SQL queries and dashboard folders for the analysis outputs.

## Notes

This repository documents a training project. Dataset files and derived materials are shared with the permission you have indicated. Please contact the repository owner before reusing project materials.
