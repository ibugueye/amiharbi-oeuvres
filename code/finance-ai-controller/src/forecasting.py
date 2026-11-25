"""
Analyse prédictive : prévision de la dépense future par centre de coût.

Stratégie : ARIMA (statsmodels) sur chaque série mensuelle par centre de coût,
avec repli automatique sur une régression linéaire simple si l'historique est
trop court ou si l'ajustement ARIMA échoue (ce qui peut arriver sur des séries
courtes ou trop bruitées).
"""
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from statsmodels.tsa.arima.model import ARIMA

warnings.filterwarnings("ignore")  # statsmodels est bavard sur les séries courtes

FORECAST_HORIZON_MONTHS = 3
MIN_POINTS_FOR_ARIMA = 12


@dataclass
class ForecastResult:
    cost_center: str
    method: str  # "ARIMA" ou "Régression linéaire"
    history: pd.DataFrame        # month, actual_spend
    forecast: pd.DataFrame       # month, forecast, lower_ci, upper_ci


def _forecast_arima(series: pd.Series, horizon: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    model = ARIMA(series.values, order=(1, 1, 1))
    fit = model.fit()
    result = fit.get_forecast(steps=horizon)
    mean = result.predicted_mean
    ci = result.conf_int(alpha=0.2)  # intervalle de confiance à 80%
    return mean, ci[:, 0], ci[:, 1]


def _forecast_linear(series: pd.Series, horizon: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    X = np.arange(len(series)).reshape(-1, 1)
    y = series.values
    model = LinearRegression().fit(X, y)
    future_X = np.arange(len(series), len(series) + horizon).reshape(-1, 1)
    mean = model.predict(future_X)
    residual_std = float(np.std(y - model.predict(X))) or 1.0
    lower = mean - 1.28 * residual_std
    upper = mean + 1.28 * residual_std
    return mean, lower, upper


def forecast_cost_center(actuals: pd.DataFrame, cost_center: str,
                          horizon: int = FORECAST_HORIZON_MONTHS) -> ForecastResult:
    """Prévoit la dépense des `horizon` prochains mois pour un centre de coût donné."""
    hist = (
        actuals[actuals.cost_center == cost_center]
        .sort_values("month")[["month", "actual_spend"]]
        .reset_index(drop=True)
    )
    series = hist.set_index("month")["actual_spend"]

    method = "ARIMA"
    try:
        if len(series) < MIN_POINTS_FOR_ARIMA:
            raise ValueError("historique trop court pour ARIMA")
        mean, lower, upper = _forecast_arima(series, horizon)
    except Exception:
        method = "Régression linéaire"
        mean, lower, upper = _forecast_linear(series, horizon)

    last_month = hist["month"].max()
    future_months = pd.date_range(last_month + pd.offsets.MonthBegin(1),
                                   periods=horizon, freq="MS")

    forecast_df = pd.DataFrame({
        "month": future_months,
        "forecast": np.maximum(mean, 0),
        "lower_ci": np.maximum(lower, 0),
        "upper_ci": np.maximum(upper, 0),
    })

    return ForecastResult(cost_center=cost_center, method=method,
                           history=hist, forecast=forecast_df)


def forecast_all(actuals: pd.DataFrame, horizon: int = FORECAST_HORIZON_MONTHS) -> dict[str, ForecastResult]:
    results = {}
    for cc in sorted(actuals["cost_center"].unique()):
        results[cc] = forecast_cost_center(actuals, cc, horizon)
    return results


if __name__ == "__main__":
    from data_prep import load_and_prepare

    data = load_and_prepare()
    results = forecast_all(data["actuals"])
    for cc, res in results.items():
        total_forecast = res.forecast["forecast"].sum()
        print(f"{cc:25s} [{res.method:20s}] "
              f"prévision {FORECAST_HORIZON_MONTHS} mois : {total_forecast:,.0f} EUR")
