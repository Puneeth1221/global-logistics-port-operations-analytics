USE OceanLink_Logistics_SQL;
GO

-- Query 7: Carrier Performance Analysis

SELECT
    c.Carrier_ID,
    c.Carrier_Name,

    COUNT(s.Shipment_ID) AS Total_Shipments,

    SUM(CASE
        WHEN s.Actual_Delivery_Date IS NOT NULL
        THEN 1 ELSE 0
    END) AS Completed_Shipments,

    SUM(CASE
        WHEN s.Actual_Delivery_Date > s.Expected_Delivery_Date
        THEN 1 ELSE 0
    END) AS Late_Shipments,

    CAST(AVG(CASE
        WHEN s.Actual_Delivery_Date IS NOT NULL
        THEN DATEDIFF(
            DAY,
            s.Expected_Delivery_Date,
            s.Actual_Delivery_Date
        ) * 1.0
    END) AS DECIMAL(10,2)) AS Average_Delay_Days

FROM dbo.Shipment_Details s
INNER JOIN dbo.Carrier_Master c
    ON s.Carrier_ID = c.Carrier_ID

GROUP BY
    c.Carrier_ID,
    c.Carrier_Name

ORDER BY
    Average_Delay_Days DESC;