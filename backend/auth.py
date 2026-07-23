import hashlib
import os

def get_password_hash(password: str) -> str:
    # Menggunakan SHA-256 dengan kombinasi salt statis sederhana untuk skripsi/keamanan lokal
    salt = "skripsi_devi_secret_salt_123"
    hashed = hashlib.sha256((password + salt).encode('utf-8')).hexdigest()
    return hashed

def verify_password(plain_password: str, hashed_password: str) -> bool:
    # Memeriksa apakah password inputan menghasilkan hash yang sama dengan di database
    return get_password_hash(plain_password) == hashed_password