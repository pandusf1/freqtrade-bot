from pandas import DataFrame
import talib.abstract as ta
from freqtrade.strategy import IStrategy, informative, stoploss_from_open


class TrendPullbackV2(IStrategy):
    """Multi-timeframe (4h trend + 1h pullback) spot strategy with protections."""

    INTERFACE_VERSION = 3

    timeframe = "1h"
    can_short = False
    startup_candle_count = 200

    stoploss = -0.035
    use_custom_stoploss = True

    exit_profit_only = True
    use_exit_signal = True

    minimal_roi = {
        "0": 0.10,
        "360": 0.05,
        "1440": 0.03,
    }

    @property
    def protections(self):
        return [
            {
                "method": "CooldownPeriod",
                "stop_duration_candles": 3,
            },
            {
                "method": "StoplossGuard",
                "lookback_period_candles": 24,
                "trade_limit": 2,
                "stop_duration_candles": 12,
                "only_per_pair": False,
            },
            {
                "method": "MaxDrawdown",
                "lookback_period_candles": 48,
                "trade_limit": 5,
                "stop_duration_candles": 24,
                "max_allowed_drawdown": 0.10,
            },
        ]

    @informative("4h")
    def populate_indicators_4h(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema_50"] = ta.EMA(dataframe, timeperiod=50)
        dataframe["ema_200"] = ta.EMA(dataframe, timeperiod=200)
        dataframe["adx"] = ta.ADX(dataframe, timeperiod=14)
        dataframe["rsi"] = ta.RSI(dataframe, timeperiod=14)
        return dataframe

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema_20"] = ta.EMA(dataframe, timeperiod=20)
        dataframe["ema_50"] = ta.EMA(dataframe, timeperiod=50)
        dataframe["rsi"] = ta.RSI(dataframe, timeperiod=14)

        bollinger = ta.BBANDS(dataframe, timeperiod=20, nbdevup=2.0, nbdevdn=2.0)
        dataframe["bb_upperband"] = bollinger["upperband"]
        dataframe["bb_middleband"] = bollinger["middleband"]
        dataframe["bb_lowerband"] = bollinger["lowerband"]

        dataframe["volume_mean"] = dataframe["volume"].rolling(20).mean()
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (
                (dataframe["ema_50_4h"] > dataframe["ema_200_4h"])
                & (dataframe["close_4h"] > dataframe["ema_50_4h"])
                & (dataframe["adx_4h"] > 18)
                & (dataframe["close"] <= dataframe["bb_middleband"])
                & (dataframe["rsi"] < 46)
                & (dataframe["rsi"] > 28)
                & (dataframe["close"] > dataframe["open"])
                & (dataframe["volume"] > dataframe["volume_mean"] * 0.5)
                & (dataframe["volume"] > 0)
            ),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (
                (dataframe["rsi"] > 74)
                & (dataframe["close"] > dataframe["bb_upperband"])
                & (dataframe["volume"] > 0)
            ),
            "exit_long",
        ] = 1
        return dataframe

    def custom_stoploss(
        self,
        pair: str,
        trade,
        current_time,
        current_rate: float,
        current_profit: float,
        after_fill: bool,
        **kwargs,
    ) -> float:
        if current_profit >= 0.08:
            return 0.025
        if current_profit >= 0.045:
            return 0.015
        if current_profit >= 0.02:
            return stoploss_from_open(0.004, current_profit)
        return self.stoploss
