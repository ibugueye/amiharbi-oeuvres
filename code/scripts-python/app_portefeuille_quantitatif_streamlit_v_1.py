"""
Application Streamlit V1 — Portefeuille quantitatif, optimisation et backtesting
--------------------------------------------------------------------------------
Fonctionnalités principales :
- Téléchargement des données de marché via yfinance
- Analyse de qualité des données
- Calcul des rendements, risques et ratios de performance
- Optimisation statique : Equal Weight, Minimum Variance, Maximum Sharpe, Risk Parity
- Backtesting walk-forward avec rééquilibrage mensuel ou trimestriel
- Coûts de transaction
- Stratégie Momentum Top-K pondérée par inverse de volatilité
- Tableaux comparatifs, graphiques interactifs et export Excel/CSV

Commande d'exécution :
    streamlit run app.py
"""

from __future__ import annotations

import io
import re
import warnings
from dataclasses import dataclass
from datetime import date
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf

warnings.filterwarnings("ignore")

# ============================================================================
# CONFIGURATION GÉNÉRALE
# ============================================================================

TRADING_DAYS = 252
DEFAULT_TICKERS = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "META"]
DEFAULT_BENCHMARK = "SPY"

st.set_page_config(
    page_title="Portefeuille Quantitatif — Optimisation & Backtesting",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
    .block-container {
        padding-top: 1.1rem;
        padding-bottom: 2.2rem;
    }
    .metric-card {
        border: 1px solid rgba(128, 128, 128, 0.25);
        border-radius: 16px;
        padding: 0.85rem 1rem;
        background: rgba(128, 128, 128, 0.06);
    }
    .small-note {
        font-size: 0.92rem;
        opacity: 0.85;
    }
    .section-title {
        margin-top: 0.8rem;
        margin-bottom: 0.5rem;
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# ============================================================================
# STRUCTURES DE DONNÉES
# ============================================================================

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


@dataclass
class BacktestResult:
    net_returns: pd.Series
    gross_returns: pd.Series
    costs: pd.Series
    daily_weights: pd.DataFrame
    turnover: pd.Series


# ============================================================================
# OUTILS D'INTERFACE
# ============================================================================

def parse_tickers(raw_text: str) -> List[str]:
    """Convertit une saisie libre en liste de tickers uniques."""
    tokens = re.split(r"[,;\s]+", raw_text.strip())
    tickers = [token.strip().upper() for token in tokens if token.strip()]
    return list(dict.fromkeys(tickers))


def format_percent(value: float) -> str:
    if pd.isna(value):
        return "—"
    return f"{value:.2%}"


def format_ratio(value: float) -> str:
    if pd.isna(value):
        return "—"
    return f"{value:.2f}"


def render_metric_row(summary_row: pd.Series) -> None:
    cols = st.columns(5)
    metrics = [
        ("CAGR", format_percent(summary_row.get("CAGR", np.nan))),
        ("Volatilité", format_percent(summary_row.get("Volatilité annualisée", np.nan))),
        ("Sharpe", format_ratio(summary_row.get("Sharpe", np.nan))),
        ("Max Drawdown", format_percent(summary_row.get("Max Drawdown", np.nan))),
        ("Calmar", format_ratio(summary_row.get("Calmar", np.nan))),
    ]
    for col, (label, value) in zip(cols, metrics):
        col.metric(label, value)


def style_performance_table(df: pd.DataFrame):
    percent_cols = [
        "CAGR",
        "Volatilité annualisée",
        "Max Drawdown",
        "VaR 95%",
        "CVaR 95%",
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


def style_weights_table(df: pd.DataFrame):
    return df.style.format("{:.2%}", na_rep="—")


# ============================================================================
# CHARGEMENT ET PRÉPARATION DES DONNÉES
# ============================================================================

@st.cache_data(show_spinner=False, ttl=3600)
def download_prices(tickers: Tuple[str, ...], start_date: str, end_date: str) -> pd.DataFrame:
    """
    Télécharge les prix de clôture ajustés via yfinance.
    Le paramètre auto_adjust=True ajuste les séries téléchargées.
    """
    data = yf.download(
        tickers=list(tickers),
        start=start_date,
        end=end_date,
        auto_adjust=True,
        progress=False,
        group_by="column",
        multi_level_index=True,
        threads=True,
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

    prices = prices.sort_index()
    prices.index = pd.to_datetime(prices.index)
    prices = prices.replace([np.inf, -np.inf], np.nan)
    prices = prices.dropna(axis=1, how="all")

    return prices


def align_price_data(asset_prices: pd.DataFrame, benchmark_prices: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
    """Aligne les dates communes des actifs et du benchmark."""
    if asset_prices.empty or benchmark_prices.empty:
        return pd.DataFrame(), pd.Series(dtype=float)

    benchmark_series = benchmark_prices.iloc[:, 0].copy()
    benchmark_series.name = benchmark_prices.columns[0]

    common_index = asset_prices.index.intersection(benchmark_series.index)
    prices = asset_prices.loc[common_index].copy()
    benchmark = benchmark_series.loc[common_index].copy()

    prices = prices.dropna(how="any")
    benchmark = benchmark.loc[prices.index]

    return prices, benchmark


def data_quality_report(prices: pd.DataFrame) -> pd.DataFrame:
    """Rapport synthétique de qualité des données."""
    if prices.empty:
        return pd.DataFrame()

    return pd.DataFrame({
        "Observations": prices.count(),
        "Valeurs manquantes": prices.isna().sum(),
        "Date de début": prices.apply(lambda s: s.first_valid_index()),
        "Date de fin": prices.apply(lambda s: s.last_valid_index()),
        "Prix minimum": prices.min(),
        "Prix maximum": prices.max(),
    })


def compute_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Rendements simples quotidiens."""
    return prices.pct_change().replace([np.inf, -np.inf], np.nan).dropna(how="any")


def compute_log_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Rendements logarithmiques quotidiens."""
    return np.log(prices / prices.shift(1)).replace([np.inf, -np.inf], np.nan).dropna(how="any")


# ============================================================================
# MÉTRIQUES DE PERFORMANCE ET DE RISQUE
# ============================================================================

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


def drawdown_series(return_series: pd.Series) -> pd.Series:
    wealth = (1 + return_series.fillna(0)).cumprod()
    peaks = wealth.cummax()
    return wealth / peaks - 1


def max_drawdown(return_series: pd.Series) -> float:
    dd = drawdown_series(return_series)
    return dd.min() if not dd.empty else np.nan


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
    downside_deviation = np.sqrt((downside ** 2).mean()) * np.sqrt(periods_per_year)
    if downside_deviation == 0 or pd.isna(downside_deviation):
        return np.nan
    annual_excess = excess.mean() * periods_per_year
    return annual_excess / downside_deviation


def calmar_ratio(return_series: pd.Series) -> float:
    mdd = max_drawdown(return_series)
    if pd.isna(mdd) or mdd == 0:
        return np.nan
    return cagr(return_series) / abs(mdd)


def historical_var(return_series: pd.Series, confidence_level: float = 0.95) -> float:
    series = return_series.dropna()
    if series.empty:
        return np.nan
    quantile = np.quantile(series, 1 - confidence_level)
    return -quantile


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
    if aligned.empty or aligned.shape[1] < 2:
        return np.nan
    aligned.columns = ["Strategy", "Benchmark"]
    variance = aligned["Benchmark"].var(ddof=1)
    if variance == 0 or pd.isna(variance):
        return np.nan
    covariance = aligned["Strategy"].cov(aligned["Benchmark"])
    return covariance / variance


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


def performance_summary(
    return_series: pd.Series,
    benchmark_returns: Optional[pd.Series] = None,
    strategy_name: str = "Strategy",
    risk_free_rate: float = 0.0,
) -> pd.DataFrame:
    stats = {
        "CAGR": cagr(return_series),
        "Volatilité annualisée": annualized_volatility(return_series),
        "Sharpe": sharpe_ratio(return_series, risk_free_rate),
        "Sortino": sortino_ratio(return_series, risk_free_rate),
        "Max Drawdown": max_drawdown(return_series),
        "Calmar": calmar_ratio(return_series),
        "VaR 95%": historical_var(return_series, 0.95),
        "CVaR 95%": historical_cvar(return_series, 0.95),
    }

    if benchmark_returns is not None:
        stats["Beta vs Benchmark"] = beta_against_benchmark(return_series, benchmark_returns)
        stats["Tracking Error"] = tracking_error(return_series, benchmark_returns)
        stats["Information Ratio"] = information_ratio(return_series, benchmark_returns)

    return pd.DataFrame(stats, index=[strategy_name])


def asset_performance_table(
    returns: pd.DataFrame,
    benchmark_returns: pd.Series,
    risk_free_rate: float,
) -> pd.DataFrame:
    tables = []
    for col in returns.columns:
        tables.append(
            performance_summary(
                returns[col],
                benchmark_returns=benchmark_returns,
                strategy_name=col,
                risk_free_rate=risk_free_rate,
            )
        )
    return pd.concat(tables)


# ============================================================================
# GRAPHIQUES
# ============================================================================

def cumulative_returns_df(return_df: pd.DataFrame) -> pd.DataFrame:
    return (1 + return_df.fillna(0)).cumprod()


def plot_cumulative_returns(return_df: pd.DataFrame, title: str) -> go.Figure:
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


def plot_normalized_prices(prices: pd.DataFrame, title: str) -> go.Figure:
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


def plot_drawdowns(return_df: pd.DataFrame, title: str) -> go.Figure:
    dd = pd.DataFrame({col: drawdown_series(return_df[col]) for col in return_df.columns})
    fig = px.line(
        dd,
        x=dd.index,
        y=dd.columns,
        title=title,
        labels={"x": "Date", "value": "Drawdown", "variable": "Série"},
    )
    fig.update_layout(legend_title_text="", yaxis_tickformat=".0%")
    return fig


def plot_correlation_heatmap(returns: pd.DataFrame) -> go.Figure:
    corr = returns.corr()
    fig = px.imshow(
        corr,
        text_auto=".2f",
        color_continuous_scale="RdBu_r",
        zmin=-1,
        zmax=1,
        title="Matrice de corrélation des rendements",
        aspect="auto",
    )
    return fig


def plot_rolling_volatility(returns: pd.DataFrame, window: int = 63) -> go.Figure:
    rolling_vol = returns.rolling(window).std() * np.sqrt(TRADING_DAYS)
    fig = px.line(
        rolling_vol,
        x=rolling_vol.index,
        y=rolling_vol.columns,
        title=f"Volatilité annualisée glissante — fenêtre {window} jours",
        labels={"x": "Date", "value": "Volatilité", "variable": "Actif"},
    )
    fig.update_layout(legend_title_text="", yaxis_tickformat=".0%")
    return fig


def plot_weight_bars(weights_df: pd.DataFrame, title: str) -> go.Figure:
    melted = weights_df.reset_index(names="Portefeuille").melt(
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


def plot_weight_evolution(weights: pd.DataFrame, title: str) -> go.Figure:
    fig = px.area(
        weights.fillna(0),
        x=weights.index,
        y=weights.columns,
        title=title,
        labels={"x": "Date", "value": "Poids", "variable": "Actif"},
    )
    fig.update_layout(legend_title_text="", yaxis_tickformat=".0%")
    return fig


def plot_turnover(turnover_df: pd.DataFrame) -> go.Figure:
    cumulative = turnover_df.cumsum()
    fig = px.line(
        cumulative,
        x=cumulative.index,
        y=cumulative.columns,
        title="Turnover cumulé des stratégies",
        labels={"x": "Date", "value": "Turnover cumulé", "variable": "Stratégie"},
    )
    fig.update_layout(legend_title_text="")
    return fig


# ============================================================================
# OPTIMISATION DE PORTEFEUILLE
# ============================================================================

def equal_weight_portfolio(asset_names: Iterable[str]) -> pd.Series:
    assets = list(asset_names)
    n_assets = len(assets)
    if n_assets == 0:
        return pd.Series(dtype=float)
    return pd.Series(np.repeat(1 / n_assets, n_assets), index=assets, name="Equal Weight")


def ledoit_wolf_covariance(return_df: pd.DataFrame) -> pd.DataFrame:
    model = LedoitWolf()
    model.fit(return_df.values)
    covariance = pd.DataFrame(
        model.covariance_,
        index=return_df.columns,
        columns=return_df.columns,
    )
    return covariance * TRADING_DAYS


def covariance_matrix(return_df: pd.DataFrame, use_ledoit_wolf: bool) -> pd.DataFrame:
    if use_ledoit_wolf:
        return ledoit_wolf_covariance(return_df)
    return return_df.cov() * TRADING_DAYS


def _safe_max_weight(max_weight: float, n_assets: int) -> float:
    feasible_floor = 1 / max(n_assets, 1)
    return max(max_weight, feasible_floor)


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
        options={"maxiter": 500, "ftol": 1e-10},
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
        options={"maxiter": 500, "ftol": 1e-10},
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
        options={"maxiter": 500, "ftol": 1e-10},
    )

    if not result.success:
        return equal_weight_portfolio(cov_matrix.columns).rename("Risk Parity")

    return pd.Series(result.x, index=cov_matrix.columns, name="Risk Parity")


def static_portfolio_weights(
    returns: pd.DataFrame,
    risk_free_rate: float,
    use_ledoit_wolf: bool,
    max_weight: float,
) -> pd.DataFrame:
    cov = covariance_matrix(returns, use_ledoit_wolf)
    expected = returns.mean() * TRADING_DAYS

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


# ============================================================================
# BACKTEST WALK-FORWARD
# ============================================================================

def period_end_rebalance_dates(index: pd.DatetimeIndex, frequency: str) -> pd.DatetimeIndex:
    if frequency == "Mensuel":
        period = index.to_period("M")
    elif frequency == "Trimestriel":
        period = index.to_period("Q")
    else:
        period = index.to_period("M")
    locator = pd.Series(np.arange(len(index)), index=index)
    return locator.groupby(period).tail(1).index


def generate_rolling_weights(
    returns: pd.DataFrame,
    rebalance_dates: pd.DatetimeIndex,
    method: str,
    estimation_window: int,
    risk_free_rate: float,
    use_ledoit_wolf: bool,
    max_weight: float,
) -> pd.DataFrame:
    min_observations = max(63, estimation_window // 2)
    schedules: Dict[pd.Timestamp, pd.Series] = {}

    for rebalance_date in rebalance_dates:
        history = returns.loc[:rebalance_date].tail(estimation_window)
        if len(history) < min_observations:
            continue

        if method == "Equal Weight":
            weights = equal_weight_portfolio(returns.columns)
        else:
            cov = covariance_matrix(history, use_ledoit_wolf)
            expected = history.mean() * TRADING_DAYS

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
        return BacktestResult(empty, empty, empty, pd.DataFrame(), empty)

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
        position = returns.index.get_loc(rebalance_date)
        if position < len(returns.index) - 1:
            execution_date = returns.index[position + 1]
            costs.loc[execution_date] += traded_notional * transaction_cost_rate

    costs = costs.loc[valid_index]
    costs.name = "Costs"

    net_returns = gross_returns - costs
    net_returns.name = "Net Returns"

    return BacktestResult(
        net_returns=net_returns,
        gross_returns=gross_returns,
        costs=costs,
        daily_weights=daily_weights,
        turnover=turnover,
    )


# ============================================================================
# STRATÉGIE MOMENTUM
# ============================================================================

def compute_momentum_scores(
    prices: pd.DataFrame,
    lookback_days: int,
    skip_recent_days: int,
) -> pd.DataFrame:
    past_price = prices.shift(skip_recent_days)
    older_price = prices.shift(skip_recent_days + lookback_days)
    return past_price / older_price - 1


def rolling_asset_volatility(returns: pd.DataFrame, volatility_window: int) -> pd.DataFrame:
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
        common_assets = scores.index.intersection(vols.index)
        scores = scores.loc[common_assets]
        vols = vols.loc[common_assets]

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


# ============================================================================
# EXPORTS
# ============================================================================

def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=True).encode("utf-8")


def create_excel_export(
    prices: pd.DataFrame,
    returns: pd.DataFrame,
    benchmark_returns: pd.Series,
    asset_metrics: pd.DataFrame,
    performance_table: pd.DataFrame,
    static_weights: pd.DataFrame,
    rolling_weights: Dict[str, pd.DataFrame],
    strategy_returns: pd.DataFrame,
    turnover_table: pd.DataFrame,
) -> bytes:
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        prices.to_excel(writer, sheet_name="Prix")
        returns.to_excel(writer, sheet_name="Rendements actifs")
        benchmark_returns.to_frame().to_excel(writer, sheet_name="Benchmark")
        asset_metrics.to_excel(writer, sheet_name="Metrics actifs")
        performance_table.to_excel(writer, sheet_name="Metrics stratégies")
        static_weights.to_excel(writer, sheet_name="Poids statiques")
        strategy_returns.to_excel(writer, sheet_name="Backtests")
        turnover_table.to_excel(writer, sheet_name="Turnover")
        for strategy_name, weights in rolling_weights.items():
            safe_sheet = strategy_name.replace("/", "-")[:31]
            weights.to_excel(writer, sheet_name=safe_sheet)
    output.seek(0)
    return output.getvalue()


# ============================================================================
# BARRE LATÉRALE — PARAMÈTRES UTILISATEUR
# ============================================================================

st.sidebar.title("⚙️ Paramètres")
st.sidebar.caption("Configurez l'univers, le risque, les rééquilibrages et la stratégie momentum.")

raw_tickers = st.sidebar.text_area(
    "Tickers du portefeuille",
    value=", ".join(DEFAULT_TICKERS),
    help="Séparez les tickers par des virgules, des espaces ou des points-virgules.",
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
    help="10 bps = 0,10% du notional échangé.",
)

st.sidebar.divider()
st.sidebar.subheader("Optimisation & backtesting")
estimation_window = st.sidebar.slider(
    "Fenêtre d'estimation (jours)",
    min_value=126,
    max_value=756,
    value=252,
    step=21,
)
rebalance_frequency = st.sidebar.selectbox(
    "Fréquence de rééquilibrage",
    options=["Mensuel", "Trimestriel"],
    index=0,
)
max_weight_pct = st.sidebar.slider(
    "Poids maximum par actif (%)",
    min_value=20,
    max_value=100,
    value=60,
    step=5,
)
use_ledoit_wolf = st.sidebar.checkbox(
    "Utiliser Ledoit-Wolf pour la covariance",
    value=True,
)

st.sidebar.divider()
st.sidebar.subheader("Stratégie Momentum")
top_k = st.sidebar.slider("Nombre d'actifs retenus", min_value=1, max_value=6, value=3, step=1)
momentum_lookback = st.sidebar.slider("Lookback momentum (jours)", min_value=63, max_value=252, value=126, step=21)
momentum_skip = st.sidebar.slider("Jours récents ignorés", min_value=0, max_value=63, value=21, step=21)
momentum_vol_window = st.sidebar.slider("Fenêtre de volatilité (jours)", min_value=21, max_value=126, value=63, step=21)
positive_momentum_only = st.sidebar.checkbox("Ne retenir que les momentum positifs", value=True)

run_analysis = st.sidebar.button("🚀 Lancer l'analyse", type="primary", use_container_width=True)

# ============================================================================
# PAGE D'ACCUEIL
# ============================================================================

st.title("📈 Portefeuille quantitatif — Optimisation, backtesting et momentum")
st.markdown(
    """
    Cette application transforme un cas d'étude de finance quantitative en tableau de bord interactif :
    **analyse des rendements**, **mesure du risque**, **optimisation de portefeuille**, **backtesting walk-forward**
    et **stratégie momentum pondérée par inverse de volatilité**.
    """
)

if not run_analysis:
    st.info("Configurez les paramètres dans la barre latérale puis cliquez sur **Lancer l'analyse**.")
    st.stop()

# ============================================================================
# VALIDATION DES PARAMÈTRES
# ============================================================================

tickers = parse_tickers(raw_tickers)

if len(tickers) < 2:
    st.error("Veuillez saisir au moins deux tickers pour construire un portefeuille.")
    st.stop()

if not benchmark:
    st.error("Veuillez saisir un benchmark valide.")
    st.stop()

if start_date >= end_date:
    st.error("La date de début doit précéder la date de fin.")
    st.stop()

max_weight = max_weight_pct / 100
minimum_feasible_weight = 1 / len(tickers)
if max_weight < minimum_feasible_weight:
    st.warning(
        f"Le poids maximum saisi ({max_weight:.0%}) est trop faible pour {len(tickers)} actifs. "
        f"Il est automatiquement relevé à {minimum_feasible_weight:.2%}."
    )
    max_weight = minimum_feasible_weight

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
)

# ============================================================================
# CHARGEMENT DES DONNÉES
# ============================================================================

with st.spinner("Téléchargement et préparation des données de marché..."):
    asset_prices_raw = download_prices(tuple(config.tickers), str(config.start_date), str(config.end_date))
    benchmark_prices_raw = download_prices((config.benchmark,), str(config.start_date), str(config.end_date))
    prices, benchmark_prices = align_price_data(asset_prices_raw, benchmark_prices_raw)

if prices.empty or benchmark_prices.empty:
    st.error("Impossible d'obtenir des séries de prix exploitables pour les paramètres choisis.")
    st.stop()

returns = compute_returns(prices)
log_returns = compute_log_returns(prices)
benchmark_returns = benchmark_prices.pct_change().dropna()

common_returns_index = returns.index.intersection(benchmark_returns.index)
returns = returns.loc[common_returns_index]
log_returns = log_returns.loc[common_returns_index]
benchmark_returns = benchmark_returns.loc[common_returns_index]
benchmark_returns.name = config.benchmark

if returns.empty:
    st.error("Les rendements calculés sont vides. Vérifiez les tickers ou la période.")
    st.stop()

# ============================================================================
# ANALYSE DES ACTIFS ET OPTIMISATION STATIQUE
# ============================================================================

asset_metrics = asset_performance_table(
    returns=returns,
    benchmark_returns=benchmark_returns,
    risk_free_rate=config.risk_free_rate,
)

static_weights = static_portfolio_weights(
    returns=returns,
    risk_free_rate=config.risk_free_rate,
    use_ledoit_wolf=config.use_ledoit_wolf,
    max_weight=config.max_weight,
)

static_strategy_returns = pd.DataFrame({
    strategy: returns @ static_weights.loc[strategy]
    for strategy in static_weights.index
})
static_strategy_returns[config.benchmark] = benchmark_returns

# ============================================================================
# BACKTESTS DYNAMIQUES
# ============================================================================

rebalance_dates = period_end_rebalance_dates(returns.index, config.rebalance_frequency)

rolling_weight_schedules = {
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
        returns, rolling_weight_schedules["Poids Rolling Equal Weight"], config.transaction_cost_rate
    ),
    "Rolling Minimum Variance": backtest_from_weight_schedule(
        returns, rolling_weight_schedules["Poids Rolling Minimum Variance"], config.transaction_cost_rate
    ),
    "Rolling Maximum Sharpe": backtest_from_weight_schedule(
        returns, rolling_weight_schedules["Poids Rolling Maximum Sharpe"], config.transaction_cost_rate
    ),
    "Rolling Risk Parity": backtest_from_weight_schedule(
        returns, rolling_weight_schedules["Poids Rolling Risk Parity"], config.transaction_cost_rate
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

momentum_backtest = backtest_from_weight_schedule(
    returns,
    momentum_weights,
    config.transaction_cost_rate,
)

backtests["Momentum Top-K + Inverse Vol"] = momentum_backtest
rolling_weight_schedules["Poids Momentum"] = momentum_weights

strategy_returns = pd.concat({name: result.net_returns for name, result in backtests.items()}, axis=1)
strategy_returns[config.benchmark] = benchmark_returns
strategy_returns = strategy_returns.dropna(how="any")

if strategy_returns.empty:
    st.error("Les backtests dynamiques n'ont pas produit de période commune exploitable.")
    st.stop()

benchmark_aligned = strategy_returns[config.benchmark]

performance_tables = []
for strategy_name in strategy_returns.columns:
    performance_tables.append(
        performance_summary(
            strategy_returns[strategy_name],
            benchmark_returns=benchmark_aligned,
            strategy_name=strategy_name,
            risk_free_rate=config.risk_free_rate,
        )
    )
performance_table = pd.concat(performance_tables)

turnover_table = pd.DataFrame({name: result.turnover for name, result in backtests.items()}).fillna(0)

# ============================================================================
# ONGLETS DE RESTITUTION
# ============================================================================

tabs = st.tabs([
    "1. Synthèse exécutive",
    "2. Données & qualité",
    "3. Rendement & risque",
    "4. Optimisation statique",
    "5. Backtests dynamiques",
    "6. Stratégie Momentum",
    "7. Exports",
])

# ---------------------------------------------------------------------------
# TAB 1 — SYNTHÈSE EXÉCUTIVE
# ---------------------------------------------------------------------------
with tabs[0]:
    st.subheader("Synthèse comparative des stratégies")

    selectable_strategies = list(strategy_returns.columns)
    chosen_strategy = st.selectbox(
        "Stratégie à mettre en avant",
        options=selectable_strategies,
        index=0,
    )

    chosen_summary = performance_table.loc[chosen_strategy]
    render_metric_row(chosen_summary)

    st.plotly_chart(
        plot_cumulative_returns(strategy_returns, "Performance cumulée des stratégies et du benchmark"),
        use_container_width=True,
    )

    st.dataframe(style_performance_table(performance_table), use_container_width=True)

    best_sharpe = performance_table["Sharpe"].dropna().idxmax()
    best_calmar = performance_table["Calmar"].dropna().idxmax()
    lowest_drawdown = performance_table["Max Drawdown"].dropna().idxmax()

    c1, c2, c3 = st.columns(3)
    c1.info(f"Meilleur Sharpe : **{best_sharpe}**")
    c2.info(f"Meilleur Calmar : **{best_calmar}**")
    c3.info(f"Drawdown le moins profond : **{lowest_drawdown}**")

    st.markdown(
        """
        **Lecture recommandée** :
        - le **CAGR** mesure la croissance annualisée ;
        - le **Sharpe** compare le rendement à la volatilité ;
        - le **Max Drawdown** mesure la pire baisse historique ;
        - le **Calmar** relie performance et perte maximale.
        """
    )

# ---------------------------------------------------------------------------
# TAB 2 — DONNÉES ET QUALITÉ
# ---------------------------------------------------------------------------
with tabs[1]:
    st.subheader("Données de prix et contrôle qualité")

    col_a, col_b = st.columns([2, 1])
    with col_a:
        st.plotly_chart(
            plot_normalized_prices(prices, "Prix normalisés des actifs — Base 100"),
            use_container_width=True,
        )
    with col_b:
        st.write("**Période effectivement utilisée**")
        st.write(f"Début : `{prices.index.min().date()}`")
        st.write(f"Fin : `{prices.index.max().date()}`")
        st.write(f"Nombre de séances : `{len(prices):,}`")
        st.write(f"Nombre d'actifs : `{prices.shape[1]}`")
        st.write(f"Benchmark : `{config.benchmark}`")

    st.markdown("### Rapport de qualité")
    quality = data_quality_report(asset_prices_raw)
    st.dataframe(quality, use_container_width=True)

    with st.expander("Aperçu des prix alignés"):
        st.dataframe(prices.tail(20), use_container_width=True)

    with st.expander("Aperçu des rendements simples"):
        st.dataframe(returns.tail(20), use_container_width=True)

    with st.expander("Aperçu des rendements logarithmiques"):
        st.dataframe(log_returns.tail(20), use_container_width=True)

# ---------------------------------------------------------------------------
# TAB 3 — RENDEMENT ET RISQUE
# ---------------------------------------------------------------------------
with tabs[2]:
    st.subheader("Analyse rendement / risque des actifs")

    st.dataframe(style_performance_table(asset_metrics), use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(plot_correlation_heatmap(returns), use_container_width=True)
    with col2:
        st.plotly_chart(plot_rolling_volatility(returns, window=63), use_container_width=True)

    st.plotly_chart(
        plot_drawdowns(returns, "Drawdowns historiques des actifs"),
        use_container_width=True,
    )

# ---------------------------------------------------------------------------
# TAB 4 — OPTIMISATION STATIQUE
# ---------------------------------------------------------------------------
with tabs[3]:
    st.subheader("Optimisation statique — Diagnostic exploratoire")
    st.warning(
        "Ces allocations sont calculées sur l'ensemble de l'échantillon. Elles sont utiles pour comprendre "
        "les profils d'allocation, mais ne constituent pas à elles seules un backtest hors échantillon."
    )

    st.dataframe(style_weights_table(static_weights), use_container_width=True)
    st.plotly_chart(
        plot_weight_bars(static_weights, "Poids des portefeuilles statiques"),
        use_container_width=True,
    )

    static_perf_tables = []
    for strategy_name in static_strategy_returns.columns:
        static_perf_tables.append(
            performance_summary(
                static_strategy_returns[strategy_name],
                benchmark_returns=benchmark_returns,
                strategy_name=strategy_name,
                risk_free_rate=config.risk_free_rate,
            )
        )
    static_perf = pd.concat(static_perf_tables)

    st.markdown("### Performance descriptive des portefeuilles statiques")
    st.dataframe(style_performance_table(static_perf), use_container_width=True)

# ---------------------------------------------------------------------------
# TAB 5 — BACKTESTS DYNAMIQUES
# ---------------------------------------------------------------------------
with tabs[4]:
    st.subheader("Backtests walk-forward avec coûts de transaction")

    st.plotly_chart(
        plot_cumulative_returns(strategy_returns, "Backtests dynamiques nets de coûts"),
        use_container_width=True,
    )

    st.dataframe(style_performance_table(performance_table), use_container_width=True)

    turnover_summary = pd.DataFrame({
        "Turnover total": turnover_table.sum(),
        "Turnover moyen par rééquilibrage": turnover_table.mean(),
        "Nombre de rééquilibrages": turnover_table.notna().sum(),
    })
    st.markdown("### Turnover")
    st.dataframe(turnover_summary.style.format({
        "Turnover total": "{:.2f}",
        "Turnover moyen par rééquilibrage": "{:.2f}",
        "Nombre de rééquilibrages": "{:.0f}",
    }), use_container_width=True)

    st.plotly_chart(plot_turnover(turnover_table), use_container_width=True)

    selected_weights_strategy = st.selectbox(
        "Visualiser les poids d'une stratégie dynamique",
        options=list(rolling_weight_schedules.keys()),
        index=1,
    )
    selected_weights = rolling_weight_schedules[selected_weights_strategy]
    if not selected_weights.empty:
        st.plotly_chart(
            plot_weight_evolution(selected_weights, f"Évolution des poids — {selected_weights_strategy}"),
            use_container_width=True,
        )
        st.dataframe(style_weights_table(selected_weights.tail(24)), use_container_width=True)

# ---------------------------------------------------------------------------
# TAB 6 — MOMENTUM
# ---------------------------------------------------------------------------
with tabs[5]:
    st.subheader("Stratégie Momentum Top-K + pondération inverse volatilité")

    momentum_name = "Momentum Top-K + Inverse Vol"
    momentum_returns_aligned = strategy_returns[momentum_name]
    momentum_summary = performance_table.loc[momentum_name]
    render_metric_row(momentum_summary)

    momentum_only_df = pd.concat([
        momentum_returns_aligned.rename(momentum_name),
        benchmark_aligned.rename(config.benchmark),
    ], axis=1)

    st.plotly_chart(
        plot_cumulative_returns(momentum_only_df, "Momentum vs Benchmark"),
        use_container_width=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(
            plot_weight_evolution(momentum_weights, "Poids de la stratégie Momentum"),
            use_container_width=True,
        )
    with col2:
        selection_frequency = (momentum_weights > 0).sum().sort_values(ascending=False)
        fig_selection = px.bar(
            x=selection_frequency.index,
            y=selection_frequency.values,
            title="Fréquence de sélection des actifs",
            labels={"x": "Actif", "y": "Nombre de périodes"},
        )
        st.plotly_chart(fig_selection, use_container_width=True)

    gross_vs_net = pd.concat([
        momentum_backtest.gross_returns.rename("Momentum brut"),
        momentum_backtest.net_returns.rename("Momentum net"),
    ], axis=1).dropna()
    st.plotly_chart(
        plot_cumulative_returns(gross_vs_net, "Impact des coûts sur la stratégie Momentum"),
        use_container_width=True,
    )

    total_momentum_cost = momentum_backtest.costs.sum()
    st.info(f"Coût cumulé imputé au momentum sur la période simulée : **{total_momentum_cost:.2%}**")

    with st.expander("Derniers poids Momentum"):
        st.dataframe(style_weights_table(momentum_weights.tail(24)), use_container_width=True)

# ---------------------------------------------------------------------------
# TAB 7 — EXPORTS
# ---------------------------------------------------------------------------
with tabs[6]:
    st.subheader("Exports de résultats")
    st.write(
        "Téléchargez les tableaux de performance, les backtests, les poids et les séries de données pour les "
        "réutiliser dans Excel, un rapport ou une extension de l'application."
    )

    export_excel_bytes = create_excel_export(
        prices=prices,
        returns=returns,
        benchmark_returns=benchmark_returns,
        asset_metrics=asset_metrics,
        performance_table=performance_table,
        static_weights=static_weights,
        rolling_weights=rolling_weight_schedules,
        strategy_returns=strategy_returns,
        turnover_table=turnover_table,
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        st.download_button(
            label="📥 Télécharger le classeur Excel",
            data=export_excel_bytes,
            file_name="portefeuille_quantitatif_resultats.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
    with col2:
        st.download_button(
            label="📥 Télécharger les performances CSV",
            data=dataframe_to_csv_bytes(performance_table),
            file_name="performances_strategies.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with col3:
        st.download_button(
            label="📥 Télécharger les backtests CSV",
            data=dataframe_to_csv_bytes(strategy_returns),
            file_name="backtests_strategies.csv",
            mime="text/csv",
            use_container_width=True,
        )

    st.markdown("### Aperçu du tableau consolidé")
    st.dataframe(style_performance_table(performance_table), use_container_width=True)

# ============================================================================
# PIED DE PAGE
# ============================================================================

st.divider()
st.caption(
    "Application pédagogique de finance quantitative. Les résultats historiques ne constituent pas une promesse "
    "de performance future. Pour un usage professionnel, renforcer la qualité des données, le modèle de coûts, "
    "les stress tests, la gouvernance et la validation hors échantillon."
)
