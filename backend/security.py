"""觅影 — 密码哈希与校验（PBKDF2 加盐，兼容旧版 SHA256）。

单独成模块以避免 auth.py 与 models.py 的循环导入。
"""

import hashlib
import hmac
import os

_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    """返回 "salt_hex$hash_hex" 格式的 PBKDF2-SHA256 哈希。"""
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return salt.hex() + "$" + dk.hex()


def verify_password(password: str, stored: str) -> bool:
    """校验密码。兼容旧版无盐 SHA256（不含 $ 分隔符的存量数据）。"""
    if not stored:
        return False
    if "$" in stored:
        try:
            salt_hex, hash_hex = stored.split("$", 1)
            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(hash_hex)
        except ValueError:
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
        return hmac.compare_digest(dk, expected)
    # 旧版 sha256 哈希
    legacy = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(legacy, stored)
