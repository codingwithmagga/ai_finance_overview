"""Market prices of held securities: settings, the fetch, and its API.

The connection is off by default. The settings live in the database, the key of
the service only in the keyring. Nothing but the key and what names a held
security is ever sent: its ISIN (for a WKN the one that the user entered), or the
ticker of a known cryptocurrency, with the exchange rate that its price needs.
"""

import json
import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy.orm import Session

from finance_overview import price_client
from finance_overview.accounts import DatabaseSession
from finance_overview.config import (
    PRICES_CRYPTO_CURRENCY,
    PRICES_CRYPTO_SYMBOLS,
    PRICES_DOLLAR_RATES,
    PRICES_MAX_KEY_LENGTH,
    PRICES_RETRY_SECONDS,
)
from finance_overview.holding_math import position_of
from finance_overview.price_client import Close, Listing, PriceServiceError
from finance_overview.securities import as_trade, latest_prices, trades_by_position
from finance_overview.security_isins import ISIN, entered_isins
from finance_overview.storage import keys
from finance_overview.storage.errors import KeyringUnavailable
from finance_overview.storage.models import SecurityPrice, Setting

SETTINGS_KEY = "security_prices"
STATE_KEY = "security_prices_state"


class Refusal(StrEnum):
    DISABLED = "prices_disabled"
    KEY_MISSING = "prices_key_missing"
    KEYRING_UNAVAILABLE = "keyring_unavailable"


class PricesRefused(Exception):
    def __init__(self, reason: Refusal) -> None:
        super().__init__(reason.value)
        self.reason = reason


@dataclass(frozen=True)
class PriceKeyVault:
    """The entry of the service's key for this data set in the keyring."""

    store: keys.PriceKeyStore
    service: str

    def read(self) -> str | None:
        return self._guarded(lambda: self.store.read_price_key(self.service))

    def write(self, key: str) -> None:
        self._guarded(lambda: self.store.write_price_key(self.service, key))

    def delete(self) -> None:
        self._guarded(lambda: self.store.delete_price_key(self.service))

    @staticmethod
    def _guarded[T](action: Callable[[], T]) -> T:
        try:
            return action()
        except KeyringUnavailable as error:
            raise PricesRefused(Refusal.KEYRING_UNAVAILABLE) from error


@dataclass(frozen=True)
class PriceSettings:
    enabled: bool = False
    # Whether the running app fetches prices once a day on its own.
    daily: bool = False


@dataclass(frozen=True)
class PriceState:
    """What the last fetch left behind; all times in UTC."""

    last_success_at: datetime | None = None
    last_attempt_at: datetime | None = None
    last_problem: str | None = None


# One fetch at a time, whether started by the schedule or by the user.
_running = threading.Lock()


def load_settings(session: Session) -> PriceSettings:
    stored = session.get(Setting, SETTINGS_KEY)
    return (
        PriceSettings() if stored is None else PriceSettings(**json.loads(stored.value))
    )


def load_state(session: Session) -> PriceState:
    stored = session.get(Setting, STATE_KEY)
    if stored is None:
        return PriceState()
    values = json.loads(stored.value)
    for name in ("last_success_at", "last_attempt_at"):
        if values[name] is not None:
            values[name] = datetime.fromisoformat(values[name])
    return PriceState(**values)


def is_due(settings: PriceSettings, state: PriceState, now: datetime) -> bool:
    """Once per day in UTC, the day for which the service counts its calls."""
    if not (settings.enabled and settings.daily):
        return False
    if state.last_attempt_at is None:
        return True
    if state.last_problem is None or (
        state.last_problem == price_client.Problem.LIMIT_REACHED
    ):
        return state.last_attempt_at.date() < now.date()
    return now - state.last_attempt_at >= timedelta(seconds=PRICES_RETRY_SECONDS)


def refresh_if_due(
    engine: sa.Engine, vault: PriceKeyVault, now: datetime | None = None
) -> None:
    now = now or datetime.now(UTC)
    with Session(engine) as session:
        due = is_due(load_settings(session), load_state(session), now)
    if due:
        refresh(engine, vault, now)


