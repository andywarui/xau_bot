"""
Risk Manager Module
===================

Manages risk limits per account to stay within prop firm rules.

Rules:
- Max daily loss: 4% (buffer below 5% firm limit)
- Max overall drawdown alert: 8% (warn before 10% firm limit)
- Max trades per day: 2
"""

import MetaTrader5 as mt5
from dataclasses import dataclass
from typing import Dict, Optional, Tuple
from datetime import datetime, date


@dataclass
class AccountRiskState:
    """Risk state for an account"""
    account_id: str
    balance: float
    equity: float
    daily_start_balance: float
    daily_pnl: float
    daily_pnl_percent: float
    trades_today: int
    trading_enabled: bool
    alert_level: str        # "OK", "WARNING", "CRITICAL", "STOPPED"


class RiskManager:
    """
    Manages risk limits per account.
    
    Enforces:
    - Maximum daily loss limit
    - Maximum overall drawdown limit
    - Maximum trades per day
    
    Usage:
        manager = RiskManager()
        manager.initialize_account("FTMO_001")
        can_trade, reason = manager.can_open_trade("FTMO_001")
    """
    
    def __init__(self, config: dict = None):
        """
        Initialize Risk Manager.
        
        Args:
            config: Configuration dictionary
        """
        self.config = config or {
            "max_daily_loss_percent": 4.0,      # Self-imposed (firm is 5%)
            "daily_loss_warning_percent": 3.0,  # Warning threshold
            "max_overall_drawdown_percent": 8.0,# Self-imposed (firm is 10%)
            "overall_drawdown_warning_percent": 6.0,
            "max_trades_per_day": 2,
            "magic_number": 123456
        }
        
        self.account_states: Dict[str, AccountRiskState] = {}
        self.daily_start_balances: Dict[str, float] = {}
        self.initial_balances: Dict[str, float] = {}  # For overall DD tracking
    
    def initialize_account(
        self, 
        account_id: str, 
        initial_balance: float = None
    ) -> Optional[AccountRiskState]:
        """
        Initialize tracking for an account.
        
        Args:
            account_id: Account identifier
            initial_balance: Starting balance for DD tracking (optional)
            
        Returns:
            AccountRiskState or None if failed
        """
        
        info = mt5.account_info()
        if info is None:
            print(f"✗ Cannot get account info for {account_id}")
            return None
        
        balance = info.balance
        equity = info.equity
        
        # Set initial balance (for overall DD) if not provided
        if initial_balance is None:
            initial_balance = balance
        
        self.initial_balances[account_id] = initial_balance
        self.daily_start_balances[account_id] = balance
        
        self.account_states[account_id] = AccountRiskState(
            account_id=account_id,
            balance=balance,
            equity=equity,
            daily_start_balance=balance,
            daily_pnl=0.0,
            daily_pnl_percent=0.0,
            trades_today=0,
            trading_enabled=True,
            alert_level="OK"
        )
        
        print(f"✓ Risk tracking initialized for {account_id}")
        print(f"  Balance: ${balance:,.2f}")
        print(f"  Initial Balance: ${initial_balance:,.2f}")
        
        return self.account_states[account_id]
    
    def reset_daily(self, account_id: str):
        """
        Reset daily tracking (call at start of each day).
        
        Args:
            account_id: Account identifier
        """
        
        info = mt5.account_info()
        if info is None:
            return
        
        balance = info.balance
        
        self.daily_start_balances[account_id] = balance
        
        if account_id in self.account_states:
            state = self.account_states[account_id]
            state.daily_start_balance = balance
            state.daily_pnl = 0.0
            state.daily_pnl_percent = 0.0
            state.trades_today = 0
            state.trading_enabled = True
            state.alert_level = "OK"
        
        print(f"✓ Daily reset for {account_id} | Start Balance: ${balance:,.2f}")
    
    def _count_todays_trades(self) -> int:
        """
        Count trades opened today.
        
        Returns:
            Number of trades opened today
        """
        
        today_start = datetime.combine(date.today(), datetime.min.time())
        timestamp = int(today_start.timestamp())
        
        # Get today's deals
        deals = mt5.history_deals_get(timestamp, datetime.now().timestamp())
        
        if deals is None:
            return 0
        
        # Count entry deals with our magic number
        count = 0
        for deal in deals:
            if deal.magic == self.config["magic_number"]:
                if deal.entry == mt5.DEAL_ENTRY_IN:
                    count += 1
        
        return count
    
    def _calculate_alert_level(
        self, 
        account_id: str, 
        state: AccountRiskState
    ) -> str:
        """
        Calculate current alert level.
        
        Args:
            account_id: Account identifier
            state: Current account state
            
        Returns:
            Alert level string
        """
        
        # Check daily loss
        daily_loss_percent = -state.daily_pnl_percent if state.daily_pnl_percent < 0 else 0
        
        if daily_loss_percent >= self.config["max_daily_loss_percent"]:
            return "STOPPED"
        elif daily_loss_percent >= self.config["daily_loss_warning_percent"]:
            return "CRITICAL"
        
        # Check overall drawdown
        initial = self.initial_balances.get(account_id, state.balance)
        overall_dd_percent = ((initial - state.equity) / initial) * 100 if initial > 0 else 0
        
        if overall_dd_percent >= self.config["max_overall_drawdown_percent"]:
            return "STOPPED"
        elif overall_dd_percent >= self.config["overall_drawdown_warning_percent"]:
            return "CRITICAL"
        elif overall_dd_percent >= (self.config["overall_drawdown_warning_percent"] - 2):
            return "WARNING"
        
        # Check trade count
        if state.trades_today >= self.config["max_trades_per_day"]:
            return "WARNING"
        
        return "OK"
    
    def update_state(self, account_id: str) -> Optional[AccountRiskState]:
        """
        Update and return current risk state.
        
        Args:
            account_id: Account identifier
            
        Returns:
            Updated AccountRiskState or None
        """
        
        info = mt5.account_info()
        if info is None:
            return self.account_states.get(account_id)
        
        balance = info.balance
        equity = info.equity
        
        # Get state or create new one
        if account_id not in self.account_states:
            self.initialize_account(account_id)
        
        state = self.account_states[account_id]
        
        # Update values
        state.balance = balance
        state.equity = equity
        
        # Calculate daily P&L (use equity for floating positions)
        daily_start = self.daily_start_balances.get(account_id, balance)
        state.daily_pnl = equity - daily_start
        state.daily_pnl_percent = (state.daily_pnl / daily_start) * 100 if daily_start > 0 else 0
        
        # Count today's trades
        state.trades_today = self._count_todays_trades()
        
        # Determine alert level
        state.alert_level = self._calculate_alert_level(account_id, state)
        
        # Auto-disable if critical
        if state.alert_level == "STOPPED":
            state.trading_enabled = False
        
        return state
    
    def can_open_trade(self, account_id: str) -> Tuple[bool, str]:
        """
        Check if a new trade can be opened.
        
        Args:
            account_id: Account identifier
            
        Returns:
            Tuple of (can_trade, reason)
        """
        
        state = self.update_state(account_id)
        
        if state is None:
            return False, "Account state not available"
        
        if not state.trading_enabled:
            return False, f"Trading disabled (Alert: {state.alert_level})"
        
        if state.alert_level == "STOPPED":
            return False, "Risk limit reached - trading stopped"
        
        if state.alert_level == "CRITICAL":
            return False, f"Critical risk level - Daily P&L: {state.daily_pnl_percent:.2f}%"
        
        if state.trades_today >= self.config["max_trades_per_day"]:
            return False, f"Max daily trades reached ({state.trades_today}/{self.config['max_trades_per_day']})"
        
        return True, "OK"
    
    def record_trade(self, account_id: str):
        """
        Record that a trade was opened.
        
        Args:
            account_id: Account identifier
        """
        
        if account_id in self.account_states:
            self.account_states[account_id].trades_today += 1
    
    def get_risk_report(self, account_id: str) -> dict:
        """
        Get detailed risk report for an account.
        
        Args:
            account_id: Account identifier
            
        Returns:
            Risk report dictionary
        """
        
        state = self.update_state(account_id)
        if state is None:
            return {}
        
        initial = self.initial_balances.get(account_id, state.balance)
        
        overall_dd = ((initial - state.equity) / initial) * 100 if initial > 0 else 0
        daily_remaining = self.config["max_daily_loss_percent"] + state.daily_pnl_percent
        overall_remaining = self.config["max_overall_drawdown_percent"] - overall_dd
        
        return {
            "account_id": account_id,
            "balance": state.balance,
            "equity": state.equity,
            "daily_pnl": state.daily_pnl,
            "daily_pnl_percent": state.daily_pnl_percent,
            "daily_loss_remaining_percent": max(0, daily_remaining),
            "overall_drawdown_percent": overall_dd,
            "overall_dd_remaining_percent": max(0, overall_remaining),
            "trades_today": state.trades_today,
            "trades_remaining": max(0, self.config["max_trades_per_day"] - state.trades_today),
            "trading_enabled": state.trading_enabled,
            "alert_level": state.alert_level
        }
    
    def print_risk_status(self, account_id: str):
        """
        Print formatted risk status.
        
        Args:
            account_id: Account identifier
        """
        
        report = self.get_risk_report(account_id)
        
        if not report:
            print(f"No risk data for {account_id}")
            return
        
        # Status indicators
        alert = report["alert_level"]
        if alert == "OK":
            status_color = "✅"
        elif alert == "WARNING":
            status_color = "⚠️"
        elif alert == "CRITICAL":
            status_color = "🔴"
        else:
            status_color = "🛑"
        
        print("\n" + "=" * 50)
        print(f"RISK STATUS: {account_id} {status_color}")
        print("=" * 50)
        print(f"Balance:     ${report['balance']:,.2f}")
        print(f"Equity:      ${report['equity']:,.2f}")
        print(f"Daily P&L:   ${report['daily_pnl']:,.2f} ({report['daily_pnl_percent']:.2f}%)")
        print(f"Daily Room:  {report['daily_loss_remaining_percent']:.2f}% until limit")
        print(f"Overall DD:  {report['overall_drawdown_percent']:.2f}%")
        print(f"DD Room:     {report['overall_dd_remaining_percent']:.2f}% until limit")
        print(f"Trades:      {report['trades_today']}/{self.config['max_trades_per_day']}")
        print(f"Status:      {alert}")
        print("=" * 50)
    
    def disable_account(self, account_id: str, reason: str = "Manual"):
        """
        Manually disable an account.
        
        Args:
            account_id: Account identifier
            reason: Reason for disabling
        """
        
        if account_id in self.account_states:
            self.account_states[account_id].trading_enabled = False
            self.account_states[account_id].alert_level = "STOPPED"
            print(f"🛑 {account_id} disabled: {reason}")
    
    def enable_account(self, account_id: str):
        """
        Re-enable an account.
        
        Args:
            account_id: Account identifier
        """
        
        if account_id in self.account_states:
            self.account_states[account_id].trading_enabled = True
            self.account_states[account_id].alert_level = "OK"
            print(f"✓ {account_id} enabled")


# === STANDALONE TEST ===
def test_risk_manager():
    """Test risk manager"""
    
    print("\n" + "=" * 50)
    print("RISK MANAGER TEST")
    print("=" * 50)
    
    if not mt5.initialize():
        print(f"MT5 init failed: {mt5.last_error()}")
        return
    
    try:
        manager = RiskManager()
        
        # Initialize with test account
        manager.initialize_account("TEST_001", initial_balance=100000)
        
        # Print status
        manager.print_risk_status("TEST_001")
        
        # Check if can trade
        can_trade, reason = manager.can_open_trade("TEST_001")
        print(f"\nCan Open Trade: {can_trade}")
        print(f"Reason: {reason}")
        
        # Get full report
        report = manager.get_risk_report("TEST_001")
        print(f"\nFull Report: {report}")
        
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    test_risk_manager()
