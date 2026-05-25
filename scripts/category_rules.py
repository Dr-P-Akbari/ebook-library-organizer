"""Pattern rules for Phase 8 hierarchical category tagging.

═══════════════════════════════════════════════════════════════════════════════
  THIS IS A PRESET — REPLACE FOR YOUR DOMAIN
═══════════════════════════════════════════════════════════════════════════════

The default rules in this file are an EXAMPLE PRESET tuned for a real-world
architecture + urban-design + philosophy + engineering library. They are
included so you can see the format and see how a substantial ruleset looks
in practice.

If your library is fiction, science, law, medicine, history, finance, music,
etc. — DELETE the rules below and write your own, or copy one of the example
presets from `examples/` (when more are contributed).

The framework around these rules — Phase 8 itself — is fully general. Only
this file is domain-specific.

Format
------
Each TITLE_RULES entry is a tuple:
  (regex_pattern, [tags_to_add], reason_string)

The regex is matched case-insensitively against `"{title} | {authors}"`.
A book accumulates ALL matching tags from ALL matching rules — so a book
can end up with several hierarchical tags from different branches.

Tags use `.` as a separator. Calibre's tag browser renders these as a
collapsible tree (e.g. `philosophy.continental.foucault` shows up under
philosophy → continental → foucault).

After editing, run:
    python phase8_categorize.py --calibre-library PATH --output proposed.csv
to see the proposed tag distribution before applying with --apply.

For minimal libraries you can shrink TITLE_RULES to empty and rely entirely
on the TAG_FALLBACKS table below (which just promotes folder-derived flat tags
into the hierarchical namespace).
"""
import re

