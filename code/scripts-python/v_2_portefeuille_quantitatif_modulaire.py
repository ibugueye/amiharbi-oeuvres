# =============================================================================
# V2 — APPLICATION STREAMLIT MODULAIRE DE PORTEFEUILLE QUANTITATIF
# =============================================================================
# Ce document regroupe tous les fichiers du projet V2.
# Copiez chaque bloc dans le fichier correspondant.
#
# Objectifs de la V2 :
# - architecture modulaire et maintenable ;
# - optimisation enrichie ;
# - backtesting rigoureux ;
# - stratégie momentum ;
# - volatility targeting ;
# - stress tests historiques ;
# - base Black-Litterman ;
# - exports Excel et rapport HTML ;
# - préparation directe à une V3 avec scoring IA / ML.
# =============================================================================


# =============================================================================
# ARBORESCENCE RECOMMANDÉE
# =============================================================================
# portfolio_quant_v2/
# │
# ├── app.py
# ├── requirements.txt
# ├── README.md
# │
# ├── src/
# │   ├── __init__.py
# │   ├── config.py
# │   ├── data_loader.py
# │   ├── metrics.py
# │   ├── optimization.py
# │   ├── backtest.py
# │   ├── signals.py
# │   ├── risk_overlay.py
# │   ├── stress_tests.py
# │   ├── reporting.py
# │   └── charts.py
# │
# └── exports/
#     └── .gitkeep


# =============================================================================
# FILE: requirements.txt
# =============================================================================
# streamlit
# pandas
# numpy
# plotly
# scipy
# scikit-learn
# yfinance
# openpyxl
# xlsxwriter
# jinja2


# =============================================================================
# FILE: README.md
# =============================================================================
# # Portefeuille Quantitatif V2
#
# Application Streamlit modulaire pour :
# - analyser des actifs financiers ;
# - optimiser des portefeuilles ;
# - backtester des allocations dynamiques ;
# - construire une stratégie Momentum ;
# - appliquer un overlay de volatility targeting ;
# - réaliser des stress tests historiques ;
# - préparer un rapport de synthèse exportable.
#
# ## Installation
# ```bash
# python -m venv .venv
# source .venv/bin/activate  # Linux/macOS
# # ou
# .venv\Scripts\activate     # Windows
# pip install -r requirements.txt
# ```
#
# ## Lancement
# ```bash
# streamlit run app.py
# ```
#
# ## Philosophie de la V2
# Cette version sépare clairement :
# - la donnée ;
# - les métriques ;
# - l’optimisation ;
# - les signaux ;
# - le backtesting ;
# - le reporting.
#
# Elle est conçue comme une base de plateforme finance quantitative plus avancée.


# =============================================================================
# FILE: src/__init__.py
# =============================================================================
# Fichier volontairement vide.


# =============================================================================
# FILE: src/config.py
# =============================================================================
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import List

TRADING_DAYS = 252
DEFAULT_TICKERS = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "META"]
DEFAULT_BENCHMARK = "SPY"


@dataclass
class AppConfig:
    tickers: List[str]
    benchmark: str
    start_date: date
    end_date: date
    risk_free_rate: float
    transaction_cost_rate: float
    estimation_window: int
    rebalance_frequency: str
    max_weight: float
    use_ledoit_wolf: bool
    top_k: int
    momentum_lookback: int
    momentum_skip: int
    momentum_vol_window: int
    positive_momentum_only: bool
    target_volatility: float
    leverage_cap: float
    use_volatility_targeting: bool


# =============================================================================
# FILE: src/data_loader.py
# =============================================================================
from __future__ import annotations

from typing import Iterable, Tuple

import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf


@st.cache_data(show_spinner=False, ttl=3600)
def download_prices(
    tickers: Tuple[str, ...],
    start_date: str,
    end_date: str,
) -> pd.DataFrame:
    """Télécharge les prix de clôture ajustés."""
    data = yf.download(
        tickers=list(tickers),
        start=start_date,
        end=end_date,
        auto_adjust=True,
        progress=False,
        group_by="column",
        threads=True,
        multi_level_index=True,
    )

    if data is None or data.empty:
        return pd.DataFrame()

    if isinstance(data.columns, pd.MultiIndex):
        if "Close" not in data.columns.get_level_values(0):
            return pd.DataFrame()
        prices = data["Close"].copy()
    else:
        if "Close" not in data.columns:
            return pd.DataFrame()
        prices = data[["Close"]].copy()
        prices.columns = list(tickers)[:1]

    if isinstance(prices, pd.Series):
        prices = prices.to_frame()

    prices.index = pd.to_datetime(prices.index)
    prices = prices.sort_index()
    prices = prices.replace([np.inf, -np.inf], np.nan)
    prices = prices.dropna(axis=1, how="all")
    return prices


def align_price_data(
    asset_prices: pd.DataFrame,
    benchmark_prices: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.Series]:
    """Aligne les prix des actifs et du benchmark."""
    if asset_prices.empty or benchmark_prices.empty:
        return pd.DataFrame(), pd.Series(dtype=float)

    benchmark = benchmark_prices.iloc[:, 0].copy()
    benchmark.name = benchmark_prices.columns[0]

    common_index = asset_prices.index.intersection(benchmark.index)
    prices = asset_prices.loc[common_index].copy()
    benchmark = benchmark.loc[common_index].copy()

    prices = prices.dropna(how="any")
    benchmark = benchmark.loc[prices.index]

    return prices, benchmark


def compute_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Calcule les rendements simples quotidiens."""
    returns = prices.pct_change()
    returns = returns.replace([np.inf, -np.inf], np.nan)
    returns = returns.dropna(how="any")
    return returns


def compute_log_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Calcule les rendements logarithmiques quotidiens."""
    log_returns = np.log(prices / prices.shift(1))
    log_returns = log_returns.replace([np.inf, -np.inf], np.nan)
    return log_returns.dropna(how="any")


def data_quality_report(prices: pd.DataFrame) -> pd.DataFrame:
    """Produit un rapport de qualité des données."""
    if prices.empty:
        return pd.DataFrame()

    report = pd.DataFrame({
        "Observations": prices.count(),
        "Valeurs manquantes": prices.isna().sum(),
        "Début de série": prices.apply(lambda s: s.first_valid_index()),
        "Fin de série": prices.apply(lambda s: s.last_valid_index()),
        "Prix minimum": prices.min(),
        "Prix maximum": prices.max(),
    })
    return report


def validate_universe(prices: pd.DataFrame, tickers: Iterable[str]) -> list[str]:
    """Retourne les tickers demandés qui n'ont pas été récupérés."""
    expected = set(tickers)
    found = set(prices.columns)
    return sorted(expected - found)


# =============================================================================
# FILE: src/metrics.py
# =============================================================================
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from src.config import TRADING_DAYS


def cagr(return_series: pd.Series, periods_per_year: int = TRADING_DAYS) -> float:
    series = return_series.dropna()
    if series.empty:
        return np.nan
    total_growth = (1 + series).prod()
    years = len(series) / periods_per_year
    if years <= 0 or total_growth <= 0:
        return np.nan
    return total_growth ** (1 / years) - 1


def annualized_volatility(return_series: pd.Series, periods_per_year: int = TRADING_DAYS) -> float:
    series = return_series.dropna()
    if series.empty:
        return np.nan
    return series.std(ddof=1) * np.sqrt(periods_per_year)


def annualized_return_arithmetic(return_series: pd.Series, periods_per_year: int = TRADING_DAYS) -> float:
    series = return_series.dropna()
    if series.empty:
        return np.nan
    return series.mean() * periods_per_year


def wealth_index(return_series: pd.Series) -> pd.Series:
    return (1 + return_series.fillna(0)).cumprod()


