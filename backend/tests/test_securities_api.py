"""Securities accounts from a broker export to holdings and totals."""

import base64
from datetime import date

import bitstamp_documents
import comdirect_documents
import pytest
import sqlalchemy as sa
from broker_documents import ISIN_A, ISIN_B, NAME_A, NAME_B, export, record, trade
from camt_documents import entry
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from test_imports_api import new_account, run_import, statement

from finance_overview import recurring
from finance_overview.main import create_app
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.schema import upgrade_schema

BASE = "http://127.0.0.1:8000"
GIRO_IBAN = "DE00000000000000000001"
BROKER_IBAN = "DE00000000000000000002"


@pytest.fixture
def engine(key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profiles.demo_profile(), key_store)
    upgrade_schema(engine)
    return engine


@pytest.fixture
def client(engine: sa.Engine) -> TestClient:
    app = create_app(database=engine)
    app.dependency_overrides[recurring.today] = lambda: date(2026, 7, 5)
    return TestClient(app, base_url=BASE, headers={"Origin": BASE})


@pytest.fixture
def depot(client: TestClient) -> int:
    response = client.post(
        "/api/accounts", json={"name": "Invented depot", "type": "securities"}
    )
    return response.json()["id"]


def upload(data: bytes, account_id: int | None, **extra: object) -> dict:
    return {
        "file_name": "invented-export.CSV",
        "content": base64.b64encode(data).decode(),
        "account_id": account_id,
    } | extra


def import_rows(client: TestClient, depot: int, *rows: tuple[str, ...]) -> dict:
    data = export(*rows)
    shown = client.post("/api/imports/preview", json=upload(data, depot))
    assert shown.status_code == 200, shown.json()
    body = upload(data, depot, token=shown.json()["token"], decisions=[])
    response = client.post("/api/imports", json=body)
    assert response.status_code == 201, response.json()
    return response.json()


def search(client: TestClient, **body: object) -> dict:
    response = client.post("/api/transactions/search", json=body)
    assert response.status_code == 200, response.json()
    return response.json()


def holdings(client: TestClient) -> list[dict]:
    response = client.get("/api/securities/holdings")
    assert response.status_code == 200, response.json()
    return response.json()["holdings"]


def totals(client: TestClient, **body: object) -> dict[str, tuple[int, int, int]]:
    found = search(client, **body)["totals"]
    return {
        t["currency"]: (t["income_minor"], t["expense_minor"], t["booked_count"])
        for t in found
    }


def buy(shares: str, amount: str, day: int = 3, ref: str = "b", **extra: str):
    return trade(
        "BUY",
        shares=shares,
        amount=amount,
        date=f"2026-03-{day:02d}",
        transaction_id=ref,
        **extra,
    )


def sell(shares: str, amount: str, day: int = 10, ref: str = "s", **extra: str):
    return trade(
        "SELL",
        shares=shares,
        amount=amount,
        date=f"2026-03-{day:02d}",
        transaction_id=ref,
        **extra,
    )


def test_import_stores_the_security_details(client: TestClient, depot: int) -> None:
    import_rows(client, depot, buy("1.5", "-150.00", price="100", fee="-1.00"))

    items = search(client, sort="amount", order="ascending")["items"]
    bought, fee = items
    assert bought["kind"] == "buy"
    assert bought["symbol"] == ISIN_A
    assert bought["security_name"] == NAME_A
    assert bought["quantity"] == "1.5"
    assert bought["price"] == "100"
    assert fee["kind"] == "fee"
    assert fee["quantity"] is None
    detail = client.get(f"/api/transactions/{bought['id']}").json()
    assert detail["bank_reference"] == "b"
    assert detail["import_origin"]["source_format"] == "trade_republic"


def test_buying_and_selling_are_neither_income_nor_expense(
    client: TestClient, depot: int
) -> None:
    import_rows(client, depot, buy("2", "-200.00"), sell("1", "120.00"))

    assert totals(client) == {}
    only_trades = search(client)
    assert only_trades["matching_count"] == 2
    assert only_trades["asset_movement_count"] == 2
    assert search(client, direction="expense")["totals"] == []
    assert search(client, direction="income")["totals"] == []


