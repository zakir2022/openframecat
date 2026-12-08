"""OpenFrameCat: an open dataset of metal sites in framework catalysts.

Plan the calculations, write job bundles for the DFT server, read the results
into a schema-checked database, analyse them, benchmark ML potentials against
them, and publish them with a static web browser and a data card.

Typical use::

    from openframecat import Database, site_table

    db = Database("openframecat.db")
    db.ingest_bundle("runs/pilot/02-reference")
    rows = site_table(db)
"""

__version__ = "0.1.0.dev0"

from .analysis import site_table, volcano
from .db import Database
from .protocol import DEFAULT_PROTOCOL, Protocol, get_protocol
from .schema import SCHEMA_VERSION, Record, validate

__all__ = [
    "DEFAULT_PROTOCOL",
    "SCHEMA_VERSION",
    "Database",
    "Protocol",
    "Record",
    "get_protocol",
    "site_table",
    "validate",
    "volcano",
]