def drawdown_series(return_series: pd.Series) -> pd.Series:
    wealth = wealth_index(return_series)
    peaks = wealth.cummax()
    return wealth / peaks - 1


def max_drawdown(return_series: pd.Series) -> float:
    dd = drawdown_series(return_series)
    return dd.min() if not dd.empty else np.nan


def drawdown_duration(return_series: pd.Series) -> int:
    dd = drawdown_series(return_series)
    if dd.empty:
        return 0
    underwater = dd < 0
    max_duration = 0
    current = 0
    for flag in underwater:
        if flag:
            current += 1
            max_duration = max(max_duration, current)
        else:
            current = 0
    return max_duration


def sharpe_ratio(
    return_series: pd.Series,
    risk_free_rate_annual: float = 0.0,
    periods_per_year: int = TRADING_DAYS,
) -> float:
    series = return_series.dropna()
    if series.empty:
        return np.nan
    daily_rf = (1 + risk_free_rate_annual) ** (1 / periods_per_year) - 1
    excess = series - daily_rf
    sigma = excess.std(ddof=1)
    if sigma == 0 or pd.isna(sigma):
        return np.nan
    return excess.mean() / sigma * np.sqrt(periods_per_year)


def sortino_ratio(
    return_series: pd.Series,
    risk_free_rate_annual: float = 0.0,
    periods_per_year: int = TRADING_DAYS,
) -> float:
    series = return_series.dropna()
    if series.empty:
        return np.nan
    daily_rf = (1 + risk_free_rate_annual) ** (1 / periods_per_year) - 1
    excess = series - daily_rf
    downside = excess[excess < 0]
    if downside.empty:
        return np.nan
    downside_dev = np.sqrt((downside ** 2).mean()) * np.sqrt(periods_per_year)
    if downside_dev == 0 or pd.isna(downside_dev):
        return np.nan
    annual_excess = excess.mean() * periods_per_year
    return annual_excess / downside_dev


def calmar_ratio(return_series: pd.Series) -> float:
    mdd = max_drawdown(return_series)
    if pd.isna(mdd) or mdd == 0:
        return np.nan
    return cagr(return_series) / abs(mdd)


def historical_var(return_series: pd.Series, confidence_level: float = 0.95) -> float:
    series = return_series.dropna()
    if series.empty:
        return np.nan
    threshold = np.quantile(series, 1 - confidence_level)
    return -threshold


def historical_cvar(return_series: pd.Series, confidence_level: float = 0.95) -> float:
    series = return_series.dropna()
    if series.empty:
        return np.nan
    threshold = np.quantile(series, 1 - confidence_level)
    tail = series[series <= threshold]
    if tail.empty:
        return np.nan
    return -tail.mean()


def beta_against_benchmark(strategy_returns: pd.Series, benchmark_returns: pd.Series) -> float:
    aligned = pd.concat([strategy_returns, benchmark_returns], axis=1).dropna()
    if aligned.empty:
        return np.nan
    aligned.columns = ["Strategy", "Benchmark"]
    variance = aligned["Benchmark"].var(ddof=1)
    if variance == 0 or pd.isna(variance):
        return np.nan
    covariance = aligned["Strategy"].cov(aligned["Benchmark"])
    return covariance / variance


def alpha_capm(
    strategy_returns: pd.Series,
    benchmark_returns: pd.Series,
    risk_free_rate_annual: float = 0.0,
) -> float:
    beta = beta_against_benchmark(strategy_returns, benchmark_returns)
    if pd.isna(beta):
        return np.nan
    strategy_ann = annualized_return_arithmetic(strategy_returns)
    benchmark_ann = annualized_return_arithmetic(benchmark_returns)
    return strategy_ann - (risk_free_rate_annual + beta * (benchmark_ann - risk_free_rate_annual))


def tracking_error(strategy_returns: pd.Series, benchmark_returns: pd.Series) -> float:
    aligned = pd.concat([strategy_returns, benchmark_returns], axis=1).dropna()
    if aligned.empty:
        return np.nan
    active = aligned.iloc[:, 0] - aligned.iloc[:, 1]
    return active.std(ddof=1) * np.sqrt(TRADING_DAYS)


def information_ratio(strategy_returns: pd.Series, benchmark_returns: pd.Series) -> float:
    aligned = pd.concat([strategy_returns, benchmark_returns], axis=1).dropna()
    if aligned.empty:
        return np.nan
    active = aligned.iloc[:, 0] - aligned.iloc[:, 1]
    sigma = active.std(ddof=1)
    if sigma == 0 or pd.isna(sigma):
        return np.nan
    return active.mean() / sigma * np.sqrt(TRADING_DAYS)


def win_rate(return_series: pd.Series) -> float:
    series = return_series.dropna()
    if series.empty:
        return np.nan
    return (series > 0).mean()


def best_day(return_series: pd.Series) -> float:
    series = return_series.dropna()
    return series.max() if not series.empty else np.nan


def worst_day(return_series: pd.Series) -> float:
    series = return_series.dropna()
    return series.min() if not series.empty else np.nan


def performance_summary(
    return_series: pd.Series,
    benchmark_returns: Optional[pd.Series] = None,
    strategy_name: str = "Strategy",
    risk_free_rate: float = 0.0,
) -> pd.DataFrame:
    stats = {
        "CAGR": cagr(return_series),
        "Rendement annualisé moyen": annualized_return_arithmetic(return_series),
        "Volatilité annualisée": annualized_volatility(return_series),
        "Sharpe": sharpe_ratio(return_series, risk_free_rate),
        "Sortino": sortino_ratio(return_series, risk_free_rate),
        "Max Drawdown": max_drawdown(return_series),
        "Durée max drawdown (jours)": drawdown_duration(return_series),
        "Calmar": calmar_ratio(return_series),
        "VaR 95%": historical_var(return_series, 0.95),
        "CVaR 95%": historical_cvar(return_series, 0.95),
        "Win Rate journalier": win_rate(return_series),
        "Meilleur jour": best_day(return_series),
        "Pire jour": worst_day(return_series),
    }

    if benchmark_returns is not None:
        stats["Beta vs Benchmark"] = beta_against_benchmark(return_series, benchmark_returns)
        stats["Alpha CAPM annualisé"] = alpha_capm(return_series, benchmark_returns, risk_free_rate)
        stats["Tracking Error"] = tracking_error(return_series, benchmark_returns)
        stats["Information Ratio"] = information_ratio(return_series, benchmark_returns)

    return pd.DataFrame(stats, index=[strategy_name])


def asset_performance_table(
    returns: pd.DataFrame,
    benchmark_returns: pd.Series,
    risk_free_rate: float,
) -> pd.DataFrame:
    summaries = []
    for asset in returns.columns:
        summaries.append(
            performance_summary(
                returns[asset],
                benchmark_returns=benchmark_returns,
                strategy_name=asset,
                risk_free_rate=risk_free_rate,
            )
        )
    return pd.concat(summaries)


# =============================================================================
# FILE: src/optimization.py
# =============================================================================
from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf

from src.config import TRADING_DAYS


def equal_weight_portfolio(asset_names: Iterable[str]) -> pd.Series:
    assets = list(asset_names)
    n_assets = len(assets)
    if n_assets == 0:
        return pd.Series(dtype=float)
    return pd.Series(np.repeat(1 / n_assets, n_assets), index=assets, name="Equal Weight")


def ledoit_wolf_covariance(return_df: pd.DataFrame) -> pd.DataFrame:
    estimator = LedoitWolf()
    estimator.fit(return_df.values)
    cov = pd.DataFrame(
        estimator.covariance_,
        index=return_df.columns,
        columns=return_df.columns,
    )
    return cov * TRADING_DAYS


