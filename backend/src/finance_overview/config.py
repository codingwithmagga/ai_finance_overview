"""Settings that several modules share."""

from dataclasses import dataclass

# Deliberately not configurable: the app must never be reachable from a network.
HOST = "127.0.0.1"
# The names under which a browser on this computer may address the app.
LOCAL_HOST_NAMES = (HOST, "localhost")
DEFAULT_PORT = 8000
# A port of its own, so that a running demo is never taken for the real app.
DEMO_PORT = 8001
PORT_VARIABLE = "FINANCE_OVERVIEW_PORT"


@dataclass(frozen=True)
class ImportLimits:
    """Bounds for imported files, which are untrusted."""

    # One statement file, also inside an archive.
    max_file_bytes: int = 10 * 1024 * 1024
    max_archive_bytes: int = 10 * 1024 * 1024
    # All files of one archive together, unpacked.
    max_unpacked_bytes: int = 50 * 1024 * 1024
    max_archive_members: int = 1000
    # Many tiny XML elements need far more memory than their bytes.
    max_elements: int = 500_000
    max_depth: int = 50
    max_csv_rows: int = 100_000
    max_csv_columns: int = 200

    @property
    def max_request_bytes(self) -> int:
        """The largest request body: the largest upload as base64, and decisions."""
        encoded = 4 * ((max(self.max_file_bytes, self.max_archive_bytes) + 2) // 3)
        return encoded + 1024 * 1024


# How far apart the booking dates of the two sides of a transfer may be. Banks
# book on different days, and weekends and holidays add more.
TRANSFER_WINDOW_DAYS = 5

# Recurring payments. A series needs this many payments; a yearly one backed by
# a direct debit mandate needs one fewer, because its mandate is strong evidence.
RECURRING_MIN_PAYMENTS = 3
RECURRING_MIN_YEARLY_MANDATE_PAYMENTS = 2
# Weekly shopping lines up by chance more easily than monthly payments do.
RECURRING_MIN_WEEKLY_PAYMENTS = 4
# How much a payment may differ from the one before it, in percent of the
# larger one, if only the counterparty ties the payments together. Prices
# change; a different contract at the same provider differs by more.
RECURRING_AMOUNT_TOLERANCE_PERCENT = 30
# How many periods in a row may be missing inside a series (a pause).
RECURRING_MAX_SKIPPED_PERIODS = 3
# A payment service such as PayPal debits every purchase with one mandate and
# its own name. Its purpose names the merchant after this phrase; the merchant
# ends where the bank's SEPA fields or the service's own markers begin.
RECURRING_MERCHANT_PHRASE = "Ihr Einkauf bei"
RECURRING_MERCHANT_END = (
    r"(?:(?:EREF|MREF|CRED|IBAN|BIC|SVWZ|ABWA|ABWE|KREF|PURP)\s*[:+]"
    r"|PP\.\d+\.PP\b|PAYPAL\b)"
)
# A price increase counts as a reason to look at a subscription for this long.
RECURRING_RECENT_PRICE_CHANGE_DAYS = 365

# Backups. A backup is protected by its passphrase alone once it leaves this
# computer, so a short one is refused. The upper bound only limits the request.
BACKUP_MIN_PASSPHRASE_LENGTH = 12
BACKUP_MAX_PASSPHRASE_LENGTH = 1024
# Automatic backups: how many to keep by default and at most, and how often the
# running app looks whether one is due.
AUTOMATIC_BACKUP_DEFAULT_KEEP = 7
AUTOMATIC_BACKUP_MAX_KEEP = 100
AUTOMATIC_BACKUP_CHECK_SECONDS = 15 * 60

# Contracts. Deadlines this many days ahead are shown on the start page unless
# the user sets another lead time, which may be up to the maximum.
CONTRACT_DEFAULT_LEAD_DAYS = 30
CONTRACT_MAX_LEAD_DAYS = 365
# Dates of contracts and the length of a term or notice period are bounded, so
# that every computed date stays a valid calendar date.
CONTRACT_EARLIEST_DATE = (1900, 1, 1)
CONTRACT_LATEST_DATE = (2199, 12, 31)
CONTRACT_MAX_TERM_YEARS = 100
# How many recurring series may pay for one contract.
CONTRACT_MAX_SERIES = 100

# Paperless-ngx, one of the allowed outgoing connections. Only the backend talks to
# it, reads only, and gives up quickly: a slow or broken instance must never
# hold up the app.
PAPERLESS_API_VERSION = 10
PAPERLESS_TIMEOUT_SECONDS = 5
PAPERLESS_MAX_RESPONSE_BYTES = 1024 * 1024
PAPERLESS_MAX_URL_LENGTH = 500
PAPERLESS_MAX_TOKEN_LENGTH = 256
# Documents asked for in one request when checking that linked ones exist.
PAPERLESS_MAX_IDS_PER_REQUEST = 100
# Receipt suggestions: documents per search request, with their content, and
# the larger bound such an answer may have.
PAPERLESS_MAX_CANDIDATES_PER_SEARCH = 25
PAPERLESS_MAX_SEARCH_RESPONSE_BYTES = 8 * 1024 * 1024
PAPERLESS_MAX_SUGGESTIONS = 10
# Days around the reference date of a transaction; yearly invoices often
# arrive weeks early. The user can change both.
PAPERLESS_DEFAULT_WINDOW_DAYS = 14
PAPERLESS_DEFAULT_YEARLY_WINDOW_DAYS = 45
PAPERLESS_MAX_WINDOW_DAYS = 366
# Tags or document types the user can exclude, and how many are read to
# choose from.
PAPERLESS_MAX_EXCLUDED = 200
PAPERLESS_MAX_CHOICES = 2000
PAPERLESS_CHOICES_PAGE_SIZE = 250
PAPERLESS_MAX_NAME_LENGTH = 256
# One document read whole for field suggestions, and the part of its text that
# is read: contract terms are on the first pages, and long texts only cost time.
PAPERLESS_MAX_DOCUMENT_RESPONSE_BYTES = 4 * 1024 * 1024
CONTRACT_DOCUMENT_MAX_CHARS = 100_000

# Market prices from EODHD, another allowed outgoing connection. The host is
# fixed, so that the key can never be sent anywhere else.
PRICES_HOST = "eodhd.com"
PRICES_TIMEOUT_SECONDS = 10
PRICES_MAX_RESPONSE_BYTES = 256 * 1024
PRICES_MAX_KEY_LENGTH = 128
# One security is listed on many exchanges; more than this are not read.
PRICES_MAX_LISTINGS = 100
# Where to take the price from if the security is listed there, best first.
PRICES_PREFERRED_EXCHANGES = ("XETRA", "F")
# A listing whose last price is this much older than the newest one of the same
# security is no longer traded.
PRICES_MAX_LISTING_LAG_DAYS = 7
# Cryptocurrencies by the ticker of the broker. Only listed ones are asked for,
# since a ticker alone may mean something else at the service. All are quoted in
# US dollars: not every one has a price in euros.
PRICES_CRYPTO_SYMBOLS = {"BTC": "BTC-USD.CC", "ETH": "ETH-USD.CC"}
PRICES_CRYPTO_EXCHANGE = "CC"
PRICES_CRYPTO_CURRENCY = "USD"
# US dollars per unit of a currency that a holding may be in.
PRICES_DOLLAR_RATES = {"EUR": "EURUSD.FOREX"}
# How many days back a daily series is read, and how much older than the price
# the exchange rate may be: currencies are not traded on weekends and holidays.
PRICES_SERIES_DAYS = 14
PRICES_MAX_RATE_LAG_DAYS = 7
# Decimal places of a converted price, which has no exact decimal form.
PRICES_CONVERTED_PLACES = 6
# How often the running app looks whether the daily fetch is due, and how long
# it waits after a failed one, such as at a start without a network.
PRICES_CHECK_SECONDS = 15 * 60
PRICES_RETRY_SECONDS = 60 * 60

# Transactions without proof. Smaller expenses are left out unless the user
# sets another minimum, which applies in the currency of each transaction.
PROOF_DEFAULT_MIN_AMOUNT = "50.00"
# Whole units the minimum may have, so that it fits every amount.
PROOF_MAX_MIN_AMOUNT_DIGITS = 12

# Category suggestions from a language model that runs on this computer in
# Ollama, the third allowed connection. The address is fixed: descriptions of
# transactions must never leave this computer.
LOCAL_MODEL_HOST = "127.0.0.1"
LOCAL_MODEL_PORT = 11434
LOCAL_MODEL_DEFAULT_NAME = "qwen3.5:4b"
LOCAL_MODEL_MAX_NAME_LENGTH = 100
# Asking what is installed is quick; an answer takes long without a graphics
# card, and the first one also loads the model.
LOCAL_MODEL_CHECK_TIMEOUT_SECONDS = 5
LOCAL_MODEL_ANSWER_TIMEOUT_SECONDS = 300
LOCAL_MODEL_MAX_RESPONSE_BYTES = 1024 * 1024
# Payees per question. Cancelling waits for the running question, so few.
LOCAL_MODEL_BATCH_SIZE = 5
LOCAL_MODEL_MAX_PAYEE_CHARS = 80
LOCAL_MODEL_MAX_PURPOSE_CHARS = 140
# The model silently drops what exceeds its context, so the list of categories
# is bounded to leave room for the payees and the answer.
LOCAL_MODEL_CONTEXT_TOKENS = 4096
LOCAL_MODEL_MAX_ANSWER_TOKENS = 400
LOCAL_MODEL_MAX_CATEGORY_CHARS = 6000
# How long the model stays in memory after an answer; it takes several GB.
LOCAL_MODEL_KEEP_ALIVE = "1m"
