"""Invented exports of the comdirect securities account."""

HEADER = (
    "Buchungstag",
    "Geschäftstag",
    "Stück / Nom.",
    "Bezeichnung",
    "WKN",
    "Währung",
    "Ausführungskurs",
    "Umsatz in EUR",
    # Every line ends with a delimiter.
    "",
)
TITLE = ("Umsätze Depot ", "Zeitraum: 01.01.2026 - 31.03.2026", "")
WKN = "INV001"
NAME = "INVENTED WORLD ETF"


def line(*fields: str) -> str:
    return ";".join(f'"{field}"' if field else "" for field in fields) + "\n"


def trade(**values: str) -> tuple[str, ...]:
    """A purchase of two and a half shares by default."""
    defaults = {
        "Buchungstag": "10.03.2026",
        "Geschäftstag": "06.03.2026",
        "Stück / Nom.": "2.5",
        "Bezeichnung": NAME,
        "WKN": WKN,
        "Währung": "EUR",
        "Ausführungskurs": "100,40",
        "Umsatz in EUR": "251,00",
    }
    unknown = set(values) - set(HEADER)
    assert not unknown, unknown
    return tuple((defaults | values).get(name, "") for name in HEADER)


def export(*rows: tuple[str, ...], title: tuple[str, ...] = TITLE) -> bytes:
    text = ";\n" + line(*title) + "\n" + line(*HEADER) + "".join(line(*r) for r in rows)
    return text.encode("windows-1252")
