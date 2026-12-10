from __future__ import annotations

from pathlib import Path

# db.properties sits in the project root (one folder above util/)
_DEFAULT_FILE = Path(__file__).resolve().parent.parent / "db.properties"


class PropertyUtil:
    """Reads the settings file and builds the ODBC connection string."""

    @staticmethod
    def load_properties(file_path=None) -> dict:
        """Read key=value lines (lines starting with # are comments) into a dict."""
        path = Path(file_path) if file_path else _DEFAULT_FILE
        if not path.is_file():
            raise FileNotFoundError(f"Settings file not found: {path}")
        props: dict = {}
        for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                raise ValueError(f"{path.name}, line {number}: expected key=value, got {raw!r}")
            key, value = line.split("=", 1)
            props[key.strip().lower()] = value.strip()
        return props

    @staticmethod
    def get_property_string(file_path=None) -> str:
        """Return the connection string built from hostname, port, database, username, password."""
        props = PropertyUtil.load_properties(file_path)
        for key in ("hostname", "database"):
            if not props.get(key):
                raise ValueError(f"Setting '{key}' is missing in db.properties")

        driver = props.get("driver") or "ODBC Driver 18 for SQL Server"
        server = props["hostname"]
        port = props.get("port", "")
        if port and "\\" not in server:          # a named instance (host\INSTANCE) has no port
            server = f"{server},{port}"

        parts = [f"DRIVER={{{driver}}}", f"SERVER={server}", f"DATABASE={props['database']}"]
        username = props.get("username", "")
        if username:                              # SQL Server login
            password = props.get("password", "").replace("}", "}}")
            parts += [f"UID={username}", f"PWD={{{password}}}"]
        else:                                     # Windows login
            parts.append("Trusted_Connection=yes")
        parts.append(f"TrustServerCertificate={props.get('trust_server_certificate', 'yes')}")
        return ";".join(parts) + ";"