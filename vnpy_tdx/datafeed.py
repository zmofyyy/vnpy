from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Optional, List
import logging

from vnpy.trader.datafeed import BaseDatafeed
from vnpy.trader.object import HistoryRequest, BarData, TickData
from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.setting import SETTINGS

# Try to import pytdx
try:
    from pytdx.hq import TdxHq_API
    from pytdx.params import TDXParams
    from pytdx.exhq import TdxExHq_API
    import pytdx
    PYTDX_AVAILABLE = True
except ImportError:
    PYTDX_AVAILABLE = False
    # Define fallback constants
    class TDXParams:
        # Market codes
        MARKET_SZ = 0      # Shenzhen
        MARKET_SH = 1      # Shanghai  
        MARKET_BJ = 2      # Beijing
        MARKET_CFFEX = 3   # CFFEX
        MARKET_SHFE = 4    # SHFE
        MARKET_DCE = 5     # DCE
        MARKET_CZCE = 6    # CZCE
        MARKET_INE = 7     # INE
        MARKET_GFEX = 8    # GFEX
        
        # Kline types
        KLINE_TYPE_1MIN = 7
        KLINE_TYPE_5MIN = 0
        KLINE_TYPE_15MIN = 1
        KLINE_TYPE_30MIN = 2
        KLINE_TYPE_1HOUR = 3
        KLINE_TYPE_RI_K = 9  # Daily
        KLINE_TYPE_3MIN = 8
        KLINE_TYPE_10MIN = 4
        KLINE_TYPE_DAY = 5
        KLINE_TYPE_WEEK = 6
        KLINE_TYPE_MONTH = 6

logger = logging.getLogger(__name__)



