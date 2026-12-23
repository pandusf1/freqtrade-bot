from datetime import datetime
from pandas import DataFrame
import talib.abstract as ta
from freqtrade.strategy import IStrategy, stoploss_from_open


class FuturesTrendV3(IStrategy):
    """Symmetric 1x Long & Short Donchian breakout trend-following strategy."""

    INTERFACE_VERSION = 3

    timeframe = "4h"
    can_short = True
    startup_candle_count = 100

    minimal_roi = {"0": 100}

    stoploss = -0.07
    use_custom_stoploss = True

    use_exit_signal = True
    exit_profit_only = False

    @property
    def protections(self):
        return [
            {
                "method": "CooldownPeriod",
                "stop_duration_candles": 2,
            },
            {
                "method": "StoplossGuard",
                "lookback_period_candles": 24,
                "trade_limit": 3,
                "stop_duration_candles": 6,
                "only_per_pair": False,
            },
        ]

    def leverage(
        self,
        pair: str,
        current_time: datetime,
        current_rate: float,
        proposed_leverage: float,
        max_leverage: float,
        entry_tag: str | None,
        side: str,
        **kwargs,
    ) -> float:
        return 1.0

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema_20"] = ta.EMA(dataframe, timeperiod=20)
        dataframe["ema_50"] = ta.EMA(dataframe, timeperiod=50)
        dataframe["adx"] = ta.ADX(dataframe, timeperiod=14)
        dataframe["atr"] = ta.ATR(dataframe, timeperiod=14)

        dataframe["dc_upper_30"] = dataframe["high"].rolling(30).max().shift(1)
        dataframe["dc_lower_30"] = dataframe["low"].rolling(30).min().shift(1)
        dataframe["dc_upper_15"] = dataframe["high"].rolling(15).max().shift(1)
        dataframe["dc_lower_15"] = dataframe["low"].rolling(15).min().shift(1)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (
                (dataframe["close"] > dataframe["dc_upper_30"])
                & (dataframe["close"] > dataframe["ema_50"])
                & (dataframe["ema_20"] > dataframe["ema_50"])
                & (dataframe["adx"] > 22)
                & (dataframe["volume"] > 0)
            ),
            "enter_long",
        ] = 1

        dataframe.loc[
            (
                (dataframe["close"] < dataframe["dc_lower_30"])
                & (dataframe["close"] < dataframe["ema_50"])
                & (dataframe["ema_20"] < dataframe["ema_50"])
                & (dataframe["adx"] > 22)
                & (dataframe["volume"] > 0)
            ),
            "enter_short",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (
                (dataframe["close"] < dataframe["dc_lower_15"])
                & (dataframe["volume"] > 0)
            ),
            "exit_long",
        ] = 1

        dataframe.loc[
            (
                (dataframe["close"] > dataframe["dc_upper_15"])
                & (dataframe["volume"] > 0)
            ),
            "exit_short",
        ] = 1
        return dataframe

    def custom_stoploss(
        self,
        pair: str,
        trade,
        current_time: datetime,
        current_rate: float,
        current_profit: float,
        after_fill: bool,
        **kwargs,
    ) -> float:
        if current_profit >= 0.25:
            return 0.07
        if current_profit >= 0.15:
            return 0.05
        if current_profit >= 0.08:
            return stoploss_from_open(0.01, current_profit, is_short=trade.is_short)
        return self.stoploss
