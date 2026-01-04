"""
Encryption Module
=================

Handles encryption and decryption of account credentials.

Security Features:
- Fernet symmetric encryption
- Key stored separately in .env file
- Credentials never stored in plain text
"""

import os
import json
from pathlib import Path
from typing import List, Optional

try:
    from cryptography.fernet import Fernet
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False
    print("⚠ cryptography not installed. Run: pip install cryptography")


class CredentialManager:
    """
    Encrypts and decrypts account credentials.
    
    Usage:
        manager = CredentialManager()
        manager.encrypt_accounts_file("plain.json", "encrypted.json")
        accounts = manager.load_accounts("encrypted.json")
    """
    
    def __init__(self, key_path: str = ".env"):
        """
        Initialize Credential Manager.
        
        Args:
            key_path: Path to .env file containing encryption key
        """
        self.key_path = key_path
        
        if not CRYPTO_AVAILABLE:
            raise ImportError("cryptography package required. Run: pip install cryptography")
        
        self.key = self._load_or_create_key()
        self.cipher = Fernet(self.key)
    
    def _load_or_create_key(self) -> bytes:
        """
        Load existing key or create new one.
        
        Returns:
            Encryption key bytes
        """
        
        # Try to load existing key
        if os.path.exists(self.key_path):
            with open(self.key_path, "r") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("ENCRYPTION_KEY="):
                        key_value = line.split("=", 1)[1]
                        return key_value.encode()
        
        # Generate new key
        key = Fernet.generate_key()
        
        # Append to .env file
        mode = "a" if os.path.exists(self.key_path) else "w"
        with open(self.key_path, mode) as f:
            f.write(f"ENCRYPTION_KEY={key.decode()}\n")
        
        print(f"✓ New encryption key generated and saved to {self.key_path}")
        print("⚠ Keep this file safe and never commit to git!")
        
        return key
    
    def encrypt(self, plaintext: str) -> str:
        """
        Encrypt a string.
        
        Args:
            plaintext: String to encrypt
            
        Returns:
            Encrypted string
        """
        return self.cipher.encrypt(plaintext.encode()).decode()
    
    def decrypt(self, ciphertext: str) -> str:
        """
        Decrypt a string.
        
        Args:
            ciphertext: Encrypted string
            
        Returns:
            Decrypted string
        """
        return self.cipher.decrypt(ciphertext.encode()).decode()
    
    def encrypt_accounts_file(self, input_path: str, output_path: str):
        """
        Encrypt a plain accounts JSON file.
        
        Args:
            input_path: Path to plain text accounts file
            output_path: Path to save encrypted accounts file
        """
        
        with open(input_path, "r") as f:
            data = json.load(f)
        
        # Encrypt sensitive fields
        for account in data["accounts"]:
            account["login"] = self.encrypt(str(account["login"]))
            account["password"] = self.encrypt(str(account["password"]))
        
        # Ensure output directory exists
        output_dir = os.path.dirname(output_path)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
        
        with open(output_path, "w") as f:
            json.dump(data, f, indent=4)
        
        print(f"✓ Encrypted accounts saved to {output_path}")
        print(f"⚠ DELETE the plain text file: {input_path}")
    
    def load_accounts(self, encrypted_path: str) -> List[dict]:
        """
        Load and decrypt accounts from encrypted JSON.
        
        Args:
            encrypted_path: Path to encrypted accounts file
            
        Returns:
            List of account dictionaries with decrypted credentials
        """
        
        with open(encrypted_path, "r") as f:
            data = json.load(f)
        
        accounts = []
        for acc in data["accounts"]:
            accounts.append({
                "id": acc["id"],
                "broker": acc["broker"],
                "server": acc["server"],
                "login": self.decrypt(acc["login"]),
                "password": self.decrypt(acc["password"]),
                "risk_percent": acc.get("risk_percent", 1.0),
                "enabled": acc.get("enabled", True)
            })
        
        return accounts
    
    def add_account(
        self, 
        encrypted_path: str,
        account_id: str,
        broker: str,
        server: str,
        login: int,
        password: str,
        risk_percent: float = 1.0,
        enabled: bool = True
    ):
        """
        Add a new account to the encrypted file.
        
        Args:
            encrypted_path: Path to encrypted accounts file
            account_id: Unique account identifier
            broker: Broker name
            server: Server name
            login: Account login number
            password: Account password
            risk_percent: Risk percentage per trade
            enabled: Whether account is enabled
        """
        
        # Load existing accounts
        with open(encrypted_path, "r") as f:
            data = json.load(f)
        
        # Add new account
        data["accounts"].append({
            "id": account_id,
            "broker": broker,
            "server": server,
            "login": self.encrypt(str(login)),
            "password": self.encrypt(password),
            "risk_percent": risk_percent,
            "enabled": enabled
        })
        
        # Save
        with open(encrypted_path, "w") as f:
            json.dump(data, f, indent=4)
        
        print(f"✓ Account {account_id} added to {encrypted_path}")
    
    def remove_account(self, encrypted_path: str, account_id: str):
        """
        Remove an account from the encrypted file.
        
        Args:
            encrypted_path: Path to encrypted accounts file
            account_id: Account ID to remove
        """
        
        with open(encrypted_path, "r") as f:
            data = json.load(f)
        
        # Filter out the account
        data["accounts"] = [
            acc for acc in data["accounts"] 
            if acc["id"] != account_id
        ]
        
        with open(encrypted_path, "w") as f:
            json.dump(data, f, indent=4)
        
        print(f"✓ Account {account_id} removed from {encrypted_path}")
    
    def list_accounts(self, encrypted_path: str) -> List[str]:
        """
        List all account IDs (without decrypting).
        
        Args:
            encrypted_path: Path to encrypted accounts file
            
        Returns:
            List of account IDs
        """
        
        with open(encrypted_path, "r") as f:
            data = json.load(f)
        
        return [acc["id"] for acc in data["accounts"]]


