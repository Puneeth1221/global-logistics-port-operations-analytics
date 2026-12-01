USE OceanLink_Logistics_SQL;
GO

-- Query 5: Logistics Cost Analysis

SELECT
    COUNT(*) AS Total_Shipments,

    CAST(SUM(Total_Logistics_Cost)
        AS DECIMAL(18,2)) AS Total_Logistics_Spend,

    CAST(AVG(Total_Logistics_Cost)
        AS DECIMAL(18,2)) AS Average_Logistics_Cost,

    CAST(SUM(Transportation_Cost)
        AS DECIMAL(18,2)) AS Total_Transportation_Cost,

    CAST(SUM(Warehouse_Cost)
        AS DECIMAL(18,2)) AS Total_Warehouse_Cost,

    CAST(SUM(Customs_Cost)
        AS DECIMAL(18,2)) AS Total_Customs_Cost

FROM dbo.Cost_Analysis;