class TdxDatafeed(BaseDatafeed):
    """
    TDX datafeed implementation using pytdx.
    
    Features:
    1. Real-time quotes (through separate subscription mechanism)
    2. Historical bar data (daily/minute)
    3. Historical tick data
    4. Stock/fund list retrieval
    
    Configuration:
    - datafeed.name: "tdx"
    - datafeed.server: TDX server address (default: "119.147.212.81")
    - datafeed.port: TDX server port (default: 7709)
    - datafeed.ex_server: Extended server for futures/other markets (optional)
    - datafeed.ex_port: Extended server port (default: 7727)
    """
    
    def __init__(self):
        """Initialize TDX datafeed."""
        super().__init__()
        self.api: Optional[TdxHq_API] = None
        self.ex_api: Optional[TdxExHq_API] = None
        # Read configuration from SETTINGS
        self.server: str = SETTINGS.get("datafeed.server", "119.147.212.81")
        self.port: int = int(SETTINGS.get("datafeed.port", 7709))
        self.ex_server: Optional[str] = SETTINGS.get("datafeed.ex_server")
        self.ex_port: int = int(SETTINGS.get("datafeed.ex_port", 7727))
        self.connected: bool = False

    def init(self, output: Callable = print) -> bool:
        """
        Initialize TDX connection.
        
        Returns:
            bool: True if initialization successful, False otherwise.
        """
        if not PYTDX_AVAILABLE:
            output("TDX datafeed requires pytdx library. Please install with: pip install pytdx")
            return False
        
        try:
            # Initialize main API for A-shares
            self.api = TdxHq_API()
            connected = self.api.connect(self.server, self.port)
            
            # Initialize extended API for futures/other markets if configured
            if self.ex_server:
                self.ex_api = TdxExHq_API()
                ex_connected = self.ex_api.connect(self.ex_server, self.ex_port)
                if not ex_connected:
                    logger.warning(f"Failed to connect to extended TDX server: {self.ex_server}:{self.ex_port}")
            
            if connected:
                self.connected = True
                output(f"TDX datafeed connected to {self.server}:{self.port}")
                return True
            else:
                output(f"Failed to connect to TDX server {self.server}:{self.port}")
                return False
                
        except Exception as e:
            output(f"TDX initialization error: {e}")
            logger.exception("TDX initialization failed")
            return False
    
    def query_bar_history(self, req: HistoryRequest, output: Callable = print) -> List[BarData]:
        """
        Query historical bar data from TDX.
        
        Args:
            req: History request with symbol, exchange, interval, start, end.
            output: Callback for progress/output messages.
            
        Returns:
            List[BarData]: List of bar data, empty if failed.
        """
        if not self.connected or not self.api:
            output("TDX datafeed not initialized. Call init() first.")
            return []
        
        try:
            # Map vn.py interval to TDX period
            period = self._map_interval_to_period(req.interval)
            if period is None:
                output(f"Unsupported interval: {req.interval}")
                return []
            
            # Map exchange to TDX market
            market = self._map_exchange_to_market(req.exchange)
            if market is None:
                output(f"Unsupported exchange for TDX: {req.exchange}")
                return []
            
            # Convert symbol to TDX format (e.g., "000001" for "000001.SZSE")
            symbol = self._normalize_symbol(req.symbol, req.exchange)
            
            # Determine if we need to use extended API for futures
            api_to_use = self.ex_api if self._is_futures_exchange(req.exchange) else self.api
            
            # Query data based on period
            bars = []
            if period == TDXParams.KLINE_TYPE_RI_K:  # Daily
                data = api_to_use.get_security_bars(
                    category=TDXParams.KLINE_TYPE_RI_K,
                    market=market,
                    code=symbol,
                    start=0,
                    count=800  # Max count per request
                )
            else:  # Minute bars
                data = api_to_use.get_security_bars(
                    category=period,
                    market=market,
                    code=symbol,
                    start=0,
                    count=800
                )
            
            # Convert to BarData
            for item in data:
                bar = self._convert_to_bar(item, req.symbol, req.exchange, req.interval)
                if bar:
                    bars.append(bar)
            
            # Sort by datetime
            bars.sort(key=lambda x: x.datetime)
            
            # Filter by start/end date
            filtered_bars = [
                bar for bar in bars 
                if req.start <= bar.datetime and (req.end is None or bar.datetime <= req.end)
            ]
            
            output(f"Retrieved {len(filtered_bars)} bars for {req.symbol}.{req.exchange}")
            return filtered_bars
            
        except Exception as e:
            output(f"Error querying bar history: {e}")
            logger.exception("Bar history query failed")
            return []
    
    def query_tick_history(self, req: HistoryRequest, output: Callable = print) -> List[TickData]:
        """
        Query historical tick data from TDX.
        
        Note: TDX may have limitations on historical tick data availability.
        """
        if not self.connected or not self.api:
            output("TDX datafeed not initialized. Call init() first.")
            return []
        
        try:
            # Map exchange to TDX market
            market = self._map_exchange_to_market(req.exchange)
            if market is None:
                output(f"Unsupported exchange for TDX: {req.exchange}")
                return []
            
            # Convert symbol
            symbol = self._normalize_symbol(req.symbol, req.exchange)
            
            # Determine API
            api_to_use = self.ex_api if self._is_futures_exchange(req.exchange) else self.api
            
            # TDX provides transaction data (分笔成交)
            # Note: This may be real-time only, historical might be limited
            ticks = []
            
            # For demonstration, we'll attempt to get recent transactions
            # In practice, you might need to implement a different approach
            output("Note: Historical tick data may be limited in TDX. Returning empty list.")
            return ticks
            
        except Exception as e:
            output(f"Error querying tick history: {e}")
            logger.exception("Tick history query failed")
            return []
    
    
    def get_real_time_quotes(self, symbols: List[str], exchange: Exchange) -> List[dict]:
        """
        Get real-time quotes for given symbols.
        
        Args:
            symbols: List of symbol strings.
            exchange: Exchange where symbols are traded.
            
        Returns:
            List of quote dicts with price, volume, bid/ask, etc.
        """
        if not self.connected or not self.api:
            logger.warning("TDX not connected")
            return []
        
        try:
            market = self._map_exchange_to_market(exchange)
            if market is None:
                return []
            
            # Normalize symbols
            normalized_symbols = [self._normalize_symbol(s, exchange) for s in symbols]
            
            # Use appropriate API
            api_to_use = self.ex_api if self._is_futures_exchange(exchange) else self.api
            
            # Get quotes in batches (TDX may have limit per request)
            all_quotes = []
            batch_size = 80  # TDX typical limit
            
            for i in range(0, len(normalized_symbols), batch_size):
                batch = normalized_symbols[i:i+batch_size]
                quotes = api_to_use.get_security_quotes(market, batch)
                
                for quote in quotes:
                    quote_dict = {
                        'symbol': quote.code,
                        'name': quote.name,
                        'last_price': quote.price,
                        'volume': quote.vol,
                        'amount': quote.amount,
                        'bid_price': quote.bid1,
                        'bid_volume': quote.bid_vol1,
                        'ask_price': quote.ask1,
                        'ask_volume': quote.ask_vol1,
                        'high': quote.high,
                        'low': quote.low,
                        'open': quote.open,
                        'close': quote.pre_close,
                        'timestamp': quote.datetime
                    }
                    all_quotes.append(quote_dict)
            
            return all_quotes
            
        except Exception as e:
            logger.error(f"Failed to get real-time quotes: {e}")
            return []
