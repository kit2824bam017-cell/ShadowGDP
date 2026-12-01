from __future__ import annotations

from dataclasses import dataclass

from data_engine.preprocessing.geography import CANONICAL_GEOS


@dataclass(frozen=True)
class PortSpatialAttribution:
    """Separates physical port site coordinates/host state from economic catchment notes."""

    port_code: str
    port_name: str
    host_state_code: str
    latitude: float
    longitude: float
    catchment_scope: str
    attribution_note: str


# Authoritative coordinates for Tamil Nadu Major Ports (stored distinctly from district GDP)
TAMIL_NADU_MAJOR_PORTS: dict[str, PortSpatialAttribution] = {
    "PORT-INMAA": PortSpatialAttribution(
        port_code="PORT-INMAA",
        port_name="Chennai Port",
        host_state_code="IND-TN",
        latitude=13.0844,
        longitude=80.2906,
        catchment_scope="multi_state_hinterland",
        attribution_note="Physical site in Chennai, Tamil Nadu; serves wider southern/central industrial corridor.",
    ),
    "PORT-INKAM": PortSpatialAttribution(
        port_code="PORT-INKAM",
        port_name="Kamarajar Port (Ennore)",
        host_state_code="IND-TN",
        latitude=13.2610,
        longitude=80.3260,
        catchment_scope="multi_state_hinterland",
        attribution_note="Physical site in Tiruvallur coast, Tamil Nadu; handles coal/energy/automobiles.",
    ),
    "PORT-INTUT": PortSpatialAttribution(
        port_code="PORT-INTUT",
        port_name="V.O. Chidambaranar Port",
        host_state_code="IND-TN",
        latitude=8.7550,
        longitude=78.1880,
        catchment_scope="southern_tamil_nadu_hinterland",
        attribution_note="Physical site in Thoothukudi, Tamil Nadu; cargo not automatically attributed solely to host district GDP.",
    ),
}


def resolve_indicator_spatial_level(source_code: str, geo_code: str) -> str:
    """Return explicit spatial resolution without disaggregating coarse indicators to districts."""
    if geo_code.startswith("PORT-"):
        return "major_port"
    if geo_code.startswith("IND-REG-"):
        return "power_region"
    if geo_code == "IND":
        return "country"
    if geo_code.startswith("IND-TN-DIST-"):
        return "district"
    if geo_code.startswith("IND-") and len(geo_code) == 6:
        return "state"
    for canonical in CANONICAL_GEOS.values():
        if canonical.geo_code == geo_code:
            return canonical.geo_type
    return "unknown"
