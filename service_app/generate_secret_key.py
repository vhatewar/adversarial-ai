"""Print a random SECRET_KEY for the Flask session cookie. Paste it into service_app/.env."""
import secrets

if __name__ == "__main__":
    print(f"SECRET_KEY={secrets.token_hex(32)}")
