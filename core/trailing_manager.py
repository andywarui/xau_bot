"""
Trailing Stop Manager Module
============================

Manages trailing stops using ATR-based logic.

Stages:
1. Move to breakeven at 1x ATR profit
2. Trail by 1.5x ATR for every 0.5x ATR move
"""

import MetaTrader5 as mt5
import pandas as pd
from dataclasses import dataclass
from typing import Dict, List, Optional
from datetime import datetime


@dataclass
class PositionState:
    """State tracking for an open position"""
    ticket: int
    symbol: str
    direction: str          # "BUY" or "SELL"
    entry_price: float
    current_sl: float
    current_tp: float
    volume: float
    profit: float
    at_breakeven: bool
    trail_level: int        # 0 = initial, 1 = breakeven, 2+ = trailing


class TrailingStopManager:
    """
    Manages trailing stops using ATR-based logic.
    
    Stage 1: Move to breakeven at 1x ATR profit
    Stage 2: Trail by 1.5x ATR for every 0.5x ATR move
    
    Usage:
        manager = TrailingStopManager()
        actions = manager.update_all_positions()
    """
    
    def __init__(self, config: dict = None):
        """
        Initialize Trailing Stop Manager.
        
        Args:
            config: Configuration dictionary
        """
        self.config = config or {
            "symbol": "XAUUSD",
            "atr_period": 14,
            "breakeven_atr_multiple": 1.0,      # Move to BE at 1x ATR
            "trail_trigger_atr_multiple": 1.5,  # Start trailing at 1.5x ATR
            "trail_distance_atr_multiple": 1.5, # Trail distance = 1.5x ATR
            "trail_step_atr_multiple": 0.5,     # Update every 0.5x ATR move
            "breakeven_buffer": 0.5,            # $0.50 buffer past breakeven
            "magic_number": 123456,
            "slippage": 20
        }
        
        self.symbol = self.config["symbol"]
        self.position_states: Dict[int, PositionState] = {}
    
    def _calculate_atr(self) -> float:
        """
        Calculate current ATR.
        
        Returns:
            ATR value (default 5.0 if calculation fails)
        """
        
        rates = mt5.copy_rates_from_pos(
            self.symbol, 
            mt5.TIMEFRAME_H1, 
            0, 
            self.config["atr_period"] + 10
        )
        
        if rates is None or len(rates) < self.config["atr_period"]:
            return 5.0  # Default fallback for gold
        
        df = pd.DataFrame(rates)
        
        # Calculate True Range
        df['prev_close'] = df['close'].shift(1)
        df['tr1'] = df['high'] - df['low']
        df['tr2'] = abs(df['high'] - df['prev_close'])
        df['tr3'] = abs(df['low'] - df['prev_close'])
        df['tr'] = df[['tr1', 'tr2', 'tr3']].max(axis=1)
        
        # Calculate ATR
        atr = df['tr'].rolling(window=self.config["atr_period"]).mean().iloc[-1]
        return float(atr) if pd.notna(atr) else 5.0
    
    def _get_open_positions(self) -> List[dict]:
        """
        Get all open positions for our symbol and magic number.
        
        Returns:
            List of position dictionaries
        """
        
        positions = mt5.positions_get(symbol=self.symbol)
        
        if positions is None:
            return []
        
        our_positions = []
        for pos in positions:
            if pos.magic == self.config["magic_number"]:
                our_positions.append({
                    "ticket": pos.ticket,
                    "symbol": pos.symbol,
                    "direction": "BUY" if pos.type == mt5.ORDER_TYPE_BUY else "SELL",
                    "entry_price": pos.price_open,
                    "current_sl": pos.sl,
                    "current_tp": pos.tp,
                    "volume": pos.volume,
                    "profit": pos.profit,
                    "current_price": pos.price_current
                })
        
        return our_positions
    
    def _modify_sl(self, ticket: int, new_sl: float) -> bool:
        """
        Modify stop loss for a position.
        
        Args:
            ticket: Position ticket
            new_sl: New stop loss price
            
        Returns:
            True if modification successful
        """
        
        position = mt5.positions_get(ticket=ticket)
        if not position:
            print(f"✗ Position {ticket} not found")
            return False
        
        pos = position[0]
        
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "symbol": self.symbol,
            "position": ticket,
            "sl": new_sl,
            "tp": pos.tp,
            "deviation": self.config["slippage"],
            "magic": self.config["magic_number"],
        }
        
        result = mt5.order_send(request)
        
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"✗ Failed to modify SL for {ticket}: {result.retcode if result else 'Unknown'} - {result.comment if result else ''}")
            return False
        
        print(f"✓ SL modified for {ticket}: {new_sl:.2f}")
        return True
    
    def _calculate_profit_distance(
        self, 
        entry: float, 
        current: float, 
        direction: str
    ) -> float:
        """
        Calculate profit distance in price terms.
        
        Args:
            entry: Entry price
            current: Current price
            direction: "BUY" or "SELL"
            
        Returns:
            Profit distance (positive = in profit)
        """
        
        if direction == "BUY":
            return current - entry
        else:
            return entry - current
    
    def process_position(self, position: dict, atr: float) -> Optional[str]:
        """
        Process a single position for trailing stop adjustment.
        
        Args:
            position: Position dictionary
            atr: Current ATR value
            
        Returns:
            Action taken string or None
        """
        
        ticket = position["ticket"]
        direction = position["direction"]
        entry = position["entry_price"]
        current_sl = position["current_sl"]
        current_price = position["current_price"]
        
        # Get or create position state
        if ticket not in self.position_states:
            self.position_states[ticket] = PositionState(
                ticket=ticket,
                symbol=position["symbol"],
                direction=direction,
                entry_price=entry,
                current_sl=current_sl,
                current_tp=position["current_tp"],
                volume=position["volume"],
                profit=position["profit"],
                at_breakeven=False,
                trail_level=0
            )
        
        state = self.position_states[ticket]
        profit_distance = self._calculate_profit_distance(entry, current_price, direction)
        
        # ===== STAGE 1: Move to Breakeven =====
        breakeven_threshold = atr * self.config["breakeven_atr_multiple"]
        
        if not state.at_breakeven and profit_distance >= breakeven_threshold:
            # Move SL to entry + small buffer in profit direction
            buffer = self.config["breakeven_buffer"]
            
            if direction == "BUY":
                new_sl = entry + buffer
            else:
                new_sl = entry - buffer
            
            if self._modify_sl(ticket, new_sl):
                state.at_breakeven = True
                state.current_sl = new_sl
                state.trail_level = 1
                return f"BREAKEVEN @ {new_sl:.2f}"
        
        # ===== STAGE 2: Active Trailing =====
        trail_trigger = atr * self.config["trail_trigger_atr_multiple"]
        
        if profit_distance >= trail_trigger:
            trail_distance = atr * self.config["trail_distance_atr_multiple"]
            
            if direction == "BUY":
                new_sl = current_price - trail_distance
                # Only move SL up, never down
                if new_sl > state.current_sl:
                    if self._modify_sl(ticket, new_sl):
                        state.current_sl = new_sl
                        state.trail_level += 1
                        return f"TRAIL @ {new_sl:.2f} (Level {state.trail_level})"
            
            else:  # SELL
                new_sl = current_price + trail_distance
                # Only move SL down, never up
                if new_sl < state.current_sl:
                    if self._modify_sl(ticket, new_sl):
                        state.current_sl = new_sl
                        state.trail_level += 1
                        return f"TRAIL @ {new_sl:.2f} (Level {state.trail_level})"
        
        return None
    
    def update_all_positions(self) -> Dict[int, str]:
        """
        Update trailing stops for all open positions.
        
        Returns:
            Dict mapping ticket to action taken
        """
        
        positions = self._get_open_positions()
        
        if not positions:
            return {}
        
        atr = self._calculate_atr()
        actions = {}
        
        print(f"\n📊 Processing {len(positions)} positions | ATR: {atr:.2f}")
        
        for pos in positions:
            action = self.process_position(pos, atr)
            if action:
                actions[pos["ticket"]] = action
                print(f"   Position {pos['ticket']}: {action}")
        
        # Clean up closed positions from state
        open_tickets = {p["ticket"] for p in positions}
        closed = [t for t in self.position_states.keys() if t not in open_tickets]
        for t in closed:
            del self.position_states[t]
            print(f"   Position {t}: CLOSED (removed from tracking)")
        
        return actions
    
    def get_position_summary(self) -> List[dict]:
        """
        Get summary of all tracked positions.
        
        Returns:
            List of position summary dictionaries
        """
        
        positions = self._get_open_positions()
        atr = self._calculate_atr()
        
        summary = []
        for pos in positions:
            ticket = pos["ticket"]
            state = self.position_states.get(ticket)
            
            profit_distance = self._calculate_profit_distance(
                pos["entry_price"], 
                pos["current_price"], 
                pos["direction"]
            )
            
            summary.append({
                "ticket": ticket,
                "direction": pos["direction"],
                "entry": pos["entry_price"],
                "current_price": pos["current_price"],
                "current_sl": pos["current_sl"],
                "profit_distance": profit_distance,
                "profit_atr": profit_distance / atr if atr > 0 else 0,
                "at_breakeven": state.at_breakeven if state else False,
                "trail_level": state.trail_level if state else 0,
                "pnl": pos["profit"]
            })
        
        return summary
    
    def force_breakeven(self, ticket: int) -> bool:
        """
        Force a position to breakeven.
        
        Args:
            ticket: Position ticket
            
        Returns:
            True if successful
        """
        
        position = mt5.positions_get(ticket=ticket)
        if not position:
            return False
        
        pos = position[0]
        entry = pos.price_open
        direction = "BUY" if pos.type == mt5.ORDER_TYPE_BUY else "SELL"
        
        buffer = self.config["breakeven_buffer"]
        if direction == "BUY":
            new_sl = entry + buffer
        else:
            new_sl = entry - buffer
        
        return self._modify_sl(ticket, new_sl)


