"""Image Recognition Service web front end (chapter 3).

Adapted from the book's ch3/service_app/app.py. Users sign in with GitHub, upload an image,
and the app forwards it to the inference API and shows the predicted class.

Run from the project root:
    python service_app/app.py
Environment (service_app/.env, see sample_env):
    SECRET_KEY, GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET   required
    API_KEY            sent to the API as x-api-key if set
    FLASK_API_URL      default https://localhost:5000
    API_SSL_CERT       cert used to verify the API (default ../ssl/service_cert.pem), or "system"
    HOST               default 127.0.0.1 (the Docker image sets 0.0.0.0)
    PORT               default 8000
    BEHIND_PROXY       1 when nginx is in front, so redirects use the proxy's scheme and host
"""
import logging
import os

import requests
from flask import Flask, jsonify, redirect, render_template, request, send_from_directory, session, url_for
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import secure_filename

from auth import api_key, create_github_oauth, login_required

HERE = os.path.dirname(os.path.abspath(__file__))
FLASK_API_URL = os.environ.get("FLASK_API_URL", "https://localhost:5000")
API_SSL_CERT = os.environ.get("API_SSL_CERT", os.path.join(HERE, "..", "ssl", "service_cert.pem"))
API_VERIFY = True if API_SSL_CERT == "system" else API_SSL_CERT   # NOTE: the API's cert is self-signed
UPLOAD_FOLDER = os.path.join(HERE, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", MAX_CONTENT_LENGTH=10 * 1024 * 1024)
if os.environ.get("BEHIND_PROXY") == "1":
    # NOTE: trust one proxy hop (nginx) so url_for(_external=True) builds https://<proxy host>/... for
    # the OAuth callback. Only enable when nginx is in front, since clients could forge the headers.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create GitHub OAuth object
github = create_github_oauth(app)


@app.route("/heartbeat", methods=["GET"])
def heartbeat():
    return jsonify({"system": "web", "status": "OK"}), 200


@app.route("/", methods=["GET", "POST"])
@login_required
def home():
    prediction = None
    image_url = None
    error = None
    if request.method == "POST":
        # Get the image from the form and send it to the Flask API
        image = request.files.get("image")
        if image and image.filename:
            filename = secure_filename(image.filename)   # NOTE: never trust a client-supplied filename
            logger.info(f"Filename: {filename}")
            logger.info(f"Content-Type: {image.content_type}")
            image.save(os.path.join(UPLOAD_FOLDER, filename))
            image.seek(0)
            image_url = url_for("uploaded_file", filename=filename)
            logger.info(f"Sending prediction request to {FLASK_API_URL}")
            headers = {"x-api-key": api_key} if api_key else {}
            try:
                response = requests.post(f"{FLASK_API_URL}/predict", files={"file": (filename, image.stream, image.content_type)},
                                         headers=headers, verify=API_VERIFY, timeout=30)
                logger.info(f"Received prediction response: {response.status_code} {response.text[:200]}")
                if response.status_code == 200:
                    prediction_data = response.json().get("prediction")
                    if prediction_data:
                        prediction = prediction_data.get("class_name")
                else:
                    error = f"API returned {response.status_code}"
            except requests.RequestException as e:
                logger.error(f"API request failed: {e}")
                error = "Could not reach the inference API"
    return render_template("index.html", prediction=prediction, image_url=image_url, error=error,
                           user=session.get("user_info"))


@app.route("/uploads/<filename>")
@login_required
def uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, secure_filename(filename))


@app.route("/login")
def login():
    return github.authorize_redirect(url_for("authorized", _external=True))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/login/authorized")
def authorized():
    if "error" in request.args:
        return "Access denied: reason={} error={}".format(
            request.args.get("error"), request.args.get("error_description")), 403
    token = github.authorize_access_token()
    if not token or not token.get("access_token"):
        return "Access denied: no access token returned", 403

    session["github_token"] = token["access_token"]
    user = github.get("user").json()
    session["user_info"] = {"login": user.get("login"), "name": user.get("name")}   # store only what the page needs
    logger.info(f"Logged in GitHub user {user.get('login')}")

    next_url = session.pop("next", None)
    return redirect(next_url or url_for("home"))


if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")   # NOTE: local only unless HOST is set
    port = int(os.environ.get("PORT", "8000"))
    print(f"Web app on http://{host}:{port}, API at {FLASK_API_URL}")
    app.run(host=host, port=port)
