import os
import json

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SERVICE_ACCOUNT_PATH = os.path.join(DATA_DIR, "service_account.json")
APP_CONFIG_PATH = os.path.join(DATA_DIR, "app_config.json")


def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def save_service_account_json(json_content: str) -> bool:
    ensure_data_dir()
    try:
        parsed = json.loads(json_content)
        if "type" not in parsed or "project_id" not in parsed:
            return False
        with open(SERVICE_ACCOUNT_PATH, "w") as f:
            json.dump(parsed, f, indent=2)
        return True
    except (json.JSONDecodeError, IOError):
        return False


def get_service_account_path() -> str | None:
    if os.path.exists(SERVICE_ACCOUNT_PATH):
        return SERVICE_ACCOUNT_PATH
    return None


def get_service_account_info() -> dict | None:
    env_json = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "")
    if env_json:
        try:
            return json.loads(env_json)
        except json.JSONDecodeError:
            pass

    sa_path = get_service_account_path()
    if sa_path:
        try:
            with open(sa_path, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass

    return None


def has_service_account() -> bool:
    return get_service_account_info() is not None


def save_app_config(spreadsheet_id: str, places_api_key: str = "") -> bool:
    ensure_data_dir()
    try:
        config = load_app_config()
        if spreadsheet_id:
            config["spreadsheet_id"] = spreadsheet_id.strip()
        if places_api_key:
            config["places_api_key"] = places_api_key.strip()
        with open(APP_CONFIG_PATH, "w") as f:
            json.dump(config, f, indent=2)
        return True
    except IOError:
        return False


def load_app_config() -> dict:
    if os.path.exists(APP_CONFIG_PATH):
        try:
            with open(APP_CONFIG_PATH, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {}


def get_spreadsheet_id() -> str:
    env_val = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID", "")
    if env_val:
        return env_val
    config = load_app_config()
    return config.get("spreadsheet_id", "")


def get_places_api_key() -> str:
    env_val = os.getenv("GOOGLE_PLACES_API_KEY", "")
    if env_val:
        return env_val
    config = load_app_config()
    return config.get("places_api_key", "")


def is_configured() -> bool:
    return has_service_account() and bool(get_spreadsheet_id())


def delete_service_account():
    if os.path.exists(SERVICE_ACCOUNT_PATH):
        os.remove(SERVICE_ACCOUNT_PATH)


def delete_app_config():
    if os.path.exists(APP_CONFIG_PATH):
        os.remove(APP_CONFIG_PATH)
