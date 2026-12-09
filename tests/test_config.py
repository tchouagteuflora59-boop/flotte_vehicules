from pathlib import Path

from flotv.config import DeviceSettings


def test_settings_survive_save_and_reload(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    s = DeviceSettings.load("superuser")
    s.mode, s.server_port = "super_admin", 8765
    s.save()
    again = DeviceSettings.load("superuser")  # plantait : multiple values for keyword argument 'device'
    assert (again.device, again.mode, again.server_port) == ("superuser", "super_admin", 8765)


def test_old_role_name_is_migrated(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    f = tmp_path / ".flot_v" / "superuser"
    f.mkdir(parents=True)
    (f / "settings.json").write_text('{"device": "superuser", "mode": "super_user", "unknown": 1}')
    assert DeviceSettings.load("superuser").mode == "super_admin"
