USE OceanLink_Logistics_SQL;
GO

-- Customer Shipment Analysis

SELECT
    c.Customer_ID,
    c.Customer_Name,
    COUNT(s.Shipment_ID) AS Total_Shipments,

    SUM(
        CASE
            WHEN s.Actual_Delivery_Date IS NOT NULL
            THEN 1 ELSE 0
        END
    ) AS Completed_Shipments,

    SUM(
        CASE
            WHEN s.Actual_Delivery_Date > s.Expected_Delivery_Date
            THEN 1 ELSE 0
        END
    ) AS Late_Shipments,

    CAST(
        AVG(
            CASE
                WHEN s.Actual_Delivery_Date IS NOT NULL
                THEN DATEDIFF(
                    DAY,
                    s.Expected_Delivery_Date,
                    s.Actual_Delivery_Date
                ) * 1.0
            END
        ) AS DECIMAL(10,2)
    ) AS Average_Delay_Days

FROM dbo.Customer_Master c
INNER JOIN dbo.Shipment_Details s
    ON c.Customer_ID = s.Customer_ID

GROUP BY
    c.Customer_ID,
    c.Customer_Name

ORDER BY Total_Shipments DESC;