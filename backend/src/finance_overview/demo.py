"""Invented data for demo mode and development.

Every name, reference, and amount is made up. The data depends only on the date
it is generated for, so the same date always gives the same data.
"""

import json
import random
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Session

from finance_overview.categorizing import categorize_automatically
from finance_overview.contract_terms import PaymentInterval, Renewal, Unit
from finance_overview.money import Money
from finance_overview.statements import Balance, SecurityKind
from finance_overview.storage.models import (
    Account,
    AccountType,
    BuildingSavingsTerms,
    Category,
    Contract,
    ImportBatch,
    Rule,
    SecurityPrice,
    Transaction,
    TransactionStatus,
)
from finance_overview.transferring import link_certain

# Full months before the month of the given date.
HISTORY_MONTHS = 13
SEED = 20260101
SOURCE_NAME = "Demo-Daten"
SOURCE_FORMAT = "demo"
CURRENCY = "EUR"
# The counterparty of transfers between the demo accounts.
OWNER = "Erika Beispiel"


@dataclass(frozen=True)
class DemoTransaction:
    booking_date: date | None
    amount: Money
    counterparty_name: str | None
    purpose: str
    status: TransactionStatus = TransactionStatus.BOOKED
    value_date: date | None = None
    counterparty_iban: str | None = None
    end_to_end_reference: str | None = None
    mandate_reference: str | None = None
    creditor_id: str | None = None
    bank_reference: str | None = None
    purchase_date: date | None = None
    original_amount_minor: int | None = None
    original_currency: str | None = None
    kind: SecurityKind | None = None
    symbol: str | None = None
    security_name: str | None = None
    quantity: Decimal | None = None
    price: Decimal | None = None


@dataclass(frozen=True)
class DemoAccount:
    name: str
    type: AccountType
    transactions: tuple[DemoTransaction, ...]
    # Assigns imported files to the account.
    iban: str | None = None


def _iban(number: int) -> str:
    # 00 is never a valid pair of check digits, so no such IBAN exists.
    return f"DE00{number:018d}"


GIRO_IBAN = _iban(1)
CARD_IBAN = _iban(2)
SETTLEMENT_IBAN = _iban(3)
BUILDING_SAVINGS_IBAN = _iban(4)
SAVINGS_IBAN = _iban(5)
BUILDING_SOCIETY = "Bausparkasse Beispiel"
# Invented, but shaped like an ISIN.
FUND_ISIN = "ZZ00DEMO0011"
FUND_NAME = "Invented World ETF"


@dataclass(frozen=True)
class Recurring:
    day: int
    cents: int
    counterparty: str
    purpose: str
    iban: int
    months: tuple[int, ...] = tuple(range(1, 13))


# Direct debits with a mandate: monthly, quarterly, and yearly.
DIRECT_DEBITS = (
    Recurring(1, -95000, "Hausverwaltung Muster", "Miete", 11),
    Recurring(3, -6800, "Stadtwerke Beispielstadt", "Abschlag Strom", 12),
    Recurring(5, -3999, "Beispielnetz GmbH", "Internet und Telefon", 13),
    Recurring(12, -1299, "Streamfabrik", "Monatsabo", 14),
    Recurring(15, -5508, "Rundfunkbeitrag (Beispiel)", "Beitrag", 15, (2, 5, 8, 11)),
    Recurring(20, -18990, "Muster Versicherung AG", "Haftpflicht", 16, (4,)),
)


@dataclass(frozen=True)
class Subscription:
    """A card-style subscription without a mandate: tied by its counterparty."""

    day: int
    cents: int
    counterparty: str
    purpose: str
    # A new price from this month of the demo period on.
    new_cents: int | None = None
    new_from: int = 0
    # Months of the demo period without a payment.
    paused: tuple[int, ...] = ()