def refresh(
    engine: sa.Engine, vault: PriceKeyVault, now: datetime | None = None
) -> PriceState:
    """Fetch the price of every held security, and record how it went.

    The first problem ends the fetch: the next request would most likely fail in
    the same way. Prices that arrived before it are kept, as are all earlier ones.
    """
    now = now or datetime.now(UTC)
    with _running:
        with Session(engine) as session:
            if not load_settings(session).enabled:
                raise PricesRefused(Refusal.DISABLED)
            wanted = _held(session)
            state = load_state(session)
        try:
            key = vault.read()
            if key is None:
                raise PricesRefused(Refusal.KEY_MISSING)
            source = _Source(key, now.date())
            for symbol, currencies in wanted.items():
                # No database transaction is open while the service is asked.
                listings = source.listings(symbol, currencies)
                with Session(engine) as session, session.begin():
                    _keep(session, symbol, currencies, listings, now)
            state = PriceState(last_success_at=now, last_attempt_at=now)
        except PriceServiceError as error:
            state = replace(
                state, last_attempt_at=now, last_problem=error.problem.value
            )
        except PricesRefused as refused:
            state = replace(
                state, last_attempt_at=now, last_problem=refused.reason.value
            )
        with Session(engine) as session, session.begin():
            _store(session, STATE_KEY, _serialized(state))
        return state


class _Source:
    """The service during one fetch; each exchange rate is asked for once."""

    def __init__(self, key: str, today: date) -> None:
        self._key = key
        self._today = today
        self._rates: dict[str, list[Close]] = {}

    def listings(self, symbol: str, currencies: list[str]) -> list[Listing]:
        if symbol not in PRICES_CRYPTO_SYMBOLS:
            return price_client.fetch_listings(self._key, symbol)
        closes = price_client.fetch_closes(
            self._key, PRICES_CRYPTO_SYMBOLS[symbol], self._today
        )
        found = (
            price_client.crypto_listing(
                closes, PRICES_CRYPTO_CURRENCY, currency, self._rates_of(currency)
            )
            for currency in currencies
        )
        return [listing for listing in found if listing is not None]

    def _rates_of(self, currency: str) -> list[Close]:
        # Without a known rate the holding stays without a price.
        if currency not in PRICES_DOLLAR_RATES:
            return []
        if currency not in self._rates:
            self._rates[currency] = price_client.fetch_closes(
                self._key, PRICES_DOLLAR_RATES[currency], self._today
            )
        return self._rates[currency]


def _has_price_source(symbol: str) -> bool:
    """An ISIN names a security without doubt; a ticker may mean something else at
    the service, so only the cryptocurrencies in the configuration are asked for.
    """
    return symbol in PRICES_CRYPTO_SYMBOLS or ISIN.fullmatch(symbol) is not None


def _held(session: Session) -> dict[str, list[str]]:
    """The currencies per symbol that is held now, the oldest prices first.

    A WKN counts as the ISIN that the user entered for it.

    So a limit of calls per day does not always leave out the same securities.
    """
    held: dict[str, list[str]] = {}
    isins = entered_isins(session)
    for (_, own_symbol, currency), rows in trades_by_position(session).items():
        symbol = isins.get(own_symbol, own_symbol)
        if not _has_price_source(symbol) or currency in held.get(symbol, ()):
            continue
        if position_of(as_trade(row) for row in rows).quantity > 0:
            held.setdefault(symbol, []).append(currency)
    fetched: dict[str, datetime] = {}
    for (symbol, _), price in latest_prices(session).items():
        fetched[symbol] = max(price.fetched_at, fetched.get(symbol, price.fetched_at))
    never = datetime.min.replace(tzinfo=UTC)
    return {
        symbol: held[symbol]
        for symbol in sorted(held, key=lambda s: (fetched.get(s, never), s))
    }


