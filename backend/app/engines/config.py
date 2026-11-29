"""Tunable planning parameters and impact factors.

Impact factors are explicit ASSUMPTIONS for estimation, surfaced in the UI and
README. Replace them with locally sourced factors before any real reporting.
"""
DEMAND_WINDOW_DAYS = 28        # history used for the demand estimate
DEMAND_HALF_LIFE_DAYS = 10     # recency weighting of the demand estimate
PROTECTION_DAYS = 30           # a donor keeps this many days of its own demand
SAFETY_DAYS = 7                # plus this safety reserve
CONFIDENCE_HALF_LIFE_DAYS = 7  # trust in a stock figure halves every 7 days since last count
CONFIDENCE_REJECT = 0.2        # below this, a donor's figure is too stale to match on
CONFIDENCE_VERIFY = 0.5        # below this, donor must re-count on approval
MAX_TRAVEL_MIN = 150           # road travel budget for a transfer
MAX_COLD_CHAIN_TRAVEL_MIN = 90 # tighter for cold-chain items
ROAD_FACTOR = 1.35             # straight-line km -> road km
URBAN_SPEED_KMH = 22           # Lagos average road speed (assumption)
HANDLING_MIN = 15

MATCH_WEIGHTS = {"coverage": 0.40, "confidence": 0.25, "delivery": 0.20, "rescue": 0.15}

# ---- impact assumptions (estimates) ----
CO2E_KG_PER_KG_PHARMA_WASTE = 2.0  # incineration + replacement manufacture, assumption
CO2E_KG_PER_VEHICLE_KM = 0.25      # light vehicle, assumption
EMERGENCY_PROCUREMENT_TRIP_KM = 40 # round trip to a distributor for an emergency buy, assumption
