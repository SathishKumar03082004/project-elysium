"""Domain-specific knowledge curricula and topic classification for all citizen occupations."""

from __future__ import annotations

from typing import Any


# Curated 10-topic curricula per occupation.
# Live Wikipedia / DuckDuckGo summaries are always preferred when online;
# foundational summaries serve strictly as an offline curriculum fallback.
DOMAIN_CURRICULA: dict[str, dict[str, Any]] = {
    "Researcher": {
        "domain": "Scientific Research",
        "skill": "research",
        "study_locations": ["research_lab", "library", "observatory"],
        "subfields": [
            "ai", "artificial intelligence", "machine learning", "deep learning",
            "data", "algorithm", "quantum", "statistics", "computing", "neural",
            "bioinformatics", "cryptography", "research", "information theory",
        ],
        "topics": [
            ("Artificial intelligence", "Study of computational systems capable of reasoning, learning, perception, and autonomous decision-making."),
            ("Machine learning", "Methods enabling algorithms to improve task performance automatically from data and experience."),
            ("Scientific method", "Empirical process of observation, hypothesis formulation, controlled experimentation, and iterative verification."),
            ("Quantum computing", "Computation leveraging superposition and entanglement of qubits to solve certain problems faster than classical computers."),
            ("Data science", "Interdisciplinary extraction of insights from structured and unstructured data using statistics and computing."),
            ("Information theory", "Mathematical quantification of information, entropy, compression, and reliable communication over noisy channels."),
            ("Complex systems", "Study of systems with many interacting components exhibiting emergent behavior and feedback loops."),
            ("Computational neuroscience", "Mathematical modeling and simulation of neural circuits to understand brain function and cognition."),
            ("Bioinformatics", "Computational analysis of biological datasets including DNA sequences, proteins, and cellular networks."),
            ("Cryptography", "Mathematical techniques for securing communication, verifying authenticity, and protecting data integrity."),
        ],
    },
    "Engineer": {
        "domain": "Engineering",
        "skill": "engineering",
        "study_locations": ["workshop", "library", "construction_site"],
        "subfields": [
            "engineering", "mechanical", "electrical", "civil", "robotics",
            "thermodynamics", "materials", "control", "structural", "systems",
            "circuit", "sensor", "actuator", "turbine", "solar", "energy", "cad",
        ],
        "topics": [
            ("Renewable energy", "Energy harnessed from naturally replenished sources such as sunlight, wind, hydro, and geothermal heat."),
            ("Mechanical engineering", "Design, analysis, and manufacturing of machines, mechanisms, engines, and thermal systems."),
            ("Electrical engineering", "Study and application of electricity, electronics, electromagnetism, power grids, and signal processing."),
            ("Civil engineering", "Design, construction, and maintenance of infrastructure including bridges, roads, dams, and water systems."),
            ("Robotics", "Interdisciplinary design of programmable machines integrating sensors, actuators, mechanics, and autonomous control."),
            ("Thermodynamics", "Branch of physics governing heat, work, energy conservation, entropy, and efficiency of energy conversion."),
            ("Materials science", "Relationship between atomic structure, processing, and properties of metals, ceramics, polymers, and composites."),
            ("Control theory", "Design of feedback loops and controllers that keep dynamical systems stable, accurate, and responsive."),
            ("Structural engineering", "Analysis of loads, stresses, and stability so buildings and bridges safely withstand real-world forces."),
            ("Systems engineering", "Holistic lifecycle design and integration of complex multi-component technical systems."),
        ],
    },
    "Farmer": {
        "domain": "Agriculture & Sustainability",
        "skill": "agriculture",
        "study_locations": ["farm", "library", "market"],
        "subfields": [
            "farm", "farming", "agriculture", "hydroponic", "permaculture",
            "soil", "crop", "irrigation", "compost", "harvest", "agroecology",
            "organic", "greenhouse", "pest", "botany", "seed",
        ],
        "topics": [
            ("Hydroponics", "Soil-free cultivation supplying crops directly with mineral nutrient solutions in controlled environments."),
            ("Sustainable agriculture", "Farming practices that produce food while conserving soil fertility, water, biodiversity, and ecosystems."),
            ("Permaculture", "Ecological design approach modeling agricultural systems on resilient, self-sustaining natural ecosystems."),
            ("Soil science", "Study of soil composition, microbiome, pH, nutrient cycling, and structure for healthy plant growth."),
            ("Crop rotation", "Growing different crops sequentially on the same plot to replenish nutrients and disrupt pest cycles."),
            ("Agroecology", "Application of ecological principles to optimize interactions among plants, animals, soil, and climate."),
            ("Irrigation", "Managed application of water to crops using drip, sprinkler, or sensor-guided systems to maximize efficiency."),
            ("Composting", "Controlled biological decomposition of organic matter into nutrient-rich humus that improves soil health."),
            ("Vertical farming", "Producing crops in vertically stacked layers indoors using LED lighting and climate control."),
            ("Integrated pest management", "Combining biological controls, resistant varieties, and monitoring to manage pests with minimal chemicals."),
        ],
    },
    "Teacher": {
        "domain": "Education & Pedagogy",
        "skill": "education",
        "study_locations": ["school", "library", "plaza"],
        "subfields": [
            "education", "teaching", "pedagogy", "learning", "cognitive",
            "psychology", "curriculum", "literacy", "spaced repetition",
            "montessori", "critical thinking", "student", "memory",
        ],
        "topics": [
            ("Cognitive science", "Interdisciplinary study of mind, perception, memory, language, reasoning, and human learning processes."),
            ("Pedagogy", "Theory and practice of teaching methods that adapt instruction to learners' needs and understanding."),
            ("Educational psychology", "Study of how motivation, attention, development, and environment influence how people learn."),
            ("Active learning", "Instructional strategies engaging students directly through problem-solving, discussion, and creation."),
            ("Spaced repetition", "Memory technique reviewing concepts at expanding intervals to strengthen long-term retention."),
            ("Curriculum", "Structured sequence of learning objectives, lessons, resources, and assessments guiding mastery."),
            ("Developmental psychology", "Study of cognitive, emotional, and social growth across the human lifespan."),
            ("Montessori education", "Learner-centered approach emphasizing hands-on exploration, autonomy, and prepared environments."),
            ("Literacy", "Ability to read, write, interpret, and critically communicate ideas across written and digital media."),
            ("Critical thinking", "Disciplined evaluation of evidence, assumptions, and logic to form well-reasoned judgments."),
        ],
    },
    "Builder": {
        "domain": "Architecture & Construction",
        "skill": "construction",
        "study_locations": ["construction_site", "workshop", "library"],
        "subfields": [
            "architecture", "construction", "building", "concrete", "timber",
            "urban planning", "insulation", "modular", "acoustics", "foundation",
            "geotechnical", "structural", "green building", "blueprint",
        ],
        "topics": [
            ("Sustainable architecture", "Building design minimizing environmental impact through passive lighting, ventilation, and low-carbon materials."),
            ("Structural mechanics", "Principles of forces, bending, tension, and compression governing safe load-bearing structures."),
            ("Reinforced concrete", "Composite material combining concrete's compressive strength with steel's tensile strength."),
            ("Green building", "Resource-efficient construction covering energy use, water conservation, indoor air quality, and durability."),
            ("Urban planning", "Spatial design of streets, housing, transit, parks, and utilities for livable, resilient cities."),
            ("Timber framing", "Traditional and modern construction using engineered wood joinery for strong, renewable structures."),
            ("Geotechnical engineering", "Evaluation of soil and rock mechanics to design stable building foundations and retaining systems."),
            ("Building insulation", "Thermal and moisture barriers reducing heat loss and lowering building heating and cooling loads."),
            ("Modular building", "Prefabrication of standardized building sections off-site for faster, lower-waste assembly."),
            ("Acoustics", "Design of rooms and materials to control sound reflection, absorption, and noise isolation."),
        ],
    },
    "Doctor": {
        "domain": "Medicine & Healthcare",
        "skill": "medicine",
        "study_locations": ["clinic", "library", "research_lab"],
        "subfields": [
            "medicine", "health", "healthcare", "epidemiology", "immunology",
            "nutrition", "cardiology", "neuroscience", "pharmacology",
            "sleep", "clinical", "therapy", "vaccine", "physiology", "anatomy",
        ],
        "topics": [
            ("Preventive healthcare", "Proactive measures including screening, lifestyle care, and immunization to prevent illness before onset."),
            ("Epidemiology", "Study of disease patterns, causes, risk factors, and control strategies across populations."),
            ("Immunology", "Science of the immune system's cells, antibodies, and responses to pathogens and vaccines."),
            ("Nutrition", "How macronutrients, vitamins, minerals, and hydration fuel metabolism, immunity, and recovery."),
            ("Cardiology", "Diagnosis, physiology, and care of the heart and circulatory system."),
            ("Neuroscience", "Study of the nervous system, brain signaling, behavior, and neurological health."),
            ("Pharmacology", "Study of how medications interact with biological targets to treat conditions safely and effectively."),
            ("Public health", "Organized community efforts improving sanitation, disease prevention, health equity, and longevity."),
            ("Evidence-based medicine", "Integrating best clinical research, practitioner expertise, and patient values in care decisions."),
            ("Sleep medicine", "Science of circadian rhythms, sleep stages, and restorative rest for physical and mental health."),
        ],
    },
    "Artist": {
        "domain": "Visual & Digital Arts",
        "skill": "creativity",
        "study_locations": ["studio", "library", "plaza"],
        "subfields": [
            "art", "painting", "sculpture", "color", "composition", "design",
            "typography", "perspective", "printmaking", "impressionism",
            "digital art", "generative art", "illustration", "aesthetics",
        ],
        "topics": [
            ("Generative art", "Art created partially or wholly using autonomous systems, rules, algorithms, or procedural tools."),
            ("Color theory", "Principles of hue, value, saturation, and contrast guiding harmony and mood in visual design."),
            ("Composition (visual arts)", "Arrangement of visual elements, balance, rhythm, and focal points to guide viewer attention."),
            ("Art history", "Historical evolution of visual styles, materials, cultural movements, and artistic innovation."),
            ("Sculpture", "Three-dimensional artistic form shaped by carving, modeling, casting, or assembling materials."),
            ("Digital art", "Creative works produced or presented using digital drawing, 3D modeling, shaders, and software tools."),
            ("Typography", "Art and technique of arranging typefaces, spacing, and hierarchy for legibility and expression."),
            ("Perspective (graphical)", "Geometric projection representing three-dimensional depth and scale accurately on flat surfaces."),
            ("Printmaking", "Transferring inked designs from carved wood, metal, stone, or screens onto paper or fabric."),
            ("Impressionism", "19th-century art movement capturing transient light, color, and atmosphere with expressive brushwork."),
        ],
    },
    "Scientist": {
        "domain": "Natural Sciences",
        "skill": "science",
        "study_locations": ["observatory", "research_lab", "library"],
        "subfields": [
            "science", "physics", "astronomy", "astrophysics", "exoplanet",
            "quantum", "biology", "ecology", "climate", "chemistry", "geology",
            "optics", "evolution", "cosmos", "experiment",
        ],
        "topics": [
            ("Exoplanet", "Planets orbiting stars outside our Solar System, detected via transit, radial velocity, or imaging."),
            ("Astrophysics", "Application of physics and chemistry to explain stars, galaxies, black holes, and cosmic evolution."),
            ("Quantum mechanics", "Fundamental theory describing matter and energy behavior at atomic and subatomic scales."),
            ("Molecular biology", "Study of DNA, RNA, proteins, and biochemical mechanisms regulating living cells."),
            ("Ecology", "Study of relationships among living organisms and the physical environments they inhabit."),
            ("Climate science", "Analysis of Earth's atmosphere, oceans, energy balance, and long-term climate variability."),
            ("Chemistry", "Science of atomic composition, chemical bonding, reactions, and transformation of matter."),
            ("Geology", "Study of Earth's solid materials, plate tectonics, rock strata, and deep planetary history."),
            ("Optics", "Study of light propagation, refraction, diffraction, lenses, spectroscopy, and imaging instruments."),
            ("Evolution", "Change in heritable traits across generations driven by variation, inheritance, and natural selection."),
        ],
    },
    "Merchant": {
        "domain": "Commerce & Trade",
        "skill": "commerce",
        "study_locations": ["market", "library", "plaza"],
        "subfields": [
            "trade", "commerce", "market", "supply chain", "economics",
            "logistics", "negotiation", "inventory", "marketing", "finance",
            "game theory", "pricing", "merchant", "business", "retail",
        ],
        "topics": [
            ("Supply chain", "Coordinated network transforming raw inputs into goods and delivering them efficiently to customers."),
            ("Microeconomics", "Study of how individuals and businesses allocate scarce resources through supply, demand, and pricing."),
            ("Behavioral economics", "Examination of how psychological biases and social cues influence real economic decisions."),
            ("Logistics", "Planning, routing, warehousing, and scheduling for reliable movement of goods and materials."),
            ("Negotiation", "Structured dialogue aiming to reach mutually beneficial agreements among parties with differing interests."),
            ("Inventory management", "Balancing stock levels, reorder points, and demand forecasts to avoid shortages or waste."),
            ("International trade", "Exchange of goods, services, and capital across borders driven by comparative advantage."),
            ("Marketing", "Understanding customer needs, positioning value, and building lasting trust and awareness."),
            ("Game theory", "Mathematical modeling of strategic decision-making when outcomes depend on others' choices."),
            ("Finance", "Management of money, budgeting, capital allocation, risk assessment, and long-term value."),
        ],
    },
    "Writer": {
        "domain": "Literature & Storytelling",
        "skill": "writing",
        "study_locations": ["library", "dining_hall", "plaza"],
        "subfields": [
            "writing", "literature", "story", "narrative", "rhetoric",
            "linguistics", "poetry", "mythology", "journalism", "drama",
            "history", "historiography", "essay", "novel", "editing",
        ],
        "topics": [
            ("World literature", "Global literary heritage spanning epics, novels, plays, and essays across diverse cultures."),
            ("Narrative", "Craft of structuring plot, character arcs, conflict, theme, and perspective into compelling stories."),
            ("Rhetoric", "Art of persuasive, clear, and memorable expression in writing and public speaking."),
            ("Linguistics", "Scientific study of language structure, grammar, meaning, sound, and historical evolution."),
            ("Creative writing", "Original composition of fiction, poetry, and creative nonfiction emphasizing voice and imagery."),
            ("Dramaturgy", "Principles of dramatic composition, pacing, tension, and scene design for stage and screen."),
            ("Historiography", "Study of how historical narratives are researched, verified, interpreted, and written over time."),
            ("Poetry", "Condensed literary form using rhythm, metaphor, sound patterns, and structure to evoke meaning."),
            ("Mythology", "Traditional stories explaining origins, human nature, values, and cultural symbols."),
            ("Journalism", "Gathering, fact-checking, synthesizing, and reporting accurate stories of public interest."),
        ],
    },
}

