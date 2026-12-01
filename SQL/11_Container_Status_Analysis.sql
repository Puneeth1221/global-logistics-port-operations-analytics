USE OceanLink_Logistics_SQL;
GO

-- Container Status Analysis

SELECT
    Container_Status,
    COUNT(*) AS Total_Containers,
    CAST(
        100.0 * COUNT(*) / SUM(COUNT(*)) OVER ()
        AS DECIMAL(5,2)
    ) AS Status_Percentage
FROM dbo.Container_Master
GROUP BY Container_Status
ORDER BY Total_Containers DESC;