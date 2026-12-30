"""Domain-specific knowledge curricula and topic classification for all citizen occupations."""

from __future__ import annotations

from typing import Any


# Curated 10-topic curricula per occupation.
# Live Wikipedia / DuckDuckGo summaries are always preferred when online;
# foundational summaries serve strictly as an offline curriculum fallback.
DOMAIN_CURRICULA: dict[str, dict[str, Any]] = {
    "Software Architect": {
        "domain": "Software Architecture & System Design",
        "skill": "architecture",
        "study_locations": ["research_lab", "library", "workshop"],
        "subfields": [
            "architecture", "system design", "microservices", "distributed",
            "scalability", "event-driven", "design pattern", "ddd", "cqrs",
            "api", "latency", "load balancing", "caching", "reliability",
        ],
        "topics": [
            ("Software architecture", "High-level structuring of software systems into components, interfaces, and quality-attribute trade-offs."),
            ("Microservices", "Architectural style decomposing an application into loosely coupled, independently deployable services."),
            ("Distributed computing", "Coordinating multiple networked nodes to achieve scalability, fault tolerance, and consistency."),
            ("Event-driven architecture", "Decoupled system design communicating state changes through asynchronous events and message brokers."),
            ("Software design pattern", "Reusable architectural solutions to recurring software design problems such as Factory, Observer, and Strategy."),
            ("Domain-driven design", "Aligning software models and bounded contexts closely with real business domain concepts."),
            ("Load balancing", "Distributing incoming network traffic across servers to maximize throughput and prevent single points of failure."),
            ("Cache (computing)", "High-speed storage layer reducing latency and database load by serving frequently requested data quickly."),
            ("CAP theorem", "Trade-off principle stating distributed stores balance consistency, availability, and partition tolerance."),
            ("Clean architecture", "Dependency-inversion layering keeping core business logic independent from frameworks and databases."),
        ],
    },
    "Software Developer": {
        "domain": "Software Engineering & Coding",
        "skill": "coding",
        "study_locations": ["workshop", "library", "research_lab"],
        "subfields": [
            "code", "coding", "programming", "python", "javascript", "typescript",
            "algorithm", "data structure", "refactoring", "git", "compiler",
            "clean code", "oop", "functional programming", "software", "debug",
        ],
        "topics": [
            ("Computer programming", "Writing, reading, debugging, and maintaining source code to implement reliable software."),
            ("Data structure", "Specialized layouts such as trees, graphs, hash maps, and queues enabling efficient data operations."),
            ("Algorithm", "Step-by-step computational procedures analyzed by time and space complexity."),
            ("Object-oriented programming", "Organizing code around encapsulated objects combining state, behavior, and clear interfaces."),
            ("Functional programming", "Declarative programming emphasizing pure functions, immutability, and composable transformations."),
            ("Code refactoring", "Restructuring existing code to improve clarity and maintainability without changing external behavior."),
            ("Version control", "Tracking source code history, branching, code reviews, and collaboration using tools like Git."),
            ("API", "Well-defined contracts enabling software components and external applications to communicate cleanly."),
            ("Debugging", "Systematic identification, isolation, and resolution of defects in running software."),
            ("Concurrency (computer science)", "Safely structuring programs to execute overlapping tasks using threads, async IO, or processes."),
        ],
    },
    "QA Tester": {
        "domain": "Software Testing & QA Automation",
        "skill": "testing",
        "study_locations": ["clinic", "workshop", "library"],
        "subfields": [
            "test", "testing", "qa", "quality assurance", "pytest", "selenium",
            "playwright", "regression", "unit test", "integration test", "e2e",
            "bug", "coverage", "fuzz", "tdd", "bdd", "load test", "automation",
        ],
        "topics": [
            ("Software testing", "Executing and evaluating software to verify correctness, edge cases, and release readiness."),
            ("Unit testing", "Automated tests isolating individual functions or classes to catch regressions early."),
            ("Integration testing", "Verifying that multiple modules, APIs, and databases collaborate correctly together."),
            ("Test-driven development", "Iterative workflow writing failing tests first, implementing minimal code, and refactoring."),
            ("Regression testing", "Re-running automated suites after changes to confirm existing features still work."),
            ("End-to-end testing", "Validating complete user journeys from UI through backend APIs and persistence."),
            ("Code coverage", "Measuring which lines and branches of code are exercised during automated test execution."),
            ("Fuzzing", "Feeding malformed or randomized inputs to discover crashes, security flaws, and edge-case bugs."),
            ("Performance testing", "Measuring latency, throughput, and stability under realistic and peak workloads."),
            ("Test automation", "Building repeatable CI-integrated test frameworks to accelerate safe software delivery."),
        ],
    },
    "Requirements Analyst": {
        "domain": "Requirements Engineering & Product Analysis",
        "skill": "requirements",
        "study_locations": ["school", "library", "plaza"],
        "subfields": [
            "requirement", "requirements", "user story", "acceptance criteria",
            "stakeholder", "prd", "spec", "specification", "agile", "scrum",
            "product", "backlog", "use case", "bpmn", "elicitation", "roadmap",
        ],
        "topics": [
            ("Requirements engineering", "Systematic elicitation, documentation, validation, and management of software requirements."),
            ("User story", "Concise feature description capturing who needs a capability, what they want, and why it matters."),
            ("Use case", "Structured scenarios detailing interactions between actors and systems to achieve goals."),
            ("Acceptance criteria", "Clear, testable conditions defining when a feature satisfies stakeholder expectations."),
            ("Software requirements specification", "Formal blueprint capturing functional behavior, constraints, and non-functional requirements."),
            ("Agile software development", "Iterative delivery model emphasizing customer feedback, adaptability, and cross-functional collaboration."),
            ("Stakeholder analysis", "Identifying, prioritizing, and aligning the needs of users, sponsors, and engineering teams."),
            ("Non-functional requirement", "Quality attributes such as latency, security, accessibility, compliance, and availability."),
            ("Business process modeling", "Visualizing workflows and handoffs to spot bottlenecks and automation opportunities."),
            ("Product management", "Balancing user value, technical feasibility, and strategic priorities across a product roadmap."),
        ],
    },
    "DevOps Engineer": {
        "domain": "DevOps, Cloud & Infrastructure",
        "skill": "devops",
        "study_locations": ["construction_site", "workshop", "library"],
        "subfields": [
            "devops", "docker", "kubernetes", "ci/cd", "cicd", "terraform",
            "cloud", "aws", "azure", "gcp", "linux", "container", "monitoring",
            "observability", "sre", "deployment", "prometheus", "nginx", "iac",
        ],
        "topics": [
            ("DevOps", "Culture and automation practices unifying software development and infrastructure operations."),
            ("CI/CD", "Automated build, test, and deployment pipelines delivering reliable releases continuously."),
            ("Docker (software)", "Containerization packaging applications and dependencies consistently across environments."),
            ("Kubernetes", "Container orchestration automating scheduling, scaling, service discovery, and self-healing."),
            ("Infrastructure as code", "Managing servers, networks, and cloud resources declaratively through versioned code."),
            ("Site reliability engineering", "Applying software engineering to operations with SLIs, SLOs, error budgets, and automation."),
            ("Observability (software)", "Understanding system health in production using structured logs, metrics, and distributed traces."),
            ("Cloud computing", "On-demand compute, storage, and managed platform services scaling flexibly over the internet."),
            ("Linux", "Open-source operating system powering most cloud servers, containers, and developer infrastructure."),
            ("Blue-green deployment", "Zero-downtime release strategy routing traffic between parallel production environments."),
        ],
    },
    "Cybersecurity Engineer": {
        "domain": "Cybersecurity & Application Security",
        "skill": "security",
        "study_locations": ["observatory", "research_lab", "library"],
        "subfields": [
            "security", "cybersecurity", "owasp", "xss", "sql injection", "csrf",
            "cryptography", "encryption", "oauth", "jwt", "zero trust", "threat",
            "firewall", "penetration", "vulnerability", "authentication", "tls",
        ],
        "topics": [
            ("Computer security", "Protecting software, networks, and data from unauthorized access, abuse, and disruption."),
            ("Threat modeling", "Systematically identifying attack surfaces, adversaries, risks, and mitigations early in design."),
            ("OWASP", "Industry-standard security guidance covering top web vulnerabilities and secure coding controls."),
            ("Cryptography", "Mathematical protocols ensuring confidentiality, integrity, and authenticity of digital data."),
            ("Zero trust security model", "Security model assuming no implicit trust inside networks and verifying every request continuously."),
            ("OAuth", "Open authorization standard enabling scoped, delegated access without sharing raw passwords."),
            ("Penetration testing", "Authorized simulated attacks uncovering exploitable weaknesses before real attackers do."),
            ("SQL injection", "Preventing untrusted input from altering database queries via parameterized statements."),
            ("Cross-site scripting", "Mitigating injected browser scripts through strict output encoding and Content Security Policy."),
            ("Transport Layer Security", "Cryptographic protocol encrypting network traffic and verifying server identity over HTTPS."),
        ],
    },
    "Game Developer": {
        "domain": "Game Development & Graphics",
        "skill": "gamedev",
        "study_locations": ["studio", "workshop", "library"],
        "subfields": [
            "game", "game dev", "unity", "unreal", "godot", "three.js", "shader",
            "webgl", "physics", "3d", "rendering", "ray tracing", "procedural",
            "multiplayer", "ecs", "level design", "animation", "gameplay",
        ],
        "topics": [
            ("Video game development", "End-to-end creation of interactive games combining code, art, audio, design, and optimization."),
            ("Game engine", "Core software framework providing rendering, physics, audio, input, and scene management."),
            ("Shader", "GPU programs controlling lighting, materials, reflections, post-processing, and visual style."),
            ("Game physics", "Real-time simulation of rigid bodies, collisions, gravity, and articulated character motion."),
            ("Procedural generation", "Algorithmic creation of worlds, levels, textures, and quests for rich replayability."),
            ("Entity component system", "Data-oriented architecture separating game entities, components, and high-performance systems."),
            ("Computer graphics", "Mathematical representation, rasterization, and real-time rendering of 2D and 3D scenes."),
            ("Artificial intelligence in video games", "Pathfinding (A*), behavior trees, and RL agents driving lifelike NPCs."),
            ("Level design", "Crafting spatial flow, pacing, landmarks, and environmental storytelling in game worlds."),
            ("WebGL", "Browser-native 3D graphics API powering interactive web scenes and engines like Three.js."),
        ],
    },
    "AI/ML Engineer": {
        "domain": "Artificial Intelligence & Machine Learning",
        "skill": "ai_ml",
        "study_locations": ["research_lab", "observatory", "library"],
        "subfields": [
            "ai", "ml", "machine learning", "deep learning", "llm", "transformer",
            "ppo", "reinforcement learning", "neural", "embedding", "rag", "fine-tuning",
            "prompt", "gradient", "inference", "agent", "computer vision", "nlp",
        ],
        "topics": [
            ("Artificial intelligence", "Building autonomous software systems capable of reasoning, perception, planning, and learning."),
            ("Machine learning", "Algorithms that generalize patterns and improve decisions automatically from training data."),
            ("Deep learning", "Multi-layer neural networks learning hierarchical representations for vision, speech, and language."),
            ("Transformer (deep learning architecture)", "Self-attention architecture powering modern large language models and multimodal AI."),
            ("Reinforcement learning", "Training agents via rewards, policy gradients, value functions, and environment interaction."),
            ("Proximal Policy Optimization", "Stable policy-gradient RL method clipping probability ratios with GAE advantage estimates."),
            ("Retrieval-augmented generation", "Grounding LLM responses with live vector or web search results for accuracy."),
            ("Large language model", "Foundation models trained on vast corpora to understand, synthesize, and generate text and code."),
            ("AI agent", "Goal-directed LLM system combining planning, memory, and tool execution to complete tasks."),
            ("Model evaluation", "Measuring accuracy, latency, robustness, hallucination rates, and real-world safety of AI models."),
        ],
    },
    "Backend Engineer": {
        "domain": "Databases & Distributed Backends",
        "skill": "backend",
        "study_locations": ["market", "research_lab", "workshop"],
        "subfields": [
            "backend", "database", "sql", "postgres", "postgresql", "redis",
            "mongodb", "rest", "graphql", "grpc", "queue", "kafka", "index",
            "transaction", "acid", "orm", "fastapi", "server", "webhook",
        ],
        "topics": [
            ("Database", "Structured storage systems enabling reliable querying, indexing, and concurrent data access."),
            ("SQL", "Declarative query language for defining, joining, aggregating, and updating relational datasets."),
            ("PostgreSQL", "Advanced open-source relational database supporting ACID transactions, JSONB, and extensions."),
            ("Database index", "Data structures like B-trees and GIN indexes accelerating lookups from scans to logarithmic time."),
            ("ACID", "Atomicity, Consistency, Isolation, and Durability guarantees keeping database transactions trustworthy."),
            ("REST", "Stateless HTTP resource architectural style powering clean, cacheable web APIs."),
            ("GraphQL", "Typed API query language allowing clients to request precisely the data shape they need."),
            ("Message queue", "Asynchronous broker decoupling producers and workers for resilient background job processing."),
            ("Redis", "In-memory key-value data store used for caching, rate limiting, sessions, and pub/sub."),
            ("Database sharding", "Horizontal partitioning splitting massive datasets across nodes to scale write throughput."),
        ],
    },
    "Frontend Developer": {
        "domain": "Frontend Engineering & UI/UX Design",
        "skill": "frontend",
        "study_locations": ["library", "studio", "plaza"],
        "subfields": [
            "frontend", "ui", "ux", "html", "css", "react", "vue", "typescript",
            "accessibility", "responsive", "animation", "dom", "component",
            "design system", "state management", "browser", "tailwind", "wcag",
        ],
        "topics": [
            ("Front-end web development", "Building fast, interactive, accessible user interfaces that run inside web browsers."),
            ("HTML", "Semantic markup structuring documents, forms, media, and accessible page landmarks."),
            ("Cascading Style Sheets", "Layout, responsive grids, typography, theming, and smooth motion styling for the web."),
            ("JavaScript", "Dynamic browser programming language powering interactivity, async networking, and UI state."),
            ("TypeScript", "Statically typed superset of JavaScript catching interface bugs early in large frontends."),
            ("Responsive web design", "Fluid layouts adapting cleanly across phones, tablets, laptops, and ultrawide monitors."),
            ("Web accessibility", "Designing inclusive interfaces supporting screen readers, keyboard navigation, and contrast."),
            ("User experience design", "Crafting intuitive user flows, clear feedback, and low-friction digital interactions."),
            ("Design system", "Reusable UI component libraries, tokens, and guidelines ensuring visual consistency."),
            ("Web performance", "Optimizing bundle size, rendering, caching, and Core Web Vitals for instant feel."),
        ],
    },
    # Legacy occupation curricula retained for backward compatibility with existing tests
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