def covariance_matrix(return_df: pd.DataFrame, use_ledoit_wolf: bool) -> pd.DataFrame:
    if use_ledoit_wolf:
        return ledoit_wolf_covariance(return_df)
    return return_df.cov() * TRADING_DAYS


def expected_returns_annualized(return_df: pd.DataFrame) -> pd.Series:
    return return_df.mean() * TRADING_DAYS


def _safe_max_weight(max_weight: float, n_assets: int) -> float:
    return max(max_weight, 1 / max(n_assets, 1))


def min_variance_weights(cov_matrix: pd.DataFrame, max_weight: float = 1.0) -> pd.Series:
    n_assets = cov_matrix.shape[0]
    max_weight = _safe_max_weight(max_weight, n_assets)
    x0 = np.repeat(1 / n_assets, n_assets)
    bounds = [(0, max_weight)] * n_assets
    constraints = ({"type": "eq", "fun": lambda w: np.sum(w) - 1},)

    result = minimize(
        fun=lambda w: float(w.T @ cov_matrix.values @ w),
        x0=x0,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints,
        options={"maxiter": 700, "ftol": 1e-12},
    )
    if not result.success:
        return equal_weight_portfolio(cov_matrix.columns).rename("Minimum Variance")
    return pd.Series(result.x, index=cov_matrix.columns, name="Minimum Variance")


def max_sharpe_weights(
    expected_returns: pd.Series,
    cov_matrix: pd.DataFrame,
    risk_free_rate: float = 0.0,
    max_weight: float = 1.0,
) -> pd.Series:
    n_assets = len(expected_returns)
    max_weight = _safe_max_weight(max_weight, n_assets)
    x0 = np.repeat(1 / n_assets, n_assets)
    bounds = [(0, max_weight)] * n_assets
    constraints = ({"type": "eq", "fun": lambda w: np.sum(w) - 1},)

    def objective(w: np.ndarray) -> float:
        portfolio_return = float(w @ expected_returns.values)
        portfolio_vol = float(np.sqrt(w.T @ cov_matrix.values @ w))
        if portfolio_vol <= 0 or pd.isna(portfolio_vol):
            return 1e6
        return -((portfolio_return - risk_free_rate) / portfolio_vol)

    result = minimize(
        fun=objective,
        x0=x0,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints,
        options={"maxiter": 700, "ftol": 1e-12},
    )
    if not result.success:
        return equal_weight_portfolio(cov_matrix.columns).rename("Maximum Sharpe")
    return pd.Series(result.x, index=cov_matrix.columns, name="Maximum Sharpe")


def risk_contributions(weights: np.ndarray, cov_matrix: pd.DataFrame) -> np.ndarray:
    covariance = cov_matrix.values
    portfolio_var = float(weights.T @ covariance @ weights)
    portfolio_vol = np.sqrt(portfolio_var)
    if portfolio_vol <= 0 or pd.isna(portfolio_vol):
        return np.zeros_like(weights)
    marginal = covariance @ weights / portfolio_vol
    return weights * marginal


def risk_parity_weights(cov_matrix: pd.DataFrame, max_weight: float = 1.0) -> pd.Series:
    n_assets = cov_matrix.shape[0]
    max_weight = _safe_max_weight(max_weight, n_assets)
    x0 = np.repeat(1 / n_assets, n_assets)
    target = np.repeat(1 / n_assets, n_assets)
    bounds = [(0, max_weight)] * n_assets
    constraints = ({"type": "eq", "fun": lambda w: np.sum(w) - 1},)

    def objective(w: np.ndarray) -> float:
        contributions = risk_contributions(w, cov_matrix)
        total = contributions.sum()
        if total <= 0 or pd.isna(total):
            return 1e6
        relative = contributions / total
        return float(np.sum((relative - target) ** 2))

    result = minimize(
        fun=objective,
        x0=x0,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints,
        options={"maxiter": 700, "ftol": 1e-12},
    )
    if not result.success:
        return equal_weight_portfolio(cov_matrix.columns).rename("Risk Parity")
    return pd.Series(result.x, index=cov_matrix.columns, name="Risk Parity")


def black_litterman_like_blend(
    market_weights: pd.Series,
    equilibrium_returns: pd.Series,
    user_views: pd.Series,
    view_confidence: float = 0.50,
) -> pd.Series:
    """
    Version pédagogique préparatoire :
    combinaison simple entre rendements d'équilibre et vues utilisateur.

    Cette fonction n'est pas une implémentation mathématique complète
    du modèle Black-Litterman avec matrices P, Q, Omega.
    Elle prépare la logique d'interface V2 et peut être remplacée en V3
    par une implémentation académique complète.
    """
    view_confidence = float(np.clip(view_confidence, 0.0, 1.0))
    aligned_views = user_views.reindex(equilibrium_returns.index).fillna(equilibrium_returns)
    blended = (1 - view_confidence) * equilibrium_returns + view_confidence * aligned_views
    return blended.rename("BL-like Expected Returns")


def static_portfolio_weights(
    returns: pd.DataFrame,
    risk_free_rate: float,
    use_ledoit_wolf: bool,
    max_weight: float,
) -> pd.DataFrame:
    cov = covariance_matrix(returns, use_ledoit_wolf)
    expected = expected_returns_annualized(returns)

    weights = pd.concat([
        equal_weight_portfolio(returns.columns),
        min_variance_weights(cov, max_weight=max_weight),
        max_sharpe_weights(expected, cov, risk_free_rate=risk_free_rate, max_weight=max_weight),
        risk_parity_weights(cov, max_weight=max_weight),
    ], axis=1).T

    weights.index = [
        "Equal Weight",
        "Minimum Variance",
        "Maximum Sharpe",
        "Risk Parity",
    ]
    return weights


# =============================================================================
# FILE: src/backtest.py
# =============================================================================
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

import numpy as np
import pandas as pd

from src.optimization import (
    covariance_matrix,
    equal_weight_portfolio,
    expected_returns_annualized,
    max_sharpe_weights,
    min_variance_weights,
    risk_parity_weights,
)


@dataclass
class BacktestResult:
    net_returns: pd.Series
    gross_returns: pd.Series
    costs: pd.Series
    daily_weights: pd.DataFrame
    turnover: pd.Series
    weight_schedule: pd.DataFrame


def period_end_rebalance_dates(index: pd.DatetimeIndex, frequency: str) -> pd.DatetimeIndex:
    if frequency == "Mensuel":
        periods = index.to_period("M")
    elif frequency == "Trimestriel":
        periods = index.to_period("Q")
    else:
        periods = index.to_period("M")
    locator = pd.Series(np.arange(len(index)), index=index)
    return locator.groupby(periods).tail(1).index


