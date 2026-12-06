"""
Tools package for the Crypto Council flow.

Exports all tool classes organised by agent domain.
"""

from crypto_council_flow.tools.technical_indicators import (
    ATRTool,
    BollingerBandsTool,
    EMACrossTool,
    MACDTool,
    RSITool,
)
from crypto_council_flow.tools.sentiment_tools import (
    CommunitySentimentTool,
    CryptoNewsTool,
    FearGreedIndexTool,
    MarketDominanceTool,
)
from crypto_council_flow.tools.risk_tools import (
    AssetCorrelationTool,
    LiquidationPriceTool,
    PortfolioVaRTool,
    PositionSizingTool,
)
from crypto_council_flow.tools.exchange_abstract import ExchangeAbstract
from crypto_council_flow.tools.execution_abstract import ExecutionAbstract, ExecutionError, ExecutionHalted
from crypto_council_flow.tools.paper_execution import PaperExecution
from crypto_council_flow.tools.live_execution import LiveExecution
from crypto_council_flow.tools.nobitex_client import NobitexClient
from crypto_council_flow.tools.scout_tools import (
    MomentumScreenerTool,
    NewListingsTool,
    TrendingCoinsTool,
    UpcomingCatalystsTool,
    VolatilityScreenerTool,
)
from crypto_council_flow.tools.portfolio_tools import (
    PortfolioExposureTool,
    RebalanceAllocatorTool,
)
from crypto_council_flow.tools.execution_abstract import (
    MODE_HALTED,
    MODE_LIVE,
    MODE_PAPER,
    get_execution_client,
    get_execution_mode,
)

__all__ = [
    # Technical analysis
    "RSITool",
    "MACDTool",
    "BollingerBandsTool",
    "EMACrossTool",
    "ATRTool",
    # Sentiment analysis
    "FearGreedIndexTool",
    "CryptoNewsTool",
    "CommunitySentimentTool",
    "MarketDominanceTool",
    # Risk management
    "PositionSizingTool",
    "LiquidationPriceTool",
    "PortfolioVaRTool",
    # Exchange abstract
    "ExchangeAbstract",
    # Execution abstract
    "ExecutionAbstract",
    "ExecutionError",
    "ExecutionHalted",
    # Paper execution
    "PaperExecution",
    # Live execution
    "LiveExecution",
    # Nobitex client
    "NobitexClient",
    # Execution client factory
    "get_execution_client",
    "get_execution_mode",
    "MODE_PAPER",
    "MODE_LIVE",
    "MODE_HALTED",
    # Market scouting
    "TrendingCoinsTool",
    "MomentumScreenerTool",
    "NewListingsTool",
    "UpcomingCatalystsTool",
    "VolatilityScreenerTool",
    # Portfolio management
    "PortfolioExposureTool",
    "RebalanceAllocatorTool",
]