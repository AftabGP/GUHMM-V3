"""Early Warning System — traffic light classification + alert generation.

Literature-grounded thresholds for macroprudential monitoring:
- Credit gap: Drehmann & Tsatsaronis (2014) CCyB trigger
- DSR: Drehmann & Juselius (2014) debt service ratio
- HPI deviation: Lang et al. (2019) ECB d-SRI
- SRISK share: Brownlees & Engle (2017)
- VIX: IMF/FSB/BIS (2016) macroprudential framework
- Minsky stage: Minsky (1986) financial instability hypothesis

Composite rule: Red if >=2 Red; Amber if >=2 Amber or 1 Red; else Green.
Matches IMF macroprudential graduated response framework.
"""

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class TrafficLight(str, Enum):
    """Traffic light state for a single EWS indicator."""

    GREEN = "green"
    AMBER = "amber"
    RED = "red"


class AlertLevel(str, Enum):
    """Alert severity level."""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class MinskyStage(str, Enum):
    """Minsky financial fragility stage."""

    HEDGE = "hedge"
    SPECULATIVE = "speculative"
    PONZI = "ponzi"


@dataclass(frozen=True)
class EWSThresholds:
    """Literature-grounded thresholds for EWS traffic lights.

    Every threshold has a citation — auditable for journal submission.
    """

    # Credit-to-GDP gap (pp above HP-filter trend)
    # Drehmann & Tsatsaronis (2014): >2pp triggers CCyB, >10pp extreme
    credit_gap_amber: float = 2.0
    credit_gap_red: float = 10.0

    # Debt service ratio (% of income)
    # Drehmann & Juselius (2014): strong predictor at 1-4Q horizon
    dsr_amber: float = 20.0
    dsr_red: float = 25.0

    # House price index deviation from trend (%)
    # Lang et al. (2019) ECB d-SRI: property price-to-income ratio
    hpi_dev_amber: float = 5.0
    hpi_dev_red: float = 20.0

    # SRISK as share of GDP (%)
    # Brownlees & Engle (2017): aggregate systemic risk measure
    srisk_share_amber: float = 5.0
    srisk_share_red: float = 15.0

    # VIX index level
    # IMF/FSB/BIS (2016): market stress proxy
    vix_amber: float = 20.0
    vix_red: float = 30.0


DEFAULT_THRESHOLDS = EWSThresholds()


@dataclass(frozen=True)
class EWSIndicators:
    """Seven EWS indicators for a single country-quarter.

    These feed the traffic light system.
    """

    credit_gap: float = 0.0       # pp above trend
    dsr: float = 15.0             # % of income
    hpi_deviation: float = 0.0    # % above trend
    srisk_share: float = 3.0      # % of GDP
    minsky_stage: str = "hedge"   # hedge / speculative / ponzi
    vix: float = 15.0             # index level
    gar_5th: float = 0.5          # Growth-at-Risk 5th percentile (%)


@dataclass(frozen=True)
class TrafficLightState:
    """Traffic light state for a single country."""

    country_code: str
    timestamp: str  # ISO 8601

    # Per-indicator lights
    credit_gap_light: str   # green / amber / red
    dsr_light: str
    hpi_light: str
    srisk_light: str
    minsky_light: str
    vix_light: str

    # Composite
    composite_light: str
    n_red: int
    n_amber: int
    n_green: int

    # Underlying values
    indicators: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Alert:
    """Alert generated on traffic light transition."""

    alert_id: str
    timestamp: str  # ISO 8601
    country_code: str
    level: str      # info / warning / critical
    indicator: str
    message: str
    previous_light: str
    current_light: str
    value: float