def generate_rolling_weights(
    returns: pd.DataFrame,
    rebalance_dates: pd.DatetimeIndex,
    method: str,
    estimation_window: int,
    risk_free_rate: float,
    use_ledoit_wolf: bool,
    max_weight: float,
) -> pd.DataFrame:
    schedules: Dict[pd.Timestamp, pd.Series] = {}
    min_obs = max(63, estimation_window // 2)

    for rebalance_date in rebalance_dates:
        history = returns.loc[:rebalance_date].tail(estimation_window)
        if len(history) < min_obs:
            continue

        if method == "Equal Weight":
            weights = equal_weight_portfolio(returns.columns)
        else:
            cov = covariance_matrix(history, use_ledoit_wolf)
            expected = expected_returns_annualized(history)

            if method == "Minimum Variance":
                weights = min_variance_weights(cov, max_weight=max_weight)
            elif method == "Maximum Sharpe":
                weights = max_sharpe_weights(
                    expected,
                    cov,
                    risk_free_rate=risk_free_rate,
                    max_weight=max_weight,
                )
            elif method == "Risk Parity":
                weights = risk_parity_weights(cov, max_weight=max_weight)
            else:
                raise ValueError(f"Méthode inconnue : {method}")

        schedules[rebalance_date] = weights.reindex(returns.columns).fillna(0)

    if not schedules:
        return pd.DataFrame(columns=returns.columns)
    return pd.DataFrame(schedules).T.sort_index()


def turnover_from_weights(weight_schedule: pd.DataFrame) -> pd.Series:
    if weight_schedule.empty:
        return pd.Series(dtype=float)
    turnover = weight_schedule.diff().abs().sum(axis=1).fillna(0)
    turnover.iloc[0] = weight_schedule.iloc[0].abs().sum()
    return turnover


def backtest_from_weight_schedule(
    returns: pd.DataFrame,
    weight_schedule: pd.DataFrame,
    transaction_cost_rate: float,
) -> BacktestResult:
    if weight_schedule.empty:
        empty = pd.Series(dtype=float)
        return BacktestResult(empty, empty, empty, pd.DataFrame(), empty, weight_schedule)

    daily_weights = weight_schedule.reindex(returns.index).ffill().shift(1)
    valid_index = daily_weights.dropna(how="all").index
    daily_weights = daily_weights.loc[valid_index].fillna(0)
    aligned_returns = returns.loc[valid_index]

    gross_returns = (daily_weights * aligned_returns).sum(axis=1)
    gross_returns.name = "Gross Returns"

    turnover = turnover_from_weights(weight_schedule)
    costs = pd.Series(0.0, index=returns.index)

    for rebalance_date, traded_notional in turnover.items():
        if rebalance_date not in returns.index:
            continue
        loc = returns.index.get_loc(rebalance_date)
        if loc < len(returns.index) - 1:
            execution_date = returns.index[loc + 1]
            costs.loc[execution_date] += traded_notional * transaction_cost_rate

    costs = costs.loc[valid_index]
    costs.name = "Transaction Costs"

    net_returns = gross_returns - costs
    net_returns.name = "Net Returns"

    return BacktestResult(
        net_returns=net_returns,
        gross_returns=gross_returns,
        costs=costs,
        daily_weights=daily_weights,
        turnover=turnover,
        weight_schedule=weight_schedule,
    )


# =============================================================================
# FILE: src/signals.py
# =============================================================================
from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd

from src.config import TRADING_DAYS


def compute_momentum_scores(
    prices: pd.DataFrame,
    lookback_days: int,
    skip_recent_days: int,
) -> pd.DataFrame:
    """Momentum moyen terme avec possibilité d'ignorer la période la plus récente."""
    past_price = prices.shift(skip_recent_days)
    older_price = prices.shift(skip_recent_days + lookback_days)
    return past_price / older_price - 1


def rolling_asset_volatility(
    returns: pd.DataFrame,
    volatility_window: int,
) -> pd.DataFrame:
    return returns.rolling(volatility_window).std() * np.sqrt(TRADING_DAYS)


def generate_momentum_weights(
    prices: pd.DataFrame,
    returns: pd.DataFrame,
    rebalance_dates: pd.DatetimeIndex,
    top_k: int,
    lookback_days: int,
    skip_recent_days: int,
    volatility_window: int,
    positive_momentum_only: bool,
) -> pd.DataFrame:
    momentum = compute_momentum_scores(prices, lookback_days, skip_recent_days)
    volatility = rolling_asset_volatility(returns, volatility_window)
    schedules: Dict[pd.Timestamp, pd.Series] = {}

    for rebalance_date in rebalance_dates:
        if rebalance_date not in momentum.index or rebalance_date not in volatility.index:
            continue

        scores = momentum.loc[rebalance_date].dropna()
        vols = volatility.loc[rebalance_date].dropna()
        common = scores.index.intersection(vols.index)
        scores = scores.loc[common]
        vols = vols.loc[common]

        weights = pd.Series(0.0, index=returns.columns)

        if positive_momentum_only:
            scores = scores[scores > 0]

        if not scores.empty:
            selected = scores.nlargest(min(top_k, len(scores))).index
            selected_vols = vols.loc[selected].replace(0, np.nan).dropna()
            if not selected_vols.empty:
                inverse_vol = 1 / selected_vols
                normalized = inverse_vol / inverse_vol.sum()
                weights.loc[normalized.index] = normalized

        schedules[rebalance_date] = weights

    if not schedules:
        return pd.DataFrame(columns=returns.columns)
    return pd.DataFrame(schedules).T.sort_index()


def signal_diagnostics(momentum_weights: pd.DataFrame) -> pd.DataFrame:
    """Diagnostics simples sur la stratégie de sélection."""
    if momentum_weights.empty:
        return pd.DataFrame()

    selected = momentum_weights > 0
    diagnostics = pd.DataFrame({
        "Fréquence de sélection": selected.sum(),
        "Poids moyen conditionnel": momentum_weights.where(selected).mean(),
        "Poids moyen global": momentum_weights.mean(),
    })
    return diagnostics.sort_values("Fréquence de sélection", ascending=False)


# =============================================================================
# FILE: src/risk_overlay.py
# =============================================================================
from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import TRADING_DAYS


def realized_portfolio_volatility(
    return_series: pd.Series,
    window: int = 63,
) -> pd.Series:
    return return_series.rolling(window).std() * np.sqrt(TRADING_DAYS)


def volatility_targeting_overlay(
    return_series: pd.Series,
    target_volatility: float,
    estimation_window: int = 63,
    leverage_cap: float = 1.50,
) -> tuple[pd.Series, pd.Series]:
    """
    Applique un multiplicateur d'exposition fondé sur la volatilité réalisée.

    exposure_t = target_volatility / realized_vol_t
    puis bornage entre 0 et leverage_cap.

    Le multiplicateur est décalé d'un jour pour éviter le look-ahead bias.
    """
    realized_vol = realized_portfolio_volatility(return_series, estimation_window)
    exposure = target_volatility / realized_vol
    exposure = exposure.replace([np.inf, -np.inf], np.nan)
    exposure = exposure.clip(lower=0, upper=leverage_cap)
    exposure = exposure.shift(1).fillna(1.0)

    adjusted_returns = return_series * exposure
    adjusted_returns.name = f"{return_series.name} + Vol Target"
    exposure.name = "Exposure Multiplier"
    return adjusted_returns, exposure


# =============================================================================
# FILE: src/stress_tests.py
# =============================================================================
from __future__ import annotations

import pandas as pd

from src.metrics import performance_summary


HISTORICAL_STRESS_WINDOWS = {
    "Crise COVID — choc initial": ("2020-02-19", "2020-03-23"),
    "Hausse des taux / Tech sell-off 2022": ("2022-01-03", "2022-10-14"),
    "Reprise post-COVID": ("2020-03-24", "2020-08-31"),
}


def slice_returns(return_series: pd.Series, start: str, end: str) -> pd.Series:
    return return_series.loc[start:end]


def stress_test_table(
    strategy_returns: pd.DataFrame,
    benchmark_column: str,
    risk_free_rate: float = 0.0,
) -> pd.DataFrame:
    rows = []

    for stress_name, (start, end) in HISTORICAL_STRESS_WINDOWS.items():
        benchmark_slice = strategy_returns[benchmark_column].loc[start:end]

        for strategy in strategy_returns.columns:
            series = strategy_returns[strategy].loc[start:end]
            if series.empty:
                continue
            summary = performance_summary(
                series,
                benchmark_returns=benchmark_slice,
                strategy_name=strategy,
                risk_free_rate=risk_free_rate,
            )
            summary.insert(0, "Scénario", stress_name)
            summary.insert(1, "Début", start)
            summary.insert(2, "Fin", end)
            rows.append(summary.reset_index(names="Stratégie"))

    if not rows:
        return pd.DataFrame()

    return pd.concat(rows, ignore_index=True)


# =============================================================================
# FILE: src/charts.py
# =============================================================================
from __future__ import annotations

import pandas as pd
import plotly.express as px

from src.config import TRADING_DAYS
from src.metrics import drawdown_series


def cumulative_returns_df(return_df: pd.DataFrame) -> pd.DataFrame:
    return (1 + return_df.fillna(0)).cumprod()


def plot_cumulative_returns(return_df: pd.DataFrame, title: str):
    cumulative = cumulative_returns_df(return_df)
    fig = px.line(
        cumulative,
        x=cumulative.index,
        y=cumulative.columns,
        title=title,
        labels={"x": "Date", "value": "Valeur cumulée", "variable": "Série"},
    )
    fig.update_layout(legend_title_text="")
    return fig


def plot_normalized_prices(prices: pd.DataFrame, title: str):
    normalized = prices / prices.iloc[0] * 100
    fig = px.line(
        normalized,
        x=normalized.index,
        y=normalized.columns,
        title=title,
        labels={"x": "Date", "value": "Base 100", "variable": "Actif"},
    )
    fig.update_layout(legend_title_text="")
    return fig


def plot_drawdowns(return_df: pd.DataFrame, title: str):
    drawdowns = pd.DataFrame({col: drawdown_series(return_df[col]) for col in return_df.columns})
    fig = px.line(
        drawdowns,
        x=drawdowns.index,
        y=drawdowns.columns,
        title=title,
        labels={"x": "Date", "value": "Drawdown", "variable": "Série"},
    )
    fig.update_layout(legend_title_text="", yaxis_tickformat=".0%")
    return fig


def plot_correlation_heatmap(returns: pd.DataFrame):
    corr = returns.corr()
    fig = px.imshow(
        corr,
        text_auto=".2f",
        color_continuous_scale="RdBu_r",
        zmin=-1,
        zmax=1,
        aspect="auto",
        title="Matrice de corrélation des rendements",
    )
    return fig


def plot_rolling_volatility(returns: pd.DataFrame, window: int = 63):
    rolling_vol = returns.rolling(window).std() * (TRADING_DAYS ** 0.5)
    fig = px.line(
        rolling_vol,
        x=rolling_vol.index,
        y=rolling_vol.columns,
        title=f"Volatilité annualisée glissante — {window} jours",
        labels={"x": "Date", "value": "Volatilité", "variable": "Actif"},
    )
    fig.update_layout(legend_title_text="", yaxis_tickformat=".0%")
    return fig


def plot_weight_evolution(weights: pd.DataFrame, title: str):
    fig = px.area(
        weights.fillna(0),
        x=weights.index,
        y=weights.columns,
        title=title,
        labels={"x": "Date", "value": "Poids", "variable": "Actif"},
    )
    fig.update_layout(legend_title_text="", yaxis_tickformat=".0%")
    return fig


def plot_weight_bars(weights: pd.DataFrame, title: str):
    melted = weights.reset_index(names="Portefeuille").melt(
        id_vars="Portefeuille",
        var_name="Actif",
        value_name="Poids",
    )
    fig = px.bar(
        melted,
        x="Portefeuille",
        y="Poids",
        color="Actif",
        barmode="stack",
        title=title,
    )
    fig.update_layout(yaxis_tickformat=".0%")
    return fig


def plot_turnover(turnover_table: pd.DataFrame):
    cumulative = turnover_table.cumsum()
    fig = px.line(
        cumulative,
        x=cumulative.index,
        y=cumulative.columns,
        title="Turnover cumulé",
        labels={"x": "Date", "value": "Turnover cumulé", "variable": "Stratégie"},
    )
    fig.update_layout(legend_title_text="")
    return fig


def plot_exposure_multiplier(exposure: pd.Series):
    fig = px.line(
        exposure,
        x=exposure.index,
        y=exposure.values,
        title="Multiplicateur d'exposition — Volatility Targeting",
        labels={"x": "Date", "y": "Multiplicateur"},
    )
    return fig


# =============================================================================
# FILE: src/reporting.py
# =============================================================================
from __future__ import annotations

import io
from typing import Dict

import pandas as pd
from jinja2 import Template


def style_numeric_for_export(df: pd.DataFrame) -> pd.DataFrame:
    return df.copy()


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=True).encode("utf-8")


