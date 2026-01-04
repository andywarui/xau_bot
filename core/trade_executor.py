"""
Trade Executor Module
=====================

Executes trades with human-like randomization to avoid
pattern detection across multiple prop firm accounts.

Features:
- Random entry delays
- Lot size variation
- SL/TP variation
- Skip trade probability
- Inter-account delays
"""

import MetaTrader5 as mt5
import random
import time
from typing import Optional
from dataclasses import dataclass


@dataclass
class TradeSignal:
    """Trade signal from signal generator"""
    direction: str          # "BUY" or "SELL"
    entry_price: float
    stop_loss: float
    take_profit: float
    sl_distance: float
    setup_type: str = ""
    timestamp: object = None


class HumanizedExecutor:
    """
    Executes trades with human-like randomization.
    
    This helps avoid pattern detection when running the same
    strategy across multiple prop firm accounts.
    
    Usage:
        executor = HumanizedExecutor()
        ticket = executor.execute_trade(signal, balance, risk_percent)
    """
    
    def __init__(self, config: dict = None):
        """
        Initialize Humanized Executor.
        
        Args:
            config: Configuration dictionary for randomization parameters
        """
        self.config = config or {
            "entry_delay_min": 3,
            "entry_delay_max": 45,
            "lot_variation": 0.05,
            "sl_variation_min": 1.0,
            "sl_variation_max": 2.5,
            "tp_variation_min": 2.0,
            "tp_variation_max": 5.0,
            "skip_probability": 0.10,
            "inter_account_delay_min": 5,
            "inter_account_delay_max": 30,
            "magic_number": 123456,
            "slippage": 20
        }
    
    def should_skip_trade(self) -> bool:
        """
        Randomly skip some valid setups (human imperfection).
        
        Returns:
            True if trade should be skipped
        """
        return random.random() < self.config["skip_probability"]
    
    def get_entry_delay(self) -> int:
        """
        Get random delay before entry (seconds).
        
        Returns:
            Delay in seconds
        """
        return random.randint(
            self.config["entry_delay_min"],
            self.config["entry_delay_max"]
        )
    
    def get_inter_account_delay(self) -> int:
        """
        Get random delay between account executions.
        
        Returns:
            Delay in seconds
        """
        return random.randint(
            self.config["inter_account_delay_min"],
            self.config["inter_account_delay_max"]
        )
    
    def randomize_lot(self, base_lot: float) -> float:
        """
        Vary lot size slightly.
        
        Args:
            base_lot: Calculated lot size
            
        Returns:
            Randomized lot size
        """
        variation = random.uniform(
            -self.config["lot_variation"],
            self.config["lot_variation"]
        )
        adjusted = base_lot * (1 + variation)
        return round(max(0.01, adjusted), 2)
    
    def randomize_sl(self, base_sl: float, direction: str) -> float:
        """
        Vary stop loss slightly.
        
        Args:
            base_sl: Calculated stop loss
            direction: "BUY" or "SELL"
            
        Returns:
            Randomized stop loss
        """
        variation = random.uniform(
            self.config["sl_variation_min"],
            self.config["sl_variation_max"]
        )
        if direction == "BUY":
            return round(base_sl - variation, 2)
        else:
            return round(base_sl + variation, 2)
    
    def randomize_tp(self, base_tp: float, direction: str) -> float:
        """
        Vary take profit slightly.
        
        Args:
            base_tp: Calculated take profit
            direction: "BUY" or "SELL"
            
        Returns:
            Randomized take profit
        """
        variation = random.uniform(
            self.config["tp_variation_min"],
            self.config["tp_variation_max"]
        )
        if direction == "BUY":
            return round(base_tp - variation, 2)
        else:
            return round(base_tp + variation, 2)
    
    def calculate_lot_size(
        self, 
        balance: float, 
        risk_percent: float, 
        sl_distance: float,
        symbol: str = "XAUUSD"
    ) -> float:
        """
        Calculate position size based on risk.
        
        Args:
            balance: Account balance
            risk_percent: Risk percentage (e.g., 1.0 for 1%)
            sl_distance: Stop loss distance in price
            symbol: Trading symbol
            
        Returns:
            Lot size
        """
        if sl_distance <= 0:
            return 0.01
        
        risk_amount = balance * (risk_percent / 100)
        
        # For XAUUSD: 1 lot = 100 oz
        # Pip value calculation (approximate)
        # $1 move = $100 per lot
        lot_size = risk_amount / (sl_distance * 100)
        
        # Clamp between 0.01 and 10.0 lots
        lot_size = max(0.01, min(lot_size, 10.0))
        
        return round(lot_size, 2)
    
    def execute_trade(
        self, 
        signal: TradeSignal, 
        balance: float, 
        risk_percent: float,
        symbol: str = "XAUUSD"
    ) -> Optional[int]:
        """
        Execute a single trade with humanization.
        
        Args:
            signal: TradeSignal object
            balance: Account balance
            risk_percent: Risk percentage
            symbol: Trading symbol
            
        Returns:
            Order ticket number or None if failed
        """
        
        # Get symbol info
        symbol_info = mt5.symbol_info(symbol)
        if symbol_info is None:
            mt5.symbol_select(symbol, True)
            symbol_info = mt5.symbol_info(symbol)
        
        if symbol_info is None:
            print(f"✗ Symbol {symbol} not found")
            return None
        
        if not symbol_info.visible:
            if not mt5.symbol_select(symbol, True):
                print(f"✗ Failed to select {symbol}")
                return None
        
        # Calculate humanized parameters
        base_lot = self.calculate_lot_size(balance, risk_percent, signal.sl_distance, symbol)
        lot = self.randomize_lot(base_lot)
        sl = self.randomize_sl(signal.stop_loss, signal.direction)
        tp = self.randomize_tp(signal.take_profit, signal.direction)
        
        # Get current price
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            print("✗ Failed to get tick")
            return None
        
        # Build order request
        if signal.direction == "BUY":
            order_type = mt5.ORDER_TYPE_BUY
            price = tick.ask
        else:
            order_type = mt5.ORDER_TYPE_SELL
            price = tick.bid
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lot,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": self.config["slippage"],
            "magic": self.config["magic_number"],
            "comment": f"XAU_BOT_{signal.setup_type}",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        # Send order
        result = mt5.order_send(request)
        
        if result is None:
            print(f"✗ Order send failed: {mt5.last_error()}")
            return None
        
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"✗ Order failed: {result.retcode} - {result.comment}")
            return None
        
        print(f"✓ Order placed | {signal.direction} | Lot: {lot} | SL: {sl:.2f} | TP: {tp:.2f} | Ticket: {result.order}")
        return result.order
    
    def close_position(self, ticket: int, symbol: str = "XAUUSD") -> bool:
        """
        Close an open position.
        
        Args:
            ticket: Position ticket number
            symbol: Trading symbol
            
        Returns:
            True if closed successfully
        """
        
        position = mt5.positions_get(ticket=ticket)
        if not position:
            print(f"✗ Position {ticket} not found")
            return False
        
        pos = position[0]
        
        # Determine close direction
        if pos.type == mt5.ORDER_TYPE_BUY:
            order_type = mt5.ORDER_TYPE_SELL
            price = mt5.symbol_info_tick(symbol).bid
        else:
            order_type = mt5.ORDER_TYPE_BUY
            price = mt5.symbol_info_tick(symbol).ask
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": pos.volume,
            "type": order_type,
            "position": ticket,
            "price": price,
            "deviation": self.config["slippage"],
            "magic": self.config["magic_number"],
            "comment": "XAU_BOT_CLOSE",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        result = mt5.order_send(request)
        
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"✗ Close failed: {result.retcode if result else 'Unknown'}")
            return False
        
        print(f"✓ Position {ticket} closed")
        return True
    
    def modify_position(
        self, 
        ticket: int, 
        sl: float = None, 
        tp: float = None,
        symbol: str = "XAUUSD"
    ) -> bool:
        """
        Modify an open position's SL/TP.
        
        Args:
            ticket: Position ticket number
            sl: New stop loss (optional)
            tp: New take profit (optional)
            symbol: Trading symbol
            
        Returns:
            True if modified successfully
        """
        
        position = mt5.positions_get(ticket=ticket)
        if not position:
            print(f"✗ Position {ticket} not found")
            return False
        
        pos = position[0]
        
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "symbol": symbol,
            "position": ticket,
            "sl": sl if sl is not None else pos.sl,
            "tp": tp if tp is not None else pos.tp,
            "deviation": self.config["slippage"],
            "magic": self.config["magic_number"],
        }
        
        result = mt5.order_send(request)
        
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"✗ Modify failed: {result.retcode if result else 'Unknown'}")
            return False
        
        print(f"✓ Position {ticket} modified | SL: {request['sl']:.2f} | TP: {request['tp']:.2f}")
        return True


