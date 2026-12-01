USE OceanLink_Logistics_SQL;
GO

-- Query 8: Destination Port Performance Analysis

SELECT
    s.Destination_Port_ID,
    p.Port_Name,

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
INNER JOIN dbo.Port_Master p
    ON s.Destination_Port_ID = p.Port_ID

GROUP BY
    s.Destination_Port_ID,
    p.Port_Name

ORDER BY
    Average_Delay_Days DESC;