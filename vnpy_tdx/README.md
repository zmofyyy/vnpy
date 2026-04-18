# vnpy_tdx - TDX Datafeed for vn.py

TDX (通达信) datafeed integration for vn.py quantitative trading framework.

## Features

- Real-time market data subscription (via separate gateway mechanism)
- Historical bar data (daily, minute)
- Historical tick data (limited availability)
- Stock/fund list retrieval
- Support for A-shares, futures, and other Chinese markets

## Installation

### Prerequisites

- Python >= 3.10
- vn.py >= 3.0.0

### Install from source

```bash
pip install pytdx>=1.72
cd vnpy_tdx
pip install -e .
```

## Configuration

In your vn.py global configuration (`~/.vntrader/vt_setting.json`), set:

```json
{
  "datafeed.name": "tdx",
  "datafeed.server": "119.147.212.81",
  "datafeed.port": 7709,
  "datafeed.ex_server": "119.147.212.81",
  "datafeed.ex_port": 7727
}
```

### Server Options

- Default server: `119.147.212.81:7709` (A-shares)
- Extended server: `119.147.212.81:7727` (futures and other markets)

You can find other public TDX servers online if the default one is unavailable.

## Usage

### Initialize Datafeed

```python
from vnpy.trader.datafeed import get_datafeed

datafeed = get_datafeed()
if datafeed.init():
    print("TDX datafeed initialized successfully")
```

### Query Historical Data

```python
from datetime import datetime
from vnpy.trader.object import HistoryRequest
from vnpy.trader.constant import Exchange, Interval

req = HistoryRequest(
    symbol="000001",
    exchange=Exchange.SZSE,
    interval=Interval.DAILY,
    start=datetime(2024, 1, 1),
    end=datetime(2024, 12, 31)
)

bars = datafeed.query_bar_history(req)
print(f"Retrieved {len(bars)} bars")
```

### Get Stock List

```python
from vnpy_tdx import TdxDatafeed

tdx = TdxDatafeed()
if tdx.init():
    stocks = tdx.get_stock_list(Exchange.SZSE)
    print(f"Found {len(stocks)} stocks in SZSE")
```

## API Reference

### `TdxDatafeed` Class

#### `init(output: Callable = print) -> bool`
Initialize connection to TDX server.

#### `query_bar_history(req: HistoryRequest, output: Callable = print) -> List[BarData]`
Query historical bar data.

#### `query_tick_history(req: HistoryRequest, output: Callable = print) -> List[TickData]`
Query historical tick data (limited).

#### `get_stock_list(exchange: Exchange) -> List[dict]`
Get list of securities for given exchange.

#### `close()`
Close TDX connection.

## Supported Markets

| Exchange | Market | Support |
|----------|--------|---------|
| SSE (上海证券交易所) | A-shares | ✅ |
| SZSE (深圳证券交易所) | A-shares | ✅ |
| BSE (北京证券交易所) | A-shares | ✅ |
| CFFEX (中金所) | Financial futures | ✅ |
| SHFE (上期所) | Commodity futures | ✅ |
| DCE (大商所) | Commodity futures | ✅ |
| CZCE (郑商所) | Commodity futures | ✅ |
| INE (上能源) | Energy futures | ✅ |
| GFEX (广期所) | Futures | ✅ |

## Limitations

1. **Historical tick data**: TDX may not provide extensive historical tick data. Real-time tick data is available through other mechanisms.
2. **Rate limits**: TDX servers may have rate limits. Implement appropriate throttling in production.
3. **Server availability**: Public TDX servers may be unstable. Consider using local TDX installation for better reliability.
4. **Data completeness**: Some securities or time periods may have missing data.

## Development

### Running Tests

```bash
pytest tests/
```

### Code Style

Follow PEP 8 and vn.py coding conventions.

## License

MIT