from cryptography.fernet import Fernet
import bcrypt
import jwt
import datetime
from typing import Any, Dict

def generate_key():
    """
    Generates a Fernet key (bytes) and returns it.
    """
    return Fernet.generate_key()

def save_key(key, file_path="secret.key"):
    """
    Saves the given key (bytes) to a binary file.
    
    :param key: The Fernet key to be saved.
    :param file_path: Path to the file where the key will be stored.
    """
    with open(file_path, "wb") as file:
        file.write(key)

def load_key(file_path="secret.key"):
    """
    Loads a Fernet key (bytes) from a binary file and returns it.
    
    :param file_path: Path to the file where the key is stored.
    :return: A Fernet key (bytes).
    """
    with open(file_path, "rb") as file:
        return file.read()

def encrypt_message(key, message):
    """
    Encrypts a string using the provided Fernet key.
    
    :param key: Fernet key in bytes.
    :param message: The string to be encrypted.
    :return: A bytes object containing the encrypted token.
    """
    fernet = Fernet(key)
    return fernet.encrypt(message.encode())

def decrypt_message(key, encrypted_message):
    """
    Decrypts an encrypted bytes message using the provided Fernet key.
    
    :param key: Fernet key in bytes.
    :param encrypted_message: The encrypted bytes token.
    :return: A string with the decrypted message.
    """
    fernet = Fernet(key)
    decrypted_bytes = fernet.decrypt(encrypted_message)
    return decrypted_bytes.decode()

def generate_hashed_password(plain_password: str) -> str:
	"""
	Generates a hashed password from a plain-text password.
	
	:param plain_password: The plain-text password to be hashed.
	:return: The hashed password as a string.
	"""
	# Convert the plain text to bytes
	plain_bytes = plain_password.encode("utf-8")
	# Hash the password and return the result as a string
	return bcrypt.hashpw(plain_bytes, bcrypt.gensalt()).decode("utf-8")

def verify_hashed_password(plain_password: str, hashed_password_str: str) -> bool:
    """
    Verifies a plain-text password against a bcrypt-hashed password string.
    
    :param plain_password: The plain-text password provided by the user.
    :param hashed_password_str: The previously hashed password as a string.
    :return: True if the passwords match, False otherwise.
    """
    # Convert both the plain text and the stored hash to bytes
    plain_bytes = plain_password.encode("utf-8")
    hashed_bytes = hashed_password_str.encode("utf-8")

    return bcrypt.checkpw(plain_bytes, hashed_bytes)

def create_jwt(payload: Dict[str, Any], secret: str, expires_in_minutes: int = 30) -> str:
    """
    Creates a JSON Web Token (JWT) with the given payload and secret.
    
    :param payload: The data you want to include in the token (e.g., user_id, roles, etc.).
    :param secret: The secret key used to sign the token.
    :param expires_in_minutes: The number of minutes until the token expires (default 30).
    :return: A signed JWT as a string.
    """
    # Add expiration time to the payload (UTC)
    expiration_time = datetime.datetime.utcnow() + datetime.timedelta(minutes=expires_in_minutes)
    payload["exp"] = expiration_time
    
    # Encode and sign the JWT using HS256
    token = jwt.encode(payload, secret, algorithm="HS256")
    # If using PyJWT >= 2.0, jwt.encode() returns a string by default (in older versions it returns bytes)
    return token

def verify_jwt(token: str, secret: str) -> Dict[str, Any]:
    """
    Verifies a JWT using the given secret. Returns the decoded payload if valid.
    
    :param token: The JWT string to verify.
    :param secret: The secret key used to decode the token.
    :return: A dictionary containing the decoded payload if verification succeeds.
    :raises jwt.ExpiredSignatureError: If the token is expired.
    :raises jwt.InvalidTokenError: If the token is otherwise invalid.
    """
    try:
        decoded_payload = jwt.decode(token, secret, algorithms=["HS256"])
        return decoded_payload
    except jwt.ExpiredSignatureError:
        # The token's exp time has passed
        raise
    except jwt.InvalidTokenError:
        # The token signature is invalid or the token structure is incorrect
        raise