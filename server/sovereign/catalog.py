"""Rules and curated faction catalogs shared by simulation and clients."""

RESOURCES = {
    "oil": ("Crude oil", 72), "gas": ("Natural gas", 38), "coal": ("Coal", 24),
    "electricity": ("Electricity", 44), "water": ("Water", 9), "food": ("Food", 31),
    "iron": ("Iron", 43), "steel": ("Steel", 73), "copper": ("Copper", 92),
    "lithium": ("Lithium", 111), "rare_earth": ("Rare-earth minerals", 130),
    "chips": ("Semiconductors", 180), "goods": ("Consumer goods", 57),
    "medicine": ("Pharmaceuticals", 103), "machinery": ("Industrial machinery", 124),
    "batteries": ("Batteries", 95),
}

CHAINS = {
    "electricity": {"gas": .19, "coal": .10}, "food": {"water": .35, "electricity": .14},
    "steel": {"iron": .51, "coal": .27, "electricity": .17},
    "batteries": {"lithium": .34, "copper": .23, "electricity": .16},
    "chips": {"rare_earth": .21, "copper": .11, "electricity": .34},
    "goods": {"steel": .12, "chips": .06, "electricity": .14},
    "medicine": {"water": .22, "electricity": .32},
    "machinery": {"steel": .26, "chips": .12, "electricity": .24},
}

GROUPS = ("Workers", "Business owners", "Farmers", "Students", "Pensioners",
          "Industrial organizations", "Environmental groups", "Public-sector employees")

# Name, capital, focal longitude and latitude, relative output, specializations.
FICTION = [
    ("Aurelia", "Meridian", -29, 35, 2.48, ("chips", "machinery")),
    ("Vandor", "Serein", 27, 40, 1.75, ("oil", "gas")),
    ("Solmere", "Port Lumen", -93, 29, 1.64, ("food", "water")),
    ("Kestrel Union", "Highwatch", -69, 48, 1.91, ("coal", "steel")),
    ("Norwyn", "Larkhaven", -103, 51, 1.12, ("iron", "gas")),
    ("Estavian League", "Istrava", 2, 51, 1.58, ("medicine", "chips")),
    ("Valoria", "Peregrin", 52, 52, 1.32, ("steel", "machinery")),
    ("Tamaris", "Hearth", -71, -28, .93, ("lithium", "food")),
    ("Riven Coast", "Saltcross", -55, -9, 1.21, ("copper", "food")),
    ("Iskar", "Nacre", -93, -8, .85, ("water", "goods")),
    ("Orinth", "Juniper", -21, 10, 1.13, ("gas", "medicine")),
    ("Dalca", "Teran", 4, 13, .78, ("oil", "copper")),
    ("Mavren", "Kiln", -12, -11, .82, ("iron", "steel")),
    ("Nemeris", "Cairn", 17, -26, 1.04, ("rare_earth", "lithium")),
    ("Sael", "Ader", 36, 6, 1.05, ("oil", "water")),
    ("Jadewater", "Sapphire Port", 80, 30, 2.15, ("chips", "batteries")),
    ("Korava", "Vera", 72, 48, 1.36, ("rare_earth", "coal")),
    ("Tessen", "Sunbreak", 108, 42, 1.55, ("goods", "machinery")),
    ("Belisar", "Cobalt", 63, 15, .99, ("copper", "electricity")),
    ("The Ardent Isles", "Clearbay", 86, -11, .94, ("gas", "food")),
    ("Ossian", "Amberwick", 97, -30, 1.25, ("water", "medicine")),
    ("Pelagos", "Glass Harbor", 124, -24, .77, ("water", "lithium")),
    ("Bracken", "Windward", -133, 15, .71, ("water", "food")),
    ("Velran", "Tidegate", 125, 12, 1.19, ("goods", "electricity")),
]

# Gameplay statistics and specialties are fictional in both modes.
EARTH = [
    ("United States", "Washington", -99, 39, "840"),
    ("Canada", "Ottawa", -105, 58, "124"),
    ("Mexico", "Mexico City", -102, 23, "484"),
    ("Brazil", "Brasília", -53, -11, "076"),
    ("Argentina", "Buenos Aires", -64, -36, "032"),
    ("Chile", "Santiago", -71, -30, "152"),
    ("United Kingdom", "London", -2, 54, "826"),
    ("France", "Paris", 2, 46, "250"),
    ("Germany", "Berlin", 10, 51, "276"),
    ("Norway", "Oslo", 10, 63, "578"),
    ("Egypt", "Cairo", 29, 27, "818"),
    ("Nigeria", "Abuja", 8, 9, "566"),
    ("South Africa", "Pretoria", 24, -29, "710"),
    ("Türkiye", "Ankara", 34, 39, "792"),
    ("Saudi Arabia", "Riyadh", 45, 24, "682"),
    ("India", "New Delhi", 79, 23, "356"),
    ("China", "Beijing", 103, 36, "156"),
    ("Japan", "Tokyo", 138, 36, "392"),
    ("South Korea", "Seoul", 128, 36, "410"),
    ("Indonesia", "Jakarta", 116, -2, "360"),
    ("Australia", "Canberra", 134, -25, "036"),
    ("New Zealand", "Wellington", 173, -42, "554"),
    ("Peru", "Lima", -75, -11, "604"),
    ("Vietnam", "Hanoi", 107, 16, "704"),
]

