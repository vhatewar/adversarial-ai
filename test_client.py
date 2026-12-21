"""Send an image to the CIFAR-10 inference service and print the prediction (chapter 2).

Usage:
    python test_client.py images/dog.jpg
Environment overrides:
    INFERENCE_URL  full endpoint URL. Default: https://localhost:5000/predict when ssl/service_cert.pem
                   exists, otherwise http://localhost:5000/predict
    SSL_CERT       certificate used to verify the service (default: ssl/service_cert.pem).
                   Needed because the cert is self-signed. Set SSL_CERT=system to use the system trust store.
    API_KEY        sent as the x-api-key header (chapter 3). Also read from .env in the project root.
"""
import os
import argparse
import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
API_KEY = os.environ.get("API_KEY")
headers = {"x-api-key": API_KEY} if API_KEY else {}

# NOTE: the service's certificate is self-signed, so requests must be told to trust it explicitly.
SSL_CERT = os.environ.get("SSL_CERT", os.path.join("ssl", "service_cert.pem"))
_default_scheme = "https" if os.path.exists(SSL_CERT) else "http"

# Define the URL of the API endpoint
url = os.environ.get("INFERENCE_URL", f"{_default_scheme}://localhost:5000/predict")
verify = (True if SSL_CERT == "system" else SSL_CERT) if url.startswith("https") else None


def send_request(image_path):
    # Open the image file in binary mode
    with open(image_path, "rb") as image_file:
        # Define the files for the request
        files = {"file": image_file}

        # Make the POST request and store the response
        response = requests.post(url, files=files, headers=headers, verify=verify, timeout=30)

    # return the JSON response
    return response.json()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Send a POST request to the Flask CIFAR-10 Inference Service with an image.')
    parser.add_argument('image_path', type=str, help='Path to the image to be sent.')

    args = parser.parse_args()

    result = send_request(args.image_path)
    print(result)
