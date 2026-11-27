from datetime import datetime, timezone


def utc(value: datetime | None):
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


def dataset_view(dataset, include_rows=False):
    item = {
        "id": dataset.id, "name": dataset.name, "count": len(dataset.rows),
        "checksum": dataset.checksum, "author": dataset.author, "created_at": utc(dataset.created_at),
    }
    if include_rows:
        item["rows"] = dataset.rows
    return item


def run_view(run, include_result=False):
    item = {
        "id": run.id, "dataset_id": run.dataset_id, "label": run.label, "parameter": run.parameter,
        "status": run.status, "error": run.error, "actor": run.actor,
        "created_at": utc(run.created_at), "started_at": utc(run.started_at),
        "finished_at": utc(run.finished_at),
    }
    if include_result:
        item["result"] = run.result
    return item


def review_view(review):
    return {
        "id": review.id, "run_id": review.run_id, "decision": review.decision,
        "samples": review.samples, "note": review.note, "reviewer": review.reviewer,
        "created_at": utc(review.created_at),
    }


def audit_view(event):
    return {"actor": event.actor, "action": event.action, "subject": event.subject, "created_at": utc(event.created_at)}


def stock_view(stock):
    if stock is None:
        return {"carbon": 0, "terra": 0, "ochre": 0, "ivory": 0, "updated_by": None, "updated_at": None}
    return {
        "carbon": stock.carbon, "terra": stock.terra, "ochre": stock.ochre, "ivory": stock.ivory,
        "updated_by": stock.updated_by, "updated_at": utc(stock.updated_at),
    }


def plan_view(plan, confirmations):
    by_sample = {confirmation.sample_id: confirmation for confirmation in confirmations}
    orders = []
    for sample_id in sorted(plan.allocations):
        entry = plan.allocations[sample_id]
        confirmation = by_sample.get(sample_id)
        orders.append({
            "sample_id": sample_id,
            "grams": entry["grams"],
            "weighing": " / ".join(str(gram) for gram in entry["grams"]),
            "deviation_pp": entry["deviation_pp"],
            "status": "confirmed" if confirmation else "pending",
            "line": confirmation.line if confirmation else None,
            "actor": confirmation.actor if confirmation else None,
        })
    return {
        "id": plan.id, "run_id": plan.run_id, "version": plan.version, "tolerance": plan.tolerance,
        "deviation": plan.deviation, "deferred": plan.deferred, "notes": plan.notes,
        "actor": plan.actor, "created_at": utc(plan.created_at), "orders": orders,
    }


def confirmation_view(confirmation, duplicate=False):
    return {
        "id": confirmation.id, "plan_id": confirmation.plan_id, "run_id": confirmation.run_id,
        "sample_id": confirmation.sample_id, "line": confirmation.line, "grams": confirmation.grams,
        "weighing": " / ".join(str(gram) for gram in confirmation.grams),
        "actor": confirmation.actor, "created_at": utc(confirmation.created_at), "duplicate": duplicate,
    }
