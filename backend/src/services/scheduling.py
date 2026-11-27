from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from src.business.algorithm import references
from src.business.composition import COMPONENTS
from src.business.scheduling import schedule
from src.config.settings import Session
from src.constants.workflow import Stage
from src.models.dataset import Dataset
from src.models.plan import Confirmation, Plan
from src.models.stock import Stock
from src.schemas.resources import confirmation_view, plan_view, stock_view
from src.services import runs
from src.services.audit import record

TOLERANCE = {"min": 0.1, "max": 5.0, "default": 0.5}


def _column(key):
    return key.removesuffix("_g")


def _locked_stock(db):
    stock = db.scalar(select(Stock).where(Stock.id == "main").with_for_update())
    if stock is None:
        stock = Stock(id="main", updated_by="system")
        db.add(stock)
        db.flush()
    return stock


def _run_confirmations(db, run_id):
    return list(db.scalars(select(Confirmation).where(Confirmation.run_id == run_id)))


def stock_details():
    with Session() as db:
        return stock_view(db.get(Stock, "main"))


def set_stock(body, actor):
    with Session.begin() as db:
        stock = _locked_stock(db)
        for key, _ in COMPONENTS:
            setattr(stock, _column(key), getattr(body, _column(key)))
        stock.updated_by = actor
        record(db, actor, "stock_updated", stock.id)
        return stock_view(stock)


def plan_details(run_id):
    with Session() as db:
        run = runs.require(db, run_id)
        plan = db.scalar(
            select(Plan).where(Plan.run_id == run.id).order_by(Plan.version.desc()).limit(1)
        )
        return {
            "stock": stock_view(db.get(Stock, "main")),
            "tolerance": TOLERANCE,
            "plan": plan_view(plan, _run_confirmations(db, run.id)) if plan else None,
        }


def _deviation_pp(grams, total, parts):
    return round(max(abs(gram / total - part) * 100 for gram, part in zip(grams, parts)), 4)


def create_plan(run_id, body, actor):
    with Session.begin() as db:
        run = runs.require(db, run_id)
        if run.status != Stage.SUCCEEDED.value:
            raise HTTPException(409, "计算成功后才能排单。")
        stock = _locked_stock(db)
        dataset = db.get(Dataset, run.dataset_id)
        recipes = references(dataset.rows, run.parameter)
        confirmed = {row.sample_id: row for row in _run_confirmations(db, run.id)}
        available = [getattr(stock, _column(key)) for key, _ in COMPONENTS]
        orders = [
            (sample_id, grams, parts)
            for sample_id, (grams, parts) in sorted(recipes.items())
            if sample_id not in confirmed
        ]
        outcome = schedule(orders, available, body.tolerance)
        allocations = {}
        deviation = outcome["deviation"]
        for sample_id, grams4 in outcome["started"].items():
            total, parts = recipes[sample_id]
            allocations[sample_id] = {
                "grams": grams4,
                "deviation_pp": _deviation_pp(grams4, total, parts),
            }
        for sample_id, confirmation in confirmed.items():
            total, parts = recipes[sample_id]
            allocations[sample_id] = {
                "grams": list(confirmation.grams),
                "deviation_pp": _deviation_pp(confirmation.grams, total, parts),
            }
            deviation += sum(
                abs(gram - part * total) for gram, part in zip(confirmation.grams, parts)
            )
        version = db.scalar(select(func.max(Plan.version)).where(Plan.run_id == run.id)) or 0
        notes = [
            "排单先保证可开工的单数最多，再取四色总偏差最小的整克配比。",
            f"每单四色合计称足指定克数，各色与参考中心的偏差不超过 ±{body.tolerance} 个百分点。",
            "已确认的领料在重算时照留；请以最新排单为准确认，配方变化需重新确认。",
        ]
        if not outcome["exact"]:
            notes.append("待排批次过多，本次排单使用贪心近似，未精确枚举。")
        plan = Plan(
            run_id=run.id, version=version + 1, tolerance=body.tolerance,
            allocations=allocations, deferred=outcome["deferred"],
            deviation=round(deviation, 4), notes=notes, actor=actor,
        )
        db.add(plan)
        db.flush()
        record(db, actor, "plan_created", plan.id)
        return plan_view(plan, _run_confirmations(db, run.id))


def confirm(plan_id, body, actor):
    key = body.request_key or f"{plan_id}:{body.sample_id}:{body.line}"
    try:
        with Session.begin() as db:
            plan = db.get(Plan, plan_id)
            if plan is None:
                raise HTTPException(404, "排单不存在。")
            existing = db.scalar(select(Confirmation).where(Confirmation.request_key == key))
            if existing is not None:
                return confirmation_view(existing, duplicate=True)
            stock = _locked_stock(db)
            latest = db.scalar(select(func.max(Plan.version)).where(Plan.run_id == plan.run_id))
            if plan.version != latest:
                raise HTTPException(409, "排单已更新，配方可能变化，请按最新排单重新确认。")
            entry = plan.allocations.get(body.sample_id)
            if entry is None:
                raise HTTPException(422, "该批次不在此排单中。")
            taken = db.scalar(
                select(Confirmation).where(
                    Confirmation.run_id == plan.run_id, Confirmation.sample_id == body.sample_id
                )
            )
            if taken is not None:
                raise HTTPException(409, f"该单已由 {taken.line} 号线确认领料。")
            grams = entry["grams"]
            for (component, label), need in zip(COMPONENTS, grams):
                have = getattr(stock, _column(component))
                if have < need:
                    raise HTTPException(409, f"{label}余料不足（需 {need} g，余 {have} g），请重算排单。")
            for (component, _), need in zip(COMPONENTS, grams):
                column = _column(component)
                setattr(stock, column, getattr(stock, column) - need)
            stock.updated_by = actor
            confirmation = Confirmation(
                plan_id=plan.id, run_id=plan.run_id, line=body.line,
                sample_id=body.sample_id, grams=grams, request_key=key, actor=actor,
            )
            db.add(confirmation)
            db.flush()
            record(db, actor, "pickup_confirmed", confirmation.id)
            return confirmation_view(confirmation)
    except IntegrityError:
        pass
    with Session() as db:
        existing = db.scalar(select(Confirmation).where(Confirmation.request_key == key))
        if existing is not None:
            return confirmation_view(existing, duplicate=True)
    raise HTTPException(409, "该单已由其他产线确认领料，请刷新查看。")
