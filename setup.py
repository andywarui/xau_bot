"""
XAUUSD Bot Setup Script
=======================

First-time setup script for the trading bot.

Run this to:
1. Create directory structure
2. Generate encryption key
3. Encrypt your account credentials
4. Verify MT5 connection

Usage:
    python setup.py              # Full setup
    python setup.py --encrypt    # Encrypt credentials only
    python setup.py --test       # Test MT5 connection
"""

import os
import sys
import json


def create_directories():
    """Create required directories"""
    
    directories = [
        "config",
        "core",
        "filters",
        "utils",
        "logs"
    ]
    
    print("\n📁 Creating directories...")
    
    for dir_name in directories:
        os.makedirs(dir_name, exist_ok=True)
        print(f"  ✓ {dir_name}/")
    
    # Create __init__.py files if they don't exist
    for dir_name in ["core", "filters", "utils"]:
        init_file = os.path.join(dir_name, "__init__.py")
        if not os.path.exists(init_file):
            with open(init_file, "w") as f:
                f.write(f'"""{dir_name.capitalize()} module"""\n')


def create_gitignore():
    """Create .gitignore file"""
    
    content = """# Credentials and secrets
.env
config/accounts.json
config/accounts_TEMPLATE.json
config/news_cache.json

# Logs
logs/
*.log

# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Virtual environments
venv/
.venv/
ENV/

# IDE
.idea/
.vscode/
*.swp
*.swo
*.sublime-workspace
*.sublime-project

# OS
.DS_Store
.DS_Store?
._*
.Spotlight-V100
.Trashes
ehthumbs.db
Thumbs.db

# Testing
.pytest_cache/
.coverage
htmlcov/
"""
    
    with open(".gitignore", "w") as f:
        f.write(content)
    
    print("✓ Created .gitignore")


def create_sample_accounts():
    """Create sample accounts template file"""
    
    sample = {
        "accounts": [
            {
                "id": "FTMO_001",
                "broker": "FTMO",
                "server": "FTMO-Demo",
                "login": 12345678,
                "password": "YOUR_PASSWORD_HERE",
                "risk_percent": 1.0,
                "enabled": True
            },
            {
                "id": "FTMO_002",
                "broker": "FTMO",
                "server": "FTMO-Demo",
                "login": 87654321,
                "password": "YOUR_PASSWORD_HERE",
                "risk_percent": 1.0,
                "enabled": False
            },
            {
                "id": "THE5ERS_001",
                "broker": "The5ers",
                "server": "The5ers-Server",
                "login": 11111111,
                "password": "YOUR_PASSWORD_HERE",
                "risk_percent": 0.8,
                "enabled": False
            }
        ]
    }
    
    path = "config/accounts_TEMPLATE.json"
    
    if os.path.exists(path):
        print(f"⚠ {path} already exists, skipping...")
        return
    
    with open(path, "w") as f:
        json.dump(sample, f, indent=4)
    
    print(f"\n✓ Created {path}")
    print("  → Edit this file with your real credentials")
    print("  → Then run: python setup.py --encrypt")


def encrypt_accounts():
    """Encrypt the accounts file"""
    
    template_path = "config/accounts_TEMPLATE.json"
    encrypted_path = "config/accounts.json"
    
    if not os.path.exists(template_path):
        print(f"\n✗ {template_path} not found")
        print("  → First edit the template with your credentials")
        print("  → Run: python setup.py")
        return False
    
    # Check if credentials are still placeholder
    with open(template_path, "r") as f:
        data = json.load(f)
    
    has_placeholder = False
    for acc in data["accounts"]:
        if acc.get("enabled", True):
            if "YOUR_PASSWORD" in str(acc.get("password", "")):
                has_placeholder = True
                break
            if acc.get("login", 0) in [12345678, 87654321, 11111111]:
                has_placeholder = True
                break
    
    if has_placeholder:
        print("\n⚠ Template still contains placeholder values!")
        print("  → Edit config/accounts_TEMPLATE.json with your real credentials")
        response = input("  → Continue anyway? (y/n): ")
        if response.lower() != 'y':
            return False
    
    try:
        from utils.encryption import CredentialManager
        
        cred_manager = CredentialManager()
        cred_manager.encrypt_accounts_file(template_path, encrypted_path)
        
        print("\n" + "=" * 50)
        print("✓ ENCRYPTION COMPLETE")
        print("=" * 50)
        print(f"\n1. Encrypted credentials saved to: {encrypted_path}")
        print(f"2. ⚠ DELETE the plain text file: {template_path}")
        print("3. Never commit .env or accounts.json to git!")
        
        return True
        
    except ImportError as e:
        print(f"\n✗ Could not import encryption module: {e}")
        print("  → Make sure cryptography is installed: pip install cryptography")
        return False
    except Exception as e:
        print(f"\n✗ Error during encryption: {e}")
        return False


