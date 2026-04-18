"""
Tests for vnpy_tdx datafeed module.
"""

import unittest
from unittest.mock import Mock, patch
from datetime import datetime

from vnpy.trader.object import HistoryRequest
from vnpy.trader.constant import Exchange, Interval

from vnpy_tdx import TdxDatafeed


class TestTdxDatafeed(unittest.TestCase):
    """Test cases for TdxDatafeed."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.datafeed = TdxDatafeed()
        
    def test_init_without_pytdx(self):
        """Test initialization without pytdx installed."""
        with patch.dict('sys.modules', {'pytdx': None}):
            datafeed = TdxDatafeed()
            result = datafeed.init()
            self.assertFalse(result)
    
    def test_map_exchange_to_market(self):
        """Test exchange to market mapping."""
        # Test supported exchanges
        self.assertEqual(
            self.datafeed._map_exchange_to_market(Exchange.SSE),
            1  # TDXParams.MARKET_SH
        )
        self.assertEqual(
            self.datafeed._map_exchange_to_market(Exchange.SZSE),
            0  # TDXParams.MARKET_SZ
        )
        
        # Test unsupported exchange
        self.assertIsNone(
            self.datafeed._map_exchange_to_market(Exchange.NYSE)
        )
    
    def test_map_interval_to_period(self):
        """Test interval to period mapping."""
        # Test daily interval
        self.assertEqual(
            self.datafeed._map_interval_to_period(Interval.DAILY),
            9
        )
        
        # Test minute interval
        self.assertEqual(
            self.datafeed._map_interval_to_period(Interval.MINUTE),
            7
        )
        
        # Test tick interval (should be None)
        self.assertIsNone(
            self.datafeed._map_interval_to_period(Interval.TICK)
        )
    
    def test_normalize_symbol(self):
        """Test symbol normalization."""
        # Test with exchange suffix
        symbol = self.datafeed._normalize_symbol("000001.SZSE", Exchange.SZSE)
        self.assertEqual(symbol, "000001")
        
        # Test without suffix
        symbol = self.datafeed._normalize_symbol("600000", Exchange.SSE)
        self.assertEqual(symbol, "600000")
        
        # Test futures symbol
        symbol = self.datafeed._normalize_symbol("IF2401", Exchange.CFFEX)
        self.assertEqual(symbol, "IF2401")
    
    def test_is_futures_exchange(self):
        """Test futures exchange detection."""
        self.assertTrue(self.datafeed._is_futures_exchange(Exchange.CFFEX))
        self.assertTrue(self.datafeed._is_futures_exchange(Exchange.SHFE))
        self.assertFalse(self.datafeed._is_futures_exchange(Exchange.SSE))
        self.assertFalse(self.datafeed._is_futures_exchange(Exchange.SZSE))
    
    @patch('vnpy_tdx.datafeed.TdxHq_API')
    def test_init_success(self, mock_api_class):
        """Test successful initialization."""
        mock_api = Mock()
        mock_api.connect.return_value = True
        mock_api_class.return_value = mock_api
        
        result = self.datafeed.init()
        
        self.assertTrue(result)
        self.assertTrue(self.datafeed.connected)
        mock_api.connect.assert_called_once_with("119.147.212.81", 7709)
    
    @patch('vnpy_tdx.datafeed.TdxHq_API')
    def test_init_failure(self, mock_api_class):
        """Test failed initialization."""
        mock_api = Mock()
        mock_api.connect.return_value = False
        mock_api_class.return_value = mock_api
        
        result = self.datafeed.init()
        
        self.assertFalse(result)
        self.assertFalse(self.datafeed.connected)
    
    @patch('vnpy_tdx.datafeed.TdxHq_API')
    def test_query_bar_history(self, mock_api_class):
        """Test bar history query."""
        # Mock API and connection
        mock_api = Mock()
        mock_api.connect.return_value = True
        
        # Mock data returned by pytdx
        mock_bar = Mock()
        mock_bar.datetime = "20240101"
        mock_bar.open = 10.0
        mock_bar.high = 12.0
        mock_bar.low = 9.5
        mock_bar.close = 11.0
        mock_bar.volume = 1000000
        mock_bar.amount = 11000000.0
        
        mock_api.get_security_bars.return_value = [mock_bar]
        mock_api_class.return_value = mock_api
        
        # Initialize
        self.datafeed.init()
        
        # Create request
        req = HistoryRequest(
            symbol="000001",
            exchange=Exchange.SZSE,
            interval=Interval.DAILY,
            start=datetime(2024, 1, 1),
            end=datetime(2024, 1, 31)
        )
        
        # Query bars
        bars = self.datafeed.query_bar_history(req)
        
        # Verify
        self.assertEqual(len(bars), 1)
        self.assertEqual(bars[0].symbol, "000001")
        self.assertEqual(bars[0].exchange, Exchange.SZSE)
        self.assertEqual(bars[0].open_price, 10.0)
    
    def test_close(self):
        """Test connection closure."""
        # Mock API
        mock_api = Mock()
        self.datafeed.api = mock_api
        self.datafeed.connected = True
        
        self.datafeed.close()
        
        mock_api.disconnect.assert_called_once()
        self.assertIsNone(self.datafeed.api)
        self.assertFalse(self.datafeed.connected)


if __name__ == '__main__':
    unittest.main()