import os
from server import run_server
from utils.env import load_dotenv


def main() -> None:
    # Load .env if present (does not override existing env)
    load_dotenv()
    host = os.environ.get("HOST", "127.0.0.1")
    port_str = os.environ.get("PORT", "8000")
    try:
        port = int(port_str)
    except ValueError:
        port = 8000
    run_server(host=host, port=port)


if __name__ == "__main__":
    main()