# === STANDALONE TEST ===
def test_trailing_manager():
    """Test trailing stop manager"""
    
    print("\n" + "=" * 50)
    print("TRAILING STOP MANAGER TEST")
    print("=" * 50)
    
    if not mt5.initialize():
        print(f"MT5 init failed: {mt5.last_error()}")
        return
    
    try:
        manager = TrailingStopManager()
        
        # Get position summary
        summary = manager.get_position_summary()
        
        print("\n--- POSITION SUMMARY ---")
        
        if not summary:
            print("No open positions")
        else:
            for pos in summary:
                print(f"\nTicket: {pos['ticket']}")
                print(f"  Direction: {pos['direction']}")
                print(f"  Entry: {pos['entry']:.2f}")
                print(f"  Current: {pos['current_price']:.2f}")
                print(f"  SL: {pos['current_sl']:.2f}")
                print(f"  Profit: {pos['profit_distance']:.2f} ({pos['profit_atr']:.2f}x ATR)")
                print(f"  At BE: {pos['at_breakeven']}")
                print(f"  Trail Level: {pos['trail_level']}")
                print(f"  P&L: ${pos['pnl']:.2f}")
        
        # Update trailing stops
        print("\n--- UPDATING TRAILING STOPS ---")
        actions = manager.update_all_positions()
        
        if not actions:
            print("No adjustments needed")
            
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    test_trailing_manager()
