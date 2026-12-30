
from elysium.agents.citizen import (
    Citizen,
    Personality,
    Needs
)


class CitizenFactory:

    INITIAL_CITIZENS = [

        {
            "name": "Arin",
            "age": 25,
            "biography": "A Software Architect AI agent who designs scalable system architectures, microservices, and clean design patterns.",
            "occupation": "Software Architect",
            "personality": {
                "curiosity": 90,
                "creativity": 80,
                "sociability": 50,
                "discipline": 88,
                "confidence": 82,
                "empathy": 65
            }
        },

        {
            "name": "Mira",
            "age": 28,
            "biography": "A Software Developer AI agent focused on writing clean, efficient code, refactoring, and building features.",
            "occupation": "Software Developer",
            "personality": {
                "curiosity": 82,
                "creativity": 85,
                "sociability": 60,
                "discipline": 90,
                "confidence": 80,
                "empathy": 60
            }
        },

        {
            "name": "Kiran",
            "age": 32,
            "biography": "A QA Tester AI agent dedicated to automated testing, bug hunting, edge cases, and release quality.",
            "occupation": "QA Tester",
            "personality": {
                "curiosity": 85,
                "creativity": 65,
                "sociability": 70,
                "discipline": 95,
                "confidence": 75,
                "empathy": 78
            }
        },

        {
            "name": "Elena",
            "age": 26,
            "biography": "A Requirements Analyst AI agent who translates user goals into clear specs, user stories, and acceptance criteria.",
            "occupation": "Requirements Analyst",
            "personality": {
                "curiosity": 85,
                "creativity": 72,
                "sociability": 92,
                "discipline": 86,
                "confidence": 78,
                "empathy": 95
            }
        },

        {
            "name": "Noah",
            "age": 35,
            "biography": "A DevOps Engineer AI agent managing CI/CD pipelines, containers, cloud deployments, and observability.",
            "occupation": "DevOps Engineer",
            "personality": {
                "curiosity": 72,
                "creativity": 68,
                "sociability": 55,
                "discipline": 95,
                "confidence": 85,
                "empathy": 62
            }
        },

        {
            "name": "Sara",
            "age": 30,
            "biography": "A Cybersecurity Engineer AI agent protecting systems via threat modeling, secure coding, and audits.",
            "occupation": "Cybersecurity Engineer",
            "personality": {
                "curiosity": 88,
                "creativity": 70,
                "sociability": 68,
                "discipline": 95,
                "confidence": 85,
                "empathy": 80
            }
        },

        {
            "name": "Dev",
            "age": 23,
            "biography": "A Game Developer AI agent crafting gameplay mechanics, 3D shaders, physics, and interactive worlds.",
            "occupation": "Game Developer",
            "personality": {
                "curiosity": 86,
                "creativity": 98,
                "sociability": 72,
                "discipline": 70,
                "confidence": 78,
                "empathy": 78
            }
        },

        {
            "name": "Lina",
            "age": 29,
            "biography": "An AI/ML Engineer agent specializing in deep learning, PPO reinforcement learning, and LLM systems.",
            "occupation": "AI/ML Engineer",
            "personality": {
                "curiosity": 96,
                "creativity": 85,
                "sociability": 58,
                "discipline": 92,
                "confidence": 82,
                "empathy": 70
            }
        },

        {
            "name": "Omar",
            "age": 34,
            "biography": "A Backend Engineer AI agent building high-throughput APIs, distributed databases, and data pipelines.",
            "occupation": "Backend Engineer",
            "personality": {
                "curiosity": 78,
                "creativity": 74,
                "sociability": 82,
                "discipline": 88,
                "confidence": 88,
                "empathy": 72
            }
        },

        {
            "name": "Riya",
            "age": 24,
            "biography": "A Frontend Developer AI agent designing responsive UI/UX interfaces, animations, and web apps.",
            "occupation": "Frontend Developer",
            "personality": {
                "curiosity": 88,
                "creativity": 95,
                "sociability": 78,
                "discipline": 80,
                "confidence": 76,
                "empathy": 88
            }
        }
    ]

    @classmethod
    def create_initial_population(
        cls,
        count: int,
        world_time: str
    ) -> list[Citizen]:

        if count < 0:
            raise ValueError("Population count cannot be negative")

        if count > len(cls.INITIAL_CITIZENS):
            raise ValueError(
                "Not enough initial citizen profiles defined"
            )

        citizens = []

        for index, profile in enumerate(
            cls.INITIAL_CITIZENS[:count],
            start=1
        ):

            citizen = Citizen(
                citizen_id=f"CIT-{index:04d}",
                name=profile["name"],
                age=profile["age"],
                biography=profile["biography"],
                occupation=profile["occupation"],

                personality=Personality(
                    **profile["personality"]
                ),

                needs=Needs(),

                status="alive",

                created_at_world_time=world_time
            )

            citizens.append(citizen)

        return citizens
