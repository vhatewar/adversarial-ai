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
| `simple-poisoning-attack-cifar10.ipynb` | Chapter 4: simple data poisoning attack on the CIFAR-10 CNN. 26 Rutan Boomerang aircraft photos (`poisoning_data/rutan-bumerang/images.npy`) are labelled *bird* and injected into training, first by fine-tuning on them alone and then by full retraining with them mixed in. Each stage is evaluated on the test set and on the photos in `test_images/`. Requires `simple-cifar10.h5` from the chapter 2 notebook; writes poisoned models to `models/` (git-ignored). Epoch count is configurable via `EPOCHS`. |
| `backdoor-triggers-art.ipynb` | Chapter 4: the three ART backdoor trigger perturbations (single pixel, pattern, inserted image from `poisoning_data/resources/`) applied to a blank image so the trigger is visible. |

More will be added chapter by chapter.

To run a notebook non-interactively with a shorter training run, for example:

```bash
EPOCHS=5 TF_USE_LEGACY_KERAS=1 .venv/bin/jupyter nbconvert --to notebook --execute --inplace simple-poisoning-attack-cifar10.ipynb
```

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

### API key

Chapter 3 puts a shared secret between the web app and the API. Create a project-root `.env`
(git-ignored) from `sample_env` with a random key:

```bash
echo "API_KEY=$(python -c 'import secrets; print(secrets.token_hex(32))')" > .env
```