def create_env_file():
    """Create .env file for encryption key"""
    
    if os.path.exists(".env"):
        print("✓ .env file already exists")
        return
    
    try:
        from cryptography.fernet import Fernet
        key = Fernet.generate_key()
        
        with open(".env", "w") as f:
            f.write(f"ENCRYPTION_KEY={key.decode()}\n")
        
        print("✓ Created .env with encryption key")
        print("  → Keep this file safe and never commit to git!")
        
    except ImportError:
        print("⚠ cryptography not installed, skipping .env creation")
        print("  → Run: pip install cryptography")


def test_mt5_connection():
    """Test MT5 connection"""
    
    print("\n🔌 Testing MT5 connection...")
    
    try:
        import MetaTrader5 as mt5
        
        if not mt5.initialize():
            error = mt5.last_error()
            print(f"\n✗ MT5 initialization failed: {error}")
            print("\nPossible solutions:")
            print("  1. Make sure MetaTrader 5 is installed")
            print("  2. Run MT5 at least once manually")
            print("  3. Check the path in config/settings.json")
            return False
        
        # Get terminal info
        info = mt5.terminal_info()
        if info:
            print(f"\n✓ MT5 Terminal Connected")
            print(f"  Path: {info.path}")
            print(f"  Data Path: {info.data_path}")
            print(f"  Connected to Broker: {info.connected}")
        
        # Check for XAUUSD symbol
        symbol = mt5.symbol_info("XAUUSD")
        if symbol:
            print(f"\n✓ XAUUSD Symbol Available")
            print(f"  Bid: {symbol.bid:.2f}")
            print(f"  Ask: {symbol.ask:.2f}")
            print(f"  Spread: {symbol.spread}")
        else:
            print("\n⚠ XAUUSD not found")
            print("  → Add XAUUSD to Market Watch in MT5")
            
            # Try to find alternative gold symbols
            symbols = mt5.symbols_get()
            gold_symbols = [s.name for s in symbols if "XAU" in s.name or "GOLD" in s.name]
            if gold_symbols:
                print(f"  → Available gold symbols: {gold_symbols[:5]}")
        
        # Get account info if logged in
        account = mt5.account_info()
        if account:
            print(f"\n✓ Account Connected")
            print(f"  Login: {account.login}")
            print(f"  Server: {account.server}")
            print(f"  Balance: ${account.balance:,.2f}")
        else:
            print("\n⚠ No account logged in")
            print("  → Login to your account in MT5")
        
        mt5.shutdown()
        return True
        
    except ImportError:
        print("\n✗ MetaTrader5 module not installed")
        print("  → Run: pip install MetaTrader5")
        print("  → Note: Only works on Windows")
        return False


def install_requirements():
    """Check and install requirements"""
    
    print("\n📦 Checking dependencies...")
    
    required = [
        "MetaTrader5",
        "pandas",
        "numpy",
        "requests",
        "cryptography"
    ]
    
    missing = []
    
    for package in required:
        try:
            __import__(package.replace("-", "_").lower())
            print(f"  ✓ {package}")
        except ImportError:
            print(f"  ✗ {package} (missing)")
            missing.append(package)
    
    if missing:
        print(f"\n⚠ Missing packages: {missing}")
        response = input("Install now? (y/n): ")
        if response.lower() == 'y':
            import subprocess
            for package in missing:
                print(f"Installing {package}...")
                subprocess.run([sys.executable, "-m", "pip", "install", package])


def full_setup():
    """Run full setup"""
    
    print("\n" + "=" * 60)
    print("XAUUSD BOT SETUP")
    print("=" * 60)
    
    # Step 1: Create directories
    print("\n📁 Step 1: Creating directories...")
    create_directories()
    
    # Step 2: Create .gitignore
    print("\n📄 Step 2: Creating .gitignore...")
    create_gitignore()
    
    # Step 3: Check dependencies
    print("\n📦 Step 3: Checking dependencies...")
    install_requirements()
    
    # Step 4: Create encryption key
    print("\n🔐 Step 4: Creating encryption key...")
    create_env_file()
    
    # Step 5: Create account template
    print("\n👤 Step 5: Creating account template...")
    create_sample_accounts()
    
    # Step 6: Test MT5
    print("\n🔌 Step 6: Testing MT5 connection...")
    test_mt5_connection()
    
    # Summary
    print("\n" + "=" * 60)
    print("SETUP COMPLETE")
    print("=" * 60)
    print("\n📋 Next steps:")
    print("1. Edit config/accounts_TEMPLATE.json with your credentials")
    print("2. Run: python setup.py --encrypt")
    print("3. Delete config/accounts_TEMPLATE.json")
    print("4. Edit config/settings.json if needed")
    print("5. Run: python main.py --test")
    print("6. When ready: python main.py")


def main():
    """Main entry point"""
    
    if "--encrypt" in sys.argv:
        encrypt_accounts()
    elif "--test" in sys.argv:
        test_mt5_connection()
    elif "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
    else:
        full_setup()


if __name__ == "__main__":
    main()
