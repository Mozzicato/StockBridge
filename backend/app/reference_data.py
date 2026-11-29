"""Simulated reference network: 12 facilities across Lagos and 12 items.

All facility names are FICTIONAL and all figures are SIMULATED for demonstration.
Coordinates are approximate neighbourhood centroids. Unit costs are illustrative NGN.
"""

FACILITIES = [
    # id, name, kind, area, lat, lon, cold_chain, scale
    ("SUR", "Surulere Maternity Hospital", "public", "Surulere", 6.5000, 3.3500, True, 1.0),
    ("YAB", "Yaba Mainland Medical Centre", "private", "Yaba", 6.5095, 3.3711, True, 0.6),
    ("IKJ", "Ikeja Central Hospital", "public", "Ikeja", 6.6018, 3.3515, True, 1.3),
    ("IKD", "Ikorodu District Hospital", "public", "Ikorodu", 6.6194, 3.5105, True, 0.9),
    ("AJE", "Ajegunle Primary Health Centre", "phc", "Ajegunle", 6.4580, 3.3240, False, 0.35),
    ("LEK", "Lekki Specialist Clinic", "private", "Lekki", 6.4474, 3.4723, True, 0.5),
    ("VIC", "Victoria Island Medical", "private", "Victoria Island", 6.4281, 3.4219, True, 0.5),
    ("OSH", "Oshodi Community Hospital", "public", "Oshodi", 6.5550, 3.3430, True, 0.9),
    ("APA", "Apapa Port Health Clinic", "private", "Apapa", 6.4489, 3.3590, True, 0.4),
    ("MUS", "Mushin Primary Health Centre", "phc", "Mushin", 6.5300, 3.3550, True, 0.35),
    ("AGE", "Agege General Hospital", "public", "Agege", 6.6180, 3.3209, True, 1.0),
    ("EPE", "Epe Primary Health Centre", "phc", "Epe", 6.5841, 3.9834, False, 0.3),
]

RESOURCES = [
    # id, name, category, unit, cost_ngn, cold_chain, waste_kg_per_unit, critical, lead_time, base_daily_demand,
    # keywords, controlled (NAFDAC Controlled Medicines Regulations: never redistributed peer-to-peer)
    ("OXY", "Oxytocin 10 IU/ml injection", "medicine", "ampoule", 450, True, 0.008, True, 10, 12,
     "oxytocin pitocin oxy", False),
    ("MIS", "Misoprostol 200 mcg tablet", "medicine", "tablet", 250, False, 0.002, True, 14, 10,
     "misoprostol cytotec miso", False),
    ("MGS", "Magnesium sulphate 50% 10 ml injection", "medicine", "ampoule", 900, False, 0.02, True, 21, 3,
     "magnesium sulphate mgso4 mag", False),
    ("AMX", "Amoxicillin 500 mg capsule", "medicine", "capsule", 60, False, 0.001, False, 14, 120,
     "amoxicillin amoxil amox", False),
    ("ACT", "Artemether/Lumefantrine 20/120 mg (24 tabs)", "medicine", "pack", 1800, False, 0.03, True, 14, 15,
     "artemether lumefantrine coartem act antimalarial", False),
    ("ORS", "Oral rehydration salts sachet", "medicine", "sachet", 150, False, 0.03, False, 14, 20,
     "ors oral rehydration sachet", False),
    ("CEF", "Ceftriaxone 1 g injection vial", "medicine", "vial", 1200, False, 0.012, True, 14, 18,
     "ceftriaxone rocephin ceftri", False),
    ("GLV", "Examination gloves (box of 100)", "consumable", "box", 6500, False, 0.6, False, 7, 4,
     "gloves glove examination", False),
    ("SYR", "Syringes 5 ml (box of 100)", "consumable", "box", 5000, False, 0.5, False, 7, 3,
     "syringe syringes 5ml", False),
    ("RDT", "Malaria rapid diagnostic test (Pf)", "consumable", "test", 600, False, 0.02, True, 21, 30,
     "malaria rdt mrdt test kit rapid diagnostic", False),
    ("PTH", "Pethidine 50 mg/ml injection", "medicine", "ampoule", 1500, False, 0.01, False, 14, 2,
     "pethidine meperidine", True),
    ("NSL", "Normal saline 0.9% 500 ml", "medicine", "bag", 1000, False, 0.55, False, 10, 25,
     "normal saline ns infusion drip", False),
]

DEPARTMENTS = ["Maternity", "Emergency", "Outpatient", "Surgery", "Paediatrics", "Medical ward"]

# Designed demonstration scenarios (facility, resource) -> overrides.
#   dos            target days of stock today
#   demand_mult    multiplier on base demand for this facility/item
#   lots           extra on-hand lots as (qty, days_to_expiry)
#   count_age      days since last physical count
#   eta            expected purchase-order delivery (days from today)
SCENARIOS = {
    # 1. Recipient approaching a stockout of a critical maternal-health medicine
    ("SUR", "OXY"): {"dos": 2.5, "eta": 7, "count_age": 0},
    # 2. Nearby donor with verified, cold-chained oxytocin that will expire unused
    ("YAB", "OXY"): {"dos": 0, "demand_mult": 0.4, "lots": [(240, 26), (90, 300)], "count_age": 1},
    # 3. Big stock but it needs it all for its own demand — blocked by donor reserve
    ("IKJ", "OXY"): {"dos": 20, "count_age": 1},
    # 4. Apparently plenty, but last counted 20 days ago — too stale to trust
    ("APA", "OXY"): {"dos": 75, "count_age": 20},
    # 4b. Plenty and fresh, but too far for a cold-chain run
    ("IKD", "OXY"): {"dos": 75, "count_age": 1},
    # 5. Has stock but no verified cold storage — cold-chain item cannot be sourced from it
    ("AJE", "OXY"): {"dos": 60, "count_age": 2},
    # 6. Antimalarial batch about to expire in a low-demand private clinic
    ("LEK", "ACT"): {"dos": 0, "demand_mult": 0.5, "lots": [(300, 35), (40, 400)], "count_age": 1},
    ("MUS", "ACT"): {"dos": 3, "eta": 12, "count_age": 0},
    # 7. Network-wide malaria RDT shortage — no match exists, must escalate.
    #    (RDT stockouts in >50% of facilities in 5 states are documented; see docs/evidence.md)
    ("IKJ", "RDT"): {"dos": 1.5, "eta": 18, "count_age": 0, "unmet": True},
    ("SUR", "RDT"): {"dos": 4, "eta": 18, "count_age": 1},
    ("AGE", "RDT"): {"dos": 3, "eta": 18, "count_age": 2},
    ("OSH", "RDT"): {"dos": 5, "count_age": 2},
    ("MUS", "RDT"): {"dos": 6, "count_age": 1},
    # 8. Consumables: gloves running out at Oshodi, surplus in Victoria Island
    ("OSH", "GLV"): {"dos": 2, "eta": 9, "count_age": 0},
    ("VIC", "GLV"): {"dos": 95, "count_age": 1},
}

# Which facilities stock which items (PHCs don't stock everything)
PHC_ITEMS = {"OXY", "MIS", "AMX", "ACT", "ORS", "GLV", "SYR", "RDT"}

# Pharmacy Council of Nigeria premises registration: facilities must hold a valid licence to supply.
# Epe PHC's licence is lapsed in this simulation, to show the check.
PCN_LAPSED = {"EPE"}
