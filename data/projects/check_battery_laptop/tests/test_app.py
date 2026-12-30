"""Automated QA suite for Check Battery Laptop (by Kiran — QA Tester)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.service import AppService


def test_crud_and_persistence(tmp_path):
    svc = AppService(tmp_path / 'check_battery_laptop.json')
    created = svc.add('First item', 'notes')
    assert created['title'] == 'First item'
    assert created['done'] is False

    toggled = svc.toggle(created['item_id'])
    assert toggled['done'] is True

    reloaded = AppService(tmp_path / 'check_battery_laptop.json')
    assert len(reloaded.list_all()) == 1

    reloaded.delete(created['item_id'])
    assert reloaded.list_all() == []


def test_validation_and_missing_id():
    svc = AppService()
    with pytest.raises(ValueError):
        svc.add('   ')
    with pytest.raises(KeyError):
        svc.toggle('MISSING-999')
