"""
Core modules for the XAUUSD Trading Bot
"""

from .mt5_connector import MT5Connector, MultiAccountManager, AccountInfo
from .signal_generator import SignalGenerator, TradeSignal, DailyLevels
from .trade_executor import HumanizedExecutor
from .trailing_manager import TrailingStopManager
from .risk_manager import RiskManager

__all__ = [
    'MT5Connector',
    'MultiAccountManager', 
    'AccountInfo',
    'SignalGenerator',
    'TradeSignal',
    'DailyLevels',
    'HumanizedExecutor',
    'TrailingStopManager',
    'RiskManager'
]
