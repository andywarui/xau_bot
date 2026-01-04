"""
MT5 Connector Module
====================

Handles MetaTrader 5 connections for multiple prop firm accounts.
Supports connecting, disconnecting, and managing multiple accounts.
"""

import MetaTrader5 as mt5
from typing import Optional, Dict, List, Callable, Any
from dataclasses import dataclass
import time


@dataclass
class AccountInfo:
    """Data class for account credentials and settings"""
    id: str
    broker: str
    server: str
    login: int
    password: str
    risk_percent: float
    enabled: bool


class MT5Connector:
    """
    Handles MT5 connections for individual accounts.
    
    Usage:
        connector = MT5Connector()
        if connector.connect(account):
            balance = connector.get_account_balance()
            connector.disconnect()
    """
    
    def __init__(self, mt5_path: str = None):
        """
        Initialize MT5 Connector.
        
        Args:
            mt5_path: Path to MT5 terminal executable (optional)
        """
        self.mt5_path = mt5_path or "C:/Program Files/MetaTrader 5/terminal64.exe"
        self.connected_account: Optional[AccountInfo] = None
        self._is_initialized = False
        
    def connect(self, account: AccountInfo) -> bool:
        """
        Connect to a specific MT5 account.
        
        Args:
            account: AccountInfo object with credentials
            
        Returns:
            True if connection successful, False otherwise
        """
        
        # Shutdown any existing connection
        if self._is_initialized:
            mt5.shutdown()
            time.sleep(0.5)
        
        # Initialize MT5
        init_params = {}
        if self.mt5_path:
            init_params['path'] = self.mt5_path
            
        if not mt5.initialize(**init_params):
            error = mt5.last_error()
            print(f"MT5 init failed: {error}")
            return False
        
        self._is_initialized = True
        
        # Login to account
        authorized = mt5.login(
            login=int(account.login),
            password=account.password,
            server=account.server
        )
        
        if not authorized:
            error = mt5.last_error()
            print(f"Login failed for {account.id}: {error}")
            mt5.shutdown()
            self._is_initialized = False
            return False
        
        self.connected_account = account
        print(f"✓ Connected to {account.broker} | {account.id}")
        return True
    
    def disconnect(self):
        """Disconnect from MT5"""
        if self._is_initialized:
            mt5.shutdown()
            self._is_initialized = False
        self.connected_account = None
    
    def is_connected(self) -> bool:
        """Check if currently connected to an account"""
        return self.connected_account is not None and self._is_initialized
    
    def get_account_balance(self) -> float:
        """Get current account balance"""
        if not self.is_connected():
            return 0.0
        info = mt5.account_info()
        return info.balance if info else 0.0
    
    def get_account_equity(self) -> float:
        """Get current account equity"""
        if not self.is_connected():
            return 0.0
        info = mt5.account_info()
        return info.equity if info else 0.0
    
    def get_account_info(self) -> Optional[dict]:
        """Get full account information"""
        if not self.is_connected():
            return None
        info = mt5.account_info()
        if info is None:
            return None
        return {
            'login': info.login,
            'server': info.server,
            'balance': info.balance,
            'equity': info.equity,
            'margin': info.margin,
            'margin_free': info.margin_free,
            'margin_level': info.margin_level,
            'profit': info.profit,
            'currency': info.currency,
            'leverage': info.leverage
        }