# Format: (regex_string, [tags_to_add], reason_string)
TITLE_RULES = [
    # === Architects (specific) ===
    (r"Zaha Hadid", ["architecture.architects.zaha-hadid", "architecture.history.contemporary"], "Zaha Hadid"),
    (r"Mies van der Rohe|Farnsworth house|Villa Tugendhat",
     ["architecture.architects.mies", "architecture.history.modern"], "Mies"),
    (r"Norman Foster|Sir Norman Foster",
     ["architecture.architects.foster", "architecture.history.contemporary"], "Foster"),
    (r"Renzo Piano", ["architecture.architects.piano", "architecture.history.contemporary"], "Piano"),
    (r"Richard Rogers", ["architecture.architects.rogers", "architecture.history.contemporary"], "Rogers"),
    (r"Alvaro Siza|Álvaro Siza", ["architecture.architects.siza"], "Siza"),
    (r"Frank Lloyd Wright|Frank L\. Wright",
     ["architecture.architects.wright", "architecture.history.modern"], "Wright"),
    (r"Le Corbusier",
     ["architecture.architects.le-corbusier", "architecture.history.modern"], "Le Corbusier"),
    (r"Tadao Ando", ["architecture.architects.ando"], "Ando"),
    (r"Glenn Murcutt", ["architecture.architects.murcutt"], "Murcutt"),
    (r"Jacques Herzog|Pierre de Meuron|Herzog (and|&) de Meuron",
     ["architecture.architects.herzog-de-meuron"], "Herzog & de Meuron"),
    (r"Jørn Utzon|Jorn Utzon", ["architecture.architects.utzon"], "Utzon"),
    (r"Hans Kollhoff", ["architecture.architects.kollhoff"], "Kollhoff"),
    (r"Alberto Campo (de )?Baeza", ["architecture.architects.campo-baeza"], "Campo Baeza"),
    (r"Eduardo Souto de Moura", ["architecture.architects.souto-de-moura"], "Souto de Moura"),
    (r"Gaudi|Gaudí", ["architecture.architects.gaudi"], "Gaudí"),
    (r"\bAalto\b",
     ["architecture.architects.aalto", "architecture.history.modern"], "Aalto"),
    (r"Eisenman", ["architecture.architects.eisenman", "architecture.theory"], "Eisenman"),

    # === Architecture history ===
    (r"Greek|Roman", ["architecture.history.greek-roman"], "Greek/Roman"),
    (r"Gothic", ["architecture.history.gothic"], "Gothic"),
    (r"Bauhaus|De Stijl|Constructivism", ["architecture.history.modern"], "modern movement"),
    (r"Renaissance|Baroque", ["architecture.history.classical"], "classical period"),

    # === Architecture theory ===
    (r"Pattern Language", ["architecture.theory", "urban-design.pattern-language"], "Pattern Language"),
    (r"Complexity (and|&) Contradiction|Learning from Las Vegas",
     ["architecture.theory"], "Venturi theory"),
    (r"Aldo Rossi|Architecture of the City", ["architecture.theory"], "Rossi"),
    (r"Critical Theory|Critical Practice", ["architecture.theory"], "critical theory"),

    # === Practice / representation ===
    (r"Neufert|Architects[' ]?Data|Time-Saver|Architect[' ]?s Handbook|Architects[' ]?Pocket",
     ["architecture.practice"], "Practice handbook"),
    (r"Drawing|Sketch|Graphics|Render|Representation",
     ["architecture.representation"], "drawing/representation"),
    (r"Digital Fabrication|Digital Cities|Algorithm|Parametric",
     ["architecture.representation.digital"], "digital"),

    # === Construction ===
    (r"Construction of Buildings|Building Construction",
     ["architecture.construction"], "construction general"),
    (r"Detail|Construction Detail", ["architecture.construction.detail"], "detail"),
    (r"Material|Concrete|Steel|Timber|\bWood\b|Brick|\bGlass\b|Plastics? for|Carbon Fiber",
     ["architecture.construction.materials"], "materials"),
    (r"Sustainab|Green Building|Ecological|Eco-?(house|design)|Solar",
     ["architecture.construction.sustainability"], "sustainability"),
    (r"Facade|Façade", ["architecture.construction.facade"], "facade"),
    (r"Lighting|Daylight", ["architecture.construction.lighting"], "lighting"),
    (r"HVAC|Climate Control|Heating|Air[- ]?Conditioning",
     ["architecture.construction.hvac"], "hvac"),

    # === Typology ===
    (r"Housing|Houses|Home|Residential|Dwelling|Apartment",
     ["architecture.typology.housing"], "housing"),
    (r"Restaurant|Bar Design|Hospitality",
     ["architecture.typology.interior.restaurant"], "restaurant"),
    (r"Interior|Decoration", ["architecture.typology.interior"], "interior"),
    (r"Landscape|Garden", ["architecture.typology.landscape"], "landscape"),
    (r"Museum|Gallery|Cultural", ["architecture.typology.public.museum"], "museum"),
    (r"Library|Libraries", ["architecture.typology.public.library"], "library"),
    (r"Mosque|Synagogue|Church|Cathedral|Religious",
     ["architecture.typology.public.religious"], "religious"),
    (r"School building|Schoolhouse|Classroom design|School of Architecture|University Library",
     ["architecture.typology.public.education"], "education building"),
    (r"Hospital|Health Facilit", ["architecture.typology.public.health"], "health"),
    (r"Office|Workplace|Workspace",
     ["architecture.typology.commercial.office"], "office"),
    (r"Retail|Shop |Shops|Store",
     ["architecture.typology.commercial.retail"], "retail"),
    (r"Terminal|Station|Airport",
     ["architecture.typology.infrastructure.transport"], "transport"),

    # === Regional ===
    (r"\bJapan(ese)?\b", ["architecture.regional.japan"], "Japan"),
    (r"\bFrance|French\b", ["architecture.regional.france"], "France"),
    (r"Netherlands|Dutch", ["architecture.regional.netherlands"], "Netherlands"),
    (r"\bUK\b|United Kingdom|Britain|British", ["architecture.regional.uk"], "UK"),
    (r"Switzerland|Swiss", ["architecture.regional.switzerland"], "Switzerland"),
    (r"\bSpain|Spanish|Iberian|Portugal|Portuguese",
     ["architecture.regional.spain-portugal"], "Iberia"),
    (r"Germany|German|Berlin", ["architecture.regional.germany"], "Germany"),
    (r"Italy|Italian", ["architecture.regional.italy"], "Italy"),
    (r"China|Chinese", ["architecture.regional.china"], "China"),
    (r"\bIran(ian)?|Persian|Tehran", ["architecture.regional.iran"], "Iran"),
    (r"Europe(an)?\b", ["architecture.regional.europe"], "Europe"),
    (r"Australia(n)?", ["architecture.regional.australia"], "Australia"),
    (r"Canad(a|ian)", ["architecture.regional.canada"], "Canada"),
    (r"American|United States|\bUSA\b|\bUS\b|New York", ["architecture.regional.usa"], "USA"),

    # === Urban design ===
    (r"Pattern Language|Pattern Book", ["urban-design.pattern-language"], "pattern language"),
    (r"Just Urbanism|Justice|Inequality|Equity", ["urban-design.justice"], "justice"),
    (r"Public Space|Public Places|Plaza|Square", ["urban-design.public-space"], "public space"),
    (r"Activism|Participation|Community", ["urban-design.activism-participation"], "activism"),
    (r"Sustainable Urban|Sustainable Cit|Resilient|Green City",
     ["urban-design.sustainability"], "sustainable urbanism"),
    (r"Transit|Mobility|Walking|Cycling|Bicycle", ["urban-design.mobility"], "mobility"),
    (r"Slum|Informal Settlement|Squatter|Illegality|Urban Poor",
     ["urban-design.informal"], "informal settlements"),
    (r"Cartograph|\bAtlas\b|\bGIS\b|Map[- ]?Art|Map[- ]?Making",
     ["cartography"], "cartography"),
    (r"Data Visualization|Information Design", ["cartography.data-visualization"], "datavis"),

    # === Philosophy ===
    (r"Žižek|Zizek", ["philosophy.continental.zizek"], "Žižek"),
    (r"Foucault", ["philosophy.continental.foucault"], "Foucault"),
    (r"Deleuze|Guattari|Thousand Plateaus|Anti[\- ]?Oedipus|Rhizome",
     ["philosophy.continental.deleuze"], "Deleuze"),
    (r"Derrida|Deconstruction", ["philosophy.continental.derrida"], "Derrida"),
    (r"Nietzsche|Zarathustra|Beyond Good and Evil", ["philosophy.nietzsche"], "Nietzsche"),
    (r"Lacan|Psychoanalys", ["philosophy.continental.lacan"], "Lacan"),
    (r"Heidegger", ["philosophy.continental.heidegger"], "Heidegger"),
    (r"Habermas", ["philosophy.continental.habermas"], "Habermas"),
    (r"Jameson|Postmodernism", ["philosophy.critical-theory.jameson"], "Jameson"),
    (r"Adorno|Benjamin|Frankfurt School|Horkheimer|Marcuse",
     ["philosophy.critical-theory"], "Frankfurt school"),
    (r"Marx|Capital|Communist|Anti-?Capitalist|Late Capitalism",
     ["philosophy.marxism"], "Marx/Marxism"),
    (r"Butler|Performativ", ["philosophy.feminism.butler"], "Butler"),
    (r"Haraway|Cyborg|Companion Species", ["philosophy.feminism.haraway"], "Haraway"),
    (r"Braidotti|Nomadic Subject|Posthuman", ["philosophy.feminism.braidotti"], "Braidotti"),
    (r"Nancy Fraser|Fraser", ["philosophy.feminism.fraser"], "Fraser"),
    (r"Feminism|Feminist", ["philosophy.feminism"], "feminism (general)"),
    (r"Postcolonial|Decolon|Subaltern|Said|Bhabha|Spivak",
     ["philosophy.postcolonial"], "postcolonial"),
    (r"Barthes|Empire of Signs|Mythologies",
     ["philosophy.continental.barthes"], "Barthes"),
    (r"de Certeau|Practice of Everyday Life",
     ["philosophy.continental.de-certeau"], "de Certeau"),
    (r"Lefebvre|Production of Space|Right to the City",
     ["philosophy.continental.lefebvre", "urban-design.theory"], "Lefebvre"),
    (r"Harvey|Uneven Development|Neoliberal Urbanism",
     ["urban-design.theory", "philosophy.marxism"], "Harvey"),

    # === Engineering handbooks ===
    (r"Mechanical Engineer|Machinery|Mechanism|Gear|Stress Concentration|Roark",
     ["engineering.mechanical"], "mech"),
    (r"Plastics|Polymer|Rubber|Elastomer|Thermoset|Composite|Resin|Mold|Foam",
     ["engineering.materials.polymers"], "polymers"),
    (r"Corrosion|Surface Coating|Paint and Surface|Architectural Paint|Paint System",
     ["engineering.materials.corrosion"], "corrosion"),
    (r"Casting|Welding|Machining|Manufacturing",
     ["engineering.manufacturing"], "manufacturing"),
    (r"Concrete|Steel Designer|Structural|Stress and Strain|Vibration|Continuum Mechanics",
     ["engineering.civil-structural"], "structural"),
    (r"Piping|Pump|Hydraulic|Fluid Mechanics|HVAC|Insulation",
     ["engineering.hvac-fluids"], "fluids/hvac"),
    (r"Battery|Electric Motor|Industrial Electronics|Superconductiv",
     ["engineering.electrical"], "electrical"),
    (r"Indoor Air|Water Quality|Tribology",
     ["engineering.environmental"], "environmental eng"),
    (r"Mathematical Function|Smithsonian Physical|Physics Table",
     ["engineering.physics-math"], "physics/math"),
    (r"Chemistry|Synthetic Resin|Perry",
     ["engineering.chemical"], "chemical eng"),

    # === Magazines ===
    (r"^Domus\b|Architectural Record|Architectural Review|El Croquis|Detail Annual|Architecture Now|UME ",
     ["magazines"], "magazine"),

    # === Coursework ===
    # Replace these with your own university's module / course codes if applicable.
    # Example pattern (commented out): `(r"YOURCODE \d{4}", ["personal.coursework"], "coursework"),`
]

