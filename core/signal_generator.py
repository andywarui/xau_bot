"""
Signal Generator Module
=======================

Detects failed breakout (trap) setups on XAUUSD.

Strategy Logic:
1. Price breaks and closes beyond PDH/PDL (Previous Day High/Low)
2. Within 2 candles, price closes back inside the range
3. Entry on the reclaim candle close
4. SL beyond the breakout wick, TP at opposite level
"""

import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import Optional, Tuple
from enum import Enum


class BreakoutType(Enum):
    """Type of breakout detected"""
    NONE = "none"
    BULLISH = "bullish"
    BEARISH = "bearish"


@dataclass
class DailyLevels:
    """Previous day's key levels"""
    pdh: float          # Previous Day High
    pdl: float          # Previous Day Low
    pdc: float          # Previous Day Close
    date: str


@dataclass
class Breakout:
    """Active breakout being tracked"""
    type: BreakoutType
    level: float        # PDH or PDL that was broken
    breakout_candle_high: float
    breakout_candle_low: float
    candles_remaining: int
    timestamp: datetime


@dataclass
class TradeSignal:
    """Generated trade signal"""
    direction: str          # "BUY" or "SELL"
    entry_price: float
    stop_loss: float
    take_profit: float
    sl_distance: float
    setup_type: str         # "BULL_TRAP" or "BEAR_TRAP"
    timestamp: datetime


