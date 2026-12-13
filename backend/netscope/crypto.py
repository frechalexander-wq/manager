"""AES-256-GCM secret store. Master key from env, per-secret random nonce."""
import os, base64, json
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .config import get_settings


class SecretStore:
    def __init__(self, master_key_hex: str):
        key = bytes.fromhex(master_key_hex)
        if len(key) != 32:
            raise ValueError("MASTER_KEY must be 32 bytes hex (openssl rand -hex 32)")
        self._aes = AESGCM(key)

    def encrypt(self, plaintext: str, aad: str = "") -> str:
        nonce = os.urandom(12)
        ct = self._aes.encrypt(nonce, plaintext.encode(), aad.encode())
        return base64.b64encode(nonce + ct).decode()

    def decrypt(self, blob: str, aad: str = "") -> str:
        raw = base64.b64decode(blob)
        return self._aes.decrypt(raw[:12], raw[12:], aad.encode()).decode()

    def encrypt_dict(self, data: dict, aad: str = "") -> str:
        return self.encrypt(json.dumps(data), aad)

    def decrypt_dict(self, blob: str, aad: str = "") -> dict:
        return json.loads(self.decrypt(blob, aad))


_store: SecretStore | None = None


def get_store() -> SecretStore:
    global _store
    if _store is None:
        _store = SecretStore(get_settings().master_key)
    return _store
