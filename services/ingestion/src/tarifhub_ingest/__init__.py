"""tarifhub ingestion service.

Harmonization of Swiss ambulatory tariff data (a model may fill non-billing fields). Everything in this
package runs *before* the freeze line: load -> parse -> map -> validate -> score
-> flag -> freeze -> store -> audit. After a record is frozen it is an immutable,
versioned, hashed fact that the (separate) serving service returns deterministically.
"""

__version__ = "0.1.0"