# === STANDALONE TEST ===
def test_executor():
    """Test the executor (requires MT5 connection)"""
    
    print("\n" + "=" * 50)
    print("TRADE EXECUTOR TEST")
    print("=" * 50)
    
    executor = HumanizedExecutor()
    
    # Test randomization functions
    print("\n--- Randomization Tests ---")
    
    print(f"Should skip trade: {executor.should_skip_trade()}")
    print(f"Entry delay: {executor.get_entry_delay()}s")
    print(f"Inter-account delay: {executor.get_inter_account_delay()}s")
    
    base_lot = 0.10
    print(f"\nBase lot: {base_lot}")
    for i in range(5):
        print(f"  Randomized: {executor.randomize_lot(base_lot)}")
    
    base_sl = 2650.00
    print(f"\nBase SL (BUY): {base_sl}")
    for i in range(3):
        print(f"  Randomized: {executor.randomize_sl(base_sl, 'BUY')}")
    
    print(f"\nBase SL (SELL): {base_sl}")
    for i in range(3):
        print(f"  Randomized: {executor.randomize_sl(base_sl, 'SELL')}")
    
    # Test lot size calculation
    print("\n--- Lot Size Calculation ---")
    balance = 100000
    risk = 1.0
    sl_distance = 5.0
    
    lot = executor.calculate_lot_size(balance, risk, sl_distance)
    print(f"Balance: ${balance:,}")
    print(f"Risk: {risk}%")
    print(f"SL Distance: ${sl_distance}")
    print(f"Calculated Lot: {lot}")
    
    print("\n✓ Executor test complete")


if __name__ == "__main__":
    test_executor()
