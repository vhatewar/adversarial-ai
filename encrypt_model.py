"""Encrypt a saved Keras .h5 model with AES-256-GCM and print its integrity hash (chapter 3).

Usage:
    python encrypt_model.py deployed_models/simple-cifar10.h5 [--key keys/service.key] [--out <path>.enc]

Creates the key file with 32 random bytes if it does not exist, writes <model>.enc next to the
model, and prints the SHA-256 of the encrypted file plus the .env lines the service needs.
Re-run this after every new deployment from the notebook: a new .h5 means a new .enc and hash.
"""
import argparse
import hashlib
import os
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

NONCE_SIZE = 12


def ensure_key(key_path):
    if os.path.exists(key_path):
        key = open(key_path, "rb").read().strip()
        if len(key) not in (16, 24, 32):
            raise SystemExit(f"{key_path} is not a valid AES key (16, 24 or 32 bytes)")
        return key
    os.makedirs(os.path.dirname(key_path) or ".", exist_ok=True)
    key = secrets.token_bytes(32)
    with open(key_path, "wb") as f:
        f.write(key)
    os.chmod(key_path, 0o600)
    print(f"Generated new AES-256 key: {key_path}")
    return key


def encrypt_file(src, dst, key):
    data = open(src, "rb").read()
    nonce = secrets.token_bytes(NONCE_SIZE)
    ciphertext = AESGCM(key).encrypt(nonce, data, None)
    with open(dst, "wb") as f:
        f.write(nonce + ciphertext)
    return hashlib.sha256(nonce + ciphertext).hexdigest()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("model", help="path to the plaintext .h5 model")
    p.add_argument("--key", default=os.path.join("keys", "service.key"), help="AES key file (created if missing)")
    p.add_argument("--out", help="output path (default: <model>.enc)")
    a = p.parse_args()

    out = a.out or a.model + ".enc"
    key = ensure_key(a.key)
    digest = encrypt_file(a.model, out, key)
    print(f"Encrypted {a.model} -> {out} ({os.path.getsize(out) / 1e6:.1f} MB)")
    print(f"SHA-256 of encrypted file: {digest}")
    print("\nAdd to .env (or export) so inference_service.py loads the encrypted model:")
    print(f"MODEL_PATH={out}")
    print(f"MODEL_HASH={digest}")
    print(f"MODEL_KEY_PATH={a.key}")