def _keep(
    session: Session,
    symbol: str,
    currencies: list[str],
    listings: list[Listing],
    now: datetime,
) -> None:
    for currency in currencies:
        listing = price_client.choose(listings, currency)
        if listing is None:
            continue
        stored = session.scalar(
            sa.select(SecurityPrice).where(
                SecurityPrice.symbol == symbol,
                SecurityPrice.currency == currency,
                SecurityPrice.day == listing.day,
            )
        )
        if stored is None:
            stored = SecurityPrice(symbol=symbol, currency=currency, day=listing.day)
            session.add(stored)
        stored.price = listing.price
        stored.exchange = listing.exchange
        stored.converted_from = listing.converted_from
        stored.fetched_at = now


def _serialized(state: PriceState) -> dict[str, object]:
    values = asdict(state)
    for name in ("last_success_at", "last_attempt_at"):
        if values[name] is not None:
            values[name] = values[name].isoformat()
    return values


def _store(session: Session, key: str, values: dict[str, object]) -> None:
    session.merge(Setting(key=key, value=json.dumps(values)))


def price_key_vault(request: Request) -> PriceKeyVault:
    return request.app.state.price_keys


Vault = Annotated[PriceKeyVault, Depends(price_key_vault)]


class PriceSettingsView(BaseModel):
    enabled: bool
    daily: bool
    # The key itself never leaves the backend.
    key_stored: bool
    last_success_at: datetime | None
    last_attempt_at: datetime | None
    last_problem: str | None


class PriceSettingsChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    daily: bool
    # Absent keeps the stored key.
    key: (
        Annotated[
            str,
            StringConstraints(
                min_length=1,
                max_length=PRICES_MAX_KEY_LENGTH,
                pattern=r"^[A-Za-z0-9._-]+$",
            ),
        ]
        | None
    ) = None


router = APIRouter(prefix="/securities/prices")


@router.get("")
def read_price_settings(session: DatabaseSession, vault: Vault) -> PriceSettingsView:
    return _view(session, vault)


@router.put("")
def change_price_settings(
    data: PriceSettingsChange, session: DatabaseSession, vault: Vault
) -> PriceSettingsView:
    try:
        if data.key is not None:
            vault.write(data.key)
        elif data.enabled and vault.read() is None:
            raise PricesRefused(Refusal.KEY_MISSING)
    except PricesRefused as refused:
        raise _refused(refused.reason) from None
    _store(session, SETTINGS_KEY, asdict(PriceSettings(data.enabled, data.daily)))
    session.commit()
    return _view(session, vault)


@router.delete("/key")
def delete_price_key(session: DatabaseSession, vault: Vault) -> PriceSettingsView:
    """Forget the key and switch the connection off, which is useless without it."""
    try:
        vault.delete()
    except PricesRefused as refused:
        raise _refused(refused.reason) from None
    settings = replace(load_settings(session), enabled=False)
    _store(session, SETTINGS_KEY, asdict(settings))
    session.commit()
    return _view(session, vault)


@router.post("/refresh")
async def refresh_prices(request: Request, vault: Vault) -> PriceSettingsView:
    """Fetch the prices now. Those that arrived before a problem are kept."""
    engine = request.app.state.database
    try:
        # In a thread: the service may take a while to answer.
        state = await run_in_threadpool(refresh, engine, vault)
    except PricesRefused as refused:
        raise _refused(refused.reason) from None
    if state.last_problem in Refusal:
        raise _refused(Refusal(state.last_problem))
    if state.last_problem is not None:
        raise HTTPException(502, state.last_problem)
    with Session(engine) as session:
        return _view(session, vault)


def _refused(reason: Refusal) -> HTTPException:
    return HTTPException(503 if reason is Refusal.KEYRING_UNAVAILABLE else 409, reason)


def _view(session: Session, vault: PriceKeyVault) -> PriceSettingsView:
    settings = load_settings(session)
    state = load_state(session)
    try:
        key_stored = vault.read() is not None
    except PricesRefused as refused:
        raise _refused(refused.reason) from None
    return PriceSettingsView(
        enabled=settings.enabled,
        daily=settings.daily,
        key_stored=key_stored,
        last_success_at=state.last_success_at,
        last_attempt_at=state.last_attempt_at,
        last_problem=state.last_problem,
    )
