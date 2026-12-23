from datetime import datetime
from pandas import DataFrame
import talib.abstract as ta
from freqtrade.exchange import timeframe_to_prev_date
from freqtrade.persistence import Trade
from freqtrade.strategy import IStrategy, informative


class FuturesHybridV6(IStrategy):
    """Dual-sleeve all-weather 4H USDT-M futures strategy (1x leverage, strictly symmetric).

    Combines two negatively correlated, BTC-benchmarked sleeves:
    1. Momentum RS Breakout (mom_long / mom_short):
       Trades Donchian breakouts aligned with BTC 4H EMA200 macro trend, confirmed by
       relative strength vs BTC and above-average volume. Exits cleanly on the opposite
       shorter Donchian band with no upper profit cap so strong trends can run.
    2. Mean-Reversion RS Dislocation (mr_long / mr_short):
       Fades extreme 3-day coin-vs-BTC relative-return dislocations when RSI is stretched,
       a reversal candle closes in the reversion direction, and BTC is not in a runaway
       5-day impulse. Exits unconditionally on RS/RSI normalization or take-profit target.

    Portfolio guards in confirm_trade_entry cap same-direction exposure, per-sleeve slots,
    and entries opened on the same 4H candle to prevent correlated batch entries.
    Uses a fixed non-ratcheting hard stoploss (compatible with stoploss_on_exchange).
    """

    INTERFACE_VERSION = 3

    timeframe = "4h"
    can_short = True
    startup_candle_count = 210
    process_only_new_candles = True

    # Global ROI disabled so momentum winners are never capped; MR uses mr_take_profit.
    minimal_roi = {"0": 100.0}

    # Fixed non-ratcheting initial hard stoploss (safer across offline gaps and live exchange SL).
    stoploss = -0.08
    use_custom_stoploss = False

    # Per-sleeve exits are handled explicitly inside custom_exit using trade.enter_tag.
    # Must remain True so Freqtrade invokes custom_exit() in backtesting and live/dry-run.
    use_exit_signal = True
    exit_profit_only = False

    # --- Sleeve B: Momentum RS Breakout parameters ---
    btc_macro_ema = 200
    mom_dc_entry = 42
    mom_dc_exit = 20
    mom_rs_bars = 24
    mom_rs_thr = 0.04
    mom_vol_mult = 1.25

    # --- Sleeve A: Mean-Reversion RS Dislocation parameters ---
    mr_rs_bars = 18
    mr_rs_thr = 0.08
    mr_rsi_long = 38.0
    mr_rsi_short = 62.0
    mr_rsi_exit_long = 60.0
    mr_rsi_exit_short = 40.0
    mr_btc_imp_bars = 30
    mr_btc_imp_max = 0.10
    mr_take_profit = 0.09

    # --- Portfolio diversification / anti-burst caps ---
    max_same_dir = 3
    max_mom_trades = 3
    max_mom_same_dir = 2
    max_mr_trades = 3
    max_mr_same_dir = 2
    max_new_per_candle = 2

    @property
    def protections(self):
        return [
            {"method": "CooldownPeriod", "stop_duration_candles": 4},
            {
                "method": "StoplossGuard",
                "lookback_period_candles": 24,
                "trade_limit": 3,
                "stop_duration_candles": 12,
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

    @informative("4h", "BTC/{stake}:{stake}", fmt="btc_{column}_{timeframe}")
    def populate_indicators_btc_4h(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema_macro"] = ta.EMA(dataframe, timeperiod=self.btc_macro_ema)
        dataframe["ret_mom"] = dataframe["close"].pct_change(self.mom_rs_bars)
        dataframe["ret_mr"] = dataframe["close"].pct_change(self.mr_rs_bars)
        dataframe["ret_imp"] = dataframe["close"].pct_change(self.mr_btc_imp_bars)
        return dataframe

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["rsi"] = ta.RSI(dataframe, timeperiod=14)
        dataframe["vol_ma20"] = dataframe["volume"].rolling(20).mean()

        dataframe["dc_h_entry"] = dataframe["high"].rolling(self.mom_dc_entry).max().shift(1)
        dataframe["dc_l_entry"] = dataframe["low"].rolling(self.mom_dc_entry).min().shift(1)
        dataframe["dc_h_exit"] = dataframe["high"].rolling(self.mom_dc_exit).max().shift(1)
        dataframe["dc_l_exit"] = dataframe["low"].rolling(self.mom_dc_exit).min().shift(1)

        ret_mom = dataframe["close"].pct_change(self.mom_rs_bars)
        ret_mr = dataframe["close"].pct_change(self.mr_rs_bars)
        dataframe["rs_mom"] = ret_mom - dataframe["btc_ret_mom_4h"]
        dataframe["rs_mr"] = ret_mr - dataframe["btc_ret_mr_4h"]
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        valid = (
            (dataframe["volume"] > 0)
            & dataframe["btc_close_4h"].notna()
            & dataframe["btc_ema_macro_4h"].notna()
            & dataframe["btc_ret_imp_4h"].notna()
            & dataframe["rsi"].notna()
        )

        # Sleeve A: Mean-Reversion RS Dislocation (applied first; Momentum takes priority if both trigger).
        mr_long = (
            valid
            & (dataframe["rs_mr"] <= -self.mr_rs_thr)
            & (dataframe["rsi"] < self.mr_rsi_long)
            & (dataframe["close"] > dataframe["open"])
            & (dataframe["btc_ret_imp_4h"] > -self.mr_btc_imp_max)
        )
        mr_short = (
            valid
            & (dataframe["rs_mr"] >= self.mr_rs_thr)
            & (dataframe["rsi"] > self.mr_rsi_short)
            & (dataframe["close"] < dataframe["open"])
            & (dataframe["btc_ret_imp_4h"] < self.mr_btc_imp_max)
        )

        dataframe.loc[mr_long, ["enter_long", "enter_tag"]] = (1, "mr_long")
        dataframe.loc[mr_short, ["enter_short", "enter_tag"]] = (1, "mr_short")

        # Sleeve B: Momentum RS Donchian Breakout aligned with BTC 4H EMA200.
        mom_long = (
            valid
            & (dataframe["btc_close_4h"] > dataframe["btc_ema_macro_4h"])
            & (dataframe["close"] > dataframe["dc_h_entry"])
            & (dataframe["rs_mom"] >= self.mom_rs_thr)
            & (dataframe["volume"] > dataframe["vol_ma20"] * self.mom_vol_mult)
        )
        mom_short = (
            valid
            & (dataframe["btc_close_4h"] < dataframe["btc_ema_macro_4h"])
            & (dataframe["close"] < dataframe["dc_l_entry"])
            & (dataframe["rs_mom"] <= -self.mom_rs_thr)
            & (dataframe["volume"] > dataframe["vol_ma20"] * self.mom_vol_mult)
        )

        # Clear any opposite MR signal when Momentum triggers on the same candle.
        dataframe.loc[mom_long, ["enter_long", "enter_short", "enter_tag"]] = (1, 0, "mom_long")
        dataframe.loc[mom_short, ["enter_short", "enter_long", "enter_tag"]] = (1, 0, "mom_short")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe

    def confirm_trade_entry(
        self,
        pair: str,
        order_type: str,
        amount: float,
        rate: float,
        time_in_force: str,
        current_time: datetime,
        entry_tag: str | None,
        side: str,
        **kwargs,
    ) -> bool:
        open_trades = Trade.get_open_trades()
        is_short = side == "short"
        sleeve = "mom" if (entry_tag or "").startswith("mom_") else "mr"

        same_dir_count = sum(1 for t in open_trades if t.is_short == is_short)
        if same_dir_count >= self.max_same_dir:
            return False

        cur_candle = timeframe_to_prev_date(self.timeframe, current_time)
        opened_this_candle = sum(
            1 for t in open_trades if timeframe_to_prev_date(self.timeframe, t.open_date_utc) == cur_candle
        )
        if opened_this_candle >= self.max_new_per_candle:
            return False

        sleeve_prefix = f"{sleeve}_"
        sleeve_trades = [t for t in open_trades if (t.enter_tag or "").startswith(sleeve_prefix)]
        sleeve_dir_count = sum(1 for t in sleeve_trades if t.is_short == is_short)

        if sleeve == "mom":
            if len(sleeve_trades) >= self.max_mom_trades or sleeve_dir_count >= self.max_mom_same_dir:
                return False
        else:
            if len(sleeve_trades) >= self.max_mr_trades or sleeve_dir_count >= self.max_mr_same_dir:
                return False

        return True

    def custom_exit(
        self,
        pair: str,
        trade: Trade,
        current_time: datetime,
        current_rate: float,
        current_profit: float,
        **kwargs,
    ) -> str | None:
        tag = trade.enter_tag or ""

        if tag.startswith("mr_") and current_profit >= self.mr_take_profit:
            return "mr_take_profit"

        dataframe, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if dataframe is None or dataframe.empty:
            return None

        last_candle = dataframe.iloc[-1]
        trade_open_candle = timeframe_to_prev_date(self.timeframe, trade.open_date_utc)
        if last_candle["date"] < trade_open_candle:
            return None

        if tag.startswith("mr_"):
            if not trade.is_short and (
                last_candle["rs_mr"] > 0.0 or last_candle["rsi"] > self.mr_rsi_exit_long
            ):
                return "mr_revert_exit"
            if trade.is_short and (
                last_candle["rs_mr"] < 0.0 or last_candle["rsi"] < self.mr_rsi_exit_short
            ):
                return "mr_revert_exit"
            return None

        # Momentum trades (and any legacy positions carried over from earlier strategies)
        # exit cleanly on the opposite Donchian exit band.
        exit_label = "mom_dc_exit" if tag.startswith("mom_") else "legacy_dc_exit"
        if not trade.is_short and last_candle["close"] < last_candle["dc_l_exit"]:
            return exit_label
        if trade.is_short and last_candle["close"] > last_candle["dc_h_exit"]:
            return exit_label
        return None
