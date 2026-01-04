"""
Test Runner
===========

Run tests on individual components without MT5 connection.

Usage:
    python test_components.py              # Run all tests
    python test_components.py --module X   # Run specific module test
"""

import sys
import argparse


def test_logger():
    """Test the logger module"""
    print("\n" + "=" * 50)
    print("TESTING LOGGER")
    print("=" * 50)
    
    from utils.logger import get_logger, TradeLog
    from datetime import datetime
    
    logger = get_logger()
    
    # Test basic logging
    logger.log_info("Test info message")
    logger.log_warning("Test warning message")
    logger.log_error("Test error message")
    
    # Test trade logging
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
    
    print("\n✅ Logger test passed")
    return True


def test_encryption():
    """Test the encryption module"""
    print("\n" + "=" * 50)
    print("TESTING ENCRYPTION")
    print("=" * 50)
    
    try:
        from utils.encryption import CredentialManager, CRYPTO_AVAILABLE
        
        if not CRYPTO_AVAILABLE:
            print("⚠ cryptography package not installed")
            return False
        
        manager = CredentialManager()
        
        # Test encrypt/decrypt
        original = "TestPassword123!"
        encrypted = manager.encrypt(original)
        decrypted = manager.decrypt(encrypted)
        
        print(f"Original:  {original}")
        print(f"Encrypted: {encrypted[:40]}...")
        print(f"Decrypted: {decrypted}")
        
        assert original == decrypted, "Encryption/decryption mismatch!"
        
        print("\n✅ Encryption test passed")
        return True
        
    except Exception as e:
        print(f"\n❌ Encryption test failed: {e}")
        return False


def test_humanizer():
    """Test the humanization functions"""
    print("\n" + "=" * 50)
    print("TESTING HUMANIZER")
    print("=" * 50)
    
    from core.trade_executor import HumanizedExecutor
    
    executor = HumanizedExecutor()
    
    # Test randomization
    print("\nEntry delays (5 samples):")
    for i in range(5):
        print(f"  {executor.get_entry_delay()}s")
    
    print("\nLot size variations (base=0.10):")
    for i in range(5):
        print(f"  {executor.randomize_lot(0.10)}")
    
    print("\nSL variations (base=2650.00, BUY):")
    for i in range(5):
        print(f"  {executor.randomize_sl(2650.00, 'BUY'):.2f}")
    
    print("\nSkip trade probability (10 samples):")
    skips = sum(1 for _ in range(10) if executor.should_skip_trade())
    print(f"  Skipped: {skips}/10")
    
    # Test lot size calculation
    print("\nLot size calculation:")
    balance = 100000
    risk = 1.0
    sl_distance = 5.0
    lot = executor.calculate_lot_size(balance, risk, sl_distance)
    print(f"  Balance: ${balance:,}")
    print(f"  Risk: {risk}%")
    print(f"  SL Distance: ${sl_distance}")
    print(f"  Calculated Lot: {lot}")
    
    print("\n✅ Humanizer test passed")
    return True


def test_news_filter():
    """Test the news filter (requires internet)"""
    print("\n" + "=" * 50)
    print("TESTING NEWS FILTER")
    print("=" * 50)
    
    try:
        from filters.news_filter import NewsFilter, SessionFilter, TradeFilter
        
        # Test session filter
        print("\nSession Filter:")
        session = SessionFilter()
        info = session.get_session_info()
        print(f"  Current Hour (GMT): {info['current_hour_gmt']}")
        print(f"  Session: {info['session_start']}:00 - {info['session_end']}:00")
        print(f"  Valid: {info['is_valid']}")
        print(f"  Reason: {info['reason']}")
        
        # Test news filter (may fail without internet)
        print("\nNews Filter:")
        news = NewsFilter()
        
        try:
            events = news.fetch_news()
            print(f"  Events fetched: {len(events)}")
            
            is_blackout, event = news.is_blackout_active()
            print(f"  Blackout active: {is_blackout}")
            
            upcoming = news.get_upcoming_events(24)
            print(f"  Upcoming (24h): {len(upcoming)}")
            
        except Exception as e:
            print(f"  ⚠ Could not fetch news (offline?): {e}")
        
        print("\n✅ News filter test passed")
        return True
        
    except Exception as e:
        print(f"\n❌ News filter test failed: {e}")
        return False


def test_config():
    """Test configuration loading"""
    print("\n" + "=" * 50)
    print("TESTING CONFIGURATION")
    print("=" * 50)
    
    import json
    import os
    
    config_path = "config/settings.json"
    
    if not os.path.exists(config_path):
        print(f"  ⚠ Config file not found: {config_path}")
        return False
    
    with open(config_path, "r") as f:
        config = json.load(f)
    
    print(f"\nStrategy:")
    print(f"  Symbol: {config['strategy']['symbol']}")
    print(f"  Timeframe: {config['strategy']['timeframe']}")
    print(f"  Breakout Buffer: ${config['strategy']['breakout_buffer']}")
    
    print(f"\nSession:")
    print(f"  Start: {config['session']['start_hour_gmt']}:00 GMT")
    print(f"  End: {config['session']['end_hour_gmt']}:00 GMT")
    
    print(f"\nRisk:")
    print(f"  Max Daily Loss: {config['risk']['max_daily_loss_percent']}%")
    print(f"  Max Trades/Day: {config['risk']['max_trades_per_day']}")
    
    print("\n✅ Configuration test passed")
    return True


def run_all_tests():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("XAUUSD BOT - COMPONENT TESTS")
    print("=" * 60)
    
    results = {}
    
    # Tests that don't require MT5
    results["Config"] = test_config()
    results["Logger"] = test_logger()
    results["Encryption"] = test_encryption()
    results["Humanizer"] = test_humanizer()
    results["News Filter"] = test_news_filter()
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    passed = 0
    failed = 0
    
    for name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {name}: {status}")
        if result:
            passed += 1
        else:
            failed += 1
    
    print(f"\nTotal: {passed} passed, {failed} failed")
    
    return failed == 0


def main():
    parser = argparse.ArgumentParser(description="Test bot components")
    parser.add_argument("--module", choices=["logger", "encryption", "humanizer", "news", "config"],
                        help="Test specific module")
    args = parser.parse_args()
    
    if args.module:
        if args.module == "logger":
            test_logger()
        elif args.module == "encryption":
            test_encryption()
        elif args.module == "humanizer":
            test_humanizer()
        elif args.module == "news":
            test_news_filter()
        elif args.module == "config":
            test_config()
    else:
        success = run_all_tests()
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
