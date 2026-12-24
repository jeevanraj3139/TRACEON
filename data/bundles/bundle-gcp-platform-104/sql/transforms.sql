-- Model: dw.fact_deliveries (mart_deliveries.sql)
INSERT INTO dw.fact_deliveries (delivery_id, shipment_id, carrier_code, cost_per_kg, sla_met, delivered_at)
SELECT
    CONCAT(s.shipment_id, '-', s.hub_id) AS delivery_id,
    s.shipment_id,
    s.carrier_code,
    SAFE_DIVIDE(CAST(s.declared_value_usd AS FLOAT64), s.weight_kg) AS cost_per_kg,
    TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), s.event_ts, HOUR) <= 24 AS sla_met,
    s.event_ts AS delivered_at
FROM raw.shipments_events s
WHERE s.event_ts >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR);
