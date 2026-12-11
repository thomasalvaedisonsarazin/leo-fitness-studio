from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.exceptions import ConflictError, NotFoundError
from app.models import Plan
from app.schemas import PlanIn, PlanOut

router = APIRouter(prefix="/api/plans", tags=["plans"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=list[PlanOut])
def list_plans(db: Session = Depends(get_db)) -> list[Plan]:
    return list(db.scalars(select(Plan).order_by(Plan.is_active.desc(), Plan.duration_days)))


@router.post("", response_model=PlanOut, status_code=201, dependencies=[Depends(require_admin)])
def create_plan(body: PlanIn, db: Session = Depends(get_db)) -> Plan:
    if db.scalar(select(Plan).where(Plan.name == body.name)):
        raise ConflictError("A plan with this name already exists")
    p = Plan(**body.model_dump())
    db.add(p)
    db.commit()
    return p


@router.put("/{plan_id}", response_model=PlanOut, dependencies=[Depends(require_admin)])
def update_plan(plan_id: int, body: PlanIn, db: Session = Depends(get_db)) -> Plan:
    p = db.get(Plan, plan_id)
    if p is None:
        raise NotFoundError("Plan")
    clash = db.scalar(select(Plan).where(Plan.name == body.name, Plan.id != plan_id))
    if clash:
        raise ConflictError("A plan with this name already exists")
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    db.commit()
    return p
