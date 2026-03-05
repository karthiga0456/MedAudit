from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.database.session import get_db
from app.models.user import User, UserRole
from app.models.bill import Bill
from app.models.analysis import AnalysisResult
from app.api.routes.auth import get_current_user

router = APIRouter()


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


@router.get("/stats")
async def platform_stats(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    user_count = (await db.execute(select(func.count(User.id)))).scalar()
    bill_count = (await db.execute(select(func.count(Bill.id)))).scalar()
    analysis_count = (await db.execute(select(func.count(AnalysisResult.id)))).scalar()
    avg_risk = (await db.execute(select(func.avg(AnalysisResult.final_risk_score)))).scalar() or 0
    total_overcharge = (await db.execute(select(func.sum(AnalysisResult.total_overcharge_inr)))).scalar() or 0

    return {
        "total_users": user_count,
        "total_bills": bill_count,
        "total_analyses": analysis_count,
        "avg_risk_score": round(float(avg_risk), 4),
        "total_overcharge_detected_inr": round(float(total_overcharge), 2),
    }


@router.get("/fraud-network")
async def fraud_network(_: User = Depends(require_admin)):
    """
    Returns graph data for the D3 FraudNetwork visualisation.
    In production this would be computed from aggregated AnalysisResult data.
    """
    nodes = [
        {"id": "1", "name": "Apollo Hospital", "city": "Delhi", "state": "Delhi", "fraud_risk_score": 0.80, "fraud_incident_count": 12, "tier": "tier1"},
        {"id": "2", "name": "Fortis Healthcare", "city": "Mumbai", "state": "Maharashtra", "fraud_risk_score": 0.40, "fraud_incident_count": 5, "tier": "tier1"},
        {"id": "3", "name": "Medanta", "city": "Gurugram", "state": "Haryana", "fraud_risk_score": 0.90, "fraud_incident_count": 18, "tier": "tier1"},
        {"id": "4", "name": "City Clinic", "city": "Delhi", "state": "Delhi", "fraud_risk_score": 0.60, "fraud_incident_count": 7, "tier": "tier2"},
        {"id": "5", "name": "Max Hospital", "city": "Mumbai", "state": "Maharashtra", "fraud_risk_score": 0.30, "fraud_incident_count": 2, "tier": "tier1"},
        {"id": "6", "name": "Kokilaben", "city": "Mumbai", "state": "Maharashtra", "fraud_risk_score": 0.50, "fraud_incident_count": 6, "tier": "tier1"},
        {"id": "7", "name": "Narayana Health", "city": "Bangalore", "state": "Karnataka", "fraud_risk_score": 0.20, "fraud_incident_count": 1, "tier": "tier2"},
        {"id": "8", "name": "District Hospital", "city": "Delhi", "state": "Delhi", "fraud_risk_score": 0.85, "fraud_incident_count": 15, "tier": "tier3"},
    ]
    edges = [
        {"source": "1", "target": "3", "type": "shared_city_risk", "weight": 0.85},
        {"source": "1", "target": "4", "type": "shared_city_risk", "weight": 0.70},
        {"source": "3", "target": "8", "type": "shared_city_risk", "weight": 0.87},
        {"source": "2", "target": "5", "type": "shared_city_risk", "weight": 0.35},
        {"source": "2", "target": "6", "type": "shared_city_risk", "weight": 0.45},
        {"source": "4", "target": "8", "type": "shared_city_risk", "weight": 0.72},
    ]
    return {"nodes": nodes, "edges": edges}


@router.get("/hospital-pricing")
async def hospital_pricing(_: User = Depends(require_admin)):
    return {
        "benchmarks": [
            {"procedure": "MRI Scan", "cghs_rate": 3000, "avg_private": 5500, "max_recorded": 12000},
            {"procedure": "Angioplasty", "cghs_rate": 40000, "avg_private": 120000, "max_recorded": 280000},
            {"procedure": "Knee Replacement", "cghs_rate": 80000, "avg_private": 160000, "max_recorded": 350000},
            {"procedure": "Appendectomy", "cghs_rate": 8700, "avg_private": 45000, "max_recorded": 95000},
            {"procedure": "Cataract Surgery", "cghs_rate": 6000, "avg_private": 12000, "max_recorded": 40000},
            {"procedure": "Dialysis (per session)", "cghs_rate": 1200, "avg_private": 1800, "max_recorded": 5000},
        ]
    }
