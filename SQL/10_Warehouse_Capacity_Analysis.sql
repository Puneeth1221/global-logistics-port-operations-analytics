USE OceanLink_Logistics_SQL;
GO

-- Warehouse Capacity Analysis

SELECT
    Warehouse_ID,
    Warehouse_Name,
    Warehouse_Location,
    Warehouse_Type,
    Storage_Capacity
FROM dbo.Warehouse_Master
ORDER BY Storage_Capacity DESC;