def test_dividends_and_interest_are_income_fees_and_taxes_are_expenses(
    client: TestClient, depot: int
) -> None:
    dividend = record(
        category="CORPORATE_ACTION",
        type="DIVIDEND",
        name=NAME_B,
        symbol=ISIN_B,
        shares="4",
        amount="8.00",
        tax="-2.10",
        transaction_id="d1",
    )
    interest = record(
        category="CASH", type="INTEREST_PAYMENT", amount="1.50", transaction_id="i1"
    )
    import_rows(client, depot, dividend, interest, buy("1", "-100", fee="-0.99"))

    assert totals(client) == {"EUR": (950, -309, 4)}
    assert totals(client, direction="income") == {"EUR": (950, 0, 2)}
    assert totals(client, direction="expense") == {"EUR": (0, -309, 2)}


def test_the_dashboard_leaves_asset_movements_out(
    client: TestClient, depot: int
) -> None:
    import_rows(client, depot, buy("2", "-200.00"), sell("1", "120.00", ref="s"))
    import_rows(
        client,
        depot,
        record(
            category="CASH", type="INTEREST_PAYMENT", amount="2.00", date="2026-03-31"
        ),
    )

    shown = client.post("/api/dashboard", json={"account_ids": [], "months": 3})
    (currency,) = shown.json()["currencies"]
    month = currency["months"][-1]
    assert (month["income_minor"], month["expense_minor"]) == (200, 0)


def test_movements_do_not_need_a_category(client: TestClient, depot: int) -> None:
    import_rows(
        client, depot, buy("1", "-100"), record(type="INTEREST_PAYMENT", amount="1")
    )

    inbox = search(client, uncategorized=True)
    assert [item["kind"] for item in inbox["items"]] == ["interest"]


def test_savings_plan_purchases_are_no_recurring_payments(
    client: TestClient, depot: int
) -> None:
    plan = [
        trade(
            "SAVINGS_PLAN_EXECUTED",
            amount="-50.00",
            shares="0.5",
            date=f"2026-0{month}-02",
            transaction_id=f"p{month}",
        )
        for month in range(1, 6)
    ]
    import_rows(client, depot, *plan)

    assert client.post("/api/recurring/detect").json()["suggestions"] == []
    assert holdings(client)[0]["quantity"] == "2.5"


def test_importing_the_same_export_again_changes_nothing(
    client: TestClient, depot: int
) -> None:
    rows = (buy("1", "-100", fee="-1.00"), sell("0.5", "60", ref="s", tax="-0.50"))
    import_rows(client, depot, *rows)
    before = (search(client)["matching_count"], holdings(client))

    again = client.post("/api/imports/preview", json=upload(export(*rows), depot))
    assert again.json()["has_changes"] is False
    refused = client.post(
        "/api/imports",
        json=upload(export(*rows), depot, token=again.json()["token"], decisions=[]),
    )
    assert refused.status_code == 409
    assert refused.json()["detail"] == "nothing_to_import"
    assert (search(client)["matching_count"], holdings(client)) == before


def test_an_overlapping_export_adds_only_the_new_rows(
    client: TestClient, depot: int
) -> None:
    first = buy("1", "-100", fee="-1.00", ref="b1")
    import_rows(client, depot, first)
    import_rows(client, depot, first, buy("2", "-210", day=4, ref="b2"))

    assert search(client)["matching_count"] == 3
    assert holdings(client)[0]["quantity"] == "3"


def test_identical_trades_without_references_both_survive(
    client: TestClient, depot: int
) -> None:
    twin = buy("1", "-100", ref="")
    import_rows(client, depot, twin, twin)
    assert holdings(client)[0]["quantity"] == "2"

    import_rows(client, depot, twin, twin, twin)
    assert holdings(client)[0]["quantity"] == "3"


