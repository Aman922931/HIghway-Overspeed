import tempfile
from pathlib import Path

from app.database import init_db, set_settings, get_settings, stats
from app.challan import build_challan


def test_settings_roundtrip():
    with tempfile.TemporaryDirectory() as td:
        db = str(Path(td) / 'x.db')
        init_db(db)
        set_settings(db, {'speed_limit': 80, 'fine_amount': 1500})
        settings = get_settings(db)
        assert settings['speed_limit'] == '80'
        assert settings['fine_amount'] == '1500'
        assert stats(db)['total_vehicles'] == 0


def test_challan_creation():
    with tempfile.TemporaryDirectory() as td:
        path = str(Path(td) / 'c.pdf')
        build_challan(path, {
            'challan_no': 'QC-000001', 'timestamp': '2026-08-28 10:00',
            'track_id': 7, 'vehicle_type': 'car', 'owner_name': 'Demo Owner',
            'email': 'owner@example.com', 'mobile': '+911234567890',
            'speed_limit': 60, 'speed': 73.5, 'fine': 1000
        })
        assert Path(path).exists()
        assert Path(path).stat().st_size > 0