DEFAULT_PROFILE: dict[str, Any] = {
    "domain": "General Studies",
    "skill": "general",
    "study_locations": ["library", "plaza"],
    "subfields": ["city", "urban", "history", "science", "community"],
    "topics": [
        ("Urban planning", "Spatial design of streets, housing, transit, parks, and utilities for livable, resilient cities."),
        ("Systems thinking", "Understanding how interconnected parts influence one another within a larger whole."),
        ("Communication", "Clear exchange of ideas, active listening, and shared understanding across communities."),
    ],
}


def get_domain_profile(occupation: str) -> dict[str, Any]:
    """Return the domain curriculum profile for an occupation."""
    return DOMAIN_CURRICULA.get(occupation, DEFAULT_PROFILE)


def get_domain_topics(occupation: str) -> list[str]:
    """Return the ordered list of all curriculum topic titles for an occupation."""
    profile = get_domain_profile(occupation)
    return [title for title, _ in profile["topics"]]


def get_curriculum_summary(occupation: str, topic: str) -> str | None:
    """Look up the built-in foundational summary for a curriculum topic (case-insensitive)."""
    target = topic.strip().lower()
    if not target:
        return None

    # Check the citizen's own occupation curriculum first, then all curricula
    profiles = [get_domain_profile(occupation)] + list(DOMAIN_CURRICULA.values())
    for profile in profiles:
        for title, summary in profile["topics"]:
            if title.lower() == target:
                return summary
    return None