def create_excel_export(
    prices: pd.DataFrame,
    returns: pd.DataFrame,
    benchmark_returns: pd.Series,
    asset_metrics: pd.DataFrame,
    performance_table: pd.DataFrame,
    static_weights: pd.DataFrame,
    dynamic_weights: Dict[str, pd.DataFrame],
    strategy_returns: pd.DataFrame,
    turnover_table: pd.DataFrame,
    stress_tests: pd.DataFrame,
) -> bytes:
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        prices.to_excel(writer, sheet_name="Prix")
        returns.to_excel(writer, sheet_name="Rendements")
        benchmark_returns.to_frame().to_excel(writer, sheet_name="Benchmark")
        asset_metrics.to_excel(writer, sheet_name="Metrics actifs")
        performance_table.to_excel(writer, sheet_name="Metrics stratégies")
        static_weights.to_excel(writer, sheet_name="Poids statiques")
        strategy_returns.to_excel(writer, sheet_name="Backtests")
        turnover_table.to_excel(writer, sheet_name="Turnover")
        stress_tests.to_excel(writer, sheet_name="Stress tests", index=False)

        for strategy_name, weights in dynamic_weights.items():
            safe_sheet = strategy_name.replace("/", "-")[:31]
            weights.to_excel(writer, sheet_name=safe_sheet)

    output.seek(0)
    return output.getvalue()


def create_html_report(
    title: str,
    performance_table: pd.DataFrame,
    stress_tests: pd.DataFrame,
    interpretation: str,
) -> bytes:
    template = Template(
        """
        <!DOCTYPE html>
        <html lang="fr">
        <head>
            <meta charset="UTF-8">
            <title>{{ title }}</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 40px; color: #222; }
                h1, h2 { color: #17324d; }
                table { border-collapse: collapse; width: 100%; margin: 18px 0; }
                th, td { border: 1px solid #ccc; padding: 8px; text-align: right; }
                th:first-child, td:first-child { text-align: left; }
                th { background: #eef3f8; }
                .box { background: #f7f9fb; padding: 16px; border-left: 5px solid #17324d; }
                footer { margin-top: 40px; font-size: 12px; color: #666; }
            </style>
        </head>
        <body>
            <h1>{{ title }}</h1>
            <div class="box">
                <h2>Synthèse d'interprétation</h2>
                <p>{{ interpretation }}</p>
            </div>

            <h2>Tableau des performances</h2>
            {{ performance_html | safe }}

            <h2>Stress tests historiques</h2>
            {{ stress_html | safe }}

            <footer>
                Rapport généré automatiquement par la plateforme Portefeuille Quantitatif V2.
                Les performances historiques ne préjugent pas des performances futures.
            </footer>
        </body>
        </html>
        """
    )

    html = template.render(
        title=title,
        interpretation=interpretation,
        performance_html=performance_table.to_html(classes="perf", border=0),
        stress_html=stress_tests.to_html(classes="stress", border=0, index=False),
    )
    return html.encode("utf-8")


# =============================================================================
# FILE: app.py
# =============================================================================
from __future__ import annotations

