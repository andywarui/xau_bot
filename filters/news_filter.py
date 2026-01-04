"""
News Filter Module
==================

Filters trades based on economic news events and trading sessions.

Gold-impacting events:
- FOMC / Fed Rate Decision
- CPI (Inflation)
- NFP (Non-Farm Payrolls)
- PPI
- Core PCE
- Fed Chair Speech
- GDP
- Unemployment Claims
"""

import requests
import json
import os
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import List, Optional, Tuple
from enum import Enum


class NewsImpact(Enum):
    """News event impact level"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class NewsEvent:
    """Economic news event"""
    title: str
    currency: str
    impact: NewsImpact
    datetime: datetime
    actual: Optional[str] = None
    forecast: Optional[str] = None
    previous: Optional[str] = None


class NewsFilter:
    """
    Filters trades based on economic news events.
    
    Blocks trading during high-impact news releases that affect gold.
    
    Usage:
        filter = NewsFilter()
        filter.fetch_news()
        is_blackout, event = filter.is_blackout_active()
    """
    
    # Events that specifically impact gold
    GOLD_KEYWORDS = [
        "fomc", "federal reserve", "fed rate", "interest rate decision",
        "cpi", "inflation", "consumer price",
        "nfp", "non-farm", "payroll",
        "ppi", "producer price",
        "pce", "core pce",
        "powell", "fed chair", "fed speak",
        "gdp", "gross domestic",
        "unemployment", "jobless claims",
        "retail sales", "durable goods",
        "treasury", "bond", "yield"
    ]
    
    def __init__(self, config: dict = None):
        """
        Initialize News Filter.
        
        Args:
            config: Configuration dictionary
        """
        self.config = config or {
            "high_impact_blackout_minutes": 30,
            "medium_impact_blackout_minutes": 15,
            "currencies_to_watch": ["USD"],
            "cache_file": "config/news_cache.json",
            "api_source": "forexfactory"
        }
        
        self.events: List[NewsEvent] = []
        self.last_fetch_date: Optional[str] = None
    
    def fetch_news_forexfactory(self) -> List[NewsEvent]:
        """
        Fetch news from ForexFactory alternative API.
        
        Returns:
            List of NewsEvent objects
        """
        
        try:
            # Using a public calendar API
            url = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
            response = requests.get(url, timeout=10)
            
            if response.status_code != 200:
                print(f"⚠ News API returned status {response.status_code}")
                return []
            
            data = response.json()
            events = []
            
            for item in data:
                # Parse impact
                impact_str = str(item.get("impact", "")).lower()
                if "high" in impact_str or impact_str == "red":
                    impact = NewsImpact.HIGH
                elif "medium" in impact_str or impact_str == "orange":
                    impact = NewsImpact.MEDIUM
                else:
                    impact = NewsImpact.LOW
                
                # Parse datetime
                try:
                    date_str = item.get("date", "")
                    time_str = item.get("time", "00:00")
                    
                    if time_str in ["", "All Day", "Tentative"]:
                        time_str = "00:00"
                    
                    # Clean time string
                    time_str = time_str.replace("am", "").replace("pm", "").strip()
                    if ":" not in time_str:
                        time_str = "00:00"
                    
                    dt_str = f"{date_str} {time_str}"
                    event_dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
                except Exception:
                    continue
                
                event = NewsEvent(
                    title=item.get("title", ""),
                    currency=item.get("country", ""),
                    impact=impact,
                    datetime=event_dt,
                    actual=item.get("actual"),
                    forecast=item.get("forecast"),
                    previous=item.get("previous")
                )
                
                events.append(event)
            
            return events
            
        except Exception as e:
            print(f"✗ Error fetching news: {e}")
            return []
    
    def fetch_news(self) -> List[NewsEvent]:
        """
        Fetch news from configured source.
        
        Returns:
            List of NewsEvent objects
        """
        
        today = datetime.now().strftime("%Y-%m-%d")
        
        # Check if already fetched today
        if self.last_fetch_date == today and len(self.events) > 0:
            print("✓ Using cached news data")
            return self.events
        
        # Try to load from cache first
        if self._load_cache():
            return self.events
        
        print("📰 Fetching economic calendar...")
        
        events = self.fetch_news_forexfactory()
        
        # Filter for relevant currencies
        currencies = self.config["currencies_to_watch"]
        self.events = [e for e in events if e.currency in currencies]
        
        # Sort by datetime
        self.events.sort(key=lambda x: x.datetime)
        
        self.last_fetch_date = today
        
        # Cache to file
        self._save_cache()
        
        print(f"✓ Loaded {len(self.events)} news events for {currencies}")
        return self.events
    
    def _save_cache(self):
        """Save events to cache file"""
        try:
            cache_data = {
                "date": self.last_fetch_date,
                "events": [
                    {
                        "title": e.title,
                        "currency": e.currency,
                        "impact": e.impact.value,
                        "datetime": e.datetime.isoformat(),
                        "actual": e.actual,
                        "forecast": e.forecast,
                        "previous": e.previous
                    }
                    for e in self.events
                ]
            }
            
            cache_dir = os.path.dirname(self.config["cache_file"])
            if cache_dir:
                os.makedirs(cache_dir, exist_ok=True)
                
            with open(self.config["cache_file"], "w") as f:
                json.dump(cache_data, f, indent=2)
                
        except Exception as e:
            print(f"⚠ Failed to save news cache: {e}")
    
    def _load_cache(self) -> bool:
        """
        Load events from cache file.
        
        Returns:
            True if cache loaded successfully
        """
        try:
            if not os.path.exists(self.config["cache_file"]):
                return False
            
            with open(self.config["cache_file"], "r") as f:
                cache_data = json.load(f)
            
            # Check if cache is from today
            if cache_data.get("date") != datetime.now().strftime("%Y-%m-%d"):
                return False
            
            self.events = []
            for e in cache_data.get("events", []):
                self.events.append(NewsEvent(
                    title=e["title"],
                    currency=e["currency"],
                    impact=NewsImpact(e["impact"]),
                    datetime=datetime.fromisoformat(e["datetime"]),
                    actual=e.get("actual"),
                    forecast=e.get("forecast"),
                    previous=e.get("previous")
                ))
            
            self.last_fetch_date = cache_data["date"]
            print(f"✓ Loaded {len(self.events)} events from cache")
            return True
            
        except Exception as e:
            print(f"⚠ Failed to load news cache: {e}")
            return False
    
    def is_gold_impacting(self, event: NewsEvent) -> bool:
        """
        Check if event specifically impacts gold.
        
        Args:
            event: NewsEvent to check
            
        Returns:
            True if event impacts gold
        """
        
        title_lower = event.title.lower()
        
        for keyword in self.GOLD_KEYWORDS:
            if keyword in title_lower:
                return True
        
        return False
    
    def get_blackout_minutes(self, event: NewsEvent) -> int:
        """
        Get blackout duration based on impact level.
        
        Args:
            event: NewsEvent to check
            
        Returns:
            Blackout minutes
        """
        
        if event.impact == NewsImpact.HIGH:
            return self.config["high_impact_blackout_minutes"]
        elif event.impact == NewsImpact.MEDIUM:
            return self.config["medium_impact_blackout_minutes"]
        else:
            return 0
    
    def is_blackout_active(self) -> Tuple[bool, Optional[NewsEvent]]:
        """
        Check if currently in a news blackout period.
        
        Returns:
            Tuple of (is_blackout, blocking_event)
        """
        
        if not self.events:
            self.fetch_news()
        
        current_time = datetime.now()
        
        for event in self.events:
            
            # Only check HIGH and MEDIUM impact
            if event.impact == NewsImpact.LOW:
                continue
            
            # Check if this is a gold-impacting event
            if not self.is_gold_impacting(event):
                continue
            
            blackout_minutes = self.get_blackout_minutes(event)
            
            blackout_start = event.datetime - timedelta(minutes=blackout_minutes)
            blackout_end = event.datetime + timedelta(minutes=blackout_minutes)
            
            if blackout_start <= current_time <= blackout_end:
                return True, event
        
        return False, None
    
    def get_upcoming_events(self, hours: int = 24) -> List[NewsEvent]:
        """
        Get upcoming high/medium impact events.
        
        Args:
            hours: Hours to look ahead
            
        Returns:
            List of upcoming events
        """
        
        if not self.events:
            self.fetch_news()
        
        current_time = datetime.now()
        cutoff = current_time + timedelta(hours=hours)
        
        upcoming = []
        for event in self.events:
            if event.impact in [NewsImpact.HIGH, NewsImpact.MEDIUM]:
                if current_time <= event.datetime <= cutoff:
                    if self.is_gold_impacting(event):
                        upcoming.append(event)
        
        return upcoming
    
    def get_next_blackout(self) -> Optional[Tuple[datetime, NewsEvent]]:
        """
        Get the next blackout start time and event.
        
        Returns:
            Tuple of (blackout_start_time, event) or None
        """
        
        if not self.events:
            self.fetch_news()
        
        current_time = datetime.now()
        
        for event in self.events:
            if event.impact in [NewsImpact.HIGH, NewsImpact.MEDIUM]:
                if self.is_gold_impacting(event):
                    blackout_minutes = self.get_blackout_minutes(event)
                    blackout_start = event.datetime - timedelta(minutes=blackout_minutes)
                    
                    if blackout_start > current_time:
                        return blackout_start, event
        
        return None
    
    def print_today_schedule(self):
        """Print today's relevant news schedule"""
        
        if not self.events:
            self.fetch_news()
        
        today = datetime.now().date()
        
        print("\n" + "=" * 60)
        print("📅 TODAY'S GOLD-IMPACTING NEWS")
        print("=" * 60)
        
        found = False
        for event in self.events:
            if event.datetime.date() == today:
                if self.is_gold_impacting(event):
                    found = True
                    impact_emoji = "🔴" if event.impact == NewsImpact.HIGH else "🟠"
                    print(f"{impact_emoji} {event.datetime.strftime('%H:%M')} | {event.title}")
        
        if not found:
            print("✅ No major gold-impacting news today")
        
        print("=" * 60 + "\n")


