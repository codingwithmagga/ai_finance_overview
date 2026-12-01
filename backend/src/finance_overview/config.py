"""Settings that several modules share."""

# Deliberately not configurable: the app must never be reachable from a network.
HOST = "127.0.0.1"
# The names under which a browser on this computer may address the app.
LOCAL_HOST_NAMES = (HOST, "localhost")
DEFAULT_PORT = 8000
# A port of its own, so that a running demo is never taken for the real app.
DEMO_PORT = 8001
PORT_VARIABLE = "FINANCE_OVERVIEW_PORT"
