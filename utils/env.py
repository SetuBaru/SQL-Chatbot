import os
from typing import Dict


def load_dotenv(path: str = ".env") -> Dict[str, str]:
    loaded: Dict[str, str] = {}
    if not os.path.isfile(path):
        return loaded
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                raw = line.strip()
                if not raw or raw.startswith("#"):
                    continue
                if "=" not in raw:
                    continue
                key, value = raw.split("=", 1)
                key = key.strip()
                value = value.strip()
                # remove optional surrounding quotes
                if (value.startswith('"') and value.endswith('"')) or (
                    value.startswith("'") and value.endswith("'")
                ):
                    value = value[1:-1]
                if key and key not in os.environ:
                    os.environ[key] = value
                    loaded[key] = value
    except Exception:
        # Fail open: do not block startup on dotenv errors
        return loaded
    return loaded