# Fallback tags applied based on existing flat tags (only if no specific rule fired)
TAG_FALLBACKS: dict[str, list[str]] = {
    "zizek": ["philosophy.continental.zizek"],
    "philosophy": ["philosophy"],
    "feminism": ["philosophy.feminism"],
    "architecture": ["architecture"],
    "urban-design": ["urban-design"],
    "reference-handbook": ["engineering"],
    "reference": ["reference"],
    "academic-paper": ["papers-articles"],
    "magazine": ["magazines"],
    "comics": ["comics"],
    "coursework": ["personal.coursework"],
    "personal": ["personal"],
    "research-methods": ["methodology"],
    "construction-detail": ["architecture.construction.detail"],
    "restaurant-design": ["architecture.typology.interior.restaurant"],
    "cartography": ["cartography"],
    "mapping": ["cartography"],
    "activism": ["urban-design.activism-participation"],
    "data": ["data"],
    "un-habitat": ["urban-design.un-habitat"],
}

PRESERVE_TAGS = {"_needs-review", "currently-reading"}

# Off-topic titles likely from wrong-metadata Calibre matches
OFF_TOPIC_PATTERNS = [
    r"Word Search Puzzle", r"Career Strategies for", r"Doomsday: A Tale",
    r"Etchbooks", r"Wireless Networks", r"Third-Age Nurses",
    r"John Dryden", r"Democracy After the Internet.*Brazil", r"Anandmath",
]

# Pre-compile for speed
_compiled_title_rules = [(re.compile(p, re.I), tags, why) for p, tags, why in TITLE_RULES]
_compiled_off_topic = [re.compile(p, re.I) for p in OFF_TOPIC_PATTERNS]


def categorize(book: dict) -> tuple[list[str], list[str]]:
    """Apply rules. Returns (new_tags_sorted, reasons)."""
    haystack = f"{book.get('title') or ''} | {book.get('authors') or ''}"
    new_tags: set[str] = set()
    reasons: list[str] = []
    for pat, tags, why in _compiled_title_rules:
        if pat.search(haystack):
            new_tags.update(tags)
            reasons.append(why)
    cur = book.get("tags") or []
    for t in cur:
        if t in TAG_FALLBACKS:
            for nt in TAG_FALLBACKS[t]:
                if not any(x.startswith(nt + ".") for x in new_tags):
                    new_tags.add(nt)
        if t in PRESERVE_TAGS:
            new_tags.add(t)
    for ot in _compiled_off_topic:
        if ot.search(haystack):
            new_tags.add("_needs-review")
            new_tags.add("uncategorized")
            reasons.append("likely wrong metadata")
    if not new_tags:
        new_tags.add("uncategorized")
    return sorted(new_tags), reasons