class EarlyWarningSystem:
    """Traffic light EWS with alert generation.

    Thread-safe: internal lock guards state and alert list.
    Thresholds are literature-grounded and frozen.
    """

    def __init__(
        self,
        thresholds: EWSThresholds = DEFAULT_THRESHOLDS,
        max_alerts: int = 1000,
    ) -> None:
        self.thresholds = thresholds
        self.max_alerts = max_alerts
        self._lock = threading.Lock()
        self._traffic_lights: dict[str, TrafficLightState] = {}
        self._alerts: list[Alert] = []

    def classify_traffic_light(
        self, indicator: str, value: float
    ) -> TrafficLight:
        """Classify a single indicator value into Green/Amber/Red.

        Args:
            indicator: One of credit_gap, dsr, hpi_deviation, srisk_share, vix, minsky.
            value: Indicator value (for minsky: 0=hedge, 1=speculative, 2=ponzi).

        Returns:
            TrafficLight classification.
        """
        t = self.thresholds

        if indicator == "credit_gap":
            if value >= t.credit_gap_red:
                return TrafficLight.RED
            elif value >= t.credit_gap_amber:
                return TrafficLight.AMBER
            return TrafficLight.GREEN

        elif indicator == "dsr":
            if value >= t.dsr_red:
                return TrafficLight.RED
            elif value >= t.dsr_amber:
                return TrafficLight.AMBER
            return TrafficLight.GREEN

        elif indicator == "hpi_deviation":
            if value >= t.hpi_dev_red:
                return TrafficLight.RED
            elif value >= t.hpi_dev_amber:
                return TrafficLight.AMBER
            return TrafficLight.GREEN

        elif indicator == "srisk_share":
            if value >= t.srisk_share_red:
                return TrafficLight.RED
            elif value >= t.srisk_share_amber:
                return TrafficLight.AMBER
            return TrafficLight.GREEN

        elif indicator == "vix":
            if value >= t.vix_red:
                return TrafficLight.RED
            elif value >= t.vix_amber:
                return TrafficLight.AMBER
            return TrafficLight.GREEN

        elif indicator == "minsky":
            if value >= 2.0:  # Ponzi
                return TrafficLight.RED
            elif value >= 1.0:  # Speculative
                return TrafficLight.AMBER
            return TrafficLight.GREEN

        return TrafficLight.GREEN

    def compute_traffic_lights(
        self,
        country_code: str,
        indicators: EWSIndicators,
    ) -> TrafficLightState:
        """Compute all traffic lights for a country from EWS indicators.

        Args:
            country_code: ISO 3166-1 alpha-2 code.
            indicators: Current EWS indicator values.

        Returns:
            Complete TrafficLightState including composite.
        """
        minsky_val = {
            "hedge": 0.0,
            "speculative": 1.0,
            "ponzi": 2.0,
        }.get(indicators.minsky_stage, 0.0)

        lights = {
            "credit_gap": self.classify_traffic_light("credit_gap", indicators.credit_gap),
            "dsr": self.classify_traffic_light("dsr", indicators.dsr),
            "hpi_deviation": self.classify_traffic_light("hpi_deviation", indicators.hpi_deviation),
            "srisk_share": self.classify_traffic_light("srisk_share", indicators.srisk_share),
            "vix": self.classify_traffic_light("vix", indicators.vix),
            "minsky": self.classify_traffic_light("minsky", minsky_val),
        }

        light_values = list(lights.values())
        composite = self._compute_composite(light_values)
        n_red = sum(1 for l in light_values if l == TrafficLight.RED)
        n_amber = sum(1 for l in light_values if l == TrafficLight.AMBER)
        n_green = sum(1 for l in light_values if l == TrafficLight.GREEN)

        now = datetime.now(timezone.utc).isoformat()

        state = TrafficLightState(
            country_code=country_code,
            timestamp=now,
            credit_gap_light=lights["credit_gap"].value,
            dsr_light=lights["dsr"].value,
            hpi_light=lights["hpi_deviation"].value,
            srisk_light=lights["srisk_share"].value,
            minsky_light=lights["minsky"].value,
            vix_light=lights["vix"].value,
            composite_light=composite.value,
            n_red=n_red,
            n_amber=n_amber,
            n_green=n_green,
            indicators={
                "credit_gap": indicators.credit_gap,
                "dsr": indicators.dsr,
                "hpi_deviation": indicators.hpi_deviation,
                "srisk_share": indicators.srisk_share,
                "minsky_stage": indicators.minsky_stage,
                "vix": indicators.vix,
                "gar_5th": indicators.gar_5th,
            },
        )

        # Store and check for alerts
        with self._lock:
            previous = self._traffic_lights.get(country_code)
            self._traffic_lights[country_code] = state
            if previous is not None:
                new_alerts = self.check_alerts(country_code, previous, state)
                self._alerts.extend(new_alerts)
                # Trim old alerts
                if len(self._alerts) > self.max_alerts:
                    self._alerts = self._alerts[-self.max_alerts:]

        return state

    def _compute_composite(
        self, lights: list[TrafficLight]
    ) -> TrafficLight:
        """Composite traffic light: Red if >=2 Red; Amber if >=2 Amber or 1 Red.

        Follows IMF/FSB/BIS (2016) graduated macroprudential response framework.
        """
        n_red = sum(1 for l in lights if l == TrafficLight.RED)
        n_amber = sum(1 for l in lights if l == TrafficLight.AMBER)

        if n_red >= 2:
            return TrafficLight.RED
        if n_amber >= 2 or n_red >= 1:
            return TrafficLight.AMBER
        return TrafficLight.GREEN

    def check_alerts(
        self,
        country_code: str,
        previous: TrafficLightState,
        current: TrafficLightState,
    ) -> list[Alert]:
        """Generate alerts on traffic light transitions.

        Only generates alerts when a light changes state (no duplicate alerts).
        Critical for Red transitions, Warning for Amber, Info for Green (de-escalation).
        """
        alerts: list[Alert] = []
        now = datetime.now(timezone.utc).isoformat()

        indicator_pairs = [
            ("credit_gap", previous.credit_gap_light, current.credit_gap_light),
            ("dsr", previous.dsr_light, current.dsr_light),
            ("hpi_deviation", previous.hpi_light, current.hpi_light),
            ("srisk_share", previous.srisk_light, current.srisk_light),
            ("minsky", previous.minsky_light, current.minsky_light),
            ("vix", previous.vix_light, current.vix_light),
        ]

        for indicator, prev_light, curr_light in indicator_pairs:
            if prev_light == curr_light:
                continue

            value = current.indicators.get(indicator, 0.0)
            if isinstance(value, str):
                value = 0.0

            if curr_light == "red":
                level = AlertLevel.CRITICAL.value
                message = f"{country_code} {indicator} escalated to RED ({value:.1f})"
            elif curr_light == "amber":
                level = AlertLevel.WARNING.value
                message = f"{country_code} {indicator} moved to AMBER ({value:.1f})"
            else:
                level = AlertLevel.INFO.value
                message = f"{country_code} {indicator} de-escalated to GREEN ({value:.1f})"

            alerts.append(Alert(
                alert_id=str(uuid.uuid4())[:12],
                timestamp=now,
                country_code=country_code,
                level=level,
                indicator=indicator,
                message=message,
                previous_light=prev_light,
                current_light=curr_light,
                value=value,
            ))

        # Composite transition
        if previous.composite_light != current.composite_light:
            if current.composite_light == "red":
                level = AlertLevel.CRITICAL.value
                message = f"{country_code} composite risk escalated to RED"
            elif current.composite_light == "amber":
                level = AlertLevel.WARNING.value
                message = f"{country_code} composite risk moved to AMBER"
            else:
                level = AlertLevel.INFO.value
                message = f"{country_code} composite risk de-escalated to GREEN"

            alerts.append(Alert(
                alert_id=str(uuid.uuid4())[:12],
                timestamp=now,
                country_code=country_code,
                level=level,
                indicator="composite",
                message=message,
                previous_light=previous.composite_light,
                current_light=current.composite_light,
                value=0.0,
            ))

        return alerts

    def get_all_traffic_lights(self) -> dict[str, TrafficLightState]:
        """Thread-safe read of all traffic light states."""
        with self._lock:
            return dict(self._traffic_lights)

    def get_traffic_light(self, country_code: str) -> TrafficLightState | None:
        """Thread-safe read of a single country's traffic light state."""
        with self._lock:
            return self._traffic_lights.get(country_code)

    def get_alerts(
        self,
        country_code: str | None = None,
        level: str | None = None,
        limit: int = 100,
    ) -> list[Alert]:
        """Thread-safe filtered read of alerts.

        Args:
            country_code: Filter by country (None = all).
            level: Filter by alert level (None = all).
            limit: Maximum alerts to return (most recent first).

        Returns:
            List of matching alerts, newest first.
        """
        with self._lock:
            alerts = list(self._alerts)

        if country_code:
            alerts = [a for a in alerts if a.country_code == country_code]
        if level:
            alerts = [a for a in alerts if a.level == level]

        return list(reversed(alerts[-limit:]))