class SignalGenerator:
    """
    Detects failed breakout (trap) setups on XAUUSD.
    
    Logic:
    1. Price breaks and closes beyond PDH/PDL
    2. Within 2 candles, price closes back inside the range
    3. Entry on the reclaim candle close
    4. SL beyond the breakout wick, TP at opposite level
    
    Usage:
        generator = SignalGenerator()
        generator.calculate_daily_levels()
        signal = generator.process_candle()
    """
    
    def __init__(self, config: dict = None):
        """
        Initialize Signal Generator.
        
        Args:
            config: Configuration dictionary (optional)
        """
        self.config = config or {
            "symbol": "XAUUSD",
            "timeframe": mt5.TIMEFRAME_H1,
            "breakout_buffer": 3.0,         # Minimum $3 break to count
            "sl_buffer": 3.0,               # $3 beyond wick for SL
            "max_candles_to_reclaim": 2,    # Must reclaim within 2 candles
            "atr_period": 14
        }
        
        self.symbol = self.config["symbol"]
        self.timeframe = self.config.get("timeframe", mt5.TIMEFRAME_H1)
        
        # State tracking
        self.daily_levels: Optional[DailyLevels] = None
        self.active_breakout: Optional[Breakout] = None
        self.last_signal_date: Optional[str] = None
        
    def _get_candles(self, count: int) -> Optional[pd.DataFrame]:
        """
        Fetch recent candles from MT5.
        
        Args:
            count: Number of candles to fetch
            
        Returns:
            DataFrame with OHLC data or None
        """
        
        rates = mt5.copy_rates_from_pos(self.symbol, self.timeframe, 0, count)
        
        if rates is None or len(rates) == 0:
            print(f"✗ Failed to get candles for {self.symbol}")
            return None
        
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        return df
    
    def _get_daily_candles(self, count: int) -> Optional[pd.DataFrame]:
        """
        Fetch daily candles for level calculation.
        
        Args:
            count: Number of daily candles to fetch
            
        Returns:
            DataFrame with daily OHLC data or None
        """
        
        rates = mt5.copy_rates_from_pos(self.symbol, mt5.TIMEFRAME_D1, 0, count)
        
        if rates is None or len(rates) == 0:
            print(f"✗ Failed to get daily candles for {self.symbol}")
            return None
        
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        return df
    
    def calculate_daily_levels(self) -> Optional[DailyLevels]:
        """
        Calculate Previous Day High/Low/Close.
        
        Returns:
            DailyLevels object or None if failed
        """
        
        df = self._get_daily_candles(3)
        if df is None or len(df) < 2:
            return None
        
        # Previous day is index -2 (current incomplete day is -1)
        prev_day = df.iloc[-2]
        
        self.daily_levels = DailyLevels(
            pdh=float(prev_day['high']),
            pdl=float(prev_day['low']),
            pdc=float(prev_day['close']),
            date=prev_day['time'].strftime('%Y-%m-%d')
        )
        
        print(f"✓ Daily Levels | PDH: {self.daily_levels.pdh:.2f} | PDL: {self.daily_levels.pdl:.2f} | Date: {self.daily_levels.date}")
        return self.daily_levels
    
    def calculate_atr(self) -> float:
        """
        Calculate ATR(14) on 1H timeframe.
        
        Returns:
            ATR value (default 5.0 if calculation fails)
        """
        
        df = self._get_candles(self.config["atr_period"] + 10)
        if df is None:
            return 5.0  # Default fallback
        
        # Calculate True Range
        df['prev_close'] = df['close'].shift(1)
        df['tr1'] = df['high'] - df['low']
        df['tr2'] = abs(df['high'] - df['prev_close'])
        df['tr3'] = abs(df['low'] - df['prev_close'])
        df['tr'] = df[['tr1', 'tr2', 'tr3']].max(axis=1)
        
        # Calculate ATR
        atr = df['tr'].rolling(window=self.config["atr_period"]).mean().iloc[-1]
        return float(atr) if pd.notna(atr) else 5.0
    
    def check_for_breakout(self) -> Optional[Breakout]:
        """
        Check if current candle breaks PDH or PDL.
        
        Conditions:
        - Candle CLOSES beyond level (not just wick)
        - Break exceeds minimum buffer ($3)
        
        Returns:
            Breakout object if detected, None otherwise
        """
        
        if self.daily_levels is None:
            print("⚠ Daily levels not set")
            return None
        
        if self.active_breakout is not None:
            # Already tracking a breakout
            return None
        
        df = self._get_candles(3)
        if df is None:
            return None
        
        # Use the last closed candle (index -2), not current forming candle
        candle = df.iloc[-2]
        candle_close = float(candle['close'])
        candle_high = float(candle['high'])
        candle_low = float(candle['low'])
        candle_time = candle['time']
        
        pdh = self.daily_levels.pdh
        pdl = self.daily_levels.pdl
        buffer = self.config["breakout_buffer"]
        
        # Check BULLISH breakout (close above PDH)
        if candle_close > pdh + buffer:
            self.active_breakout = Breakout(
                type=BreakoutType.BULLISH,
                level=pdh,
                breakout_candle_high=candle_high,
                breakout_candle_low=candle_low,
                candles_remaining=self.config["max_candles_to_reclaim"],
                timestamp=candle_time
            )
            print(f"🔺 BULLISH Breakout detected | Close: {candle_close:.2f} > PDH: {pdh:.2f}")
            return self.active_breakout
        
        # Check BEARISH breakout (close below PDL)
        if candle_close < pdl - buffer:
            self.active_breakout = Breakout(
                type=BreakoutType.BEARISH,
                level=pdl,
                breakout_candle_high=candle_high,
                breakout_candle_low=candle_low,
                candles_remaining=self.config["max_candles_to_reclaim"],
                timestamp=candle_time
            )
            print(f"🔻 BEARISH Breakout detected | Close: {candle_close:.2f} < PDL: {pdl:.2f}")
            return self.active_breakout
        
        return None
    
    def check_for_trap(self) -> Optional[TradeSignal]:
        """
        Check if active breakout has failed (trap confirmation).
        
        BULL TRAP (Sell Setup):
        - Bullish breakout occurred
        - Price closes back BELOW PDH within 2 candles
        - Reclaim candle is bearish (close < open)
        
        BEAR TRAP (Buy Setup):
        - Bearish breakout occurred
        - Price closes back ABOVE PDL within 2 candles
        - Reclaim candle is bullish (close > open)
        
        Returns:
            TradeSignal if trap confirmed, None otherwise
        """
        
        if self.active_breakout is None:
            return None
        
        if self.daily_levels is None:
            return None
        
        df = self._get_candles(3)
        if df is None:
            return None
        
        # Use last closed candle
        candle = df.iloc[-2]
        candle_open = float(candle['open'])
        candle_close = float(candle['close'])
        candle_time = candle['time']
        
        pdh = self.daily_levels.pdh
        pdl = self.daily_levels.pdl
        sl_buffer = self.config["sl_buffer"]
        
        signal: Optional[TradeSignal] = None
        
        # Check BULL TRAP (failed bullish breakout → SELL)
        if self.active_breakout.type == BreakoutType.BULLISH:
            
            # Price reclaimed back below PDH
            if candle_close < pdh:
                
                # Confirmation: candle is bearish
                if candle_close < candle_open:
                    
                    stop_loss = self.active_breakout.breakout_candle_high + sl_buffer
                    take_profit = pdl
                    sl_distance = stop_loss - candle_close
                    
                    signal = TradeSignal(
                        direction="SELL",
                        entry_price=candle_close,
                        stop_loss=stop_loss,
                        take_profit=take_profit,
                        sl_distance=sl_distance,
                        setup_type="BULL_TRAP",
                        timestamp=candle_time
                    )
                    
                    rr_ratio = (candle_close - take_profit) / sl_distance if sl_distance > 0 else 0
                    print(f"🎯 BULL TRAP confirmed | SELL @ {candle_close:.2f}")
                    print(f"   SL: {stop_loss:.2f} | TP: {take_profit:.2f} | R:R = 1:{rr_ratio:.1f}")
        
        # Check BEAR TRAP (failed bearish breakout → BUY)
        elif self.active_breakout.type == BreakoutType.BEARISH:
            
            # Price reclaimed back above PDL
            if candle_close > pdl:
                
                # Confirmation: candle is bullish
                if candle_close > candle_open:
                    
                    stop_loss = self.active_breakout.breakout_candle_low - sl_buffer
                    take_profit = pdh
                    sl_distance = candle_close - stop_loss
                    
                    signal = TradeSignal(
                        direction="BUY",
                        entry_price=candle_close,
                        stop_loss=stop_loss,
                        take_profit=take_profit,
                        sl_distance=sl_distance,
                        setup_type="BEAR_TRAP",
                        timestamp=candle_time
                    )
                    
                    rr_ratio = (take_profit - candle_close) / sl_distance if sl_distance > 0 else 0
                    print(f"🎯 BEAR TRAP confirmed | BUY @ {candle_close:.2f}")
                    print(f"   SL: {stop_loss:.2f} | TP: {take_profit:.2f} | R:R = 1:{rr_ratio:.1f}")
        
        # Decrement candle counter
        self.active_breakout.candles_remaining -= 1
        
        # If signal found or countdown expired, reset breakout tracking
        if signal is not None or self.active_breakout.candles_remaining <= 0:
            if signal is None:
                print(f"⏱ Breakout expired without trap confirmation")
            self.active_breakout = None
        
        return signal
    
    def get_current_price(self) -> Tuple[float, float]:
        """
        Get current bid/ask prices.
        
        Returns:
            Tuple of (bid, ask)
        """
        
        tick = mt5.symbol_info_tick(self.symbol)
        if tick is None:
            return 0.0, 0.0
        return tick.bid, tick.ask
    
    def reset_breakout(self):
        """Manually reset breakout tracking"""
        self.active_breakout = None
        print("✓ Breakout tracking reset")
    
    def process_candle(self) -> Optional[TradeSignal]:
        """
        Main processing function - call this on each candle close.
        
        Returns:
            TradeSignal if a valid setup is found, None otherwise
        """
        
        # First check if we have an active breakout to monitor
        if self.active_breakout is not None:
            signal = self.check_for_trap()
            if signal is not None:
                return signal
        
        # Otherwise look for new breakouts
        self.check_for_breakout()
        
        return None
    
    def get_status(self) -> dict:
        """Get current generator status"""
        return {
            "daily_levels": {
                "pdh": self.daily_levels.pdh if self.daily_levels else None,
                "pdl": self.daily_levels.pdl if self.daily_levels else None,
                "date": self.daily_levels.date if self.daily_levels else None
            },
            "active_breakout": {
                "type": self.active_breakout.type.value if self.active_breakout else None,
                "level": self.active_breakout.level if self.active_breakout else None,
                "candles_remaining": self.active_breakout.candles_remaining if self.active_breakout else None
            } if self.active_breakout else None
        }