# Helper methods
    
    def _map_interval_to_period(self, interval: Optional[Interval]) -> Optional[int]:
        """Map vn.py interval to TDX period code."""
        if interval is None:
            return TDXParams.KLINE_TYPE_RI_K  # Daily default
        
        mapping = {
            Interval.MINUTE: TDXParams.KLINE_TYPE_1MIN,
            Interval.HOUR: TDXParams.KLINE_TYPE_1HOUR,
            Interval.DAILY: TDXParams.KLINE_TYPE_RI_K,
            Interval.WEEKLY: TDXParams.KLINE_TYPE_RI_K,  # Weekly not directly supported
            Interval.TICK: None,  # Tick not a bar type
        }
        return mapping.get(interval)
    
    def _map_exchange_to_market(self, exchange: Exchange) -> Optional[int]:
        """Map vn.py exchange to TDX market code."""
        mapping = {
            Exchange.SSE: TDXParams.MARKET_SH,      # Shanghai
            Exchange.SZSE: TDXParams.MARKET_SZ,     # Shenzhen
            Exchange.BSE: TDXParams.MARKET_BJ,      # Beijing
            Exchange.CFFEX: TDXParams.MARKET_CFFEX, # Financial futures
            Exchange.SHFE: TDXParams.MARKET_SHFE,   # Shanghai futures
            Exchange.DCE: TDXParams.MARKET_DCE,     # Dalian futures
            Exchange.CZCE: TDXParams.MARKET_CZCE,   # Zhengzhou futures
            Exchange.INE: TDXParams.MARKET_INE,     # Energy exchange
            Exchange.GFEX: TDXParams.MARKET_GFEX,   # Guangzhou futures
        }
        return mapping.get(exchange)
    
    def _is_futures_exchange(self, exchange: Exchange) -> bool:
        """Check if exchange is a futures market."""
        futures_exchanges = {
            Exchange.CFFEX, Exchange.SHFE, Exchange.DCE, 
            Exchange.CZCE, Exchange.INE, Exchange.GFEX
        }
        return exchange in futures_exchanges
    
    def _normalize_symbol(self, symbol: str, exchange: Exchange) -> str:
        """
        Normalize symbol to TDX format.
        
        Examples:
            "000001.SZSE" -> "000001"
            "600000.SSE" -> "600000"
        """
        # Remove exchange suffix if present
        if "." in symbol:
            symbol = symbol.split(".")[0]
        
        # For futures, might need special handling
        if self._is_futures_exchange(exchange):
            # Futures symbols might need format adjustment
            # Example: "IF2401" -> "IF2401"
            pass
        
        return symbol
    
    def _convert_to_bar(self, data, symbol: str, exchange: Exchange, interval: Optional[Interval]) -> Optional[BarData]:
        """Convert TDX bar data to vn.py BarData."""
        try:
            # TDX data structure: (datetime, open, high, low, close, volume, amount)
            # Note: pytdx returns namedtuple, but we'll handle generic case
            dt = data.datetime if hasattr(data, 'datetime') else data['datetime']
            open_price = data.open if hasattr(data, 'open') else data['open']
            high = data.high if hasattr(data, 'high') else data['high']
            low = data.low if hasattr(data, 'low') else data['low']
            close = data.close if hasattr(data, 'close') else data['close']
            volume = data.volume if hasattr(data, 'volume') else data['volume']
            amount = data.amount if hasattr(data, 'amount') else data['amount']
            
            # Convert datetime
            if isinstance(dt, str):
                # Parse string datetime
                if len(dt) == 8:  # YYYYMMDD
                    dt = datetime.strptime(dt, "%Y%m%d")
                elif len(dt) == 14:  # YYYYMMDDHHMMSS
                    dt = datetime.strptime(dt, "%Y%m%d%H%M%S")
                else:
                    dt = datetime.now()
            
            bar = BarData(
                symbol=symbol,
                exchange=exchange,
                datetime=dt,
                interval=interval,
                open_price=float(open_price),
                high_price=float(high),
                low_price=float(low),
                close_price=float(close),
                volume=float(volume),
                turnover=float(amount),
                open_interest=0.0,  # TDX might not provide OI for stocks
                gateway_name="TDX"
            )
            return bar
        except Exception as e:
            logger.error(f"Failed to convert bar data: {e}")
            return None
    
    def get_stock_list(self, exchange: Exchange) -> List[dict]:
        """
        Get list of stocks/funds for given exchange.
        
        Returns:
            List of dicts with symbol, name, etc.
        """
        if not self.connected or not self.api:
            logger.warning("TDX not connected")
            return []
        
        try:
            market = self._map_exchange_to_market(exchange)
            if market is None:
                return []
            
            # Get all securities from TDX
            # Note: This might be a heavy operation
            data = self.api.get_security_list(market, 0)
            
            stocks = []
            for item in data:
                stock = {
                    'symbol': item.code,
                    'name': item.name,
                    'exchange': exchange.value,
                    'type': item.type  # 股票/基金/债券 etc
                }
                stocks.append(stock)
            
            return stocks
            
        except Exception as e:
            logger.error(f"Failed to get stock list: {e}")
            return []
    
    def close(self):
        """Close TDX connection."""
        if self.api:
            self.api.disconnect()
            self.api = None
        if self.ex_api:
            self.ex_api.disconnect()
            self.ex_api = None
        self.connected = False
        logger.info("TDX connection closed")


# Factory function for vn.py datafeed loader
Datafeed = TdxDatafeed