"""KB v0.2-derived reference data the engine reads (frozen structure)."""

# §R1 cuisine_group -> zone
GROUP_ZONE = {
    "north_indian":"North","mughlai_nawabi":"North",
    "south_indian":"South","west_indian":"West","east_indian":"East",
    "central_indian":"Central","northeast_indian":"Northeast",
    "street_food":"PanIndia",
}
def zone_of_group(g): return GROUP_ZONE.get(g, "Global")

# state -> zone (§R1)
STATE_ZONE = {
 "Delhi":"North","Punjab":"North","Haryana":"North","UP":"North","Uttar Pradesh":"North",
 "Uttarakhand":"North","HP":"North","Himachal Pradesh":"North","J&K":"North","Jammu & Kashmir":"North",
 "Maharashtra":"West","Gujarat":"West","Goa":"West",
 "TN":"South","Tamil Nadu":"South","Kerala":"South","Karnataka":"South","AP":"South",
 "Andhra Pradesh":"South","Telangana":"South",
 "WB":"East","West Bengal":"East","Odisha":"East","Bihar":"East","Jharkhand":"East",
 "MP":"Central","Madhya Pradesh":"Central","Chhattisgarh":"Central",
 "Assam":"Northeast",
 # palette override: Rajasthan = palette-North / diet-West
 "Rajasthan":"North",
}
def zone_of_state(s): return STATE_ZONE.get(s, None)

# RFC-KB-002 §3.2: state -> comfort_hero sub-zone key, derived from KB §R3's OWN named
# sub-zone keys (West_Maharashtra, West_Gujarat, South_TamilNadu, South_Kerala, East_Bengal) --
# not an invented rule. A state absent here (e.g. Karnataka) has no sub-zone: per-condition
# resolution falls back to its broad zone, or empty if that condition has no broad cell either.
SUBZONE_OF_STATE = {
 "Maharashtra":"West_Maharashtra",
 "Gujarat":"West_Gujarat",
 "TN":"South_TamilNadu","Tamil Nadu":"South_TamilNadu",
 "Kerala":"South_Kerala",
 "WB":"East_Bengal","West Bengal":"East_Bengal",
}

# broad-region adjacency (for the 0.15 "adjacent zone" palette tier)
ADJACENT = {
 "North":{"Central","West","East"},
 "South":{"West","East"},
 "West":{"North","Central","South"},
 "East":{"North","Central","South","Northeast"},
 "Central":{"North","West","East"},
 "Northeast":{"East"},
}

# §Z1 season windows (India default); month(1-12) -> season
def season_of_month(m):
    if m in (3,4,5,6): return "summer"
    if m in (7,8,9):   return "monsoon"       # Jun-Sep overlap; keep Jun summer-leaning
    if m in (12,1,2):  return "winter"
    return "transitional"                      # Oct-Nov post-monsoon

# weather_affinity tag semantics for m_season / m_weather
WE_COOL = {"hot_weather","rainy"}   # matches catalogue weather_affinity vocab   # cooling/light-leaning tags present in catalogue
WE_WARM = {"cold_weather"}
