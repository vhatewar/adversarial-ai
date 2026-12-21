"""GitHub OAuth login for the chapter 3 web front end.

Adapted from the book's ch3/service_app/auth.py. NOTE: the book uses flask_oauthlib, which has
been unmaintained since 2018 and no longer installs against Flask 3 / Werkzeug 3. Authlib is
the replacement its maintainers recommend; the GitHub endpoints and scope are the same.
"""
import os
from functools import wraps

from authlib.integrations.flask_client import OAuth
from dotenv import load_dotenv
from flask import redirect, request, session, url_for

# Load environment variables from service_app/.env (copy sample_env and fill it in), then the
# project-root .env so the API_KEY shared with the inference API lives in one place.
_here = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(_here, ".env"))
load_dotenv(os.path.join(_here, "..", ".env"))
api_key = os.getenv("API_KEY")


# Function to create the OAuth object and register GitHub as a provider
def create_github_oauth(app):
    app.secret_key = os.getenv("SECRET_KEY")
    if not app.secret_key:
        raise SystemExit("SECRET_KEY is not set. Run service_app/generate_secret_key.py and put it in service_app/.env")
    oauth = OAuth(app)
    github = oauth.register(
        name="github",
        client_id=os.getenv("GITHUB_CLIENT_ID"),
        client_secret=os.getenv("GITHUB_CLIENT_SECRET"),
        access_token_url="https://github.com/login/oauth/access_token",  # nosec B106 - a URL, not a secret
        authorize_url="https://github.com/login/oauth/authorize",
        api_base_url="https://api.github.com/",
        client_kwargs={"scope": "user:email"},
    )
    return github


# Authorization decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "github_token" not in session:
            session["next"] = request.url   # NOTE: GitHub does not pass ?next= through, so keep it in the session
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function