def get_next_unlearned_topic(
    occupation: str,
    learned_topics: set[str],
) -> str | None:
    """Return the next unlearned topic title from the occupation's curriculum, or None if mastered."""
    normalized = {t.strip().lower() for t in learned_topics if t}
    for title in get_domain_topics(occupation):
        if title.lower() not in normalized:
            return title
    return None


def is_topic_in_domain(topic: str, occupation: str) -> bool:
    """Check whether a topic belongs to the given occupation's domain."""
    q = topic.strip().lower()
    if not q:
        return False

    profile = get_domain_profile(occupation)
    for title, _ in profile["topics"]:
        tl = title.lower()
        if q == tl or tl in q or q in tl:
            return True

    for kw in profile.get("subfields", []):
        if kw in q:
            return True
    return False


def classify_domain_for_topic(
    topic: str,
    preferred_occupation: str | None = None,
) -> tuple[str, str, bool]:
    """Return (domain_name, skill_key, in_preferred_domain) for a given topic."""
    q = topic.strip().lower()

    if preferred_occupation and is_topic_in_domain(q, preferred_occupation):
        pref = get_domain_profile(preferred_occupation)
        return pref["domain"], pref["skill"], True

    # Check exact topic matches across all occupations
    for occ, profile in DOMAIN_CURRICULA.items():
        for title, _ in profile["topics"]:
            tl = title.lower()
            if q == tl or tl in q or q in tl:
                in_dom = preferred_occupation == occ
                return profile["domain"], profile["skill"], in_dom

    # Check subfield keyword matches across all occupations
    for occ, profile in DOMAIN_CURRICULA.items():
        for kw in profile.get("subfields", []):
            if kw in q:
                in_dom = preferred_occupation == occ
                return profile["domain"], profile["skill"], in_dom

    if preferred_occupation:
        pref = get_domain_profile(preferred_occupation)
        return pref["domain"], pref["skill"], False

    return DEFAULT_PROFILE["domain"], DEFAULT_PROFILE["skill"], False


def build_default_first_topics() -> dict[str, tuple[str, str]]:
    """Build backward-compatible occupation -> (first_topic, skill) mapping."""
    return {
        occ: (profile["topics"][0][0], profile["skill"])
        for occ, profile in DOMAIN_CURRICULA.items()
    }