SUBSCRIPTIONS = (
    # A price increase halfway through.
    Subscription(7, -2490, "Sportverein Muster", "Mitgliedschaft", -2790, 7),
    # Two contracts with one provider, next to the direct debit above.
    Subscription(14, -499, "Streamfabrik", "Kinderprofil"),
    # A pause of two months.
    Subscription(9, -799, "Hörbuchportal Muster", "Abo", None, 0, (5, 6)),
    # Booked on the last day of the month, which shifts between 28 and 31.
    Subscription(31, -299, "Cloudspeicher Beispiel", "Speicherplatz"),
)


def generate(today: date) -> list[DemoAccount]:
    """Return demo accounts with transactions up to the given date."""
    # Not for security: the data has to be reproducible.
    chance = random.Random(SEED)  # noqa: S311
    giro: list[DemoTransaction] = []
    card: list[DemoTransaction] = []
    settlement: list[DemoTransaction] = []
    savings: list[DemoTransaction] = []
    building_savings: list[DemoTransaction] = []
    securities: list[DemoTransaction] = []
    card_balance = 0

    for number, first in enumerate(_months(today)):
        # The invoice of the previous month is paid from the checking account.
        if card_balance:
            day = first.replace(day=27)
            giro.append(_transfer(day, -card_balance, CARD_IBAN, "Kartenabrechnung"))
            card.append(_transfer(day, card_balance, GIRO_IBAN, "Ausgleich"))

        giro.append(
            _entry(first.replace(day=28), 285000, "Beispiel AG", "Gehalt", iban=10)
        )
        giro.extend(_direct_debits(first))
        giro.extend(_subscriptions(first, number))
        for week in range(4):
            day = first.replace(day=2 + 7 * week)
            giro.append(
                _entry(
                    day,
                    -chance.randrange(2500, 9500),
                    "Supermarkt Sonnenschein",
                    "Kartenzahlung",
                )
            )
            card.append(_entry(day, -1490, "Fitnessstudio Beispiel", "Wochenbeitrag"))
        # Two genuinely identical purchases on one day.
        bakery = _entry(
            first.replace(day=9), -420, "Bäckerei Körnchen", "Kartenzahlung"
        )
        giro.extend([bakery, bakery])

        purchases = [
            _entry(
                first.replace(day=chance.randrange(1, 27)),
                -chance.randrange(800, 12000),
                chance.choice(
                    ("Buchladen Eselsohr", "Tankstelle Nord", "Café Müßiggang")
                ),
                "Kartenumsatz",
            )
            for _ in range(5)
        ]
        card.extend(sorted(purchases, key=lambda entry: entry.booking_date))
        card.append(_foreign_purchase(first.replace(day=20)))
        card_balance = -sum(
            entry.amount.amount_minor
            for entry in card
            if entry.amount.amount_minor < 0
            and (entry.booking_date.year, entry.booking_date.month)
            == (first.year, first.month)
            and entry.booking_date <= today
        )

        deposit = first.replace(day=15)
        giro.append(_transfer(deposit, -5000, BUILDING_SAVINGS_IBAN, "Bausparen"))
        building_savings.append(_transfer(deposit, 5000, GIRO_IBAN, "Bausparen"))
        if first.month == 12:
            year_end = first.replace(day=31)
            building_savings.append(_entry(year_end, 87, BUILDING_SOCIETY, "Zinsen"))
            building_savings.append(
                _entry(year_end, -1200, BUILDING_SOCIETY, "Kontoführungsentgelt")
            )

        savings_rate = first.replace(day=2)
        giro.append(_transfer(savings_rate, -30000, SETTLEMENT_IBAN, "Sparrate"))
        settlement.append(_transfer(savings_rate, 30000, GIRO_IBAN, "Sparrate"))
        reserve = first.replace(day=3)
        giro.append(_transfer(reserve, -10000, SAVINGS_IBAN, "Rücklage"))
        savings.append(_transfer(reserve, 10000, GIRO_IBAN, "Rücklage"))
        if number % 3 == 0:
            savings.append(
                _entry(first.replace(day=25), 275, "Musterbank", "Zinsen Tagesgeld")
            )
        settlement.append(
            _entry(first.replace(day=8), -25000, "Beispielfonds", "Wertpapierkauf")
        )
        securities.append(
            replace(
                _entry(first.replace(day=8), -150, "Musterdepot", "Verwahrentgelt"),
                kind=SecurityKind.FEE,
            )
        )
        if number == 0:
            # Pays for the savings plan, so that the cash stays above zero.
            securities.append(
                replace(
                    _entry(first.replace(day=1), 80000, "Musterdepot", "Einzahlung"),
                    kind=SecurityKind.DEPOSIT,
                )
            )
        # A savings plan buys half a share at 100 euros every month, and now
        # and then half of that is sold again.
        securities.append(_fund_trade(first.replace(day=5), SecurityKind.SAVINGS_PLAN))
        if number % 6 == 5:
            securities.append(_fund_trade(first.replace(day=12), SecurityKind.SELL))
        if number % 3 == 0:
            dividend = chance.randrange(900, 2500)
            securities.append(
                replace(
                    _entry(
                        first.replace(day=18),
                        dividend,
                        "Invented Dividend Corp.",
                        "Dividende",
                        currency="USD",
                    ),
                    kind=SecurityKind.DIVIDEND,
                )
            )
            settlement.append(
                _entry(first.replace(day=25), 312, "Musterbank", "Zinsen")
            )

    pending = DemoTransaction(
        booking_date=None,
        value_date=today,
        amount=Money(-2350, CURRENCY),
        counterparty_name="Café Müßiggang",
        purpose="Vorgemerkter Umsatz",
        status=TransactionStatus.PENDING,
    )
    accounts = (
        ("Girokonto (Demo)", AccountType.CHECKING, GIRO_IBAN, [*giro, pending]),
        ("Tagesgeldkonto (Demo)", AccountType.SAVINGS, SAVINGS_IBAN, savings),
        ("Kreditkarte (Demo)", AccountType.CREDIT_CARD, CARD_IBAN, [*card, pending]),
        (
            "Verrechnungskonto (Demo)",
            AccountType.SETTLEMENT,
            SETTLEMENT_IBAN,
            settlement,
        ),
        ("Depot (Demo)", AccountType.SECURITIES, None, securities),
        (
            "Bausparvertrag (Demo)",
            AccountType.BUILDING_SAVINGS,
            BUILDING_SAVINGS_IBAN,
            building_savings,
        ),
    )
    return [
        DemoAccount(
            name,
            type_,
            tuple(
                entry
                for entry in entries
                if entry.booking_date is None or entry.booking_date <= today
            ),
            iban,
        )
        for name, type_, iban, entries in accounts
    ]


