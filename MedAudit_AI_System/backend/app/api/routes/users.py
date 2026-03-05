from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.database.session import get_db
from app.models.user import User, UserRole
from app.models.bill import Bill
from app.models.analysis import AnalysisResult
from app.api.routes.auth import get_current_user

# ── Users ────────────────────────────────────────────────────────────────────
router = APIRouter()


@router.get("/profile")
async def get_profile(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role.value,
        "abha_id": current_user.abha_id,
        "created_at": current_user.created_at.isoformat(),
    }


@router.get("/stats")
async def get_user_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Total bills
    bill_count = (await db.execute(
        select(func.count(Bill.id)).where(Bill.user_id == current_user.id)
    )).scalar()

    # Analyzed bills
    analyzed_count = (await db.execute(
        select(func.count(Bill.id)).where(Bill.user_id == current_user.id, Bill.analyzed == True)
    )).scalar()

    # High risk bills
    high_risk_count = (await db.execute(
        select(func.count(AnalysisResult.id)).where(
            AnalysisResult.user_id == current_user.id,
            AnalysisResult.risk_level.in_(["high", "critical"])
        )
    )).scalar()

    # Total savings
    total_savings = (await db.execute(
        select(func.sum(AnalysisResult.total_overcharge_inr)).where(
            AnalysisResult.user_id == current_user.id
        )
    )).scalar() or 0

    return {
        "total_bills": bill_count,
        "analyzed_bills": analyzed_count,
        "high_risk_bills": high_risk_count,
        "total_savings_inr": round(float(total_savings), 2),
    }
