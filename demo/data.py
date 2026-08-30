"""Pure sample data for GridViewSpec demo showcases.

All data is static and in-memory to keep the demo self-contained and minimal.
In a real host you would query ORM / services here (inside the loader).
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

# ---------------------------------------------------------------------------
# 1. Baseline Products & Sales (Maintained for backwards-compat & minimal tests)
# ---------------------------------------------------------------------------

SAMPLE_PRODUCTS: tuple[dict[str, Any], ...] = (
    {"sku": "A-100", "name": "Wireless Mouse", "category": "Accessories", "stock": 45, "price": 29.99, "updated": "2026-06-20"},
    {"sku": "B-220", "name": "USB-C Hub", "category": "Accessories", "stock": 12, "price": 49.50, "updated": "2026-06-18"},
    {"sku": "C-301", "name": "Mechanical Keyboard", "category": "Peripherals", "stock": 0, "price": 89.00, "updated": "2026-06-10"},
    {"sku": "D-410", "name": "27\" Monitor", "category": "Displays", "stock": 7, "price": 299.99, "updated": "2026-06-22"},
    {"sku": "E-550", "name": "Laptop Stand", "category": "Accessories", "stock": 33, "price": 34.95, "updated": "2026-06-15"},
    {"sku": "F-660", "name": "Webcam 1080p", "category": "Peripherals", "stock": 19, "price": 59.00, "updated": "2026-06-21"},
)

SAMPLE_SALES: tuple[dict[str, Any], ...] = (
    {"id": 1, "date": "2026-06-01", "region": "West", "product": "Mouse", "qty": 12, "amount": 359.88, "status": "shipped"},
    {"id": 2, "date": "2026-06-02", "region": "East", "product": "Hub", "qty": 5, "amount": 247.50, "status": "shipped"},
    {"id": 3, "date": "2026-06-03", "region": "West", "product": "Keyboard", "qty": 3, "amount": 267.00, "status": "pending"},
    {"id": 4, "date": "2026-06-04", "region": "South", "product": "Monitor", "qty": 2, "amount": 599.98, "status": "shipped"},
    {"id": 5, "date": "2026-06-05", "region": "East", "product": "Stand", "qty": 8, "amount": 279.60, "status": "shipped"},
    {"id": 6, "date": "2026-06-06", "region": "West", "product": "Webcam", "qty": 15, "amount": 885.00, "status": "pending"},
    {"id": 7, "date": "2026-06-07", "region": "North", "product": "Mouse", "qty": 20, "amount": 599.80, "status": "shipped"},
    {"id": 8, "date": "2026-06-08", "region": "South", "product": "Hub", "qty": 4, "amount": 198.00, "status": "shipped"},
    {"id": 9, "date": "2026-06-09", "region": "East", "product": "Keyboard", "qty": 7, "amount": 623.00, "status": "shipped"},
    {"id": 10, "date": "2026-06-10", "region": "North", "product": "Monitor", "qty": 1, "amount": 299.99, "status": "pending"},
)

def get_products() -> tuple[dict[str, Any], ...]:
    """Return enough resettable rows to exercise server pagination."""
    return tuple(
        {**row, "sku": f"{row['sku']}-{batch}", "name": f"{row['name']} {batch}"}
        for batch in range(1, 4)
        for row in SAMPLE_PRODUCTS
    )

def get_sales() -> tuple[dict[str, Any], ...]:
    """Return sales rows for dashboard demo."""
    return SAMPLE_SALES

def get_grid_sales() -> tuple[dict[str, Any], ...]:
    """Return 1,000 deterministic rows for AG Grid's infinite datasource."""
    return tuple(
        {
            **SAMPLE_SALES[index % len(SAMPLE_SALES)],
            "id": index + 1,
            "date": f"2026-06-{(index % 28) + 1:02d}",
            "product": f"{SAMPLE_SALES[index % len(SAMPLE_SALES)]['product']} {index + 1}",
            "qty": SAMPLE_SALES[index % len(SAMPLE_SALES)]["qty"] + (index % 7),
            "amount": round(SAMPLE_SALES[index % len(SAMPLE_SALES)]["amount"] + index * 1.25, 2),
        }
        for index in range(1000)
    )