# Rules of the demo data: counterparty text, then the category it belongs to.
# The categories come from the default set.
DEMO_RULES = (
    ("Hausverwaltung", "Miete"),
    ("Stadtwerke", "Strom und Heizung"),
    ("Streamfabrik", "Abonnements"),
    ("Muster Versicherung", "Versicherungen"),
    ("Beispiel AG", "Gehalt"),
    ("Fitnessstudio", "Kultur und Hobbys"),
)


def fill_if_empty(engine: sa.Engine, today: date) -> None:
    """Store the demo data, unless the database already holds an account."""
    with Session(engine) as session, session.begin():
        if session.scalar(sa.select(Account.id).limit(1)) is not None:
            return
        imported_at = datetime.now(UTC)
        for demo_account in generate(today):
            account = Account(name=demo_account.name, type=demo_account.type)
            # A hand-written file of a building society states no balance; the
            # app computes it from the transactions.
            closing = (
                None
                if demo_account.type is AccountType.BUILDING_SAVINGS
                else _closing_balance(demo_account.transactions)
            )
            batch = ImportBatch(
                account=account,
                source_name=SOURCE_NAME,
                source_format=SOURCE_FORMAT,
                imported_at=imported_at,
                account_iban=demo_account.iban,
                closing_balance_minor=closing and closing.amount.amount_minor,
                closing_balance_currency=closing and closing.amount.currency,
                closing_balance_date=closing and closing.date,
            )
            session.add(batch)
            # Flushed one by one so that the IDs follow the generated order.
            session.flush()
            for position, entry in enumerate(demo_account.transactions):
                session.add(
                    Transaction(
                        account=account,
                        import_batch=batch,
                        source_position=position,
                        **vars(entry),
                    )
                )
            session.flush()
        _add_rules(session)
        link_certain(session)
        _add_contracts(session, today)
        _add_building_savings_terms(session)
        _add_fund_price(session, today, imported_at)


