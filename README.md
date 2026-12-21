# Adversarial AI: Attacks, Mitigations and Defense Strategies

Working notebooks and exercises as I build through the Packt book
[*Adversarial AI – Attacks, Mitigations and Defense Strategies*](https://github.com/PacktPublishing/Adversarial-AI---Attacks-Mitigations-and-Defense-Strategies)
by John Sotiropoulos.

## Environment

The book's original pins target Python 3.10 from 2022. This repo uses a refreshed
set that works on current tooling.

| Component | Version | Note |
|---|---|---|
| Python | 3.12 | Required. TensorFlow 2.16.2 has no wheels for 3.13. |
| TensorFlow | 2.16.2 | Last release with macOS Intel (x86_64) wheels. |
| tf-keras | 2.16.0 | Legacy Keras 2, matching the book. Selected with `TF_USE_LEGACY_KERAS=1`. |
| NumPy | 1.26.x | Capped below 2.0 by TensorFlow 2.16. |
| Adversarial Robustness Toolbox | 1.20+ | Attacks and defenses used in later chapters. |
| scikit-learn, pandas, matplotlib, Pillow, Flask | current | |

On Apple Silicon or Linux you can likely use a newer TensorFlow. Adjust the pin in
`requirements.txt` if so.

## Setup

```bash
# macOS with Homebrew
brew install python@3.12

git clone https://github.com/vhatewar/adversarial-ai.git
cd adversarial-ai

python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Register the Jupyter kernel with the legacy-Keras switch baked in
python -m ipykernel install --user --name=secure-ai --display-name="Secure AI" \
  --env TF_USE_LEGACY_KERAS 1 --env TF_CPP_MIN_LOG_LEVEL 2

# Launch
jupyter lab
```

Select the **Secure AI** kernel when opening a notebook.

## Notebooks

| Notebook | Description |
|---|---|
| `wine_dataset_exploration.ipynb` | Load the scikit-learn wine dataset into pandas and preview features and classes. |
| `wine_classifiers.ipynb` | Train/test split, decision tree and random forest baselines, feature standardization, one-hot targets, and a small Keras neural network on the wine dataset. |
| `simple-cnn-cifar10.ipynb` | Chapter 2: CIFAR-10 CNN image classifier end to end: data exploration, normalisation, training, evaluation with a confusion matrix, and file-based deployment. Epoch count is configurable via `EPOCHS`. |

More will be added chapter by chapter.

## Inference service

Chapter 2 deploys the CIFAR-10 model behind a small Flask REST API. Train the model with
`simple-cnn-cifar10.ipynb` first, which writes `deployed_models/simple-cifar10.h5`.

```bash
# Terminal 1: start the service (defaults to port 5000, override with PORT=...)
python inference_service.py

# Terminal 2: send one of the sample images
python test_client.py images/dog.jpg
# {'prediction': {'class_name': 'dog', 'label': 5}}
```

| File | Description |
|---|---|
| `inference_service.py` | Flask app with `/predict` (multipart file upload) and `/predict_multiple` (JSON list of 32x32x3 arrays). |
| `test_client.py` | Sends an image to `/predict` and prints the response. |
| `images/` | Ten sample photos from the book, one per CIFAR-10 class. |

Changes from the book's version are marked `# NOTE` in the source: the model path, host, and
port are configurable, uploads are converted to RGB before resizing, and a missing file returns
a 400 instead of crashing. On macOS, if port 5000 is taken by AirPlay Receiver, run with
`PORT=5001` and `INFERENCE_URL=http://localhost:5001/predict`.

### HTTPS

Generate a self-signed certificate into `ssl/` (git-ignored, it holds the private key):

```bash
mkdir -p ssl
openssl req -x509 -newkey rsa:4096 -keyout ssl/service_key.pem -out ssl/service_cert.pem \
  -days 365 -nodes -subj "/C=GB/ST=Greater London/L=London/O=AISolutions/OU=ML/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
```

The `-addext` line is not in the book. Modern clients (Python `requests`, curl, browsers) ignore
the Common Name and require a Subject Alternative Name, so without it the client fails with
"certificate is not valid for 'localhost'".

Once the files exist, `inference_service.py` serves HTTPS automatically and `test_client.py`
verifies against `ssl/service_cert.pem`. Force plain HTTP with `HTTPS=0`. The client's
`SSL_CERT=system` switches to the system trust store, which correctly rejects the self-signed cert.

### nginx reverse proxy

The book's chapter 3 architecture terminates TLS in nginx and keeps Flask on plain HTTP.
The config is in `nginx/inference_service.conf`, adapted from the book's `ch3/proxy/nginx.conf`:

| Route | Behaviour |
|---|---|
| `http://…/*` | 301 redirect to HTTPS |
| `GET /status/api` | proxied to the API's `/heartbeat`, not rate limited |
| `POST /predict` | proxied to the API, rate limited to 1 request/s per client IP with a burst of 5; excess requests get 503 |
| anything else | 403, including direct access to `/heartbeat` |

The book's snippet denies direct API access with a regex location, but a regex location
outranks `location /` and would block every route, which is why the book's own file has it
commented out. Allow-listing the two routes and denying the rest achieves the same intent.

Ports 80 and 443 need root, so there is a helper that runs the same config on 8080 and 8443:

```bash
brew install nginx

# Terminal 1: Flask on plain HTTP, local only
HTTPS=0 HOST=127.0.0.1 python inference_service.py

# Terminal 2: nginx on 8080 (redirects) and 8443 (TLS)
nginx/run-local.sh start

# Terminal 3: test through the proxy
curl --cacert ssl/service_cert.pem https://localhost:8443/status/api
INFERENCE_URL=https://localhost:8443/predict python test_client.py images/dog.jpg
# rate limit: 12 concurrent requests, expect about 6 x 200 and 6 x 503
seq 1 12 | xargs -P 12 -I{} curl -s --cacert ssl/service_cert.pem -o /dev/null -w "%{http_code}\n" \
  -X POST -F "file=@images/truck.jpg" https://localhost:8443/predict | sort | uniq -c
nginx/run-local.sh stop
```

The full chapter 3 setup in the book also adds a `service_app` web front end on port 8000 with
GitHub OAuth login, an API key between the front end and the API, and AES-GCM encryption of the
model file with a SHA-256 integrity check, all run with docker-compose. Those pieces are not in
this repo yet.

## Notes

- TensorFlow prints a `cpu_feature_guard` message about AVX2 and FMA on import. It is
  informational. Set `TF_CPP_MIN_LOG_LEVEL=2` before importing to silence it.
- The notebooks run on Keras 2 via `tf-keras`, selected by `TF_USE_LEGACY_KERAS=1`. The
  Secure AI kernelspec sets this automatically, and each notebook also sets it in its first
  cell. Keras 3.16, which pip installs alongside TensorFlow 2.16, cannot save models with the
  numpy 1.x that TensorFlow 2.16 requires (`ValueError: NoneType copy mode not allowed`).
- The CIFAR-10 notebook trains for 100 epochs by default, as in the book. On a CPU, launch
  Jupyter with `EPOCHS=10 jupyter lab` (or edit the first cell) for a faster run.
- ART warns that PyTorch is not installed. Only two certified-defense modules need it,
  and the book does not use them.
