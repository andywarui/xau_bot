"""
XAUUSD Failed Breakout Trading Bot
==================================

Main entry point that ties all components together.

Usage:
    python main.py              # Run the bot
    python main.py --test       # Test mode (no live trades)
    python main.py --status     # Show current status
"""

import sys
import time
import json
import signal
import argparse
import random
from datetime import datetime, date
from typing import Optional, List

try:
    import MetaTrader5 as mt5

    MT5_AVAILABLE = True
except ImportError:
    MT5_AVAILABLE = False
    print("⚠ MetaTrader5 not installed. Run: pip install MetaTrader5")

# Core modules
from core.mt5_connector import MT5Connector, AccountInfo
from core.signal_generator import SignalGenerator, TradeSignal
from core.trade_executor import HumanizedExecutor
from core.trailing_manager import TrailingStopManager
from core.risk_manager import RiskManager

# Filters
from filters.news_filter import TradeFilter

# Utilities
from utils.encryption import CredentialManager
from utils.logger import get_logger, TradeLog


class TradingBot:
    """
    Main trading bot class.

    Coordinates all components:
    - Signal generation
    - Trade filtering
    - Order execution
    - Risk management
    - Trailing stops
    """

    def __init__(
        self, config_path: str = "config/settings.json", test_mode: bool = False
    ):
        """
        Initialize Trading Bot.

        Args:
            config_path: Path to settings JSON file
            test_mode: If True, don't execute live trades
        """
        self.test_mode = test_mode
        self.running = False
        self.logger = get_logger()
        self.mt5_connected = False  # Track if MT5 is actually connected

        # Initialize components (will be set in initialize())
        self.accounts: List[AccountInfo] = []
        self.signal_generator: Optional[SignalGenerator] = None
        self.trade_filter: Optional[TradeFilter] = None
        self.executor: Optional[HumanizedExecutor] = None
        self.trailing_manager: Optional[TrailingStopManager] = None
        self.risk_managers = {}

        # State tracking
        self.last_candle_time: Optional[datetime] = None
        self.daily_levels_date: Optional[date] = None

        self.logger.log_info(f"Bot initialized | Test Mode: {test_mode}")

    def _load_config(self, path: str) -> dict:
        """Load configuration from JSON file"""
        try:
            with open(path, "r") as f:
                config = json.load(f)
            self.logger.log_info(f"✓ Configuration loaded from {path}")
            return config
        except FileNotFoundError:
            self.logger.log_error(f"Config file not found: {path}")
            # Return default config
            return self._get_default_config()

    def _get_default_config(self) -> dict:
        """Get default configuration"""
        return {
            "strategy": {
                "symbol": "XAUUSD",
                "timeframe": "H1",
                "breakout_buffer": 3.0,
                "sl_buffer": 3.0,
                "max_candles_to_reclaim": 2,
                "atr_period": 14,
            },
            "session": {
                "start_hour_gmt": 8,
                "end_hour_gmt": 21,
                "no_trade_last_hour": True,
            },
            "risk": {
                "max_daily_loss_percent": 4.0,
                "max_trades_per_day": 2,
                "default_risk_percent": 1.0,
            },
            "trailing": {
                "breakeven_atr_multiple": 1.0,
                "trail_trigger_atr_multiple": 1.5,
                "trail_distance_atr_multiple": 1.5,
            },
            "humanization": {
                "enabled": True,
                "entry_delay_min_seconds": 3,
                "entry_delay_max_seconds": 45,
                "skip_trade_probability": 0.10,
            },
            "mt5": {
                "path": "C:/Program Files/MetaTrader 5/terminal64.exe",
                "magic_number": 123456,
                "slippage": 20,
            },
        }

    def _load_accounts(self) -> List[AccountInfo]:
        """Load and decrypt account credentials"""
        try:
            cred_manager = CredentialManager()
            accounts_data = cred_manager.load_accounts("config/accounts.json")

            accounts = []
            for acc_data in accounts_data:
                if acc_data.get("enabled", True):
                    accounts.append(
                        AccountInfo(
                            id=acc_data["id"],
                            broker=acc_data["broker"],
                            server=acc_data["server"],
                            login=int(acc_data["login"]),
                            password=acc_data["password"],
                            risk_percent=acc_data.get("risk_percent", 1.0),
                            enabled=True,
                        )
                    )

            self.logger.log_info(f"✓ Loaded {len(accounts)} accounts")
            return accounts

        except FileNotFoundError:
            self.logger.log_warning(
                "No encrypted accounts file found. Using demo mode."
            )
            return []
        except Exception as e:
            self.logger.log_error(f"Failed to load accounts: {e}", e)
            return []

    def _init_components_without_mt5(self):
        """Initialize components that don't require MT5 connection (test mode)"""
        # Load accounts
        self.accounts = self._load_accounts()

        # Initialize signal generator (won't fetch data but structure is ready)
        self.signal_generator = SignalGenerator(
            {
                "symbol": self.config["strategy"]["symbol"],
                "timeframe": None,  # Will use default in test mode
                "breakout_buffer": self.config["strategy"]["breakout_buffer"],
                "sl_buffer": self.config["strategy"]["sl_buffer"],
                "max_candles_to_reclaim": self.config["strategy"][
                    "max_candles_to_reclaim"
                ],
                "atr_period": self.config["strategy"]["atr_period"],
            }
        )
        self.logger.log_info("✓ Signal generator initialized (test mode)")

        # Initialize other components
        self.trade_filter = TradeFilter()
        self.logger.log_info("✓ Trade filters initialized (test mode)")

        humanization = self.config.get("humanization", {})
        self.executor = HumanizedExecutor(
            {
                "entry_delay_min": humanization.get("entry_delay_min_seconds", 3),
                "entry_delay_max": humanization.get("entry_delay_max_seconds", 45),
                "lot_variation": humanization.get("lot_variation_percent", 5) / 100,
                "sl_variation_min": humanization.get("sl_variation_min", 1.0),
                "sl_variation_max": humanization.get("sl_variation_max", 2.5),
                "tp_variation_min": humanization.get("tp_variation_min", 2.0),
                "tp_variation_max": humanization.get("tp_variation_max", 5.0),
                "skip_probability": humanization.get("skip_trade_probability", 0.10),
                "inter_account_delay_min": humanization.get(
                    "inter_account_delay_min_seconds", 5
                ),
                "inter_account_delay_max": humanization.get(
                    "inter_account_delay_max_seconds", 30
                ),
                "magic_number": self.config["mt5"]["magic_number"],
                "slippage": self.config["mt5"]["slippage"],
            }
        )
        self.logger.log_info("✓ Trade executor initialized (test mode)")

        self.logger.log_info("\n" + "=" * 50)
        self.logger.log_info("TEST MODE: Bot structure initialized")
        self.logger.log_info("No live trading will occur")
        self.logger.log_info("=" * 50)

    def initialize(self) -> bool:
        """
        Initialize all bot components.

        Returns:
            True if initialization successful
        """

        self.logger.log_info("=" * 50)
        self.logger.log_info("INITIALIZING BOT")
        self.logger.log_info("=" * 50)

        # Check MT5 availability
        if not MT5_AVAILABLE:
            self.logger.log_error("MetaTrader5 package not available")
            return False

        # Initialize MT5
        mt5_path = self.config["mt5"].get("path")
        if not mt5.initialize(path=mt5_path):
            error = mt5.last_error()
            if self.test_mode:
                self.logger.log_warning(f"MT5 initialization failed: {error}")
                self.logger.log_warning(
                    "Continuing in test mode without MT5 connection"
                )
                self.logger.log_info(
                    "NOTE: Make sure MT5 terminal is running and logged in for live trading"
                )
                # Skip MT5-dependent initialization in test mode
                self._init_components_without_mt5()
                return True
            else:
                self.logger.log_error(f"MT5 initialization failed: {error}")
                self.logger.log_error(
                    "Make sure MT5 terminal is running and you're logged into an account"
                )
                return False
        self.mt5_connected = True
        self.logger.log_info("✓ MT5 initialized")

        # Check XAUUSD symbol
        symbol = self.config["strategy"]["symbol"]
        if not mt5.symbol_select(symbol, True):
            self.logger.log_warning(f"Symbol {symbol} not found, trying to select...")

        symbol_info = mt5.symbol_info(symbol)
        if symbol_info:
            self.logger.log_info(f"✓ {symbol} available | Bid: {symbol_info.bid:.2f}")
        else:
            if self.test_mode:
                self.logger.log_warning(f"Symbol {symbol} not available (test mode)")
            else:
                self.logger.log_error(f"Symbol {symbol} not available")
                return False

        # Load accounts
        self.accounts = self._load_accounts()

        # Initialize signal generator
        self.signal_generator = SignalGenerator(
            {
                "symbol": self.config["strategy"]["symbol"],
                "timeframe": mt5.TIMEFRAME_H1,
                "breakout_buffer": self.config["strategy"]["breakout_buffer"],
                "sl_buffer": self.config["strategy"]["sl_buffer"],
                "max_candles_to_reclaim": self.config["strategy"][
                    "max_candles_to_reclaim"
                ],
                "atr_period": self.config["strategy"]["atr_period"],
            }
        )
        self.logger.log_info("✓ Signal generator initialized")

        # Initialize trade filter
        self.trade_filter = TradeFilter()
        self.trade_filter.news_filter.config["high_impact_blackout_minutes"] = (
            self.config.get("news", {}).get("high_impact_blackout_minutes", 30)
        )
        self.trade_filter.session_filter.config["session_start_hour"] = self.config[
            "session"
        ]["start_hour_gmt"]
        self.trade_filter.session_filter.config["session_end_hour"] = self.config[
            "session"
        ]["end_hour_gmt"]
        self.trade_filter.initialize()
        self.logger.log_info("✓ Trade filters initialized")

        # Initialize executor
        humanization = self.config.get("humanization", {})
        self.executor = HumanizedExecutor(
            {
                "entry_delay_min": humanization.get("entry_delay_min_seconds", 3),
                "entry_delay_max": humanization.get("entry_delay_max_seconds", 45),
                "lot_variation": humanization.get("lot_variation_percent", 5) / 100,
                "sl_variation_min": humanization.get("sl_variation_min", 1.0),
                "sl_variation_max": humanization.get("sl_variation_max", 2.5),
                "tp_variation_min": humanization.get("tp_variation_min", 2.0),
                "tp_variation_max": humanization.get("tp_variation_max", 5.0),
                "skip_probability": humanization.get("skip_trade_probability", 0.10),
                "inter_account_delay_min": humanization.get(
                    "inter_account_delay_min_seconds", 5
                ),
                "inter_account_delay_max": humanization.get(
                    "inter_account_delay_max_seconds", 30
                ),
                "magic_number": self.config["mt5"]["magic_number"],
                "slippage": self.config["mt5"]["slippage"],
            }
        )
        self.logger.log_info("✓ Trade executor initialized")

        # Initialize trailing manager
        trailing = self.config.get("trailing", {})
        self.trailing_manager = TrailingStopManager(
            {
                "symbol": self.config["strategy"]["symbol"],
                "atr_period": self.config["strategy"]["atr_period"],
                "breakeven_atr_multiple": trailing.get("breakeven_atr_multiple", 1.0),
                "trail_trigger_atr_multiple": trailing.get(
                    "trail_trigger_atr_multiple", 1.5
                ),
                "trail_distance_atr_multiple": trailing.get(
                    "trail_distance_atr_multiple", 1.5
                ),
                "magic_number": self.config["mt5"]["magic_number"],
                "slippage": self.config["mt5"]["slippage"],
            }
        )
        self.logger.log_info("✓ Trailing stop manager initialized")

        # Initialize risk managers for each account
        risk_config = self.config.get("risk", {})
        for account in self.accounts:
            self.risk_managers[account.id] = RiskManager(
                {
                    "max_daily_loss_percent": risk_config.get(
                        "max_daily_loss_percent", 4.0
                    ),
                    "daily_loss_warning_percent": risk_config.get(
                        "daily_loss_warning_percent", 3.0
                    ),
                    "max_overall_drawdown_percent": risk_config.get(
                        "max_overall_drawdown_percent", 8.0
                    ),
                    "max_trades_per_day": risk_config.get("max_trades_per_day", 2),
                    "magic_number": self.config["mt5"]["magic_number"],
                }
            )
        self.logger.log_info("✓ Risk managers initialized")

        # Calculate initial daily levels (skip in test mode if MT5 unavailable)
        if not self.test_mode or mt5.terminal_info() is not None:
            self.signal_generator.calculate_daily_levels()
        self.daily_levels_date = datetime.utcnow().date()

        self.logger.log_info("=" * 50)
        self.logger.log_info("BOT READY")
        self.logger.log_info("=" * 50)

        return True

    def _check_new_day(self):
        """Check if it's a new day and reset accordingly"""

        current_date = datetime.utcnow().date()

        if self.daily_levels_date != current_date:
            self.logger.log_info("\n📅 NEW DAY DETECTED - Resetting...")

            # Update daily levels (skip in test mode if MT5 unavailable)
            if not self.test_mode or mt5.terminal_info() is not None:
                self.signal_generator.calculate_daily_levels()
            self.daily_levels_date = current_date

            # Refresh news
            if not self.test_mode:
                self.trade_filter.news_filter.fetch_news()
                self.trade_filter.news_filter.print_today_schedule()

            # Reset risk tracking for all accounts (skip in test mode)
            if not self.test_mode:
                for account in self.accounts:
                    connector = MT5Connector(self.config["mt5"].get("path"))
                    if connector.connect(account):
                        if account.id in self.risk_managers:
                            self.risk_managers[account.id].reset_daily(account.id)
                        connector.disconnect()

            self.logger.log_info("✓ Daily reset complete\n")

    def _is_new_candle(self) -> bool:
        """Check if a new 1H candle has formed"""

        rates = mt5.copy_rates_from_pos(
            self.config["strategy"]["symbol"], mt5.TIMEFRAME_H1, 0, 1
        )

        if rates is None or len(rates) == 0:
            return False

        current_candle_time = datetime.fromtimestamp(rates[0]["time"])

        if self.last_candle_time is None:
            self.last_candle_time = current_candle_time
            return True

        if current_candle_time > self.last_candle_time:
            self.last_candle_time = current_candle_time
            return True

        return False

    def _execute_on_all_accounts(self, signal: TradeSignal):
        """Execute signal across all accounts with humanization"""

        if not self.accounts:
            self.logger.log_warning("No accounts configured")
            return

        # Skip trade randomly (humanization)
        if self.executor.should_skip_trade():
            self.logger.log_info("⏭ Skipping trade (humanization)")
            return

        # Shuffle account order
        accounts = self.accounts.copy()
        random.shuffle(accounts)

        for account in accounts:
            connector = MT5Connector(self.config["mt5"].get("path"))

            if not connector.connect(account):
                self.logger.log_error(f"Failed to connect to {account.id}")
                continue

            try:
                # Initialize risk manager if needed
                if account.id in self.risk_managers:
                    risk_manager = self.risk_managers[account.id]
                    risk_manager.initialize_account(account.id)

                    # Check if can trade
                    can_trade, reason = risk_manager.can_open_trade(account.id)

                    if not can_trade:
                        self.logger.log_filter_block(
                            "RiskManager", f"{account.id}: {reason}"
                        )
                        continue

                if self.test_mode:
                    self.logger.log_info(
                        f"[TEST] Would execute {signal.direction} on {account.id}"
                    )
                    continue

                # Random entry delay
                delay = self.executor.get_entry_delay()
                self.logger.log_info(
                    f"Waiting {delay}s before entry on {account.id}..."
                )
                time.sleep(delay)

                # Execute trade
                balance = connector.get_account_balance()
                ticket = self.executor.execute_trade(
                    signal, balance, account.risk_percent
                )

                if ticket:
                    # Log the trade
                    trade_log = TradeLog(
                        timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        account_id=account.id,
                        direction=signal.direction,
                        entry_price=signal.entry_price,
                        stop_loss=signal.stop_loss,
                        take_profit=signal.take_profit,
                        lot_size=0,  # Calculated in executor
                        setup_type=signal.setup_type,
                        ticket=ticket,
                    )
                    self.logger.log_trade_opened(trade_log)

                    # Record in risk manager
                    if account.id in self.risk_managers:
                        self.risk_managers[account.id].record_trade(account.id)

                # Inter-account delay
                inter_delay = self.executor.get_inter_account_delay()
                time.sleep(inter_delay)

            finally:
                connector.disconnect()

    def _update_trailing_stops(self):
        """Update trailing stops for all accounts"""

        for account in self.accounts:
            connector = MT5Connector(self.config["mt5"].get("path"))

            if connector.connect(account):
                try:
                    actions = self.trailing_manager.update_all_positions()

                    for ticket, action in actions.items():
                        self.logger.log_info(
                            f"[{account.id}] Ticket {ticket}: {action}"
                        )

                finally:
                    connector.disconnect()

    def _check_risk_status(self):
        """Check and log risk status for all accounts"""

        for account in self.accounts:
            connector = MT5Connector(self.config["mt5"].get("path"))

            if connector.connect(account):
                try:
                    if account.id in self.risk_managers:
                        risk_manager = self.risk_managers[account.id]
                        state = risk_manager.update_state(account.id)

                        if state and state.alert_level in [
                            "WARNING",
                            "CRITICAL",
                            "STOPPED",
                        ]:
                            self.logger.log_risk_alert(
                                account.id,
                                state.alert_level,
                                f"Daily P&L: {state.daily_pnl_percent:.2f}%",
                            )

                finally:
                    connector.disconnect()

    def process_candle(self):
        """Process on new candle close"""

        self.logger.log_info(
            f"\n⏰ Processing candle @ {datetime.utcnow().strftime('%H:%M:%S')} UTC"
        )

        # Check filters
        can_trade, reason = self.trade_filter.can_trade()

        if not can_trade:
            self.logger.log_filter_block("TradeFilter", reason)
            return

        # Process signal
        signal = self.signal_generator.process_candle()

        if signal:
            self.logger.log_signal(
                signal.setup_type,
                signal.direction,
                signal.entry_price,
                signal.stop_loss,
                signal.take_profit,
            )

            # Execute on all accounts
            self._execute_on_all_accounts(signal)
        else:
            # Log current state
            if self.signal_generator.active_breakout:
                self.logger.log_info(
                    f"   Tracking {self.signal_generator.active_breakout.type.value} breakout | "
                    f"Candles remaining: {self.signal_generator.active_breakout.candles_remaining}"
                )
            else:
                self.logger.log_info("   No active setup")

    def run(self):
        """Main bot loop"""

        self.running = True
        self.logger.log_info("\n🚀 BOT STARTED\n")

        # Main loop timing
        candle_check_interval = 60  # Check for new candle every minute
        trailing_interval = 300  # Update trailing every 5 minutes
        risk_check_interval = 300  # Check risk every 5 minutes

        last_trailing_check = time.time()
        last_risk_check = time.time()

        try:
            while self.running:
                current_time = time.time()

                # Check for new day
                self._check_new_day()

                # Check for new candle
                if self._is_new_candle():
                    self.process_candle()

                # Update trailing stops
                if current_time - last_trailing_check >= trailing_interval:
                    self._update_trailing_stops()
                    last_trailing_check = current_time

                # Check risk status
                if current_time - last_risk_check >= risk_check_interval:
                    self._check_risk_status()
                    last_risk_check = current_time

                # Sleep before next iteration
                time.sleep(candle_check_interval)

        except KeyboardInterrupt:
            self.logger.log_info("\n⛔ Bot stopped by user")
        except Exception as e:
            self.logger.log_error(f"Bot error: {e}", e)
            raise
        finally:
            self.shutdown()

    def shutdown(self):
        """Graceful shutdown"""

        self.running = False
        self.logger.log_info("\n🛑 Shutting down...")

        if MT5_AVAILABLE:
            mt5.shutdown()
            self.logger.log_info("✓ MT5 disconnected")

        self.logger.log_info("✓ Bot shutdown complete")

    def show_status(self):
        """Show current bot status"""

        print("\n" + "=" * 60)
        print("BOT STATUS")
        print("=" * 60)

        # Signal generator status
        if self.signal_generator:
            status = self.signal_generator.get_status()
            print(f"\nDaily Levels:")
            if status["daily_levels"]["pdh"]:
                print(f"  PDH: {status['daily_levels']['pdh']:.2f}")
                print(f"  PDL: {status['daily_levels']['pdl']:.2f}")
                print(f"  Date: {status['daily_levels']['date']}")

            if status["active_breakout"]:
                print(f"\nActive Breakout:")
                print(f"  Type: {status['active_breakout']['type']}")
                print(f"  Level: {status['active_breakout']['level']:.2f}")
                print(
                    f"  Candles Remaining: {status['active_breakout']['candles_remaining']}"
                )

        # Filter status
        if self.trade_filter:
            filter_status = self.trade_filter.get_status()
            print(f"\nFilters:")
            print(f"  Session Valid: {filter_status['session']['is_valid']}")
            print(f"  News Blackout: {filter_status['news_blackout']}")
            print(f"  Can Trade: {filter_status['can_trade']}")

        # Accounts
        print(f"\nAccounts: {len(self.accounts)}")
        for acc in self.accounts:
            print(f"  - {acc.id} ({acc.broker})")

        print("\n" + "=" * 60)


def handle_signal(signum, frame):
    """Handle interrupt signals"""
    print("\nReceived interrupt signal, shutting down...")
    sys.exit(0)


def main():
    """Entry point"""

    # Parse arguments
    parser = argparse.ArgumentParser(description="XAUUSD Failed Breakout Trading Bot")
    parser.add_argument(
        "--test", action="store_true", help="Run in test mode (no live trades)"
    )
    parser.add_argument(
        "--config", default="config/settings.json", help="Path to config file"
    )
    parser.add_argument(
        "--status", action="store_true", help="Show current status and exit"
    )
    args = parser.parse_args()

    # Set up signal handlers
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    # Create bot
    bot = TradingBot(config_path=args.config, test_mode=args.test)

    # Initialize
    if not bot.initialize():
        print("Failed to initialize bot")
        sys.exit(1)

    # Show status and exit if requested
    if args.status:
        bot.show_status()
        bot.shutdown()
        return

    # Run bot
    bot.run()


if __name__ == "__main__":
    main()
