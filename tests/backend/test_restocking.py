"""
Tests for the budget-based restocking endpoints.
"""
from datetime import datetime

import pytest

import main


@pytest.fixture(autouse=True)
def clear_restocking_orders():
    """Restocking orders are held in memory; isolate each test."""
    main.restocking_orders.clear()
    yield
    main.restocking_orders.clear()


class TestRestockingRecommendations:
    def test_zero_budget_recommends_nothing(self, client):
        data = client.get("/api/restocking/recommendations?budget=0").json()
        assert data["items"] == []
        assert data["total_cost"] == 0
        assert data["candidate_count"] > 0

    def test_never_exceeds_budget(self, client):
        for budget in (100, 2500, 10000, 40000, 75000):
            data = client.get(f"/api/restocking/recommendations?budget={budget}").json()
            assert data["total_cost"] <= budget
            assert data["remaining"] == pytest.approx(budget - data["total_cost"])
            assert sum(i["line_cost"] for i in data["items"]) == pytest.approx(data["total_cost"])

    def test_increasing_trend_items_come_first(self, client):
        data = client.get("/api/restocking/recommendations?budget=1000000").json()
        trends = [i["trend"] for i in data["items"]]
        order = {"increasing": 0, "stable": 1, "decreasing": 2}
        assert trends == sorted(trends, key=order.get)
        assert trends[0] == "increasing"

    def test_max_budget_covers_everything(self, client):
        max_budget = client.get("/api/restocking/recommendations").json()["max_budget"]
        assert max_budget % 500 == 0
        data = client.get(f"/api/restocking/recommendations?budget={max_budget}").json()
        assert len(data["items"]) == data["candidate_count"]
        assert not any(i["partial"] for i in data["items"])

    def test_items_with_enough_stock_are_excluded(self, client):
        # PSU-501 has 420 units on hand against a forecast of 252.
        data = client.get("/api/restocking/recommendations?budget=1000000").json()
        assert "PSU-501" not in {i["item_sku"] for i in data["items"]}

    def test_negative_budget_rejected(self, client):
        assert client.get("/api/restocking/recommendations?budget=-5").status_code == 422


class TestRestockingOrders:
    def test_place_order_and_list_it(self, client):
        response = client.post("/api/restocking/orders", json={"budget": 20000})
        assert response.status_code == 201
        order = response.json()
        assert order["status"] == "Submitted"
        assert order["total_value"] <= 20000
        assert order["items"]
        assert order["lead_time_days"] == max(i["lead_time_days"] for i in order["items"])

        created = datetime.fromisoformat(order["created_date"])
        expected = datetime.fromisoformat(order["expected_delivery"])
        assert (expected - created).days == order["lead_time_days"]

        listed = client.get("/api/restocking/orders").json()
        assert [o["id"] for o in listed] == [order["id"]]

    def test_budget_too_small_returns_400(self, client):
        response = client.post("/api/restocking/orders", json={"budget": 1})
        assert response.status_code == 400

    def test_non_positive_budget_rejected(self, client):
        assert client.post("/api/restocking/orders", json={"budget": 0}).status_code == 422

    def test_demand_endpoint_exposes_cost_fields(self, client):
        forecast = client.get("/api/demand").json()[0]
        assert "unit_cost" in forecast
        assert "lead_time_days" in forecast