class SessionFilter:
    """
    Filters trades based on trading session.
    
    Only allows trading during London-NY overlap.
    
    Usage:
        filter = SessionFilter()
        is_valid, reason = filter.is_valid_session()
    """
    
    def __init__(self, config: dict = None):
        """
        Initialize Session Filter.
        
        Args:
            config: Configuration dictionary
        """
        self.config = config or {
            "session_start_hour": 8,   # 08:00 GMT (London Open)
            "session_end_hour": 21,    # 21:00 GMT (NY Close)
            "no_trade_last_hour": True,
            "timezone": "GMT"
        }
    
    def is_valid_session(self) -> Tuple[bool, str]:
        """
        Check if current time is within trading session.
        
        Returns:
            Tuple of (is_valid, reason)
        """
        
        current_hour = datetime.utcnow().hour
        
        start = self.config["session_start_hour"]
        end = self.config["session_end_hour"]
        
        # Before session
        if current_hour < start:
            return False, f"Before session (starts at {start}:00 GMT)"
        
        # After session
        if current_hour >= end:
            return False, f"After session (ended at {end}:00 GMT)"
        
        # Last hour restriction
        if self.config["no_trade_last_hour"] and current_hour >= (end - 1):
            return False, "Last hour of session - no new trades"
        
        return True, "Session active"
    
    def get_session_info(self) -> dict:
        """
        Get current session information.
        
        Returns:
            Session info dictionary
        """
        
        current_hour = datetime.utcnow().hour
        is_valid, reason = self.is_valid_session()
        
        return {
            "current_hour_gmt": current_hour,
            "session_start": self.config["session_start_hour"],
            "session_end": self.config["session_end_hour"],
            "is_valid": is_valid,
            "reason": reason
        }
    
    def time_until_session_start(self) -> Optional[timedelta]:
        """
        Get time until session starts.
        
        Returns:
            timedelta or None if session is active
        """
        
        now = datetime.utcnow()
        start_hour = self.config["session_start_hour"]
        
        if now.hour >= start_hour:
            return None
        
        session_start = now.replace(hour=start_hour, minute=0, second=0, microsecond=0)
        return session_start - now
    
    def time_until_session_end(self) -> Optional[timedelta]:
        """
        Get time until session ends.
        
        Returns:
            timedelta or None if session is not active
        """
        
        now = datetime.utcnow()
        end_hour = self.config["session_end_hour"]
        
        if now.hour >= end_hour or now.hour < self.config["session_start_hour"]:
            return None
        
        session_end = now.replace(hour=end_hour, minute=0, second=0, microsecond=0)
        return session_end - now


