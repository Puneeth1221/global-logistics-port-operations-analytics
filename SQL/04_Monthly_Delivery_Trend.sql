USE OceanLink_Logistics_SQL;
GO

SELECT
    YEAR(Shipment_Date) AS Shipment_Year,
    MONTH(Shipment_Date) AS Shipment_Month,
    COUNT(*) AS Total_Shipments,

    SUM(CASE
        WHEN Actual_Delivery_Date IS NOT NULL
        THEN 1 ELSE 0
    END) AS Completed_Shipments,

    SUM(CASE
        WHEN Actual_Delivery_Date > Expected_Delivery_Date
        THEN 1 ELSE 0
    END) AS Late_Shipments,

    CAST(
        100.0 * SUM(CASE
            WHEN Actual_Delivery_Date > Expected_Delivery_Date
            THEN 1 ELSE 0
        END)
        / NULLIF(COUNT(Actual_Delivery_Date), 0)
        AS DECIMAL(5,2)
    ) AS Late_Percentage

FROM dbo.Shipment_Details
WHERE Shipment_Date IS NOT NULL

GROUP BY
    YEAR(Shipment_Date),
    MONTH(Shipment_Date)

ORDER BY
    Shipment_Year,
    Shipment_Month;;