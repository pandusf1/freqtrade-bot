from datetime import datetime
from pandas import DataFrame
import talib.abstract as ta
from freqtrade.strategy import IStrategy, informative, stoploss_from_open


class FuturesHybridV5(IStrategy):
    """FuturesTrendV4 + BTC 1h EMA50 regime filter + volume confirmation (1x leverage)."""

    INTERFACE_VERSION = 3

    timeframe = "15m"
    can_short = True
    startup_candle_count = 200

    minimal_roi = {"0": 100}

    stoploss = -0.04
    use_custom_stoploss = True

    use_exit_signal = True
    exit_profit_only = False

    @property
    def protections(self):
        return [
            {"method": "CooldownPeriod", "stop_duration_candles": 4},
            {
                "method": "StoplossGuard",
                "lookback_period_candles": 48,
                "trade_limit": 3,
                "stop_duration_candles": 16,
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

    @informative("4h")
    def populate_indicators_4h(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema_20"] = ta.EMA(dataframe, timeperiod=20)
        dataframe["ema_50"] = ta.EMA(dataframe, timeperiod=50)
        dataframe["ema_200"] = ta.EMA(dataframe, timeperiod=200)
        dataframe["adx"] = ta.ADX(dataframe, timeperiod=14)
        return dataframe

    @informative("1h", "BTC/{stake}:{stake}", fmt="btc_{column}_{timeframe}")
    def populate_indicators_btc_1h(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema_50"] = ta.EMA(dataframe, timeperiod=50)
        return dataframe

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema_20"] = ta.EMA(dataframe, timeperiod=20)
        dataframe["ema_50"] = ta.EMA(dataframe, timeperiod=50)
        dataframe["adx"] = ta.ADX(dataframe, timeperiod=14)
        dataframe["atr"] = ta.ATR(dataframe, timeperiod=14)
        dataframe["atr_pct"] = dataframe["atr"] / dataframe["close"]
        dataframe["volume_mean"] = dataframe["volume"].rolling(20).mean()

        dataframe["dc_upper_24"] = dataframe["high"].rolling(24).max().shift(1)
        dataframe["dc_lower_24"] = dataframe["low"].rolling(24).min().shift(1)
        dataframe["dc_upper_12"] = dataframe["high"].rolling(12).max().shift(1)
        dataframe["dc_lower_12"] = dataframe["low"].rolling(12).min().shift(1)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (
                (dataframe["close_4h"] > dataframe["ema_200_4h"])
                & (dataframe["ema_20_4h"] > dataframe["ema_50_4h"])
                & (dataframe["adx_4h"] > 20)
                & (dataframe["btc_close_1h"] > dataframe["btc_ema_50_1h"])
                & (dataframe["close"] > dataframe["dc_upper_24"])
                & (dataframe["close"] > dataframe["ema_50"])
                & (dataframe["adx"] > 20)
                & (dataframe["atr_pct"] > 0.003)
                & (dataframe["volume"] > dataframe["volume_mean"] * 0.8)
                & (dataframe["volume"] > 0)
            ),
            "enter_long",
        ] = 1

        dataframe.loc[
            (
                (dataframe["close_4h"] < dataframe["ema_200_4h"])
                & (dataframe["ema_20_4h"] < dataframe["ema_50_4h"])
                & (dataframe["adx_4h"] > 20)
                & (dataframe["btc_close_1h"] < dataframe["btc_ema_50_1h"])
                & (dataframe["close"] < dataframe["dc_lower_24"])
                & (dataframe["close"] < dataframe["ema_50"])
                & (dataframe["adx"] > 20)
                & (dataframe["atr_pct"] > 0.003)
                & (dataframe["volume"] > dataframe["volume_mean"] * 0.8)
                & (dataframe["volume"] > 0)
            ),
            "enter_short",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[(dataframe["close"] < dataframe["dc_lower_12"]) & (dataframe["volume"] > 0), "exit_long"] = 1
        dataframe.loc[(dataframe["close"] > dataframe["dc_upper_12"]) & (dataframe["volume"] > 0), "exit_short"] = 1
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
        if current_profit >= 0.12:
            return 0.035
        if current_profit >= 0.06:
            return 0.025
        if current_profit >= 0.03:
            return stoploss_from_open(0.005, current_profit, is_short=trade.is_short)
        return self.stoploss