def test_undo_removes_the_trades_and_the_holding(
    client: TestClient, depot: int
) -> None:
    done = import_rows(client, depot, buy("1", "-100", fee="-1"))
    assert holdings(client)

    assert client.delete(f"/api/imports/{done['id']}").status_code == 204

    assert holdings(client) == []
    assert search(client)["matching_count"] == 0


def test_fractional_quantities_add_up_exactly(client: TestClient, depot: int) -> None:
    import_rows(
        client,
        depot,
        buy("0.1", "-1.00", ref="a"),
        buy("0.2", "-2.00", ref="b"),
        buy("0.000001", "-0.01", ref="c"),
    )

    (holding,) = holdings(client)
    assert holding["quantity"] == "0.300001"
    assert holding["invested_minor"] == 301


def test_a_partial_sale_keeps_the_average_cost_of_the_rest(
    client: TestClient, depot: int
) -> None:
    import_rows(
        client,
        depot,
        buy("10", "-1000.00", day=1, ref="a"),
        buy("10", "-1200.00", day=2, ref="b"),
        sell("5", "700.00", day=3),
    )

    (holding,) = holdings(client)
    assert holding["symbol"] == ISIN_A
    assert holding["name"] == NAME_A
    assert holding["quantity"] == "15"
    assert holding["bought_minor"] == 220_000
    assert holding["sold_minor"] == 70_000
    assert holding["invested_minor"] == 165_000
    # Sold five shares at 140 each; their average cost was 110 each.
    assert holding["realized_minor"] == 15_000
    assert holding["currency"] == "EUR"
    assert holding["currency_exponent"] == 2
    assert holding["incomplete"] is False
    assert holding["account_id"] == 1


def test_a_sale_below_cost_shows_a_negative_realized_result(
    client: TestClient, depot: int
) -> None:
    import_rows(client, depot, buy("2", "-200.00"), sell("1", "60.00"))

    assert holdings(client)[0]["realized_minor"] == -4_000


def test_the_remaining_cost_is_rounded_half_away_from_zero(
    client: TestClient, depot: int
) -> None:
    import_rows(client, depot, buy("3", "-100.00"), sell("1", "40.00"))

    assert holdings(client)[0]["invested_minor"] == 6_667


def test_selling_everything_closes_the_position(client: TestClient, depot: int) -> None:
    import_rows(client, depot, buy("0.3", "-10.00"), sell("0.3", "11.00"))

    (holding,) = holdings(client)
    assert (holding["quantity"], holding["invested_minor"]) == ("0", 0)


def test_a_reversed_purchase_takes_the_shares_and_the_cost_back(
    client: TestClient, depot: int
) -> None:
    import_rows(
        client,
        depot,
        buy("2", "-200.00", ref="a"),
        buy("1", "-100.00", ref="b"),
        # The broker gives the money back and takes the shares.
        buy("1", "100.00", ref="c", day=4),
    )

    (holding,) = holdings(client)
    assert holding["quantity"] == "2"
    assert holding["invested_minor"] == 20_000
    assert holding["bought_minor"] == 20_000
    reversal = search(client, sort="booking_date", order="descending")["items"][0]
    assert reversal["quantity"] == "-1"
    detail = client.get(f"/api/transactions/{reversal['id']}").json()
    assert detail["reversal"] is True


def test_selling_more_than_was_bought_is_reported(
    client: TestClient, depot: int
) -> None:
    # The export may start after the first purchase.
    import_rows(client, depot, buy("1", "-100"), sell("3", "330"))

    (holding,) = holdings(client)
    assert holding["quantity"] == "-2"
    assert holding["incomplete"] is True


def test_securities_and_currencies_have_their_own_positions(
    client: TestClient, depot: int
) -> None:
    other = trade(
        symbol=ISIN_B,
        name=NAME_B,
        currency="USD",
        amount="-50.00",
        shares="2",
        transaction_id="u",
    )
    import_rows(
        client,
        depot,
        buy("1", "-100"),
        other,
        buy("1", "-90", currency="USD", ref="v", symbol=ISIN_B),
    )

    found = {(h["symbol"], h["currency"]): h for h in holdings(client)}
    assert set(found) == {(ISIN_A, "EUR"), (ISIN_B, "USD")}
    assert found[(ISIN_B, "USD")]["quantity"] == "3"
    assert found[(ISIN_B, "USD")]["invested_minor"] == 14_000


