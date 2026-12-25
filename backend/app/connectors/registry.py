"""Registry mapping connector_type strings to connector instances."""

from typing import Dict, List

from app.connectors.arbeitnow import ArbeitnowConnector
from app.connectors.ashby import AshbyConnector
from app.connectors.base import BaseJobConnector
from app.connectors.greenhouse import GreenhouseConnector
from app.connectors.lever import LeverConnector
from app.connectors.remoteok import RemoteOKConnector
from app.connectors.remotive import RemotiveConnector

_CONNECTORS: Dict[str, BaseJobConnector] = {
    c.connector_type: c
    for c in (
        RemotiveConnector(),
        ArbeitnowConnector(),
        RemoteOKConnector(),
        GreenhouseConnector(),
        LeverConnector(),
        AshbyConnector(),
    )
}


def get_connector(connector_type: str) -> BaseJobConnector:
    """Return a registered connector or raise KeyError."""
    key = connector_type.strip().lower()
    if key not in _CONNECTORS:
        raise KeyError(f"Unsupported connector_type '{connector_type}'. Available: {sorted(_CONNECTORS.keys())}")
    return _CONNECTORS[key]


def list_connectors() -> List[BaseJobConnector]:
    """Return all registered job connectors."""
    return list(_CONNECTORS.values())
