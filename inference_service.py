"""CIFAR-10 REST inference service (chapter 2).

Adapted from the book's ch2/inference_service.py. Changes are marked with NOTE.

Run from the project root:
    python inference_service.py
Environment overrides (also read from a .env file in the project root):
    API_KEY     shared secret clients must send as the x-api-key header (chapter 3).
                If unset, the API is unauthenticated and logs a warning.
    MODEL_PATH  path to the saved model (default: deployed_models/simple-cifar10.h5). If it ends
                in .enc it is treated as AES-GCM encrypted (see encrypt_model.py) and these are required:
    MODEL_HASH      expected SHA-256 of the encrypted file; the service refuses to start on mismatch
    MODEL_KEY_PATH  AES key file (default: keys/service.key)
    HOST        interface to bind (default: 127.0.0.1; the Docker image sets 0.0.0.0)
    PORT        port to listen on (default: 5000)
    SSL_CERT    TLS certificate (default: ssl/service_cert.pem)
    SSL_KEY     TLS private key (default: ssl/service_key.pem)
    HTTPS       1 to force HTTPS, 0 to force HTTP. Default: HTTPS if the cert and key exist.
"""
import os
os.environ.setdefault("TF_USE_LEGACY_KERAS", "1")   # NOTE: the model was saved with Keras 2 (tf-keras)
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import hmac
import io
import logging
import numpy as np
import tensorflow as tf
from dotenv import load_dotenv
from flask import Flask, request, jsonify, abort
from PIL import Image

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# NOTE: the book loads simple-cifar10.h5 from the working directory. The notebook deploys the
# model to deployed_models/, so the service reads from there by default.
MODEL_PATH = os.environ.get("MODEL_PATH", os.path.join("deployed_models", "simple-cifar10.h5"))
HOST = os.environ.get("HOST", "127.0.0.1")   # NOTE: local only unless HOST is set
PORT = int(os.environ.get("PORT", "5000"))

# NOTE: TLS. The book generates a self-signed cert with openssl into ssl/. If both files are
# present the service serves HTTPS; set HTTPS=0 to force plain HTTP or HTTPS=1 to require TLS.
SSL_CERT = os.environ.get("SSL_CERT", os.path.join("ssl", "service_cert.pem"))
SSL_KEY = os.environ.get("SSL_KEY", os.path.join("ssl", "service_key.pem"))
_tls_files_present = os.path.exists(SSL_CERT) and os.path.exists(SSL_KEY)
USE_HTTPS = os.environ.get("HTTPS", "1" if _tls_files_present else "0") == "1"
if USE_HTTPS and not _tls_files_present:
    raise SystemExit(f"HTTPS=1 but certificate or key not found: {SSL_CERT}, {SSL_KEY}")

# Load the trained model. NOTE: chapter 3 keeps the deployed model encrypted at rest and checks
# its hash before decrypting it in memory, so a tampered or swapped model file never loads.
if MODEL_PATH.endswith(".enc"):
    from model_loader import load_decrypted_model
    MODEL_HASH = os.environ.get("MODEL_HASH")
    MODEL_KEY_PATH = os.environ.get("MODEL_KEY_PATH", os.path.join("keys", "service.key"))
    if not MODEL_HASH:
        raise SystemExit("MODEL_PATH is encrypted but MODEL_HASH is not set. Run encrypt_model.py and copy its output to .env")
    model = load_decrypted_model(MODEL_PATH, MODEL_KEY_PATH, MODEL_HASH)
else:
    logger.warning(f"Loading unencrypted model {MODEL_PATH}")
    model = tf.keras.models.load_model(MODEL_PATH, compile=False)
cifar10_class_names = ["airplane", "automobile", "bird", "cat", "deer", "dog", "frog", "horse", "ship", "truck"]

app = Flask(__name__)

# NOTE: chapter 3 API key. The book compares the header with == against a literal; here the key
# comes from the environment and the comparison is constant-time to avoid leaking it via timing.
API_KEY = os.environ.get("API_KEY")
if not API_KEY:
    logger.warning("API_KEY is not set: the inference endpoints are unauthenticated")


@app.before_request
def check_api_key():
    if not API_KEY or request.path == "/heartbeat":   # heartbeat stays public for the proxy's /status/api
        return None
    # The book's text uses the header name API-Key and its code uses x-api-key; accept both.
    key = request.headers.get("x-api-key") or request.headers.get("API-Key")
    if key is None or not hmac.compare_digest(key, API_KEY):
        abort(401, description="Unauthorized: missing or invalid API key")


@app.errorhandler(401)
def unauthorized(e):
    return jsonify({"error": "Unauthorized"}), 401


# Function to preprocess image
def preprocess_image(image):
    image = Image.open(io.BytesIO(image))
    image = image.convert("RGB")           # NOTE: handles PNG with alpha and greyscale inputs
    image = image.resize((32, 32))
    image = np.array(image)
    image = image.astype('float32') / 255  # normalization
    image = np.expand_dims(image, axis=0)  # expand dimension
    return image


@app.route('/heartbeat', methods=['GET'])
def heartbeat():
    # NOTE: chapter 3 health check, exposed through the nginx proxy as /status/api
    return jsonify({'system': 'api', 'status': 'OK'}), 200


@app.route('/predict', methods=['POST'])
def predict_single():
    # NOTE: check for the file before indexing request.files, otherwise a missing file is a 500 not a 400
    if 'file' not in request.files:
        return jsonify({'error': 'no file provided'}), 400
    file = request.files['file']
    image = file.read()
    image = preprocess_image(image)
    prediction = model.predict(image, verbose=0)
    label_index = np.argmax(prediction)
    # Get the label and class name
    label = int(label_index)
    class_name = cifar10_class_names[label_index]

    # Create and send response
    response = {
        'prediction': {
            'label': label,
            'class_name': class_name
        }
    }
    return jsonify(response)


@app.route('/predict_multiple', methods=['POST'])
def predict_multiple():
    data = request.get_json()

    if not data or 'images' not in data:
        return jsonify({'error': 'no images provided'}), 400

    images = data['images']

    if not isinstance(images, list):
        return jsonify({'error': 'images must be a list'}), 400

    # Preprocess the images
    processed_images = []
    for image in images:
        image = np.array(image).reshape(32, 32, 3)
        image = image.astype('float32') / 255
        processed_images.append(image)

    processed_images = np.array(processed_images)

    # Make the prediction
    predictions = model.predict(processed_images, verbose=0)
    label_indices = np.argmax(predictions, axis=1)

    # Create list of labels and class names
    response = []
    for label_index in label_indices:
        label = int(label_index)
        class_name = cifar10_class_names[label_index]
        response.append({
            'label': label,
            'class_name': class_name
        })

    return jsonify(response)


if __name__ == '__main__':
    scheme = "https" if USE_HTTPS else "http"
    print(f"Serving {MODEL_PATH} on {scheme}://{HOST}:{PORT}")
    app.run(host=HOST, port=PORT, ssl_context=(SSL_CERT, SSL_KEY) if USE_HTTPS else None)
