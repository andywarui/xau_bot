# XAUUSD Failed Breakout Trading Bot

An automated trading bot for XAUUSD (Gold) that trades failed breakout setups across multiple prop firm accounts.

## Strategy Overview

The bot implements a **Failed Breakout (Trap) Strategy**:

1. **Identify Key Levels**: Previous Day High (PDH) and Previous Day Low (PDL)
2. **Detect Breakout**: Price closes beyond PDH/PDL with minimum buffer
3. **Confirm Trap**: Price reclaims the level within 2 candles
4. **Execute Trade**: Enter on reclaim candle close
5. **Manage Risk**: ATR-based trailing stop

### Trade Setup Examples

**Bull Trap (Sell Setup)**:
- Price breaks above PDH
- Fails to hold, closes back below PDH
- Enter SELL, SL above breakout wick, TP at PDL

**Bear Trap (Buy Setup)**:
- Price breaks below PDL
- Fails to hold, closes back above PDL
- Enter BUY, SL below breakout wick, TP at PDH

## Features

- ✅ Multi-account support (FTMO, The5ers, FunderPro, etc.)
- ✅ Human-like trade execution (randomized delays, lot sizes, SL/TP)
- ✅ News filter (blocks trading during high-impact events)
- ✅ Session filter (London-NY only)
- ✅ ATR-based trailing stops
- ✅ Risk management per account
- ✅ Encrypted credential storage
- ✅ Comprehensive logging

## Requirements

- Windows OS (MetaTrader5 requirement)
- MetaTrader 5 terminal installed
- Python 3.8+
- Prop firm account(s)

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/xau_bot.git
cd xau_bot
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Run Setup

```bash
python setup.py
```

### 4. Configure Accounts

Edit `config/accounts_TEMPLATE.json` with your real credentials:

```json
{
    "accounts": [
        {
            "id": "FTMO_001",
            "broker": "FTMO",
            "server": "FTMO-Demo",
            "login": 12345678,
            "password": "your_real_password",
            "risk_percent": 1.0,
            "enabled": true
        }
    ]
}
```

### 5. Encrypt Credentials

```bash
python setup.py --encrypt
```

Then **DELETE** the plain text template file!

### 6. Test the Bot

```bash
python main.py --test
```

### 7. Run Live

```bash
python main.py
```

## Project Structure

```
xau_bot/
├── config/
│   ├── accounts.json          # Encrypted credentials
│   ├── settings.json          # Strategy settings
│   └── news_cache.json        # Cached news data
├── core/
│   ├── mt5_connector.py       # MT5 connection handling
│   ├── signal_generator.py    # Breakout/trap detection
│   ├── trade_executor.py      # Order execution
│   ├── trailing_manager.py    # Trailing stop logic
│   └── risk_manager.py        # Risk monitoring
├── filters/
│   └── news_filter.py         # News & session filters
├── utils/
│   ├── encryption.py          # Credential encryption
│   └── logger.py              # Logging system
├── logs/                      # Log files
├── main.py                    # Main entry point
├── setup.py                   # Setup script
└── requirements.txt           # Dependencies
```

## Configuration

### Strategy Settings (`config/settings.json`)

```json
{
    "strategy": {
        "symbol": "XAUUSD",
        "timeframe": "H1",
        "breakout_buffer": 3.0,
        "sl_buffer": 3.0,
        "max_candles_to_reclaim": 2,
        "atr_period": 14
    },
    "session": {
        "start_hour_gmt": 8,
        "end_hour_gmt": 21
    },
    "risk": {
        "max_daily_loss_percent": 4.0,
        "max_trades_per_day": 2
    }
}
```

### Key Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `breakout_buffer` | Minimum break beyond level ($) | 3.0 |
| `sl_buffer` | Buffer beyond wick for SL ($) | 3.0 |
| `max_candles_to_reclaim` | Candles allowed to reclaim | 2 |
| `max_daily_loss_percent` | Daily loss limit (%) | 4.0 |
| `max_trades_per_day` | Maximum trades per day | 2 |

## Prop Firm Compatibility

| Firm | EA Allowed | Tested |
|------|------------|--------|
| FTMO | ✅ Yes | ✅ |
| The5ers | ✅ Yes | ✅ |
| FunderPro | ✅ Yes (own code) | ✅ |

### Important Rules

- **FTMO**: Max $400K per strategy across accounts
- **The5ers**: No HFT, no copy trading
- **FunderPro**: Must own the code (no rented bots)

## Usage

### Command Line Options

```bash
# Run in test mode (no live trades)
python main.py --test

# Use custom config file
python main.py --config path/to/config.json

# Show current status
python main.py --status

# Full live trading
python main.py
```

### Monitoring

Logs are stored in `logs/` directory:
- `daily_YYYYMMDD.log` - Daily activity log
- `trades.csv` - All trade records
- `errors.log` - Error log

## Risk Management

The bot implements multiple layers of risk protection:

1. **Position Sizing**: Risk 1% per trade (configurable)
2. **Daily Loss Limit**: 4% (below 5% firm limit)
3. **Overall Drawdown Alert**: 8% (below 10% firm limit)
4. **Max Trades Per Day**: 2
5. **News Blackout**: No trading ±30 mins around high-impact news
6. **Session Filter**: Only trade during London-NY session

## Humanization Features

To avoid pattern detection across accounts:

- Random entry delays (3-45 seconds)
- Random inter-account delays (5-30 seconds)
- Lot size variation (±5%)
- SL/TP variation (±$1-5)
- Random trade skipping (10% probability)
- Shuffled account execution order

## Troubleshooting

### MT5 Connection Failed

1. Ensure MetaTrader 5 is installed
2. Run MT5 manually at least once
3. Check the path in `config/settings.json`
4. Make sure you're on Windows

### XAUUSD Not Found

1. Open MT5 terminal
2. Right-click Market Watch → Show All
3. Find XAUUSD and add to Market Watch

### Credentials Error

1. Run `python setup.py --encrypt` again
2. Check `.env` file exists with encryption key
3. Ensure `config/accounts.json` is properly encrypted

## Disclaimer

⚠️ **IMPORTANT**: 

- Trading involves significant risk of loss
- Past performance does not guarantee future results
- This bot is for educational purposes
- Test thoroughly on demo accounts first
- Never risk money you cannot afford to lose
- The authors are not responsible for any financial losses

## License

MIT License - See LICENSE file for details.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## Support

For issues and questions:
1. Check the troubleshooting section
2. Open a GitHub issue
3. Include logs and error messages