class MultiAccountManager:
    """
    Manages connections across multiple prop firm accounts.
    
    Supports executing trades on multiple accounts with randomization
    to avoid pattern detection by prop firms.
    
    Usage:
        manager = MultiAccountManager(accounts)
        results = manager.execute_on_all_accounts(trade_function, *args)
    """
    
    def __init__(self, accounts: List[AccountInfo], mt5_path: str = None):
        """
        Initialize Multi-Account Manager.
        
        Args:
            accounts: List of AccountInfo objects
            mt5_path: Path to MT5 terminal (optional)
        """
        self.accounts = [acc for acc in accounts if acc.enabled]
        self.connector = MT5Connector(mt5_path)
        self.account_states: Dict[str, dict] = {}
        
        # Initialize state for each account
        for acc in self.accounts:
            self.account_states[acc.id] = {
                "daily_pnl": 0.0,
                "trades_today": 0,
                "trading_enabled": True,
                "at_breakeven": {},
                "last_trade_time": None
            }
    
    def get_enabled_accounts(self) -> List[AccountInfo]:
        """Get list of currently enabled accounts"""
        return [
            acc for acc in self.accounts 
            if self.account_states[acc.id]["trading_enabled"]
        ]
    
    def execute_on_account(
        self, 
        account: AccountInfo, 
        trade_func: Callable, 
        *args, 
        **kwargs
    ) -> Optional[Any]:
        """
        Execute a function on a specific account.
        
        Args:
            account: Account to execute on
            trade_func: Function to execute
            *args, **kwargs: Arguments to pass to the function
            
        Returns:
            Result of the function or None if failed
        """
        
        if not self.account_states[account.id]["trading_enabled"]:
            print(f"⚠ Trading disabled for {account.id}")
            return None
        
        if self.connector.connect(account):
            try:
                result = trade_func(*args, **kwargs)
                return result
            except Exception as e:
                print(f"✗ Error executing on {account.id}: {e}")
                return None
            finally:
                self.connector.disconnect()
        
        return None
    
    def execute_on_all_accounts(
        self, 
        trade_func: Callable, 
        *args, 
        **kwargs
    ) -> Dict[str, Any]:
        """
        Execute a function on all enabled accounts.
        
        Args:
            trade_func: Function to execute
            *args, **kwargs: Arguments to pass to the function
            
        Returns:
            Dict mapping account_id to result
        """
        results = {}
        
        for account in self.get_enabled_accounts():
            result = self.execute_on_account(account, trade_func, *args, **kwargs)
            results[account.id] = result
        
        return results
    
    def disable_account_for_day(self, account_id: str):
        """Disable trading for an account (daily limit hit)"""
        if account_id in self.account_states:
            self.account_states[account_id]["trading_enabled"] = False
            print(f"🛑 {account_id} disabled for today")
    
    def enable_account(self, account_id: str):
        """Re-enable trading for an account"""
        if account_id in self.account_states:
            self.account_states[account_id]["trading_enabled"] = True
            print(f"✓ {account_id} enabled")
    
    def reset_daily_states(self):
        """Reset all account states at start of new day"""
        for acc_id in self.account_states:
            self.account_states[acc_id]["daily_pnl"] = 0.0
            self.account_states[acc_id]["trades_today"] = 0
            self.account_states[acc_id]["trading_enabled"] = True
        print("✓ Daily states reset for all accounts")
    
    def increment_trade_count(self, account_id: str):
        """Increment trade count for an account"""
        if account_id in self.account_states:
            self.account_states[account_id]["trades_today"] += 1
    
    def get_account_state(self, account_id: str) -> Optional[dict]:
        """Get current state for an account"""
        return self.account_states.get(account_id)


# === STANDALONE TEST ===
def test_connector():
    """Test MT5 connection (requires MT5 installed)"""
    
    print("\n" + "=" * 50)
    print("MT5 CONNECTOR TEST")
    print("=" * 50)
    
    connector = MT5Connector()
    
    # Try to initialize MT5 without login
    if not mt5.initialize():
        print(f"MT5 not available: {mt5.last_error()}")
        return
    
    # Get terminal info
    info = mt5.terminal_info()
    if info:
        print(f"\n✓ MT5 Terminal Found")
        print(f"  Path: {info.path}")
        print(f"  Data Path: {info.data_path}")
        print(f"  Connected: {info.connected}")
    
    # Check for XAUUSD symbol
    symbol = mt5.symbol_info("XAUUSD")
    if symbol:
        print(f"\n✓ XAUUSD Symbol Available")
        print(f"  Bid: {symbol.bid}")
        print(f"  Ask: {symbol.ask}")
        print(f"  Spread: {symbol.spread}")
    else:
        print("\n⚠ XAUUSD not found - add it to Market Watch")
    
    mt5.shutdown()
    print("\n✓ Test complete")


if __name__ == "__main__":
    test_connector()
