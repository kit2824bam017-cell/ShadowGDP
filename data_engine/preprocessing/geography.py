from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GeoResolution:
    geo_code: str
    geo_name: str
    geo_type: str
    parent_code: str | None = None


# Controlled geography registry: strictly maps verified official names without guessing.
CANONICAL_GEOS: dict[str, GeoResolution] = {
    "INDIA": GeoResolution("IND", "India", "country", None),
    "ALL INDIA": GeoResolution("IND", "India", "country", None),
    # Power Grid Regions (distinct from individual states!)
    "NORTHERN": GeoResolution("IND-REG-NORTH", "Northern Region", "power_region", "IND"),
    "NORTHERN REGION": GeoResolution("IND-REG-NORTH", "Northern Region", "power_region", "IND"),
    "WESTERN": GeoResolution("IND-REG-WEST", "Western Region", "power_region", "IND"),
    "WESTERN REGION": GeoResolution("IND-REG-WEST", "Western Region", "power_region", "IND"),
    "SOUTHERN": GeoResolution("IND-REG-SOUTH", "Southern Region", "power_region", "IND"),
    "SOUTHERN REGION": GeoResolution("IND-REG-SOUTH", "Southern Region", "power_region", "IND"),
    "EASTERN": GeoResolution("IND-REG-EAST", "Eastern Region", "power_region", "IND"),
    "EASTERN REGION": GeoResolution("IND-REG-EAST", "Eastern Region", "power_region", "IND"),
    "NORTH EASTERN": GeoResolution("IND-REG-NE", "North Eastern Region", "power_region", "IND"),
    "NORTH-EASTERN": GeoResolution("IND-REG-NE", "North Eastern Region", "power_region", "IND"),
    "NORTH EASTERN REGION": GeoResolution("IND-REG-NE", "North Eastern Region", "power_region", "IND"),
    # Pilot State + Major Indian States
    "TAMIL NADU": GeoResolution("IND-TN", "Tamil Nadu", "state", "IND"),
    "ANDHRA PRADESH": GeoResolution("IND-AP", "Andhra Pradesh", "state", "IND"),
    "KARNATAKA": GeoResolution("IND-KA", "Karnataka", "state", "IND"),
    "KERALA": GeoResolution("IND-KL", "Kerala", "state", "IND"),
    "TELANGANA": GeoResolution("IND-TG", "Telangana", "state", "IND"),
    "PUDUCHERRY": GeoResolution("IND-PY", "Puducherry", "union_territory", "IND"),
    "MAHARASHTRA": GeoResolution("IND-MH", "Maharashtra", "state", "IND"),
    "GUJARAT": GeoResolution("IND-GJ", "Gujarat", "state", "IND"),
    "DELHI": GeoResolution("IND-DL", "Delhi", "union_territory", "IND"),
    "UTTAR PRADESH": GeoResolution("IND-UP", "Uttar Pradesh", "state", "IND"),
    "RAJASTHAN": GeoResolution("IND-RJ", "Rajasthan", "state", "IND"),
    "MADHYA PRADESH": GeoResolution("IND-MP", "Madhya Pradesh", "state", "IND"),
    "WEST BENGAL": GeoResolution("IND-WB", "West Bengal", "state", "IND"),
    "ODISHA": GeoResolution("IND-OD", "Odisha", "state", "IND"),
    "BIHAR": GeoResolution("IND-BR", "Bihar", "state", "IND"),
    "PUNJAB": GeoResolution("IND-PB", "Punjab", "state", "IND"),
    "HARYANA": GeoResolution("IND-HR", "Haryana", "state", "IND"),
    "CHHATTISGARH": GeoResolution("IND-CG", "Chhattisgarh", "state", "IND"),
    "CHHATISGARH": GeoResolution("IND-CG", "Chhattisgarh", "state", "IND"),
    "JHARKHAND": GeoResolution("IND-JH", "Jharkhand", "state", "IND"),
    "ASSAM": GeoResolution("IND-AS", "Assam", "state", "IND"),
    "HIMACHAL PRADESH": GeoResolution("IND-HP", "Himachal Pradesh", "state", "IND"),
    "JAMMU AND KASHMIR": GeoResolution("IND-JK", "Jammu and Kashmir", "union_territory", "IND"),
    "LADAKH": GeoResolution("IND-LA", "Ladakh", "union_territory", "IND"),
    "UTTARAKHAND": GeoResolution("IND-UK", "Uttarakhand", "state", "IND"),
    "GOA": GeoResolution("IND-GA", "Goa", "state", "IND"),
    "ARUNACHAL PRADESH": GeoResolution("IND-AR", "Arunachal Pradesh", "state", "IND"),
    "MANIPUR": GeoResolution("IND-MN", "Manipur", "state", "IND"),
    "MEGHALAYA": GeoResolution("IND-ML", "Meghalaya", "state", "IND"),
    "MIZORAM": GeoResolution("IND-MZ", "Mizoram", "state", "IND"),
    "NAGALAND": GeoResolution("IND-NL", "Nagaland", "state", "IND"),
    "SIKKIM": GeoResolution("IND-SK", "Sikkim", "state", "IND"),
    "TRIPURA": GeoResolution("IND-TR", "Tripura", "state", "IND"),
    "ANDAMAN & NICOBAR ISLANDS": GeoResolution("IND-AN", "Andaman and Nicobar Islands", "union_territory", "IND"),
    "LAKSHADWEEP": GeoResolution("IND-LD", "Lakshadweep", "union_territory", "IND"),
    "BHUTAN": GeoResolution("BTN", "Bhutan", "country", None),
    # Indian Major Ports (kept distinct from district-level economic units!)
    "SMP KOLKATA": GeoResolution("PORT-INCCU", "SMP Kolkata", "major_port", "IND-WB"),
    "KDS": GeoResolution("PORT-INCCU", "SMP Kolkata (KDS)", "major_port", "IND-WB"),
    "SMP HALDIA": GeoResolution("PORT-INHAL", "SMP Haldia", "major_port", "IND-WB"),
    "HDC": GeoResolution("PORT-INHAL", "SMP Haldia (HDC)", "major_port", "IND-WB"),
    "KOLKATA": GeoResolution("PORT-INCCU", "SMP Kolkata", "major_port", "IND-WB"),
    "PARADIP": GeoResolution("PORT-INPRT", "Paradip Port", "major_port", "IND-OD"),
    "VISAKHAPATNAM": GeoResolution("PORT-INVTZ", "Visakhapatnam Port", "major_port", "IND-AP"),
    "KAMARAJAR": GeoResolution("PORT-INKAM", "Kamarajar Port (Ennore)", "major_port", "IND-TN"),
    "KAMARAJAR (ENNORE)": GeoResolution("PORT-INKAM", "Kamarajar Port (Ennore)", "major_port", "IND-TN"),
    "CHENNAI": GeoResolution("PORT-INMAA", "Chennai Port", "major_port", "IND-TN"),
    "V.O. CHIDAMBARANAR": GeoResolution("PORT-INTUT", "V.O. Chidambaranar Port", "major_port", "IND-TN"),
    "V. O. CHIDAMBARANAR": GeoResolution("PORT-INTUT", "V.O. Chidambaranar Port", "major_port", "IND-TN"),
    "V.O.C.": GeoResolution("PORT-INTUT", "V.O. Chidambaranar Port", "major_port", "IND-TN"),
    "COCHIN": GeoResolution("PORT-INCOK", "Cochin Port", "major_port", "IND-KL"),
    "NEW MANGALORE": GeoResolution("PORT-INNML", "New Mangalore Port", "major_port", "IND-KA"),
    "MORMUGAO": GeoResolution("PORT-INMRM", "Mormugao Port", "major_port", "IND"),
    "MUMBAI": GeoResolution("PORT-INBOM", "Mumbai Port", "major_port", "IND-MH"),
    "JAWAHARLAL NEHRU": GeoResolution("PORT-INNSA", "Jawaharlal Nehru Port (JNPA)", "major_port", "IND-MH"),
    "JNPA": GeoResolution("PORT-INNSA", "Jawaharlal Nehru Port (JNPA)", "major_port", "IND-MH"),
    "DEENDAYAL": GeoResolution("PORT-INIXY", "Deendayal Port (Kandla)", "major_port", "IND-GJ"),
    "DEENDAYAL (KANDLA)": GeoResolution("PORT-INIXY", "Deendayal Port (Kandla)", "major_port", "IND-GJ"),
    "ALL MAJOR PORTS": GeoResolution("IND-MAJOR-PORTS", "All Major Ports (India)", "port_aggregate", "IND"),
    "ALL NON-MAJOR PORTS": GeoResolution("IND-NONMAJOR-PORTS", "All Non-Major Ports (India)", "port_aggregate", "IND"),
}


def resolve_geography(raw_label: str) -> GeoResolution | None:
    """Resolve an official label to a canonical GeoResolution, or None if ambiguous/unmapped."""
    normalized = " ".join(raw_label.upper().replace(".", ". ").split()).replace(". ", ".")
    # Try exact normalized forms
    candidates = [
        " ".join(raw_label.upper().split()),
        normalized,
        " ".join(raw_label.upper().replace("PORT", "").split()),
    ]
    for candidate in candidates:
        if candidate in CANONICAL_GEOS:
            return CANONICAL_GEOS[candidate]
    return None
