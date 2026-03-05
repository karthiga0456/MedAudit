#!/usr/bin/env python3
"""
seed_admin.py
Creates an admin user and optionally trains the XGBoost model.

Usage:
    python scripts/seed_admin.py
    python scripts/seed_admin.py --train-model
"""
import asyncio
import sys
import os
import argparse

# Add project root and backend to Python path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_PATH = os.path.join(PROJECT_ROOT, "backend")

sys.path.insert(0, PROJECT_ROOT)
sys.path.insert(0, BACKEND_PATH)


async def create_admin():
    os.environ.setdefault(
        "DATABASE_URL",
        "sqlite+aiosqlite:///./medical_bill_analyzer.db",
    )
    from app.database.session import init_db, AsyncSessionLocal
    from app.models.user import User, UserRole
    from app.services.auth_service import hash_password
    from sqlalchemy import select

    await init_db()

    async with AsyncSessionLocal() as db:
        existing = await db.execute(select(User).where(User.email == "admin@medaudit.ai"))
        if existing.scalar_one_or_none():
            print("Admin user already exists: admin@medaudit.ai")
            return

        admin = User(
            email="admin@medaudit.ai",
            hashed_password=hash_password("Admin@123"),
            full_name="System Administrator",
            role=UserRole.admin,
        )
        db.add(admin)
        await db.commit()
        print("✅ Admin user created:")
        print("   Email:    admin@medaudit.ai")
        print("   Password: Admin@123")
        print("   ⚠️  Change the password after first login!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-model", action="store_true", help="Also train XGBoost model")
    args = parser.parse_args()

    asyncio.run(create_admin())

    if args.train_model:
        print("\n🤖 Training XGBoost fraud detection model...")
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
        from app.services.training_data import train_and_save
        metrics = train_and_save()
        print(f"✅ Model trained — AUC: {metrics['auc']}, F1: {metrics['f1']}")