def test_each_account_has_its_own_holdings(client: TestClient, depot: int) -> None:
    second = client.post(
        "/api/accounts", json={"name": "Second depot", "type": "securities"}
    ).json()["id"]
    import_rows(client, depot, buy("1", "-100"))
    import_rows(client, second, buy("5", "-500"))

    found = {h["account_id"]: h["quantity"] for h in holdings(client)}
    assert found == {depot: "1", second: "5"}


def test_pending_status_does_not_exist_for_broker_rows(
    client: TestClient, depot: int
) -> None:
    import_rows(client, depot, buy("1", "-100"))
    assert search(client)["pending_count"] == 0


def test_an_unknown_type_stops_the_import_and_stores_nothing(
    client: TestClient, depot: int
) -> None:
    data = export(
        buy("1", "-100"),
        record(category="CASH", type="CARD_TRANSACTION", amount="-3.00"),
    )

    response = client.post("/api/imports/preview", json=upload(data, depot))

    assert response.status_code == 422
    body = response.json()["detail"]
    assert body["code"] == "invalid_file"
    assert body["problem"] == "unknown_transaction_type"
    assert body["location"]["line"] == 3
    assert "CARD_TRANSACTION" not in response.text
    assert search(client)["matching_count"] == 0


def test_a_broker_export_needs_a_securities_account(
    client: TestClient,
) -> None:
    checking = new_account(client)

    response = client.post(
        "/api/imports/preview", json=upload(export(buy("1", "-100")), checking)
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "account_type_mismatch"


def test_the_account_is_chosen_because_the_export_names_none(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/imports/preview", json=upload(export(buy("1", "-100")), None)
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "account_required"


def test_a_deposit_is_suggested_as_a_transfer_and_left_out_once_linked(
    client: TestClient, depot: int
) -> None:
    giro = new_account(client, "Invented giro")
    run_import(
        client,
        statement(
            entry(
                "500.00",
                "DBIT",
                day=3,
                name="Invented Owner",
                purpose="Einzahlung",
                counterparty_iban=BROKER_IBAN,
            ),
            iban=GIRO_IBAN,
        ),
        giro,
    )
    deposit = record(
        category="CASH",
        type="CUSTOMER_INBOUND",
        amount="500.00",
        counterparty_name="Invented Owner",
        counterparty_iban=GIRO_IBAN,
        transaction_id="c1",
        date="2026-01-03",
    )
    import_rows(client, depot, deposit)
    # The broker export does not name its own account, so the app only suggests.
    found = client.post("/api/transfers/detect").json()
    assert found["linked"] == 0
    (suggestion,) = found["suggestions"]
    assert suggestion["certainty"] == "unconfirmed"
    # The payment from the checking account is an expense until it is linked.
    assert totals(client) == {"EUR": (0, -50_000, 1)}

    ids = [suggestion["outgoing"]["id"], suggestion["incoming"]["id"]]
    assert (
        client.post("/api/transfers", json={"transaction_ids": ids}).status_code == 201
    )

    assert totals(client) == {}
    assert search(client, transfer=True)["matching_count"] == 2


def test_an_unlinked_deposit_is_still_no_income(client: TestClient, depot: int) -> None:
    import_rows(
        client,
        depot,
        record(category="CASH", type="CUSTOMER_INBOUND", amount="500.00"),
        record(category="CASH", type="CUSTOMER_OUTBOUND", amount="-80.00"),
    )

    assert totals(client) == {}
    assert search(client)["asset_movement_count"] == 2


def test_a_trade_is_never_suggested_as_a_transfer(
    client: TestClient, depot: int
) -> None:
    giro = new_account(client, "Invented giro")
    run_import(
        client,
        statement(
            entry("100.00", "DBIT", day=3, counterparty_iban=BROKER_IBAN),
            iban=GIRO_IBAN,
        ),
        giro,
    )
    sale = trade(
        "SELL",
        amount="100.00",
        shares="1",
        date="2026-01-03",
        counterparty_iban=GIRO_IBAN,
    )
    import_rows(client, depot, sale)

    assert client.post("/api/transfers/detect").json()["suggestions"] == []


def test_a_dividend_is_never_suggested_as_a_transfer(
    client: TestClient, depot: int
) -> None:
    giro = new_account(client, "Invented giro")
    run_import(client, statement(entry("8.00", day=3), iban=GIRO_IBAN), giro)
    dividend = record(
        category="CORPORATE_ACTION",
        type="DIVIDEND",
        name=NAME_B,
        symbol=ISIN_B,
        shares="4",
        amount="8.00",
        date="2026-01-03",
    )
    import_rows(client, depot, dividend)

    assert client.post("/api/transfers/detect").json()["suggestions"] == []


def import_comdirect(client: TestClient, depot: int) -> dict:
    data = comdirect_documents.export(
        comdirect_documents.trade(),
        # Two identical trades are two trades.
        comdirect_documents.trade(),
        comdirect_documents.trade(
            **{
                "Buchungstag": "12.03.2026",
                "Stück / Nom.": "-1",
                "Umsatz in EUR": "110,00",
            }
        ),
    )
    shown = client.post("/api/imports/preview", json=upload(data, depot))
    assert shown.status_code == 200, shown.json()
    body = upload(data, depot, token=shown.json()["token"], decisions=[])
    response = client.post("/api/imports", json=body)
    return response.json() | {"status_code": response.status_code}


def test_a_comdirect_export_becomes_holdings(client: TestClient, depot: int) -> None:
    assert import_comdirect(client, depot)["status_code"] == 201

    (holding,) = holdings(client)
    assert holding["symbol"] == comdirect_documents.WKN
    assert holding["quantity"] == "4"
    assert holding["invested_minor"] == 401_60
    # Trades are neither income nor expense.
    assert totals(client) == {}
    # The same file again changes nothing.
    assert import_comdirect(client, depot)["status_code"] != 201
    assert holdings(client) == [holding]


def test_comdirect_trades_leave_no_cash_in_the_net_worth(
    client: TestClient, depot: int
) -> None:
    """Their cash moves on the settlement account, which counts by itself."""
    import_comdirect(client, depot)

    values = client.get("/api/net-worth").json()["accounts"]

    assert [(v["basis"], v["value_minor"]) for v in values] == [("cost", 401_60)]


def import_transfer(client: TestClient, depot: int, *more: tuple[str, ...]) -> int:
    """Ten shares that arrive without money. Returns the transaction."""
    data = comdirect_documents.export(
        comdirect_documents.trade(
            **{"Stück / Nom.": "10", "Umsatz in EUR": "0,00"},
        ),
        *more,
    )
    shown = client.post("/api/imports/preview", json=upload(data, depot))
    body = upload(data, depot, token=shown.json()["token"], decisions=[])
    assert client.post("/api/imports", json=body).status_code == 201
    (found,) = [i["id"] for i in search(client)["items"] if i["kind"] == "transfer_in"]
    return found


def set_cost(client: TestClient, transaction_id: int, cost: str | None):
    return client.put(f"/api/transactions/{transaction_id}/cost", json={"cost": cost})


def test_a_transfer_needs_its_cost_from_the_user(
    client: TestClient, depot: int
) -> None:
    arrived = import_transfer(client, depot)
    (before,) = holdings(client)
    assert (before["quantity"], before["invested_minor"]) == ("10", 0)
    assert before["cost_missing"]
    assert client.get("/api/net-worth").json()["accounts"][0]["incomplete"]

    response = set_cost(client, arrived, "1234.50")

    assert response.status_code == 200
    assert response.json()["cost_minor"] == 1_234_50
    (after,) = holdings(client)
    assert (after["invested_minor"], after["bought_minor"]) == (1_234_50, 0)
    assert not after["cost_missing"]
    (value,) = client.get("/api/net-worth").json()["accounts"]
    assert (value["value_minor"], value["incomplete"]) == (1_234_50, False)
    found = search(client)
    assert found["totals"] == []
    assert found["asset_movement_count"] == 1


def test_a_cost_of_zero_is_known_and_null_removes_it(
    client: TestClient, depot: int
) -> None:
    arrived = import_transfer(client, depot)

    set_cost(client, arrived, "0")
    assert not holdings(client)[0]["cost_missing"]

    set_cost(client, arrived, None)
    assert holdings(client)[0]["cost_missing"]


def test_a_sale_on_the_day_of_the_transfer_comes_after_it(
    client: TestClient, depot: int
) -> None:
    arrived = import_transfer(
        client,
        depot,
        comdirect_documents.trade(**{"Stück / Nom.": "-5", "Umsatz in EUR": "600,00"}),
    )
    set_cost(client, arrived, "1000")

    (holding,) = holdings(client)
    assert (holding["invested_minor"], holding["realized_minor"]) == (500_00, 100_00)


@pytest.mark.parametrize("cost", ["-1", "1.234", "1,50", "abc", ""])
def test_an_invalid_cost_is_refused(client: TestClient, depot: int, cost: str) -> None:
    arrived = import_transfer(client, depot)

    response = set_cost(client, arrived, cost)

    assert (response.status_code, response.json()["detail"]) == (422, "invalid_cost")
    assert holdings(client)[0]["cost_missing"]


def test_only_securities_that_were_transferred_in_take_a_cost(
    client: TestClient, depot: int
) -> None:
    import_rows(client, depot, buy("1", "-100.00"))
    (bought,) = search(client)["items"]

    response = set_cost(client, bought["id"], "5")

    assert (response.status_code, response.json()["detail"]) == (
        409,
        "cost_not_allowed",
    )
    assert set_cost(client, 999, "5").status_code == 404


def test_undoing_the_import_asks_before_it_drops_the_cost(
    client: TestClient, depot: int
) -> None:
    arrived = import_transfer(client, depot)
    set_cost(client, arrived, "10")
    batch = client.get(f"/api/transactions/{arrived}").json()["import_origin"]["id"]

    undo = client.get(f"/api/imports/{batch}/undo").json()

    assert undo["manual_changes"] == 1


def import_bitstamp(client: TestClient, depot: int) -> dict:
    data = bitstamp_documents.export(
        bitstamp_documents.movement(),
        bitstamp_documents.trade(),
        # The same order, executed in a second part.
        bitstamp_documents.trade(ID="trade-2", Value="100.00", Amount="0.05"),
        bitstamp_documents.movement(
            "Withdrawal", ID="out", Amount="50.00", Fee="3.00", Fee_currency="EUR"
        ),
    )
    shown = client.post("/api/imports/preview", json=upload(data, depot))
    assert shown.status_code == 200, shown.json()
    body = upload(data, depot, token=shown.json()["token"], decisions=[])
    response = client.post("/api/imports", json=body)
    return response.json() | {"status_code": response.status_code}


def test_a_bitstamp_export_becomes_holdings_and_cash(
    client: TestClient, depot: int
) -> None:
    assert import_bitstamp(client, depot)["status_code"] == 201

    (holding,) = holdings(client)
    assert (holding["symbol"], holding["quantity"]) == ("BTC", "0.55")
    assert holding["invested_minor"] == 1100_00
    values = client.get("/api/net-worth").json()["accounts"]
    # 1200 paid in, 1100 spent, 50 paid out, and fees of 5, 5, and 3.
    assert {v["basis"]: v["value_minor"] for v in values}["cost"] == 1100_00
    assert sum(v["value_minor"] for v in values) == 1100_00 + 37_00
    # The same file again changes nothing.
    assert import_bitstamp(client, depot)["status_code"] != 201
    assert holdings(client) == [holding]