# Each policy defines permanent or recurring effects in explicit engine units.
POLICIES = {
    "progressive_tax": ("Progressive tax reform", "Taxation", 7, 1, 0, {"tax": .018, "inequality": -3}, {4: 3, 1: -5, 0: 3}, "Higher receipts help service debt", "Private investment can fall."),
    "rate_hike": ("Interest rate increase", "Monetary policy", 2, 1, 0, {"interest": .9, "inflation": -.65}, {1: -3, 4: 2}, "Reduces price pressure", "Debt service increases."),
    "healthcare": ("Primary care expansion", "Healthcare", 16, 2, 0, {"quality": 6, "spending": .007}, {4: 6, 7: 4}, "Greater access to essential services", "Creates recurring public spending."),
    "education": ("Technical colleges", "Education", 14, 2, 0, {"research": 7, "quality": 2}, {3: 7, 6: -2}, "Expands qualified labor", "Draws capital from other programs."),
    "clean_grid": ("Clean grid standards", "Environment", 17, 2, 38, {"energy": 10, "emissions": -8}, {6: 9, 5: -5}, "Improves energy resilience", "Incumbent industries resist regulation."),
    "rail": ("Freight rail modernization", "Infrastructure", 22, 2, 0, {"infrastructure": 8, "industry": 3}, {5: 5, 2: 3}, "Strengthens industrial output", "Upfront borrowing may be needed."),
    "migration": ("Skilled migration program", "Immigration", 8, 1, 0, {"population": 1.1, "research": 4}, {1: 4, 0: -2}, "Expands the skilled workforce", "Adds near-term service demand."),
    "chip_subsidy": ("Semiconductor initiative", "Industrial subsidies", 24, 2, 45, {"research": 4, "capacity:chips": 12, "spending": .003}, {5: 8, 6: -4}, "Increases chipmaking capacity", "Raises demand for electricity and copper."),
    "tariff": ("Protective tariffs", "Trade tariffs", 4, 1, 0, {"tariff": .12, "inflation": .45}, {5: 5, 1: -3}, "Discourages foreign supply competition", "Raises import costs."),
    "readiness": ("Civil defense investment", "National security", 18, 2, 0, {"defense": 9, "spending": .004}, {7: 3, 3: -3}, "Raises defensive readiness", "Creates recurring expenditure."),
    "welfare": ("Household income support", "Welfare", 12, 1, 0, {"quality": 3, "inequality": -5, "spending": .006}, {0: 5, 4: 4, 1: -2}, "Improves income distribution", "Increases the structural deficit."),
    "innovation": ("Public research endowment", "Research and development", 18, 2, 0, {"research": 9, "industry": 2}, {3: 6, 5: 4}, "Raises research capability", "Benefits take multiple turns."),
}

# Label, cost, quarters, minimum research capability, required technology, completed effects.
TECH = {
    "renewables": ("Renewable energy", 18, 2, 35, None, {"capacity:electricity": 9, "emissions": -9, "energy": 7}),
    "manufacturing": ("Advanced manufacturing", 22, 2, 45, None, {"industry": 5, "capacity:machinery": 9}),
    "ai": ("Artificial intelligence", 33, 3, 60, "digital", {"research": 5, "industry": 6}),
    "agriculture": ("Agricultural automation", 16, 2, 30, None, {"capacity:food": 12, "food": 8}),
    "semiconductors": ("Semiconductor manufacturing", 34, 3, 50, "manufacturing", {"capacity:chips": 15}),
    "storage": ("Battery storage", 23, 2, 45, "renewables", {"capacity:batteries": 12, "energy": 6}),
    "nuclear": ("Nuclear energy", 36, 4, 55, None, {"capacity:electricity": 17, "energy": 9}),
    "digital": ("Digital infrastructure", 20, 2, 40, None, {"infrastructure": 6, "research": 4}),
    "biotech": ("Biotechnology", 27, 3, 49, None, {"quality": 5, "capacity:medicine": 11}),
    "space": ("Space technology", 47, 4, 67, "ai", {"influence": 10, "research": 6}),
}
TREATIES = ("Trade", "Free trade", "Economic alliance", "Research partnership", "Investment",
            "Financial aid", "Loan", "Non-aggression", "Collective defense", "Ceasefire",
            "Peace agreement", "Technology license")
VICTORY = ("Prosperity", "Diplomacy", "Innovation", "Sustainability", "Human development", "Resilience")
SCENARIOS = {"quick": (8, 120), "standard": (18, 300), "campaign": (0, 900)}