`inference_service.py` then rejects any `/predict` or `/predict_multiple` call without a
matching `x-api-key` header (the book's prose uses `API-Key`; both names are accepted) with
a 401. `/heartbeat` stays public so the proxy's `/status/api` keeps working. `test_client.py`
and `service_app` read the same `.env` and send the key automatically. If `API_KEY` is unset
the API logs a warning and runs unauthenticated, which is the chapter 2 behaviour.

The comparison uses `hmac.compare_digest` rather than `==` so the key cannot be recovered
through timing differences.

### Model encryption

Chapter 3 keeps the deployed model encrypted at rest and verifies it before use, so a
swapped or tampered model file never loads.

```bash
python encrypt_model.py deployed_models/simple-cifar10.h5
# -> creates keys/service.key (32 random bytes, 0600) if missing,
#    writes deployed_models/simple-cifar10.h5.enc,
#    prints the SHA-256 of the encrypted file and three lines to paste into .env
```

With `MODEL_PATH` pointing at the `.enc` file, `inference_service.py` uses `model_loader.py`:
it hashes the encrypted file and refuses to start unless it matches `MODEL_HASH`, then
decrypts with AES-256-GCM in memory and loads the model through h5py without writing the
plaintext to disk. GCM is authenticated, so a wrong key or altered ciphertext fails with
`InvalidTag` even if an attacker also updates the hash. Both `keys/` and `*.enc` are git-ignored.

| File | Description |
|---|---|
| `encrypt_model.py` | Encrypts a `.h5` model, creating the key if needed, and prints the hash and `.env` lines. |
| `model_loader.py` | Hash check, in-memory AES-GCM decryption, and model load. |

Re-run `encrypt_model.py` whenever the notebook deploys a new `.h5`, and update `MODEL_HASH`.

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

### Web front end with GitHub login

Chapter 3 adds `service_app/`, a Flask web page where users sign in with GitHub, upload an
image, and see the predicted class. The app forwards the upload to the inference API.

```bash
# One-time: register an OAuth app on GitHub (Settings > Developer settings > OAuth Apps)
#   Homepage URL:               http://localhost:8000
#   Authorization callback URL: http://localhost:8000/login/authorized
cp service_app/sample_env service_app/.env
python service_app/generate_secret_key.py   # paste the output into .env
# then put the GitHub client ID and secret in .env (the file is git-ignored)

# Terminal 1: inference API (HTTPS by default)
python inference_service.py
# Terminal 2: web app, then open http://localhost:8000
python service_app/app.py
```

| File | Description |
|---|---|
| `service_app/app.py` | Routes: `/` upload page (login required), `/login`, `/login/authorized`, `/logout`, `/uploads/<file>`, `/heartbeat`. |
| `service_app/auth.py` | GitHub OAuth registration and the `login_required` decorator. |
| `service_app/templates/index.html` | The upload page. |
| `service_app/sample_env` | Template for `.env`. |
| `service_app/generate_secret_key.py` | Prints a random Flask `SECRET_KEY`. |

Changes from the book, marked `# NOTE` in the source: `flask_oauthlib` is replaced by Authlib
(the book's library is unmaintained and does not install on Flask 3); filenames are passed
through `secure_filename`; the `next` URL is kept in the session because GitHub does not
forward it; the app verifies the API's self-signed certificate (`API_SSL_CERT`); if `API_KEY`
is set it is sent as `x-api-key`.

### nginx reverse proxy

The book's chapter 3 architecture terminates TLS in nginx and runs both Flask services on
plain HTTP behind it. The config is in `nginx/inference_service.conf`, adapted from the
book's `ch3/proxy/nginx.conf`:

```
browser --HTTPS--> nginx --HTTP--> service_app (8000) --HTTP--> service_api (5000)
```

| Route | Behaviour |
|---|---|
| `http://…/*` | 301 redirect to HTTPS |
| `GET /status/app` | proxied to the web app's `/heartbeat` |
| `GET /status/api` | proxied to the API's `/heartbeat` |
| `/predict`, `/heartbeat` | 403, the API is only reachable by the web app on localhost |
| everything else | proxied to the web app, rate limited to 1 request/s per client IP with a burst of 5; excess requests get 503 |

The book's snippet denies direct API access with a regex location, but a regex location
outranks `location /` and would block every route, which is why the book's own file has it
commented out. An explicit allow-list achieves the same intent.

Ports 80 and 443 need root, so there is a helper that runs the same config on 8080 and 8443:

```bash
brew install nginx

# Terminal 1: API on plain HTTP, local only
HTTPS=0 HOST=127.0.0.1 python inference_service.py
# Terminal 2: web app pointed at the plain-HTTP API
FLASK_API_URL=http://localhost:5000 python service_app/app.py
# Terminal 3: nginx on 8080 (redirects) and 8443 (TLS), then open https://localhost:8443
nginx/run-local.sh start

curl --cacert ssl/service_cert.pem https://localhost:8443/status/app
curl --cacert ssl/service_cert.pem https://localhost:8443/status/api
nginx/run-local.sh stop
```

When going through the proxy, register the GitHub OAuth app with `https://localhost:8443`
as the homepage and `https://localhost:8443/login/authorized` as the callback instead.

### docker-compose

The whole chapter 3 stack runs as three containers, mirroring the book's `ch3/docker-compose.yml`:

```
browser --HTTPS 443--> proxy (nginx) --HTTP--> service_app:8000 --HTTP--> service_api:5000
```

| Service | Image | Published ports | Notes |
|---|---|---|---|
| `proxy` | built from `Dockerfile.proxy` (nginx 1.30 Alpine plus security updates) | 80, 443 | `nginx/docker.conf`, certs from `ssl/` |
| `service_app` | built from `service_app/Dockerfile` | 8000 | published so the GitHub OAuth callback on `localhost:8000` keeps working |
| `service_api` | built from `Dockerfile.api` | none | reachable only by `service_app` on the compose network |

Prerequisites: a Docker engine (on this Mac, Colima via `brew install colima docker docker-compose`,
then `colima start --cpu 4 --memory 4`), the `.env` files described above, `ssl/` certs, and an
encrypted model from `encrypt_model.py`. Secrets are never baked into images: `.env` values are
passed as environment variables, and `deployed_models/` and `keys/` are mounted read-only.

```bash
docker-compose up --build -d     # first build pulls TensorFlow, the API image is about 3 GB
docker-compose logs -f service_api   # "Model hash check passed", "Model decryption successful"
curl --cacert ssl/service_cert.pem https://localhost/status/api
open https://localhost            # or http://localhost:8000 to skip the proxy
docker-compose down
```

Through the proxy the OAuth callback becomes `https://localhost/login/authorized`, because the
web app runs with `BEHIND_PROXY=1` and trusts nginx's forwarded headers. Register that URL on
the GitHub OAuth app if you want to sign in via the proxy; the direct `localhost:8000` callback
works as-is.

Differences from the book's compose file: the API port is not published to the host, the model
and key are mounted read-only, and secrets come from `.env` files rather than the compose file.

## Static analysis

Chapter 3 scans the code with [Bandit](https://bandit.readthedocs.io/). It is in
`requirements.txt`; run it over the services and tools with:

```bash
bandit -r inference_service.py model_loader.py encrypt_model.py test_client.py service_app/
```

The code is clean. Findings that were fixed: a request without a timeout, and both services
binding to all interfaces by default. They now bind to `127.0.0.1` unless `HOST` is set, and
the Docker images set `HOST=0.0.0.0` because the containers need it. One finding is a false
positive, GitHub's token endpoint URL flagged as a hardcoded password, and is marked `# nosec`.

## Container scanning

Chapter 3 scans images and config with [Trivy](https://trivy.dev/) (`brew install trivy`).

```bash
trivy fs --skip-dirs .venv .                     # requirements.txt, Dockerfiles, secrets
trivy image --severity HIGH,CRITICAL adversarial-ai-service_api
trivy image --severity HIGH,CRITICAL adversarial-ai-service_app
trivy image --severity HIGH,CRITICAL adversarial-ai-proxy
```

Skip `.venv`: it contains JupyterLab's bundled JavaScript lockfiles, whose findings are not
part of this project. The one secret Trivy reports is `ssl/service_key.pem`, which is expected
and git-ignored.

What the scans changed:

- **Both Dockerfiles run as a non-root user and have a `HEALTHCHECK`.** The web app uses a
  plain `USER web`. The API cannot, because Colima's virtiofs presents the mounted key as
  root-owned with mode 0600; instead `docker-entrypoint.sh` starts as root, copies the key into
  a tmpfs owned by the `api` user in an `ml-ops` group (the container-side version of the book's
  group hardening), and drops privileges with `setpriv` before Python starts. Trivy's DS-0002
  still asks for a `USER` line, so it is listed in `.trivyignore` with that explanation. Verify
  with `docker-compose exec service_api cat /proc/1/status | grep Uid`, which shows uid 1000.
- **The proxy image moved from `nginx:1.27-alpine` to `nginx:1.30-alpine`, built through
  `Dockerfile.proxy`.** The old tag had 80 high or critical findings including a fixable critical
  in brotli. The stable tag has 9, all BusyBox bugs whose fixed Alpine packages were already
  published, so `Dockerfile.proxy` runs `apk upgrade` on top of the official image. The result
  scans clean at every severity.
- **Base-image findings remain.** Each Python image reports about 50 high findings in Debian
  packages with no fix released yet, and one in `protobuf` 4.25, which TensorFlow 2.16 pins below
  version 5. Re-pull the base images periodically to pick up Debian fixes.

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