def setup_credentials():
    """
    Interactive setup for credentials.
    Run this once to encrypt your credentials.
    """
    
    print("\n" + "=" * 50)
    print("CREDENTIAL SETUP")
    print("=" * 50)
    
    # Check for template file
    template_path = "config/accounts_TEMPLATE.json"
    encrypted_path = "config/accounts.json"
    
    if not os.path.exists(template_path):
        print(f"\n✗ Template file not found: {template_path}")
        print("Please create the template file with your account credentials first.")
        
        # Create sample template
        sample = {
            "accounts": [
                {
                    "id": "FTMO_001",
                    "broker": "FTMO",
                    "server": "FTMO-Demo",
                    "login": 12345678,
                    "password": "YOUR_PASSWORD",
                    "risk_percent": 1.0,
                    "enabled": True
                }
            ]
        }
        
        os.makedirs("config", exist_ok=True)
        with open(template_path, "w") as f:
            json.dump(sample, f, indent=4)
        
        print(f"\n✓ Sample template created at {template_path}")
        print("Edit this file with your real credentials, then run this script again.")
        return
    
    # Encrypt the template
    try:
        manager = CredentialManager()
        manager.encrypt_accounts_file(template_path, encrypted_path)
        
        print("\n" + "=" * 50)
        print("✓ SETUP COMPLETE")
        print("=" * 50)
        print(f"\n1. Encrypted credentials saved to: {encrypted_path}")
        print(f"2. DELETE the plain text file: {template_path}")
        print("3. Never commit .env or accounts.json to git!")
        
    except Exception as e:
        print(f"\n✗ Error during setup: {e}")


# === STANDALONE TEST ===
def test_encryption():
    """Test encryption functionality"""
    
    print("\n" + "=" * 50)
    print("ENCRYPTION TEST")
    print("=" * 50)
    
    if not CRYPTO_AVAILABLE:
        print("✗ cryptography package not available")
        return
    
    manager = CredentialManager()
    
    # Test encryption/decryption
    original = "MySecretPassword123"
    encrypted = manager.encrypt(original)
    decrypted = manager.decrypt(encrypted)
    
    print(f"\nOriginal:  {original}")
    print(f"Encrypted: {encrypted[:50]}...")
    print(f"Decrypted: {decrypted}")
    print(f"Match: {original == decrypted}")
    
    # Test account list
    encrypted_path = "config/accounts.json"
    if os.path.exists(encrypted_path):
        accounts = manager.list_accounts(encrypted_path)
        print(f"\nAccounts in file: {accounts}")


if __name__ == "__main__":
    import sys
    
    if "--setup" in sys.argv:
        setup_credentials()
    else:
        test_encryption()
