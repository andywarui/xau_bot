"""
Logger Module
=============

Handles all logging for the trading bot.

Features:
- Trade logging to CSV
- Daily log files
- Error logging
- Console output
"""

import os
import csv
from datetime import datetime
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict


@dataclass
class TradeLog:
    """Data class for trade log entries"""
    timestamp: str
    account_id: str
    direction: str
    entry_price: float
    stop_loss: float
    take_profit: float
    lot_size: float
    setup_type: str
    ticket: Optional[int] = None
    status: str = "OPENED"
    close_price: Optional[float] = None
    pnl: Optional[float] = None
    close_reason: Optional[str] = None


class Logger:
    """
    Handles all logging for the trading bot.
    
    Usage:
        logger = get_logger()
        logger.log_info("Bot started")
        logger.log_trade_opened(trade)
    """
    
    def __init__(self, log_dir: str = "logs"):
        """
        Initialize Logger.
        
        Args:
            log_dir: Directory for log files
        """
        self.log_dir = log_dir
        self._ensure_directories()
        
        # File paths
        self.trade_log_file = os.path.join(log_dir, "trades.csv")
        self.daily_log_file = os.path.join(
            log_dir, 
            f"daily_{datetime.now().strftime('%Y%m%d')}.log"
        )
        self.error_log_file = os.path.join(log_dir, "errors.log")
        
        # Initialize trade log CSV if doesn't exist
        self._init_trade_log()
    
    def _ensure_directories(self):
        """Create log directories if they don't exist"""
        os.makedirs(self.log_dir, exist_ok=True)
    
    def _init_trade_log(self):
        """Initialize trade log CSV with headers"""
        if not os.path.exists(self.trade_log_file):
            headers = [
                "timestamp", "account_id", "direction", "entry_price",
                "stop_loss", "take_profit", "lot_size", "setup_type",
                "ticket", "status", "close_price", "pnl", "close_reason"
            ]
            with open(self.trade_log_file, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(headers)
    
    def _get_timestamp(self) -> str:
        """Get current timestamp string"""
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    def _update_daily_log_file(self):
        """Update daily log file path for new day"""
        self.daily_log_file = os.path.join(
            self.log_dir, 
            f"daily_{datetime.now().strftime('%Y%m%d')}.log"
        )
    
    def log(self, message: str, level: str = "INFO"):
        """
        Log a general message.
        
        Args:
            message: Message to log
            level: Log level (INFO, WARNING, ERROR)
        """
        timestamp = self._get_timestamp()
        log_line = f"[{timestamp}] [{level}] {message}"
        
        # Print to console
        print(log_line)
        
        # Update daily log file
        self._update_daily_log_file()
        
        # Write to daily log
        try:
            with open(self.daily_log_file, "a") as f:
                f.write(log_line + "\n")
        except Exception as e:
            print(f"⚠ Failed to write to log file: {e}")
    
    def log_info(self, message: str):
        """Log info message"""
        self.log(message, "INFO")
    
    def log_warning(self, message: str):
        """Log warning message"""
        self.log(message, "WARNING")
    
    def log_error(self, message: str, exception: Exception = None):
        """
        Log error message.
        
        Args:
            message: Error message
            exception: Optional exception object
        """
        self.log(message, "ERROR")
        
        # Also write to error log
        try:
            with open(self.error_log_file, "a") as f:
                f.write(f"[{self._get_timestamp()}] {message}\n")
                if exception:
                    f.write(f"  Exception: {str(exception)}\n")
                    import traceback
                    f.write(f"  Traceback: {traceback.format_exc()}\n")
        except Exception as e:
            print(f"⚠ Failed to write to error log: {e}")
    
    def log_trade_opened(self, trade: TradeLog):
        """
        Log a trade being opened.
        
        Args:
            trade: TradeLog object
        """
        
        # Write to CSV
        try:
            with open(self.trade_log_file, "a", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([
                    trade.timestamp,
                    trade.account_id,
                    trade.direction,
                    trade.entry_price,
                    trade.stop_loss,
                    trade.take_profit,
                    trade.lot_size,
                    trade.setup_type,
                    trade.ticket,
                    trade.status,
                    trade.close_price,
                    trade.pnl,
                    trade.close_reason
                ])
        except Exception as e:
            self.log_error(f"Failed to write trade to CSV: {e}", e)
        
        # Also log to daily
        self.log_info(
            f"TRADE OPENED | {trade.account_id} | {trade.direction} | "
            f"Entry: {trade.entry_price:.2f} | SL: {trade.stop_loss:.2f} | "
            f"TP: {trade.take_profit:.2f} | Lot: {trade.lot_size} | Ticket: {trade.ticket}"
        )
    
    def log_trade_closed(
        self, 
        ticket: int, 
        account_id: str, 
        close_price: float, 
        pnl: float, 
        reason: str
    ):
        """
        Log a trade being closed.
        
        Args:
            ticket: Trade ticket number
            account_id: Account identifier
            close_price: Price at close
            pnl: Profit/Loss
            reason: Close reason
        """
        
        self.log_info(
            f"TRADE CLOSED | {account_id} | Ticket: {ticket} | "
            f"Close: {close_price:.2f} | PnL: ${pnl:.2f} | Reason: {reason}"
        )
    
    def log_signal(
        self, 
        signal_type: str, 
        direction: str, 
        entry: float, 
        sl: float, 
        tp: float
    ):
        """
        Log a signal being generated.
        
        Args:
            signal_type: Type of setup
            direction: BUY or SELL
            entry: Entry price
            sl: Stop loss
            tp: Take profit
        """
        
        self.log_info(
            f"SIGNAL | {signal_type} | {direction} | "
            f"Entry: {entry:.2f} | SL: {sl:.2f} | TP: {tp:.2f}"
        )
    
    def log_filter_block(self, filter_name: str, reason: str):
        """
        Log a trade being blocked by a filter.
        
        Args:
            filter_name: Name of the filter
            reason: Block reason
        """
        self.log_warning(f"BLOCKED by {filter_name}: {reason}")
    
    def log_risk_alert(self, account_id: str, alert_level: str, details: str):
        """
        Log a risk alert.
        
        Args:
            account_id: Account identifier
            alert_level: Alert level
            details: Alert details
        """
        self.log_warning(f"RISK ALERT | {account_id} | {alert_level} | {details}")
    
    def log_trailing_update(
        self, 
        ticket: int, 
        old_sl: float, 
        new_sl: float, 
        reason: str
    ):
        """
        Log a trailing stop update.
        
        Args:
            ticket: Trade ticket
            old_sl: Previous stop loss
            new_sl: New stop loss
            reason: Update reason
        """
        self.log_info(f"TRAIL | Ticket: {ticket} | SL: {old_sl:.2f} → {new_sl:.2f} | {reason}")
    
    def log_daily_summary(self, summary: Dict[str, Any]):
        """
        Log end of day summary.
        
        Args:
            summary: Summary dictionary
        """
        
        self.log_info("=" * 50)
        self.log_info("DAILY SUMMARY")
        self.log_info("=" * 50)
        
        for account_id, data in summary.items():
            self.log_info(f"\n{account_id}:")
            self.log_info(f"  Trades: {data.get('trades', 0)}")
            self.log_info(f"  Wins: {data.get('wins', 0)}")
            self.log_info(f"  Losses: {data.get('losses', 0)}")
            self.log_info(f"  P&L: ${data.get('pnl', 0):.2f}")
        
        self.log_info("=" * 50)
    
    def get_today_trades(self) -> List[dict]:
        """
        Get all trades from today.
        
        Returns:
            List of trade dictionaries
        """
        
        today = datetime.now().strftime("%Y-%m-%d")
        trades = []
        
        try:
            with open(self.trade_log_file, "r") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row["timestamp"].startswith(today):
                        trades.append(row)
        except FileNotFoundError:
            pass
        
        return trades
    
    def get_trade_stats(self, days: int = 7) -> dict:
        """
        Get trading statistics for recent days.
        
        Args:
            days: Number of days to analyze
            
        Returns:
            Statistics dictionary
        """
        
        from datetime import timedelta
        
        cutoff = datetime.now() - timedelta(days=days)
        cutoff_str = cutoff.strftime("%Y-%m-%d")
        
        trades = []
        try:
            with open(self.trade_log_file, "r") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row["timestamp"] >= cutoff_str:
                        trades.append(row)
        except FileNotFoundError:
            pass
        
        # Calculate stats
        total = len(trades)
        wins = sum(1 for t in trades if t.get("pnl") and float(t["pnl"]) > 0)
        losses = sum(1 for t in trades if t.get("pnl") and float(t["pnl"]) < 0)
        
        total_pnl = sum(
            float(t["pnl"]) for t in trades 
            if t.get("pnl") and t["pnl"] not in ["", "None"]
        )
        
        return {
            "period_days": days,
            "total_trades": total,
            "wins": wins,
            "losses": losses,
            "win_rate": (wins / total * 100) if total > 0 else 0,
            "total_pnl": total_pnl
        }


# === SINGLETON INSTANCE ===
_logger_instance = None


def get_logger(log_dir: str = "logs") -> Logger:
    """
    Get or create logger singleton.
    
    Args:
        log_dir: Log directory
        
    Returns:
        Logger instance
    """
    global _logger_instance
    if _logger_instance is None:
        _logger_instance = Logger(log_dir)
    return _logger_instance


# === STANDALONE TEST ===
def test_logger():
    """Test logger functionality"""
    
    print("\n" + "=" * 50)
    print("LOGGER TEST")
    print("=" * 50)
    
    logger = get_logger()
    
    # Test basic logging
    logger.log_info("Bot started")
    logger.log_warning("This is a warning")
    logger.log_error("This is an error")
    
    # Log a trade
    trade = TradeLog(
        timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        account_id="TEST_001",
        direction="SELL",
        entry_price=2650.50,
        stop_loss=2655.00,
        take_profit=2620.00,
        lot_size=0.10,
        setup_type="BULL_TRAP",
        ticket=123456
    )
    logger.log_trade_opened(trade)
    
    # Log signal
    logger.log_signal("BULL_TRAP", "SELL", 2650.50, 2655.00, 2620.00)
    
    # Log filter block
    logger.log_filter_block("NewsFilter", "FOMC announcement in 15 minutes")
    
    # Log risk alert
    logger.log_risk_alert("TEST_001", "WARNING", "Daily loss at 3.5%")
    
    # Log trailing update
    logger.log_trailing_update(123456, 2655.00, 2650.00, "BREAKEVEN")
    
    # Get today's trades
    trades = logger.get_today_trades()
    print(f"\nToday's trades: {len(trades)}")
    
    # Get stats
    stats = logger.get_trade_stats(7)
    print(f"7-day stats: {stats}")
    
    print("\n✓ Logger test complete. Check logs/ directory.")


if __name__ == "__main__":
    test_logger()