class TradeFilter:
    """
    Combines all filters into a single check.
    
    Usage:
        filter = TradeFilter()
        filter.initialize()
        can_trade, reason = filter.can_trade()
    """
    
    def __init__(self):
        """Initialize Trade Filter with all sub-filters"""
        self.news_filter = NewsFilter()
        self.session_filter = SessionFilter()
    
    def can_trade(self) -> Tuple[bool, str]:
        """
        Master filter check.
        
        Returns:
            Tuple of (can_trade, reason)
        """
        
        # Check session first
        session_valid, session_reason = self.session_filter.is_valid_session()
        if not session_valid:
            return False, f"Session: {session_reason}"
        
        # Check news blackout
        is_blackout, event = self.news_filter.is_blackout_active()
        if is_blackout:
            return False, f"News Blackout: {event.title} @ {event.datetime.strftime('%H:%M')}"
        
        return True, "All filters passed"
    
    def initialize(self):
        """Initialize filters (call at startup and daily)"""
        self.news_filter.fetch_news()
        self.news_filter.print_today_schedule()
    
    def get_status(self) -> dict:
        """
        Get combined filter status.
        
        Returns:
            Status dictionary
        """
        
        session_info = self.session_filter.get_session_info()
        is_blackout, blocking_event = self.news_filter.is_blackout_active()
        upcoming = self.news_filter.get_upcoming_events(4)
        
        return {
            "session": session_info,
            "news_blackout": is_blackout,
            "blocking_event": blocking_event.title if blocking_event else None,
            "upcoming_events": len(upcoming),
            "can_trade": self.can_trade()[0]
        }


