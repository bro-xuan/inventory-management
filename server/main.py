import math
from datetime import datetime, timedelta
from uuid import uuid4
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from pydantic import BaseModel, Field
from mock_data import inventory_items, orders, demand_forecasts, backlog_items, spending_summary, monthly_spending, category_spending, recent_transactions, purchase_orders

app = FastAPI(title="Factory Inventory Management System")

# Quarter mapping for date filtering
QUARTER_MAP = {
    'Q1-2025': ['2025-01', '2025-02', '2025-03'],
    'Q2-2025': ['2025-04', '2025-05', '2025-06'],
    'Q3-2025': ['2025-07', '2025-08', '2025-09'],
    'Q4-2025': ['2025-10', '2025-11', '2025-12']
}

def filter_by_month(items: list, month: Optional[str]) -> list:
    """Filter items by month/quarter based on order_date field"""
    if not month or month == 'all':
        return items

    if month.startswith('Q'):
        # Handle quarters
        if month in QUARTER_MAP:
            months = QUARTER_MAP[month]
            return [item for item in items if any(m in item.get('order_date', '') for m in months)]
    else:
        # Direct month match
        return [item for item in items if month in item.get('order_date', '')]

    return items

def apply_filters(items: list, warehouse: Optional[str] = None, category: Optional[str] = None,
                 status: Optional[str] = None) -> list:
    """Apply common filters to a list of items"""
    filtered = items

    if warehouse and warehouse != 'all':
        filtered = [item for item in filtered if item.get('warehouse') == warehouse]

    if category and category != 'all':
        filtered = [item for item in filtered if item.get('category', '').lower() == category.lower()]

    if status and status != 'all':
        filtered = [item for item in filtered if item.get('status', '').lower() == status.lower()]

    return filtered

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Data models
class InventoryItem(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    warehouse: str
    quantity_on_hand: int
    reorder_point: int
    unit_cost: float
    location: str
    last_updated: str

class Order(BaseModel):
    id: str
    order_number: str
    customer: str
    items: List[dict]
    status: str
    order_date: str
    expected_delivery: str
    total_value: float
    actual_delivery: Optional[str] = None
    warehouse: Optional[str] = None
    category: Optional[str] = None

class DemandForecast(BaseModel):
    id: str
    item_sku: str
    item_name: str
    current_demand: int
    forecasted_demand: int
    trend: str
    period: str
    unit_cost: Optional[float] = None
    lead_time_days: Optional[int] = None

class BacklogItem(BaseModel):
    id: str
    order_id: str
    item_sku: str
    item_name: str
    quantity_needed: int
    quantity_available: int
    days_delayed: int
    priority: str
    has_purchase_order: Optional[bool] = False

class PurchaseOrder(BaseModel):
    id: str
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    status: str
    created_date: str
    notes: Optional[str] = None

class CreatePurchaseOrderRequest(BaseModel):
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    notes: Optional[str] = None

# API endpoints
@app.get("/")
def root():
    return {"message": "Factory Inventory Management System API", "version": "1.0.0"}

@app.get("/api/inventory", response_model=List[InventoryItem])
def get_inventory(
    warehouse: Optional[str] = None,
    category: Optional[str] = None
):
    """Get all inventory items with optional filtering"""
    return apply_filters(inventory_items, warehouse, category)

@app.get("/api/inventory/{item_id}", response_model=InventoryItem)
def get_inventory_item(item_id: str):
    """Get a specific inventory item"""
    item = next((item for item in inventory_items if item["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

@app.get("/api/orders", response_model=List[Order])
def get_orders(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get all orders with optional filtering"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)
    return filtered_orders

@app.get("/api/orders/{order_id}", response_model=Order)
def get_order(order_id: str):
    """Get a specific order"""
    order = next((order for order in orders if order["id"] == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@app.get("/api/demand", response_model=List[DemandForecast])
def get_demand_forecasts():
    """Get demand forecasts"""
    return demand_forecasts

@app.get("/api/backlog", response_model=List[BacklogItem])
def get_backlog():
    """Get backlog items with purchase order status"""
    # Add has_purchase_order flag to each backlog item
    result = []
    for item in backlog_items:
        item_dict = dict(item)
        # Check if this backlog item has a purchase order
        has_po = any(po["backlog_item_id"] == item["id"] for po in purchase_orders)
        item_dict["has_purchase_order"] = has_po
        result.append(item_dict)
    return result

@app.get("/api/dashboard/summary")
def get_dashboard_summary(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get summary statistics for dashboard with optional filtering"""
    # Filter inventory
    filtered_inventory = apply_filters(inventory_items, warehouse, category)

    # Filter orders
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    total_inventory_value = sum(item["quantity_on_hand"] * item["unit_cost"] for item in filtered_inventory)
    low_stock_items = len([item for item in filtered_inventory if item["quantity_on_hand"] <= item["reorder_point"]])
    pending_orders = len([order for order in filtered_orders if order["status"] in ["Processing", "Backordered"]])
    total_backlog_items = len(backlog_items)

    return {
        "total_inventory_value": round(total_inventory_value, 2),
        "low_stock_items": low_stock_items,
        "pending_orders": pending_orders,
        "total_backlog_items": total_backlog_items,
        "total_orders_value": sum(order["total_value"] for order in filtered_orders)
    }

@app.get("/api/spending/summary")
def get_spending_summary():
    """Get spending summary statistics"""
    return spending_summary

@app.get("/api/spending/monthly")
def get_monthly_spending():
    """Get monthly spending breakdown"""
    return monthly_spending

@app.get("/api/spending/categories")
def get_category_spending():
    """Get spending by category"""
    return category_spending

@app.get("/api/spending/transactions")
def get_recent_transactions():
    """Get recent transactions"""
    return recent_transactions

def filtered_report_orders(warehouse, category, status, month) -> list:
    """Orders after applying the same global filters the other pages use."""
    return filter_by_month(apply_filters(orders, warehouse, category, status), month)


@app.get("/api/reports/quarterly")
def get_quarterly_reports(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get quarterly performance reports with optional filtering"""
    month_to_quarter = {m: q for q, months in QUARTER_MAP.items() for m in months}
    quarters = {}

    for order in filtered_report_orders(warehouse, category, status, month):
        quarter = month_to_quarter.get(order.get('order_date', '')[:7])
        if not quarter:
            continue
        q = quarters.setdefault(quarter, {
            'quarter': quarter,
            'total_orders': 0,
            'total_revenue': 0,
            'delivered_orders': 0,
        })
        q['total_orders'] += 1
        q['total_revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            q['delivered_orders'] += 1

    result = []
    for q in quarters.values():
        q['total_revenue'] = round(q['total_revenue'], 2)
        q['avg_order_value'] = round(q['total_revenue'] / q['total_orders'], 2)
        q['fulfillment_rate'] = round(q['delivered_orders'] / q['total_orders'] * 100, 1)
        result.append(q)

    result.sort(key=lambda x: x['quarter'])
    return result


@app.get("/api/reports/monthly-trends")
def get_monthly_trends(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get month-over-month trends with optional filtering"""
    months = {}

    for order in filtered_report_orders(warehouse, category, status, month):
        order_date = order.get('order_date', '')
        if not order_date:
            continue
        key = order_date[:7]  # YYYY-MM
        m = months.setdefault(key, {'month': key, 'order_count': 0, 'revenue': 0, 'delivered_count': 0})
        m['order_count'] += 1
        m['revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            m['delivered_count'] += 1

    for m in months.values():
        m['revenue'] = round(m['revenue'], 2)
    return sorted(months.values(), key=lambda x: x['month'])


# --- Tasks ---------------------------------------------------------------------

# In-memory task list used by the Tasks modal (client/src/App.vue, TasksModal.vue).
# Field names are camelCase because that is what the client sends and renders.
tasks: List[dict] = []


class Task(BaseModel):
    id: str
    title: str
    priority: str
    dueDate: str
    status: str


class CreateTaskRequest(BaseModel):
    title: str = Field(min_length=1)
    priority: str = Field("medium", pattern="^(high|medium|low)$")
    dueDate: str


@app.get("/api/tasks", response_model=List[Task])
def get_tasks():
    """List tasks, newest first"""
    return tasks


@app.post("/api/tasks", response_model=Task, status_code=201)
def create_task(request: CreateTaskRequest):
    """Create a task"""
    # String ids so they never collide with the integer ids of the client's mock tasks.
    task = {"id": f"task-{uuid4().hex[:8]}", **request.model_dump(), "status": "pending"}
    tasks.insert(0, task)  # the client also prepends
    return task


@app.patch("/api/tasks/{task_id}", response_model=Task)
def toggle_task(task_id: str):
    """Toggle a task between pending and completed"""
    task = next((t for t in tasks if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    task["status"] = "completed" if task["status"] == "pending" else "pending"
    return task


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: str):
    """Delete a task"""
    task = next((t for t in tasks if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    tasks.remove(task)
    return {"message": "Task deleted"}


# --- Restocking ---------------------------------------------------------------

# Submitted restocking orders live in memory, like the rest of the mock data,
# so they reset whenever the server restarts.
restocking_orders: List[dict] = []

TREND_PRIORITY = {"increasing": 0, "stable": 1, "decreasing": 2}
BUDGET_STEP = 500


class RestockingOrderRequest(BaseModel):
    budget: float = Field(gt=0)


def restock_candidates() -> List[dict]:
    """Forecast items that need restocking, ranked by priority.

    Quantity needed is forecasted demand minus stock on hand. Most forecast SKUs
    are not tracked in inventory.json; for those, stock is unknown and we plan to
    cover the full forecasted demand.
    """
    stock_by_sku = {item["sku"]: item["quantity_on_hand"] for item in inventory_items}
    candidates = []
    for f in demand_forecasts:
        if f.get("unit_cost") is None:
            continue
        on_hand = stock_by_sku.get(f["item_sku"])
        needed = f["forecasted_demand"] - (on_hand or 0)
        if needed <= 0:
            continue
        growth = (f["forecasted_demand"] - f["current_demand"]) / f["current_demand"] * 100 if f["current_demand"] else 0
        candidates.append({
            "item_sku": f["item_sku"],
            "item_name": f["item_name"],
            "trend": f["trend"],
            "growth_pct": round(growth, 1),
            "quantity_on_hand": on_hand,
            "quantity_needed": needed,
            "unit_cost": f["unit_cost"],
            "lead_time_days": f.get("lead_time_days") or 0,
        })
    # Rising demand first, then fastest growth, so the budget goes where stock-outs are likeliest.
    candidates.sort(key=lambda c: (TREND_PRIORITY.get(c["trend"], 3), -c["growth_pct"]))
    return candidates


def allocate_budget(budget: float) -> dict:
    """Greedy fill: take each candidate in priority order until the budget runs out.

    The last affordable item may get a partial quantity (whole units only).
    """
    candidates = restock_candidates()
    remaining = budget
    items = []
    for c in candidates:
        if remaining < c["unit_cost"]:
            continue  # a cheaper, lower-priority item may still fit
        qty = min(c["quantity_needed"], math.floor(remaining / c["unit_cost"]))
        line_cost = round(qty * c["unit_cost"], 2)
        remaining = round(remaining - line_cost, 2)
        items.append({**c, "quantity": qty, "line_cost": line_cost, "partial": qty < c["quantity_needed"]})

    full_cost = sum(c["quantity_needed"] * c["unit_cost"] for c in candidates)
    return {
        "budget": budget,
        "max_budget": math.ceil(full_cost / BUDGET_STEP) * BUDGET_STEP,
        "total_cost": round(budget - remaining, 2),
        "remaining": remaining,
        "items": items,
        "candidate_count": len(candidates),
    }


@app.get("/api/restocking/recommendations")
def get_restocking_recommendations(budget: float = Query(0, ge=0)):
    """Recommend what to restock from the demand forecast within a budget"""
    return allocate_budget(budget)


@app.get("/api/restocking/orders")
def get_restocking_orders():
    """List submitted restocking orders, newest first"""
    return sorted(restocking_orders, key=lambda o: o["created_date"], reverse=True)


@app.post("/api/restocking/orders", status_code=201)
def create_restocking_order(request: RestockingOrderRequest):
    """Submit a restocking order for the recommended items at the given budget.

    Items are recomputed server-side from the budget rather than trusted from the client.
    """
    plan = allocate_budget(request.budget)
    if not plan["items"]:
        raise HTTPException(status_code=400, detail="Budget is too small to restock any item")

    created = datetime.now().replace(microsecond=0)
    # The order arrives when its slowest supplier delivers.
    lead_time = max(item["lead_time_days"] for item in plan["items"])
    order = {
        "id": f"RST-{len(restocking_orders) + 1}",
        "order_number": f"RST-{created.year}-{len(restocking_orders) + 1:04d}",
        "status": "Submitted",
        "budget": request.budget,
        "total_value": plan["total_cost"],
        "items": [
            {k: item[k] for k in ("item_sku", "item_name", "quantity", "unit_cost", "line_cost", "lead_time_days")}
            for item in plan["items"]
        ],
        "created_date": created.isoformat(),
        "lead_time_days": lead_time,
        "expected_delivery": (created + timedelta(days=lead_time)).isoformat(),
    }
    restocking_orders.append(order)
    return order


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