import re
from datetime import date

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from src.backtest import (
    backtest_from_weight_schedule,
    generate_rolling_weights,
    period_end_rebalance_dates,
)
from src.charts import (
    plot_correlation_heatmap,
    plot_cumulative_returns,
    plot_drawdowns,
    plot_exposure_multiplier,
    plot_normalized_prices,
    plot_rolling_volatility,
    plot_turnover,
    plot_weight_bars,
    plot_weight_evolution,
)
from src.config import AppConfig, DEFAULT_BENCHMARK, DEFAULT_TICKERS
from src.data_loader import (
    align_price_data,
    compute_log_returns,
    compute_returns,
    data_quality_report,
    download_prices,
    validate_universe,
)
from src.metrics import asset_performance_table, performance_summary
from src.optimization import static_portfolio_weights
from src.reporting import (
    create_excel_export,
    create_html_report,
    dataframe_to_csv_bytes,
)
from src.risk_overlay import volatility_targeting_overlay
from src.signals import generate_momentum_weights, signal_diagnostics
from src.stress_tests import stress_test_table


# ----------------------------------------------------------------------------
# CONFIGURATION UI
# ----------------------------------------------------------------------------
st.set_page_config(
    page_title="Portefeuille Quantitatif V2",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.0rem; padding-bottom: 2.5rem; }
    .small-note { font-size: 0.92rem; opacity: 0.85; }
    </style>
    """,
    unsafe_allow_html=True,
)


def parse_tickers(raw_text: str) -> list[str]:
    tokens = re.split(r"[,;\s]+", raw_text.strip())
    cleaned = [token.upper().strip() for token in tokens if token.strip()]
    return list(dict.fromkeys(cleaned))


def format_percent(value: float) -> str:
    if pd.isna(value):
        return "—"
    return f"{value:.2%}"


def format_ratio(value: float) -> str:
    if pd.isna(value):
        return "—"
    return f"{value:.2f}"


def style_performance_table(df: pd.DataFrame):
    percent_cols = [
        "CAGR",
        "Rendement annualisé moyen",
        "Volatilité annualisée",
        "Max Drawdown",
        "VaR 95%",
        "CVaR 95%",
        "Win Rate journalier",
        "Meilleur jour",
        "Pire jour",
        "Alpha CAPM annualisé",
        "Tracking Error",
    ]
    ratio_cols = [
        "Sharpe",
        "Sortino",
        "Calmar",
        "Beta vs Benchmark",
        "Information Ratio",
    ]
    fmt = {col: "{:.2%}" for col in percent_cols if col in df.columns}
    fmt.update({col: "{:.2f}" for col in ratio_cols if col in df.columns})
    return df.style.format(fmt, na_rep="—")


def render_metric_row(row: pd.Series) -> None:
    cols = st.columns(6)
    cards = [
        ("CAGR", format_percent(row.get("CAGR", np.nan))),
        ("Volatilité", format_percent(row.get("Volatilité annualisée", np.nan))),
        ("Sharpe", format_ratio(row.get("Sharpe", np.nan))),
        ("Sortino", format_ratio(row.get("Sortino", np.nan))),
        ("Max Drawdown", format_percent(row.get("Max Drawdown", np.nan))),
        ("Calmar", format_ratio(row.get("Calmar", np.nan))),
    ]
    for col, (label, value) in zip(cols, cards):
        col.metric(label, value)


# ----------------------------------------------------------------------------
# SIDEBAR
# ----------------------------------------------------------------------------
st.sidebar.title("⚙️ Paramètres V2")

raw_tickers = st.sidebar.text_area(
    "Tickers du portefeuille",
    value=", ".join(DEFAULT_TICKERS),
)
benchmark = st.sidebar.text_input("Benchmark", value=DEFAULT_BENCHMARK).strip().upper()
start_date = st.sidebar.date_input("Date de début", value=date(2015, 1, 1))
end_date = st.sidebar.date_input("Date de fin", value=date(2023, 12, 31))

risk_free_pct = st.sidebar.number_input(
    "Taux sans risque annualisé (%)",
    min_value=0.0,
    max_value=20.0,
    value=0.0,
    step=0.25,
)
transaction_cost_bps = st.sidebar.number_input(
    "Coût de transaction (bps)",
    min_value=0.0,
    max_value=100.0,
    value=10.0,
    step=1.0,
)

st.sidebar.divider()
st.sidebar.subheader("Backtesting")
estimation_window = st.sidebar.slider("Fenêtre d'estimation", 126, 756, 252, 21)
rebalance_frequency = st.sidebar.selectbox("Rééquilibrage", ["Mensuel", "Trimestriel"], index=0)
max_weight_pct = st.sidebar.slider("Poids max par actif (%)", 20, 100, 60, 5)
use_ledoit_wolf = st.sidebar.checkbox("Covariance Ledoit-Wolf", value=True)

st.sidebar.divider()
st.sidebar.subheader("Momentum")
top_k = st.sidebar.slider("Top-K actifs", 1, 6, 3, 1)
momentum_lookback = st.sidebar.slider("Lookback momentum", 63, 252, 126, 21)
momentum_skip = st.sidebar.slider("Jours récents ignorés", 0, 63, 21, 21)
momentum_vol_window = st.sidebar.slider("Fenêtre vol. pondération", 21, 126, 63, 21)
positive_momentum_only = st.sidebar.checkbox("Momentum positif uniquement", value=True)

st.sidebar.divider()
st.sidebar.subheader("Volatility Targeting")
use_volatility_targeting = st.sidebar.checkbox("Activer l'overlay de volatilité", value=True)
target_volatility_pct = st.sidebar.slider("Volatilité cible (%)", 5, 30, 15, 1)
leverage_cap = st.sidebar.slider("Levier maximum", 1.0, 3.0, 1.5, 0.1)

run = st.sidebar.button("🚀 Lancer la V2", type="primary", use_container_width=True)


# ----------------------------------------------------------------------------
# PAGE D'ACCUEIL
# ----------------------------------------------------------------------------
st.title("📊 Portefeuille Quantitatif V2 — Architecture modulaire et gestion avancée")
st.markdown(
    """
    Cette V2 enrichit la première application avec une architecture en modules, des diagnostics plus complets,
    des **stress tests historiques**, un **overlay de volatility targeting**, une base préparatoire pour
    **Black-Litterman**, et des exports enrichis pour l'analyse professionnelle.
    """
)

if not run:
    st.info("Réglez les paramètres à gauche puis cliquez sur **Lancer la V2**.")
    st.stop()


# ----------------------------------------------------------------------------
# VALIDATION
# ----------------------------------------------------------------------------
tickers = parse_tickers(raw_tickers)
if len(tickers) < 2:
    st.error("Saisissez au moins deux tickers.")
    st.stop()
if not benchmark:
    st.error("Saisissez un benchmark.")
    st.stop()
if start_date >= end_date:
    st.error("La date de début doit être antérieure à la date de fin.")
    st.stop()

max_weight = max_weight_pct / 100
minimum_weight_needed = 1 / len(tickers)
if max_weight < minimum_weight_needed:
    st.warning(
        f"Poids maximum relevé automatiquement à {minimum_weight_needed:.2%}, "
        "car la contrainte était irréalisable."
    )
    max_weight = minimum_weight_needed

config = AppConfig(
    tickers=tickers,
    benchmark=benchmark,
    start_date=start_date,
    end_date=end_date,
    risk_free_rate=risk_free_pct / 100,
    transaction_cost_rate=transaction_cost_bps / 10000,
    estimation_window=estimation_window,
    rebalance_frequency=rebalance_frequency,
    max_weight=max_weight,
    use_ledoit_wolf=use_ledoit_wolf,
    top_k=min(top_k, len(tickers)),
    momentum_lookback=momentum_lookback,
    momentum_skip=momentum_skip,
    momentum_vol_window=momentum_vol_window,
    positive_momentum_only=positive_momentum_only,
    target_volatility=target_volatility_pct / 100,
    leverage_cap=leverage_cap,
    use_volatility_targeting=use_volatility_targeting,
)


# ----------------------------------------------------------------------------
# DONNÉES
# ----------------------------------------------------------------------------
with st.spinner("Téléchargement et préparation des données..."):
    raw_asset_prices = download_prices(tuple(config.tickers), str(config.start_date), str(config.end_date))
    raw_benchmark_prices = download_prices((config.benchmark,), str(config.start_date), str(config.end_date))
    prices, benchmark_prices = align_price_data(raw_asset_prices, raw_benchmark_prices)

if prices.empty or benchmark_prices.empty:
    st.error("Données insuffisantes ou introuvables.")
    st.stop()

missing_tickers = validate_universe(prices, config.tickers)
if missing_tickers:
    st.warning(f"Tickers non récupérés : {', '.join(missing_tickers)}")

returns = compute_returns(prices)
log_returns = compute_log_returns(prices)
benchmark_returns = benchmark_prices.pct_change().dropna()
benchmark_returns.name = config.benchmark

common_idx = returns.index.intersection(benchmark_returns.index)
returns = returns.loc[common_idx]
log_returns = log_returns.loc[common_idx]
benchmark_returns = benchmark_returns.loc[common_idx]

if returns.empty:
    st.error("Les rendements calculés sont vides.")
    st.stop()


# ----------------------------------------------------------------------------
# ANALYSE DES ACTIFS
# ----------------------------------------------------------------------------
asset_metrics = asset_performance_table(returns, benchmark_returns, config.risk_free_rate)
quality_report = data_quality_report(raw_asset_prices)


# ----------------------------------------------------------------------------
# OPTIMISATION STATIQUE
# ----------------------------------------------------------------------------
static_weights = static_portfolio_weights(
    returns=returns,
    risk_free_rate=config.risk_free_rate,
    use_ledoit_wolf=config.use_ledoit_wolf,
    max_weight=config.max_weight,
)

static_returns = pd.DataFrame({
    strategy: returns @ static_weights.loc[strategy]
    for strategy in static_weights.index
})
static_returns[config.benchmark] = benchmark_returns


# ----------------------------------------------------------------------------
# BACKTESTS DYNAMIQUES
# ----------------------------------------------------------------------------
rebalance_dates = period_end_rebalance_dates(returns.index, config.rebalance_frequency)

dynamic_weights = {
    "Poids Rolling Equal Weight": generate_rolling_weights(
        returns, rebalance_dates, "Equal Weight", config.estimation_window,
        config.risk_free_rate, config.use_ledoit_wolf, config.max_weight,
    ),
    "Poids Rolling Minimum Variance": generate_rolling_weights(
        returns, rebalance_dates, "Minimum Variance", config.estimation_window,
        config.risk_free_rate, config.use_ledoit_wolf, config.max_weight,
    ),
    "Poids Rolling Maximum Sharpe": generate_rolling_weights(
        returns, rebalance_dates, "Maximum Sharpe", config.estimation_window,
        config.risk_free_rate, config.use_ledoit_wolf, config.max_weight,
    ),
    "Poids Rolling Risk Parity": generate_rolling_weights(
        returns, rebalance_dates, "Risk Parity", config.estimation_window,
        config.risk_free_rate, config.use_ledoit_wolf, config.max_weight,
    ),
}

backtests = {
    "Rolling Equal Weight": backtest_from_weight_schedule(
        returns, dynamic_weights["Poids Rolling Equal Weight"], config.transaction_cost_rate
    ),
    "Rolling Minimum Variance": backtest_from_weight_schedule(
        returns, dynamic_weights["Poids Rolling Minimum Variance"], config.transaction_cost_rate
    ),
    "Rolling Maximum Sharpe": backtest_from_weight_schedule(
        returns, dynamic_weights["Poids Rolling Maximum Sharpe"], config.transaction_cost_rate
    ),
    "Rolling Risk Parity": backtest_from_weight_schedule(
        returns, dynamic_weights["Poids Rolling Risk Parity"], config.transaction_cost_rate
    ),
}

momentum_weights = generate_momentum_weights(
    prices=prices,
    returns=returns,
    rebalance_dates=rebalance_dates,
    top_k=config.top_k,
    lookback_days=config.momentum_lookback,
    skip_recent_days=config.momentum_skip,
    volatility_window=config.momentum_vol_window,
    positive_momentum_only=config.positive_momentum_only,
)

dynamic_weights["Poids Momentum"] = momentum_weights
backtests["Momentum Top-K + Inverse Vol"] = backtest_from_weight_schedule(
    returns,
    momentum_weights,
    config.transaction_cost_rate,
)

strategy_returns = pd.concat({name: result.net_returns for name, result in backtests.items()}, axis=1)
strategy_returns[config.benchmark] = benchmark_returns
strategy_returns = strategy_returns.dropna(how="any")

if strategy_returns.empty:
    st.error("Aucune période commune exploitable n'a été produite par les backtests.")
    st.stop()


# ----------------------------------------------------------------------------
# OVERLAY VOLATILITY TARGETING
# ----------------------------------------------------------------------------
vol_target_returns = pd.DataFrame(index=strategy_returns.index)
exposure_table = pd.DataFrame(index=strategy_returns.index)

if config.use_volatility_targeting:
    for strategy in [col for col in strategy_returns.columns if col != config.benchmark]:
        adjusted, exposure = volatility_targeting_overlay(
            strategy_returns[strategy],
            target_volatility=config.target_volatility,
            estimation_window=63,
            leverage_cap=config.leverage_cap,
        )
        vol_target_returns[adjusted.name] = adjusted
        exposure_table[strategy] = exposure

full_strategy_returns = pd.concat([strategy_returns, vol_target_returns], axis=1).dropna(how="any")
benchmark_aligned = full_strategy_returns[config.benchmark]


# ----------------------------------------------------------------------------
# PERFORMANCE TABLES
# ----------------------------------------------------------------------------
performance_summaries = []
for strategy in full_strategy_returns.columns:
    performance_summaries.append(
        performance_summary(
            full_strategy_returns[strategy],
            benchmark_returns=benchmark_aligned,
            strategy_name=strategy,
            risk_free_rate=config.risk_free_rate,
        )
    )
performance_table = pd.concat(performance_summaries)

turnover_table = pd.DataFrame({name: result.turnover for name, result in backtests.items()}).fillna(0)
stress_tests = stress_test_table(full_strategy_returns, config.benchmark, config.risk_free_rate)
momentum_diagnostics = signal_diagnostics(momentum_weights)


# ----------------------------------------------------------------------------
# TABS
# ----------------------------------------------------------------------------
tabs = st.tabs([
    "1. Synthèse",
    "2. Données",
    "3. Risque",
    "4. Allocation",
    "5. Backtests",
    "6. Momentum",
    "7. Vol Targeting",
    "8. Stress Tests",
    "9. Exports",
])


with tabs[0]:
    st.subheader("Synthèse exécutive")
    selected = st.selectbox("Stratégie à analyser", list(performance_table.index), index=0)
    render_metric_row(performance_table.loc[selected])
    st.plotly_chart(
        plot_cumulative_returns(full_strategy_returns, "Performance cumulée — stratégies V2"),
        use_container_width=True,
    )
    st.dataframe(style_performance_table(performance_table), use_container_width=True)

    best_sharpe = performance_table["Sharpe"].dropna().idxmax()
    best_calmar = performance_table["Calmar"].dropna().idxmax()
    least_drawdown = performance_table["Max Drawdown"].dropna().idxmax()
    c1, c2, c3 = st.columns(3)
    c1.info(f"Meilleur Sharpe : **{best_sharpe}**")
    c2.info(f"Meilleur Calmar : **{best_calmar}**")
    c3.info(f"Drawdown le moins profond : **{least_drawdown}**")


with tabs[1]:
    st.subheader("Données et contrôle qualité")
    col1, col2 = st.columns([2, 1])
    with col1:
        st.plotly_chart(plot_normalized_prices(prices, "Prix normalisés — Base 100"), use_container_width=True)
    with col2:
        st.write(f"**Début utilisé** : `{prices.index.min().date()}`")
        st.write(f"**Fin utilisée** : `{prices.index.max().date()}`")
        st.write(f"**Séances** : `{len(prices):,}`")
        st.write(f"**Actifs** : `{prices.shape[1]}`")
        st.write(f"**Benchmark** : `{config.benchmark}`")

    st.markdown("### Rapport qualité")
    st.dataframe(quality_report, use_container_width=True)

    with st.expander("Prix alignés"):
        st.dataframe(prices.tail(25), use_container_width=True)
    with st.expander("Rendements simples"):
        st.dataframe(returns.tail(25), use_container_width=True)
    with st.expander("Rendements logarithmiques"):
        st.dataframe(log_returns.tail(25), use_container_width=True)


with tabs[2]:
    st.subheader("Analyse du risque des actifs")
    st.dataframe(style_performance_table(asset_metrics), use_container_width=True)
    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(plot_correlation_heatmap(returns), use_container_width=True)
    with col2:
        st.plotly_chart(plot_rolling_volatility(returns, 63), use_container_width=True)
    st.plotly_chart(plot_drawdowns(returns, "Drawdowns des actifs"), use_container_width=True)


with tabs[3]:
    st.subheader("Optimisation statique")
    st.warning(
        "Les allocations statiques sont calculées sur l'ensemble de la période : elles servent au diagnostic, "
        "pas à une validation hors échantillon."
    )
    st.dataframe(static_weights.style.format("{:.2%}"), use_container_width=True)
    st.plotly_chart(plot_weight_bars(static_weights, "Poids des portefeuilles statiques"), use_container_width=True)

    static_perf = []
    for col in static_returns.columns:
        static_perf.append(
            performance_summary(
                static_returns[col],
                benchmark_returns=benchmark_returns,
                strategy_name=col,
                risk_free_rate=config.risk_free_rate,
            )
        )
    st.dataframe(style_performance_table(pd.concat(static_perf)), use_container_width=True)


with tabs[4]:
    st.subheader("Backtests dynamiques")
    st.plotly_chart(plot_cumulative_returns(strategy_returns, "Backtests dynamiques nets de coûts"), use_container_width=True)
    st.plotly_chart(plot_drawdowns(strategy_returns, "Drawdowns des stratégies dynamiques"), use_container_width=True)

    st.markdown("### Turnover")
    turnover_summary = pd.DataFrame({
        "Turnover total": turnover_table.sum(),
        "Turnover moyen": turnover_table.mean(),
        "Nb rééquilibrages": turnover_table.notna().sum(),
    })
    st.dataframe(turnover_summary, use_container_width=True)
    st.plotly_chart(plot_turnover(turnover_table), use_container_width=True)

    chosen_weights = st.selectbox("Poids dynamiques", list(dynamic_weights.keys()), index=1)
    if not dynamic_weights[chosen_weights].empty:
        st.plotly_chart(
            plot_weight_evolution(dynamic_weights[chosen_weights], f"Évolution des poids — {chosen_weights}"),
            use_container_width=True,
        )
        st.dataframe(dynamic_weights[chosen_weights].tail(24).style.format("{:.2%}"), use_container_width=True)


with tabs[5]:
    st.subheader("Signal Momentum")
    st.write(
        "La stratégie sélectionne les actifs les mieux classés par momentum, puis les pondère par inverse de volatilité."
    )
    momentum_col = "Momentum Top-K + Inverse Vol"
    compare = pd.concat([
        strategy_returns[momentum_col],
        strategy_returns[config.benchmark],
    ], axis=1)
    st.plotly_chart(plot_cumulative_returns(compare, "Momentum vs Benchmark"), use_container_width=True)
    st.plotly_chart(plot_weight_evolution(momentum_weights, "Poids de la stratégie Momentum"), use_container_width=True)
    st.markdown("### Diagnostics de sélection")
    st.dataframe(momentum_diagnostics.style.format({
        "Poids moyen conditionnel": "{:.2%}",
        "Poids moyen global": "{:.2%}",
    }), use_container_width=True)

    freq = (momentum_weights > 0).sum().sort_values(ascending=False)
    fig_freq = px.bar(
        x=freq.index,
        y=freq.values,
        title="Fréquence de sélection des actifs",
        labels={"x": "Actif", "y": "Nombre de périodes"},
    )
    st.plotly_chart(fig_freq, use_container_width=True)


with tabs[6]:
    st.subheader("Volatility Targeting")
    if not config.use_volatility_targeting:
        st.info("L'overlay de volatilité est désactivé.")
    else:
        st.write(
            f"Volatilité cible : **{config.target_volatility:.2%}** — levier maximum : **{config.leverage_cap:.2f}x**."
        )
        vt_cols = [col for col in vol_target_returns.columns]
        compare_vt = pd.concat([strategy_returns, vol_target_returns], axis=1).dropna(how="any")
        st.plotly_chart(plot_cumulative_returns(compare_vt, "Stratégies brutes vs overlays de volatilité"), use_container_width=True)

        chosen_exposure = st.selectbox("Multiplicateur d'exposition", list(exposure_table.columns), index=0)
        st.plotly_chart(plot_exposure_multiplier(exposure_table[chosen_exposure]), use_container_width=True)


with tabs[7]:
    st.subheader("Stress tests historiques")
    st.write(
        "Les scénarios ci-dessous examinent la réaction des stratégies pendant des épisodes de marché marquants."
    )
    if stress_tests.empty:
        st.info("Aucun stress test disponible pour la période sélectionnée.")
    else:
        st.dataframe(stress_tests, use_container_width=True)
        scenario = st.selectbox("Scénario à isoler", stress_tests["Scénario"].unique())
        st.dataframe(stress_tests[stress_tests["Scénario"] == scenario], use_container_width=True)


with tabs[8]:
    st.subheader("Exports")
    interpretation = (
        "Comparer les stratégies à travers le couple rendement-risque, la profondeur des drawdowns, "
        "la stabilité du turnover et la résistance aux stress tests. Les overlays de volatilité doivent "
        "être jugés à la fois sur la réduction du risque et sur leur impact en rendement cumulé."
    )

    excel_bytes = create_excel_export(
        prices=prices,
        returns=returns,
        benchmark_returns=benchmark_returns,
        asset_metrics=asset_metrics,
        performance_table=performance_table,
        static_weights=static_weights,
        dynamic_weights=dynamic_weights,
        strategy_returns=full_strategy_returns,
        turnover_table=turnover_table,
        stress_tests=stress_tests,
    )

    html_report = create_html_report(
        title="Rapport Portefeuille Quantitatif V2",
        performance_table=performance_table,
        stress_tests=stress_tests,
        interpretation=interpretation,
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        st.download_button(
            "📥 Excel complet",
            data=excel_bytes,
            file_name="portefeuille_quantitatif_v2.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
    with col2:
        st.download_button(
            "📥 Performances CSV",
            data=dataframe_to_csv_bytes(performance_table),
            file_name="performances_v2.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with col3:
        st.download_button(
            "📥 Rapport HTML",
            data=html_report,
            file_name="rapport_portefeuille_v2.html",
            mime="text/html",
            use_container_width=True,
        )

    st.dataframe(style_performance_table(performance_table), use_container_width=True)


st.divider()
st.caption(
    "Portefeuille Quantitatif V2 — application pédagogique avancée. "
    "Les performances historiques ne garantissent pas les performances futures."
)
