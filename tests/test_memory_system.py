from datetime import datetime

import pytest

from elysium.agents.citizen import Citizen, Needs
from elysium.agents.citizen_registry import CitizenRegistry
from elysium.memory import MemoryEntry, MemoryStore, MemorySystem
from elysium.simulation.activity_system import ActivitySystem
from elysium.simulation.needs_system import NeedsSystem


def create_citizen(citizen_id="CIT-0001", name="Arin"):
    return Citizen(
        citizen_id=citizen_id,
        name=name,
        age=25,
        biography="A curious researcher.",
        occupation="Researcher",
        needs=Needs(),
    )


def test_memory_entry_validation():
    with pytest.raises(ValueError):
        MemoryEntry(
            memory_id="MEM-000001",
            citizen_id="CIT-0001",
            timestamp="0001-01-01T08:00:00",
            event_type="activity",
            location="home",
            description="Valid",
            importance=15,
        )

    with pytest.raises(ValueError):
        MemoryEntry(
            memory_id="MEM-000002",
            citizen_id="CIT-0001",
            timestamp="0001-01-01T08:00:00",
            event_type="activity",
            location="home",
            description="   ",
            importance=5,
        )


def test_memory_store_pruning_and_long_term_promotion():
    store = MemoryStore(short_term_limit=3, promotion_threshold=7)

    # First entry has high importance -> promoted to long_term when evicted
    store.add(
        MemoryEntry("MEM-1", "CIT-0001", "t1", "milestone", "home", "Arrived", importance=9)
    )
    store.add(
        MemoryEntry("MEM-2", "CIT-0001", "t2", "activity", "home", "Slept", importance=4)
    )
    store.add(
        MemoryEntry("MEM-3", "CIT-0001", "t3", "activity", "research_lab", "Worked", importance=5)
    )
    store.add(
        MemoryEntry("MEM-4", "CIT-0001", "t4", "social", "plaza", "Chatted", importance=6)
    )

    assert len(store.get_short_term("CIT-0001")) == 3
    long_term = store.get_long_term("CIT-0001")
    assert len(long_term) == 1
    assert long_term[0].memory_id == "MEM-1"


def test_memory_store_save_and_load(tmp_path):
    path = tmp_path / "memories.json"
    system = MemorySystem()
    citizen = create_citizen()

    system.ensure_arrival_memory(citizen, datetime(1, 1, 1, 8, 0, 0))
    system.record_event(
        citizen=citizen,
        event_type="activity",
        description="Tested telescope",
        world_time=datetime(1, 1, 1, 9, 0, 0),
        importance=6,
        tags=["science"],
    )
    system.save(path)

    restored = MemorySystem.load(path)
    recent = restored.get_recent_memories("CIT-0001", limit=10)
    assert len(recent) == 2
    assert recent[0].description == "Tested telescope"


def test_memory_search_filters():
    store = MemoryStore()
    store.add(
        MemoryEntry("MEM-1", "CIT-0001", "t1", "activity", "research_lab", "Analyzed samples", 6, ["science"])
    )
    store.add(
        MemoryEntry("MEM-2", "CIT-0001", "t2", "social", "plaza", "Met Mira at fountain", 6, ["friend"])
    )

    matches = store.search("CIT-0001", query="mira", event_type="social", location="plaza")
    assert len(matches) == 1
    assert matches[0].memory_id == "MEM-2"


def test_activity_system_records_completed_activities_and_life_state():
    activity_system = ActivitySystem()
    needs_system = NeedsSystem()
    memory_system = MemorySystem()

    registry = CitizenRegistry(maximum_population=10)
    citizen = create_citizen()
    citizen.needs.hunger = 80
    registry.register(citizen)

    start = datetime(1, 1, 1, 10, 0, 0)
    memory_system.ensure_arrival_memory(citizen, start)

    # 0.5h eats at dining_hall and finishes the eat activity
    activity_system.advance(
        registry,
        1800,
        needs_system,
        start,
        memory_system=memory_system,
    )

    recent = memory_system.get_recent_memories("CIT-0001", limit=10)
    descriptions = [m.description for m in recent]
    assert any("Completed eat at dining_hall" in d for d in descriptions)

    # Force a critical state transition and verify it records a life_state memory
    citizen.needs.hunger = 95
    citizen.needs.health = 10
    activity_system.advance(
        registry,
        3600,
        needs_system,
        datetime(1, 1, 1, 10, 30, 0),
        memory_system=memory_system,
    )

    life_memories = memory_system.store.search("CIT-0001", event_type="life_state")
    assert len(life_memories) >= 1
    assert any(m.importance >= 7 for m in life_memories)


def test_memory_reflection_generation():
    system = MemorySystem(reflection_enabled=True)
    citizen = create_citizen()

    for i in range(5):
        system.record_activity_completed(
            citizen=citizen,
            activity="work",
            location="research_lab",
            duration_hours=4.0,
            world_time=datetime(1, 1, 1, 8 + i, 0, 0),
        )

    long_term = system.store.get_long_term("CIT-0001")
    assert len(long_term) == 1
    assert long_term[0].event_type == "reflection"
    assert long_term[0].importance == 8