# === STANDALONE TEST ===
def test_signal_generator():
    """Test the signal generator (requires MT5 connection)"""
    
    print("\n" + "=" * 50)
    print("SIGNAL GENERATOR TEST")
    print("=" * 50)
    
    if not mt5.initialize():
        print(f"MT5 initialization failed: {mt5.last_error()}")
        return
    
    try:
        generator = SignalGenerator()
        
        # Calculate daily levels
        print("\n--- Daily Levels ---")
        levels = generator.calculate_daily_levels()
        if levels:
            print(f"PDH: {levels.pdh:.2f}")
            print(f"PDL: {levels.pdl:.2f}")
            print(f"PDC: {levels.pdc:.2f}")
        
        # Calculate ATR
        print("\n--- ATR ---")
        atr = generator.calculate_atr()
        print(f"ATR(14): {atr:.2f}")
        
        # Get current price
        print("\n--- Current Price ---")
        bid, ask = generator.get_current_price()
        print(f"Bid: {bid:.2f} | Ask: {ask:.2f}")
        
        # Check for breakout
        print("\n--- Checking for Breakout ---")
        generator.check_for_breakout()
        
        # Check for trap
        print("\n--- Checking for Trap ---")
        signal = generator.check_for_trap()
        
        if signal:
            print(f"\n✅ SIGNAL FOUND!")
            print(f"   Direction: {signal.direction}")
            print(f"   Entry: {signal.entry_price:.2f}")
            print(f"   SL: {signal.stop_loss:.2f}")
            print(f"   TP: {signal.take_profit:.2f}")
        else:
            print("\n⏳ No signal at this time")
            
        # Show status
        print("\n--- Generator Status ---")
        status = generator.get_status()
        print(f"Status: {status}")
            
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    test_signal_generator()
