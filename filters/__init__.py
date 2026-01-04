"""
Filters module for the XAUUSD Trading Bot
"""

from .news_filter import NewsFilter, SessionFilter, TradeFilter, NewsImpact, NewsEvent

__all__ = [
    'NewsFilter',
    'SessionFilter', 
    'TradeFilter',
    'NewsImpact',
    'NewsEvent'
]