def group_sales_by_region(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group for chart data (computed in loader)."""
    by_region: dict[str, float] = defaultdict(float)
    for r in rows:
        by_region[r["region"]] += r["amount"]
    return [{"region": k, "revenue": round(v, 2)} for k, v in sorted(by_region.items())]


# ---------------------------------------------------------------------------
# 2. SaaS & Financial Operations Dataset
# ---------------------------------------------------------------------------

SAAS_ACCOUNTS: tuple[dict[str, Any], ...] = (
    {"account_id": "ACC-901", "company": "Stripe Technologies", "plan": "Enterprise", "mrr": 8500.0, "arr": 102000.0, "billing": "Annual", "health": "Healthy", "seats": 420, "region": "North America", "owner": "Alex Rivera", "renewal": "2027-01-15", "churn_risk": "Low"},
    {"account_id": "ACC-902", "company": "Vercel Cloud", "plan": "Enterprise", "mrr": 12400.0, "arr": 148800.0, "billing": "Annual", "health": "Healthy", "seats": 650, "region": "North America", "owner": "Sarah Chen", "renewal": "2026-11-30", "churn_risk": "Low"},
    {"account_id": "ACC-903", "company": "Supabase Labs", "plan": "Pro", "mrr": 2400.0, "arr": 28800.0, "billing": "Monthly", "health": "Healthy", "seats": 85, "region": "Europe", "owner": "Lucas Meyer", "renewal": "2026-09-01", "churn_risk": "Low"},
    {"account_id": "ACC-904", "company": "Fintech Alpha", "plan": "Enterprise", "mrr": 9200.0, "arr": 110400.0, "billing": "Annual", "health": "Warning", "seats": 310, "region": "Europe", "owner": "Sarah Chen", "renewal": "2026-10-15", "churn_risk": "Medium"},
    {"account_id": "ACC-905", "company": "PostHog Analytics", "plan": "Pro", "mrr": 3100.0, "arr": 37200.0, "billing": "Annual", "health": "Healthy", "seats": 120, "region": "Europe", "owner": "Lucas Meyer", "renewal": "2027-03-01", "churn_risk": "Low"},
    {"account_id": "ACC-906", "company": "Retool Studio", "plan": "Enterprise", "mrr": 7800.0, "arr": 93600.0, "billing": "Annual", "health": "Healthy", "seats": 290, "region": "North America", "owner": "Alex Rivera", "renewal": "2026-12-01", "churn_risk": "Low"},
    {"account_id": "ACC-907", "company": "Linear Sync", "plan": "Pro", "mrr": 1850.0, "arr": 22200.0, "billing": "Monthly", "health": "Healthy", "seats": 64, "region": "Europe", "owner": "Emma Watson", "renewal": "2026-09-15", "churn_risk": "Low"},
    {"account_id": "ACC-908", "company": "Figma Systems", "plan": "Enterprise", "mrr": 15600.0, "arr": 187200.0, "billing": "Annual", "health": "Healthy", "seats": 820, "region": "North America", "owner": "Alex Rivera", "renewal": "2027-04-10", "churn_risk": "Low"},
    {"account_id": "ACC-909", "company": "Raycast Hub", "plan": "Starter", "mrr": 490.0, "arr": 5880.0, "billing": "Monthly", "health": "At Risk", "seats": 18, "region": "Europe", "owner": "Emma Watson", "renewal": "2026-09-05", "churn_risk": "High"},
    {"account_id": "ACC-910", "company": "Canva Global", "plan": "Enterprise", "mrr": 11200.0, "arr": 134400.0, "billing": "Annual", "health": "Healthy", "seats": 580, "region": "Asia-Pacific", "owner": "Kenji Sato", "renewal": "2027-02-20", "churn_risk": "Low"},
    {"account_id": "ACC-911", "company": "Notion Workspace", "plan": "Enterprise", "mrr": 13900.0, "arr": 166800.0, "billing": "Annual", "health": "Warning", "seats": 710, "region": "North America", "owner": "Sarah Chen", "renewal": "2026-10-01", "churn_risk": "Medium"},
    {"account_id": "ACC-912", "company": "Zapier Automate", "plan": "Pro", "mrr": 2950.0, "arr": 35400.0, "billing": "Annual", "health": "Healthy", "seats": 140, "region": "North America", "owner": "Lucas Meyer", "renewal": "2026-11-15", "churn_risk": "Low"},
    {"account_id": "ACC-913", "company": "Miro Whiteboard", "plan": "Pro", "mrr": 3400.0, "arr": 40800.0, "billing": "Monthly", "health": "Healthy", "seats": 165, "region": "Europe", "owner": "Emma Watson", "renewal": "2026-09-20", "churn_risk": "Low"},
    {"account_id": "ACC-914", "company": "Grammarly AI", "plan": "Enterprise", "mrr": 8900.0, "arr": 106800.0, "billing": "Annual", "health": "Healthy", "seats": 440, "region": "North America", "owner": "Sarah Chen", "renewal": "2027-05-01", "churn_risk": "Low"},
    {"account_id": "ACC-915", "company": "Loom Video", "plan": "Starter", "mrr": 650.0, "arr": 7800.0, "billing": "Monthly", "health": "At Risk", "seats": 25, "region": "North America", "owner": "Emma Watson", "renewal": "2026-09-10", "churn_risk": "High"},
)

def get_saas_accounts() -> tuple[dict[str, Any], ...]:
    return SAAS_ACCOUNTS


# ---------------------------------------------------------------------------
# 3. Cloud Infrastructure & Fleet Dataset
# ---------------------------------------------------------------------------

SERVER_FLEET: tuple[dict[str, Any], ...] = (
    {"node_id": "srv-us-east-01", "hostname": "edge-gw-01.us-east", "env": "Production", "role": "API Gateway", "status": "healthy", "cpu": 42.5, "ram": 58.2, "disk": 34.0, "latency_ms": 12, "region": "us-east-1", "uptime_days": 184},
    {"node_id": "srv-us-east-02", "hostname": "edge-gw-02.us-east", "env": "Production", "role": "API Gateway", "status": "healthy", "cpu": 38.1, "ram": 55.4, "disk": 34.2, "latency_ms": 14, "region": "us-east-1", "uptime_days": 184},
    {"node_id": "srv-us-east-03", "hostname": "pg-primary-01.us-east", "env": "Production", "role": "PostgreSQL Leader", "status": "degraded", "cpu": 89.4, "ram": 91.8, "disk": 78.4, "latency_ms": 48, "region": "us-east-1", "uptime_days": 92},
    {"node_id": "srv-us-east-04", "hostname": "pg-replica-01.us-east", "env": "Production", "role": "PostgreSQL Follower", "status": "healthy", "cpu": 32.0, "ram": 64.0, "disk": 78.1, "latency_ms": 15, "region": "us-east-1", "uptime_days": 92},
    {"node_id": "srv-eu-west-01", "hostname": "edge-gw-01.eu-west", "env": "Production", "role": "API Gateway", "status": "healthy", "cpu": 45.2, "ram": 61.0, "disk": 28.5, "latency_ms": 18, "region": "eu-central-1", "uptime_days": 210},
    {"node_id": "srv-eu-west-02", "hostname": "redis-cluster-01.eu", "env": "Production", "role": "Redis Cache", "status": "healthy", "cpu": 22.8, "ram": 74.5, "disk": 19.0, "latency_ms": 6, "region": "eu-central-1", "uptime_days": 340},
    {"node_id": "srv-eu-west-03", "hostname": "worker-ml-01.eu", "env": "Production", "role": "ML Inference", "status": "critical", "cpu": 98.6, "ram": 96.2, "disk": 88.0, "latency_ms": 230, "region": "eu-central-1", "uptime_days": 14},
    {"node_id": "srv-ap-east-01", "hostname": "edge-gw-01.ap-east", "env": "Production", "role": "API Gateway", "status": "healthy", "cpu": 29.4, "ram": 48.0, "disk": 22.0, "latency_ms": 22, "region": "ap-northeast-1", "uptime_days": 115},
    {"node_id": "srv-stg-01", "hostname": "api-stage-01.global", "env": "Staging", "role": "App Server", "status": "healthy", "cpu": 18.2, "ram": 42.0, "disk": 45.0, "latency_ms": 35, "region": "us-east-1", "uptime_days": 42},
    {"node_id": "srv-stg-02", "hostname": "db-stage-01.global", "env": "Staging", "role": "PostgreSQL Leader", "status": "maintenance", "cpu": 5.0, "ram": 30.0, "disk": 52.0, "latency_ms": 0, "region": "us-east-1", "uptime_days": 3},
)

def get_server_fleet() -> tuple[dict[str, Any], ...]:
    return SERVER_FLEET


# ---------------------------------------------------------------------------
# 4. Clinical Registry & Healthcare Dataset
# ---------------------------------------------------------------------------

PATIENT_REGISTRY: tuple[dict[str, Any], ...] = (
    {"patient_id": "PT-1001", "site": "Johns Hopkins Medicine", "arm": "Arm A (Targeted Therapy)", "age": 58, "gender": "Female", "biomarker_level": 4.82, "status": "Active", "visit_phase": "Week 12", "adverse_event": "None"},
    {"patient_id": "PT-1002", "site": "Johns Hopkins Medicine", "arm": "Arm A (Targeted Therapy)", "age": 64, "gender": "Male", "biomarker_level": 3.15, "status": "Active", "visit_phase": "Week 12", "adverse_event": "Mild (Nausea)"},
    {"patient_id": "PT-1003", "site": "Johns Hopkins Medicine", "arm": "Arm B (Standard Care)", "age": 71, "gender": "Male", "biomarker_level": 5.90, "status": "Active", "visit_phase": "Week 8", "adverse_event": "None"},
    {"patient_id": "PT-1004", "site": "Mayo Clinic Rochester", "arm": "Arm A (Targeted Therapy)", "age": 52, "gender": "Female", "biomarker_level": 2.40, "status": "Active", "visit_phase": "Week 16", "adverse_event": "None"},
    {"patient_id": "PT-1005", "site": "Mayo Clinic Rochester", "arm": "Arm C (Placebo Control)", "age": 67, "gender": "Male", "biomarker_level": 6.80, "status": "Active", "visit_phase": "Week 8", "adverse_event": "None"},
    {"patient_id": "PT-1006", "site": "Mayo Clinic Rochester", "arm": "Arm B (Standard Care)", "age": 49, "gender": "Female", "biomarker_level": 4.10, "status": "Withdrawn", "visit_phase": "Week 4", "adverse_event": "Moderate (Rash)"},
    {"patient_id": "PT-1007", "site": "Charité Universitätsmedizin Berlin", "arm": "Arm A (Targeted Therapy)", "age": 61, "gender": "Male", "biomarker_level": 3.60, "status": "Active", "visit_phase": "Week 20", "adverse_event": "None"},
    {"patient_id": "PT-1008", "site": "Charité Universitätsmedizin Berlin", "arm": "Arm C (Placebo Control)", "age": 73, "gender": "Female", "biomarker_level": 7.20, "status": "Active", "visit_phase": "Week 12", "adverse_event": "None"},
    {"patient_id": "PT-1009", "site": "Karolinska Institutet Stockholm", "arm": "Arm A (Targeted Therapy)", "age": 45, "gender": "Female", "biomarker_level": 1.95, "status": "Completed", "visit_phase": "Week 24", "adverse_event": "None"},
    {"patient_id": "PT-1010", "site": "Karolinska Institutet Stockholm", "arm": "Arm B (Standard Care)", "age": 56, "gender": "Male", "biomarker_level": 4.45, "status": "Active", "visit_phase": "Week 16", "adverse_event": "None"},
)

def get_patient_registry() -> tuple[dict[str, Any], ...]:
    return PATIENT_REGISTRY

