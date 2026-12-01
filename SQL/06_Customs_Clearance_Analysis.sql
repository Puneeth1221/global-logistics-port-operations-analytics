USE OceanLink_Logistics_SQL;
GO

-- Query 6: Customs Clearance Analysis

SELECT
    Clearance_Status,
    COUNT(*) AS Total_Shipments,

    CAST(
        100.0 * COUNT(*) /
        SUM(COUNT(*)) OVER ()
        AS DECIMAL(5,2)
    ) AS Status_Percentage,

    CAST(SUM(Customs_Fee) AS DECIMAL(18,2))
        AS Total_Customs_Fees,

    CAST(AVG(Customs_Fee) AS DECIMAL(18,2))
        AS Average_Customs_Fee

FROM dbo.Customs_Clearance
GROUP BY Clearance_Status
ORDER BY Total_Shipments DESC;