def _add_fund_price(session: Session, today: date, fetched_at: datetime) -> None:
    session.add(
        SecurityPrice(
            symbol=FUND_ISIN,
            currency=CURRENCY,
            day=today - timedelta(days=1),
            price=Decimal("112.34"),
            exchange="DEMO",
            fetched_at=fetched_at,
        )
    )


def _add_building_savings_terms(session: Session) -> None:
    account_id = session.scalar(
        sa.select(Account.id).where(Account.type == AccountType.BUILDING_SAVINGS)
    )
    session.add(
        BuildingSavingsTerms(
            account_id=account_id,
            contract_sum_minor=3_000_000,
            contract_sum_currency=CURRENCY,
            tariff="Beispieltarif",
            contract_start=date(2020, 1, 1),
            interest_rate=Decimal("0.1"),
        )
    )


def _add_contracts(session: Session, today: date) -> None:
    """One contract with a deadline soon, one without a fixed end, one incomplete."""
    insurance = session.scalar(
        sa.select(Category.id).where(Category.name == "Versicherungen")
    )
    session.add_all(
        [
            Contract(
                name="Hausratversicherung Beispiel",
                provider="Muster Versicherung AG",
                category_id=insurance,
                manual_end_date=today + timedelta(days=40),
                renewal=Renewal.FIXED,
                renewal_count=1,
                renewal_unit=Unit.YEARS,
                notice_count=1,
                notice_unit=Unit.MONTHS,
                price_minor=8940,
                currency=CURRENCY,
                payment_interval=PaymentInterval.YEARLY,
            ),
            Contract(
                name="Fitnessstudio Beispiel",
                provider="Muster Fitness GmbH",
                start_date=today - timedelta(days=400),
                minimum_term_count=12,
                minimum_term_unit=Unit.MONTHS,
                renewal=Renewal.INDEFINITE,
                notice_count=1,
                notice_unit=Unit.MONTHS,
                price_minor=2990,
                currency=CURRENCY,
                payment_interval=PaymentInterval.MONTHLY,
            ),
            # The notice period is unknown, so no deadline is shown.
            Contract(
                name="Handyvertrag Beispiel",
                start_date=today - timedelta(days=100),
                minimum_term_count=24,
                minimum_term_unit=Unit.MONTHS,
                renewal=Renewal.FIXED,
                renewal_count=12,
                renewal_unit=Unit.MONTHS,
            ),
        ]
    )


def _closing_balance(entries: Sequence[DemoTransaction]) -> Balance | None:
    """The balance after all booked entries, if they share one currency."""
    booked = [e for e in entries if e.status is TransactionStatus.BOOKED]
    currencies = {e.amount.currency for e in booked}
    if len(currencies) != 1:
        return None
    last = max(e.booking_date for e in booked if e.booking_date)
    total = sum(e.amount.amount_minor for e in booked)
    return Balance(Money(total, currencies.pop()), last)


def _add_rules(session: Session) -> None:
    categories = {c.name: c.id for c in session.scalars(sa.select(Category))}
    for position, (text, category) in enumerate(DEMO_RULES):
        condition = {"field": "counterparty", "operator": "contains", "value": text}
        session.add(
            Rule(
                position=position,
                category_id=categories[category],
                conditions=json.dumps([condition]),
            )
        )
    session.flush()
    categorize_automatically(session)


