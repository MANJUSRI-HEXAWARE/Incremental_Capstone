import pytest

from util.property_util import PropertyUtil


def write(tmp_path, text):
    path = tmp_path / "db.properties"
    path.write_text(text, encoding="utf-8")
    return path


def test_sql_login_connection_string(tmp_path):
    path = write(tmp_path, "hostname=localhost\nport=1433\ndatabase=EventProDB\nusername=sa\npassword=Secret1\n")
    text = PropertyUtil.get_property_string(path)
    assert "SERVER=localhost,1433" in text and "DATABASE=EventProDB" in text
    assert "UID=sa" in text and "PWD={Secret1}" in text


def test_blank_username_uses_windows_login(tmp_path):
    path = write(tmp_path, "hostname=localhost\ndatabase=EventProDB\nusername=\npassword=\n")
    text = PropertyUtil.get_property_string(path)
    assert "Trusted_Connection=yes" in text and "UID=" not in text


def test_named_instance_ignores_the_port(tmp_path):
    path = write(tmp_path, "hostname=localhost\\SQLEXPRESS\nport=1433\ndatabase=EventProDB\n")
    assert "SERVER=localhost\\SQLEXPRESS;" in PropertyUtil.get_property_string(path)


def test_missing_settings_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        PropertyUtil.get_property_string(tmp_path / "does_not_exist.properties")


def test_missing_database_setting_raises(tmp_path):
    path = write(tmp_path, "hostname=localhost\n")
    with pytest.raises(ValueError, match="database"):
        PropertyUtil.get_property_string(path)