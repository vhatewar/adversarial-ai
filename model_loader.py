"""Load an AES-GCM encrypted Keras model after verifying its integrity (chapter 3).

Adapted from the book's ch3/service_api/model_loader.py. The encrypted file layout is
    12-byte nonce || AES-256-GCM ciphertext (which includes the 16-byte auth tag)
and the expected SHA-256 of the whole encrypted file is supplied out of band (MODEL_HASH),
so a swapped or tampered model file is refused before any decryption is attempted.
The decrypted bytes never touch disk: h5py reads them from memory.
"""
import hashlib
import io
import os

import h5py
import tensorflow as tf
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

NONCE_SIZE = 12


def load_key(file_path):
    with open(file_path, "rb") as file:
        key = file.read().strip()
    if len(key) not in (16, 24, 32):
        raise ValueError("AESGCM key must be 128, 192, or 256 bits (16, 24, or 32 bytes).")
    return key


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def decrypt_model_in_memory(encrypted_model_path, key_path, model_hash):
    key = load_key(key_path)

    with open(encrypted_model_path, "rb") as file:
        encrypted_data = file.read()

    # Calculate the hash of the encrypted model and compare with the expected hash
    encrypted_hash = hashlib.sha256(encrypted_data).hexdigest()
    if model_hash is None or encrypted_hash != model_hash.lower():
        raise ValueError(f"Hash mismatch: the encrypted model's hash {encrypted_hash} does not match the expected hash")
    print("Model hash check passed")

    # Decrypt the model. AES-GCM also authenticates, so a wrong key or altered ciphertext raises InvalidTag.
    nonce = encrypted_data[:NONCE_SIZE]
    ciphertext = encrypted_data[NONCE_SIZE:]
    decrypted_data = AESGCM(key).decrypt(nonce, ciphertext, None)
    print("Model decryption successful")
    return decrypted_data


def load_decrypted_model(encrypted_model_path, key_path, model_hash):
    decrypted_model_data = decrypt_model_in_memory(encrypted_model_path, key_path, model_hash)

    # Use h5py to read the model from the decrypted bytes without writing them to disk
    with h5py.File(io.BytesIO(decrypted_model_data), "r") as h5_file:
        model = tf.keras.models.load_model(h5_file, compile=False)

    return model