def _months(today: date) -> Iterator[date]:
    """The first day of each month of the demo period, oldest first."""
    current = today.year * 12 + today.month - 1
    for index in range(current - HISTORY_MONTHS, current + 1):
        year, month = divmod(index, 12)
        yield date(year, month + 1, 1)


def _entry(
    day: date,
    cents: int,
    counterparty: str,
    purpose: str,
    *,
    iban: int | None = None,
    currency: str = CURRENCY,
) -> DemoTransaction:
    return DemoTransaction(
        booking_date=day,
        value_date=day,
        amount=Money(cents, currency),
        counterparty_name=counterparty,
        counterparty_iban=None if iban is None else _iban(iban),
        purpose=purpose,
    )


def _fund_trade(day: date, kind: SecurityKind) -> DemoTransaction:
    """Half a share of the invented fund at 100 euros, or half of that sold."""
    shares = Decimal("0.25") if kind is SecurityKind.SELL else Decimal("0.5")
    cents = int(shares * 10000)
    return DemoTransaction(
        booking_date=day,
        value_date=day,
        amount=Money(cents if kind is SecurityKind.SELL else -cents, CURRENCY),
        counterparty_name=FUND_NAME,
        purpose="Sparplan" if kind is SecurityKind.SAVINGS_PLAN else "Verkauf",
        kind=kind,
        symbol=FUND_ISIN,
        security_name=FUND_NAME,
        quantity=-shares if kind is SecurityKind.SELL else shares,
        price=Decimal(100),
    )


def _foreign_purchase(day: date) -> DemoTransaction:
    """A purchase in US dollars, booked two days later in euros."""
    booked = day + timedelta(days=2)
    return DemoTransaction(
        booking_date=booked,
        value_date=booked,
        amount=Money(-9174, CURRENCY),
        counterparty_name="Invented Store, New York",
        purpose="Kartenumsatz Ausland",
        purchase_date=day,
        original_amount_minor=-10000,
        original_currency="USD",
    )


def _transfer(day: date, cents: int, iban: str, purpose: str) -> DemoTransaction:
    return DemoTransaction(
        booking_date=day,
        value_date=day,
        amount=Money(cents, CURRENCY),
        counterparty_name=OWNER,
        counterparty_iban=iban,
        purpose=purpose,
        # The same invented reference on both sides.
        end_to_end_reference=f"DEMO-{day:%Y%m%d}-{abs(cents)}",
    )


def _direct_debits(first: date) -> Iterator[DemoTransaction]:
    for debit in DIRECT_DEBITS:
        if first.month not in debit.months:
            continue
        day = first + timedelta(days=debit.day - 1)
        yield DemoTransaction(
            booking_date=day,
            value_date=day,
            amount=Money(debit.cents, CURRENCY),
            counterparty_name=debit.counterparty,
            counterparty_iban=_iban(debit.iban),
            purpose=f"{debit.purpose} {day:%m/%Y}",
            end_to_end_reference=f"DEMO-E2E-{debit.iban}-{day:%Y%m}",
            mandate_reference=f"DEMO-MANDAT-{debit.iban}",
            creditor_id=f"DE00ZZZ{debit.iban:011d}",
            bank_reference=f"DEMO-REF-{debit.iban}-{day:%Y%m}",
        )


def _subscriptions(first: date, number: int) -> Iterator[DemoTransaction]:
    for subscription in SUBSCRIPTIONS:
        if number in subscription.paused:
            continue
        cents = subscription.cents
        if subscription.new_cents is not None and number >= subscription.new_from:
            cents = subscription.new_cents
        last = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
        last -= timedelta(days=1)
        day = first.replace(day=min(subscription.day, last.day))
        yield DemoTransaction(
            booking_date=day,
            value_date=day,
            amount=Money(cents, CURRENCY),
            counterparty_name=subscription.counterparty,
            purpose=f"{subscription.purpose} {day:%m/%Y}",
        )