# === STANDALONE TESTS ===

def test_news_filter():
    """Test the news filter"""
    
    print("\n" + "=" * 60)
    print("TESTING NEWS FILTER")
    print("=" * 60)
    
    news_filter = NewsFilter()
    
    # Fetch news
    events = news_filter.fetch_news()
    print(f"\nTotal events fetched: {len(events)}")
    
    # Print today's schedule
    news_filter.print_today_schedule()
    
    # Check blackout
    is_blackout, event = news_filter.is_blackout_active()
    if is_blackout:
        print(f"🚫 BLACKOUT ACTIVE: {event.title}")
    else:
        print("✅ No blackout currently active")
    
    # Get upcoming events
    upcoming = news_filter.get_upcoming_events(24)
    print(f"\n📋 Upcoming events (24h): {len(upcoming)}")
    for e in upcoming:
        print(f"   - {e.datetime.strftime('%H:%M')} | {e.impact.value.upper()} | {e.title}")
    
    # Get next blackout
    next_blackout = news_filter.get_next_blackout()
    if next_blackout:
        blackout_time, event = next_blackout
        print(f"\n⏰ Next blackout: {blackout_time.strftime('%Y-%m-%d %H:%M')} ({event.title})")


def test_session_filter():
    """Test the session filter"""
    
    print("\n" + "=" * 60)
    print("TESTING SESSION FILTER")
    print("=" * 60)
    
    session_filter = SessionFilter()
    
    info = session_filter.get_session_info()
    print(f"\nCurrent GMT Hour: {info['current_hour_gmt']}")
    print(f"Session: {info['session_start']}:00 - {info['session_end']}:00 GMT")
    print(f"Is Valid: {info['is_valid']}")
    print(f"Reason: {info['reason']}")


def test_combined_filter():
    """Test the combined trade filter"""
    
    print("\n" + "=" * 60)
    print("TESTING COMBINED FILTER")
    print("=" * 60)
    
    trade_filter = TradeFilter()
    trade_filter.initialize()
    
    can_trade, reason = trade_filter.can_trade()
    
    if can_trade:
        print(f"\n✅ TRADING ALLOWED: {reason}")
    else:
        print(f"\n🚫 TRADING BLOCKED: {reason}")
    
    # Get status
    status = trade_filter.get_status()
    print(f"\nFilter Status: {status}")


if __name__ == "__main__":
    test_news_filter()
    test_session_filter()
    test_combined_filter()
