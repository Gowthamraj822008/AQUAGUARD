import time
import json
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from simulation import run_scenario
from detector import detect_leak
from localizer import (
    CANDIDATE_PIPES,
    POSITION_FRACTIONS,
    POSITION_SENSORS,
    estimate_within_pipe_position,
    get_fingerprint,
)
from openrouter_assistant import ask_aquaguard

# Optional network-map integration. The dashboard remains usable if the
# map module is unavailable or exposes a different rendering helper.
MAP_AVAILABLE = False
MAP_ERROR = None
render_network_map = None
get_pipe_information = None

try:
    from network_map import render_network_map, get_pipe_information
    MAP_AVAILABLE = True
except Exception as first_error:
    try:
        from network_map import build_network_figure, get_pipe_information
        MAP_AVAILABLE = True
        render_network_map = None
    except Exception as second_error:
        build_network_figure = None
        MAP_ERROR = f"{first_error}; {second_error}"

try:
    from network_map import build_network_figure
except Exception:
    build_network_figure = None


# ---------------------------------------------------------------------
# PAGE CONFIGURATION
# ---------------------------------------------------------------------
st.set_page_config(
    page_title="AquaGuard | Water Network Command Centre",
    page_icon="💧",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ---------------------------------------------------------------------
# SESSION STATE
# ---------------------------------------------------------------------
DEFAULT_STATE = {
    "detection": None,
    "localisation": None,
    "clicked_pipe": None,
    "analysis_events": [],
}

for key, value in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ---------------------------------------------------------------------
# CACHED HYDRAULIC SIMULATIONS
# ---------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def get_normal_data():
    return run_scenario()


@st.cache_data(show_spinner=False)
def get_leak_data(pipe, diameter, position_percent):
    return run_scenario(
        leak_diameter_cm=float(diameter),
        leak_pipe=str(pipe),
        leak_position=float(position_percent) / 100.0,
    )


@st.cache_data(show_spinner=False)
def get_fingerprint_library(diameter):
    """Five-sensor candidate-pipe library; retains the existing ranking method."""
    normal = get_normal_data()
    fingerprints = {}

    skipped_pipes = []
    for pipe in CANDIDATE_PIPES:
        observed = get_leak_data(str(pipe), float(diameter), 50)
        try:
            fingerprint, valid_count = get_fingerprint(normal, observed)
            fingerprints[str(pipe)] = fingerprint
        except ValueError as error:
            # Some candidate pipes do not produce enough matching operating-
            # state samples in the configured time window. Skip those pipes
            # instead of crashing the complete Streamlit dashboard.
            skipped_pipes.append((str(pipe), str(error)))

    if not fingerprints:
        details = "; ".join(f"Pipe {pipe}: {reason}" for pipe, reason in skipped_pipes)
        raise ValueError(
            "No candidate pipes produced enough matching operating-state readings "
            "for fingerprint ranking. Try another leak diameter or review the "
            f"operating-state filter. Details: {details}"
        )

    return fingerprints


@st.cache_data(show_spinner=False)
def get_position_fingerprint_library(pipe, diameter):
    """Calibrated two-sensor position fingerprints for the selected pipe."""
    normal = get_normal_data()
    fingerprints = {}

    for fraction in POSITION_FRACTIONS:
        observed = run_scenario(
            leak_diameter_cm=float(diameter),
            leak_pipe=str(pipe),
            leak_position=float(fraction),
        )
        fingerprint, _ = get_fingerprint(
            normal,
            observed,
            sensors=POSITION_SENSORS,
        )
        fingerprints[float(fraction)] = fingerprint

    return fingerprints


# ---------------------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------------------
def scenario_signature(pipe, diameter, position):
    return (str(pipe), float(diameter), int(position))


def current_scenario_signature():
    return scenario_signature(
        st.session_state["scenario_pipe"],
        st.session_state["scenario_diameter"],
        st.session_state["scenario_position"],
    )


def first_detection_time(report):
    alerts = report[report["leak_detected"]]
    return alerts.index[0] if not alerts.empty else None


def make_pipe_position_figure(position_percent, pipe_label, start_label, end_label):
    """Clear schematic showing the estimated leak point along a pipe."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=[0, 100],
            y=[0, 0],
            mode="lines",
            line=dict(color="#3C6E86", width=13),
            hoverinfo="skip",
            showlegend=False,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[position_percent],
            y=[0],
            mode="markers+text",
            marker=dict(
                size=23,
                color="#FF6B6B",
                line=dict(color="#FFFFFF", width=2),
                symbol="circle",
            ),
            text=[f"{position_percent:.2f}%"],
            textposition="top center",
            textfont=dict(color="#FF8A8A", size=13),
            name="Estimated leak point",
            hovertemplate=(
                f"<b>{pipe_label}</b><br>"
                "Position: %{x:.2f}%<extra></extra>"
            ),
        )
    )
    fig.add_annotation(
        x=0, y=-0.34, text=start_label, showarrow=False,
        xanchor="left", font=dict(color="#9FB5C5", size=11),
    )
    fig.add_annotation(
        x=100, y=-0.34, text=end_label, showarrow=False,
        xanchor="right", font=dict(color="#9FB5C5", size=11),
    )
    fig.update_layout(
        height=175,
        margin=dict(l=10, r=10, t=38, b=25),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(
            range=[-3, 103],
            showgrid=False,
            zeroline=False,
            showticklabels=False,
            fixedrange=True,
        ),
        yaxis=dict(
            range=[-0.65, 0.65],
            showgrid=False,
            zeroline=False,
            showticklabels=False,
            fixedrange=True,
        ),
        showlegend=False,
        title=dict(
            text=f"{pipe_label} · estimated leak position",
            x=0.02,
            font=dict(size=14, color="#D8E7EF"),
        ),
    )
    return fig


def sensor_status_data(residuals, report):
    sensor_map = {
        "P_20": "Node 20",
        "P_15": "Node 15",
        "P_40": "Node 40",
        "P_127": "Node 127",
        "P_143": "Node 143",
    }
    available = [c for c in sensor_map if c in residuals.columns]
    if not available:
        return []

    latest = residuals.iloc[-1]
    valid_report = report[report["valid_operating_state"]] if "valid_operating_state" in report.columns else report
    first_alert = first_detection_time(report)
    alert_row = report.loc[first_alert] if first_alert is not None else None

    cards = []
    for col in available:
        value = float(latest[col])
        alert_value = None
        if alert_row is not None:
            residual_col = f"{col}_residual"
            if residual_col in alert_row.index:
                alert_value = float(alert_row[residual_col])
        cards.append({
            "column": col,
            "name": sensor_map[col],
            "latest": value,
            "alert_value": alert_value,
            "valid_count": len(valid_report),
        })
    return cards



def build_ai_context(detection, localisation, scenario_is_current):
    """Build a compact, factual context from the currently displayed analysis."""
    context = {
        "platform": "AquaGuard simulation-based hydraulic leak detection and localisation prototype",
        "network": "EPANET Net3",
        "scenario_status": "current" if scenario_is_current else "not current / previous scenario",
        "live_sensor_data": False,
        "limitations": [
            "This is a simulation-based prototype, not a live field monitoring system.",
            "Do not claim field validation, real-world accuracy, actual water savings, or physical crack detection.",
            "Candidate ranking is based on hydraulic fingerprint similarity.",
            "Within-pipe position is a calibrated simulation estimate."
        ],
    }

    if detection is None:
        context["analysis_status"] = "No leak detection has been run yet."
        return context

    report = detection.get("report")
    residuals = detection.get("residuals")
    context["scenario"] = {
        "simulated_leak_pipe": str(detection.get("selected_pipe")),
        "leak_diameter_cm": detection.get("diameter"),
        "simulated_leak_position_percent": detection.get("simulated_position_percent"),
        "analysis_runtime_seconds": detection.get("elapsed"),
        "completed_at": detection.get("completed_at"),
    }

    if report is not None and not report.empty:
        alert_time = first_detection_time(report)
        detection_info = {
            "leak_detected": alert_time is not None,
            "first_detection_time_hours": float(alert_time) if alert_time is not None else None,
            "total_time_steps": int(len(report)),
        }
        if "valid_operating_state" in report.columns:
            detection_info["valid_operating_state_readings"] = int(
                report["valid_operating_state"].fillna(False).sum()
            )
        if "sensor_agreement" in report.columns and alert_time is not None:
            detection_info["sensor_agreement_at_first_alert"] = int(
                report.loc[alert_time, "sensor_agreement"]
            )
        if "leak_detected" in report.columns:
            detection_info["alert_readings"] = int(
                report["leak_detected"].fillna(False).sum()
            )
        context["detection"] = detection_info

        if residuals is not None and not residuals.empty:
            sensor_names = ["P_20", "P_15", "P_40", "P_127", "P_143"]
            available = [name for name in sensor_names if name in residuals.columns]
            context["latest_pressure_residuals_m"] = {
                name: round(float(residuals.iloc[-1][name]), 6)
                for name in available
                if pd.notna(residuals.iloc[-1][name])
            }
            if alert_time is not None and alert_time in residuals.index:
                context["pressure_residuals_at_first_alert_m"] = {
                    name: round(float(residuals.loc[alert_time, name]), 6)
                    for name in available
                    if pd.notna(residuals.loc[alert_time, name])
                }

    if localisation is None:
        context["localisation_status"] = "Localisation has not been run."
    else:
        ranking = localisation.get("ranking")
        top_candidates = []
        if ranking is not None and not ranking.empty:
            for _, row in ranking.head(10).iterrows():
                top_candidates.append({
                    "rank": int(row["Rank"]) if "Rank" in row else None,
                    "pipe": str(row["Pipe"]),
                    "fingerprint_distance": round(float(row["Distance"]), 8),
                })

        fraction = localisation.get("position_fraction")
        context["localisation"] = {
            "top_ranked_candidate_pipe": str(localisation.get("best_pipe")),
            "top_10_candidate_pipes": top_candidates,
            "position_estimated_for_pipe": str(localisation.get("position_pipe")),
            "estimated_position_percent": round(float(fraction) * 100, 3)
                if fraction is not None else None,
            "estimated_distance_from_pipe_start_m": localisation.get("position_distance"),
            "pipe_length_m": localisation.get("pipe_length"),
            "position_fingerprint_distance": localisation.get("position_fingerprint_distance"),
            "valid_position_readings": localisation.get("position_valid_count"),
        }

    return context


# ---------------------------------------------------------------------
# VISUAL DESIGN
# ---------------------------------------------------------------------
st.markdown(
    """
<style>
:root { --ag-cyan:#42D6E8; --ag-blue:#2387B8; --ag-muted:#9DB5C5; }
.stApp {
  background:
    radial-gradient(circle at 8% 0%, rgba(0,180,216,.12), transparent 27%),
    radial-gradient(circle at 95% 10%, rgba(35,135,184,.10), transparent 25%),
    var(--background-color);
}
[data-testid="stSidebar"] { border-right:1px solid rgba(100,180,210,.18); }
.ag-hero {
  padding:1.35rem 1.55rem; border:1px solid rgba(66,214,232,.25);
  border-radius:18px;
  background:linear-gradient(115deg,rgba(0,119,182,.25),rgba(0,180,216,.07) 58%,rgba(2,62,138,.18));
  margin-bottom:1rem;
}
.ag-kicker { color:#55d6e8; font-size:.74rem; font-weight:800; letter-spacing:.16em; text-transform:uppercase; }
.ag-title { font-size:clamp(2rem,4vw,3rem); font-weight:850; letter-spacing:-.045em; margin:.12rem 0; }
.ag-subtitle { color:rgba(220,240,250,.78); font-size:1rem; }
.ag-pill {
  display:inline-block; padding:.28rem .65rem; border-radius:999px; font-size:.72rem;
  border:1px solid rgba(85,214,232,.35); color:#8cecf3; background:rgba(0,150,180,.10);
  margin:.55rem .35rem 0 0;
}
.ag-panel {
  padding:.85rem 1rem; border:1px solid rgba(120,190,220,.16);
  background:rgba(100,180,210,.045); border-radius:13px; margin-bottom:.55rem;
}
.ag-note {
  padding:.8rem 1rem; border-left:3px solid #22b8cf;
  background:rgba(34,184,207,.08); border-radius:8px;
}
.ag-small { color:#9DB5C5; font-size:.82rem; }
div[data-testid="stMetric"] {
  background:rgba(100,180,210,.055); border:1px solid rgba(120,190,220,.14);
  padding:.8rem 1rem; border-radius:13px;
}
div.stButton > button, div.stDownloadButton > button { border-radius:10px; font-weight:650; }
div[data-testid="stTabs"] button { font-weight:700; }
div[data-testid="stDataFrame"] { border:1px solid rgba(120,190,220,.16); border-radius:12px; overflow:hidden; }
</style>
<div class="ag-hero">
  <div class="ag-kicker">Water Network Intelligence Platform</div>
  <div class="ag-title">💧 AquaGuard</div>
  <div class="ag-subtitle">Intelligent leak detection · Hydraulic fingerprinting · Network monitoring</div>
  <div>
    <span class="ag-pill">NET3 DIGITAL TWIN</span>
    <span class="ag-pill">MULTI-SENSOR ANALYTICS</span>
    <span class="ag-pill">SIMULATION MODE</span>
  </div>
</div>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------
# SIDEBAR · SCENARIO BUILDER
# ---------------------------------------------------------------------
st.sidebar.markdown("## 💧 AquaGuard")
st.sidebar.caption("WATER NETWORK COMMAND CENTRE")
st.sidebar.divider()
st.sidebar.subheader("Scenario Builder")

if "scenario_pipe" not in st.session_state:
    st.session_state["scenario_pipe"] = "151" if "151" in CANDIDATE_PIPES else CANDIDATE_PIPES[0]
if "scenario_diameter" not in st.session_state:
    st.session_state["scenario_diameter"] = 2
if "scenario_position" not in st.session_state:
    st.session_state["scenario_position"] = 37

st.sidebar.selectbox(
    "Simulated leak pipe",
    options=[str(p) for p in CANDIDATE_PIPES],
    key="scenario_pipe",
)
st.sidebar.select_slider(
    "Leak diameter (cm)",
    options=[1, 2, 3, 5],
    key="scenario_diameter",
)
st.sidebar.slider(
    "Simulated leak position (%)",
    min_value=10,
    max_value=90,
    step=1,
    key="scenario_position",
    help="0% is the pipe's start junction; 100% is its end junction.",
)

st.sidebar.markdown(
    '<div class="ag-note"><b>Simulation mode</b><br>Net3 hydraulic model · No live field sensors connected.</div>',
    unsafe_allow_html=True,
)
st.sidebar.caption("Run detection first, then run localisation using the same scenario settings.")

detection = st.session_state["detection"]
localisation = st.session_state["localisation"]
current_signature = current_scenario_signature()
stored_signature = detection.get("scenario_signature") if detection else None
scenario_is_current = detection is not None and stored_signature == current_signature

if detection is not None and not scenario_is_current:
    st.sidebar.warning(
        "Scenario settings changed after the last analysis. Clear or rerun detection before using these results."
    )

st.sidebar.divider()
st.sidebar.subheader("Analysis Operations")

run_detection = st.sidebar.button(
    "①  Run Leak Detection",
    type="primary",
    use_container_width=True,
)
run_localisation = st.sidebar.button(
    "②  Run Leak Localisation",
    use_container_width=True,
    disabled=not scenario_is_current,
)

if st.sidebar.button("Clear Analysis", use_container_width=True):
    st.session_state["detection"] = None
    st.session_state["localisation"] = None
    st.session_state["clicked_pipe"] = None
    st.session_state["analysis_events"] = []
    st.rerun()

if st.sidebar.button("Clear simulation cache", use_container_width=True):
    get_normal_data.clear()
    get_leak_data.clear()
    get_fingerprint_library.clear()
    get_position_fingerprint_library.clear()
    st.sidebar.success("Simulation cache cleared.")


# ---------------------------------------------------------------------
# RUN DETECTION
# ---------------------------------------------------------------------
if run_detection:
    st.session_state["detection"] = None
    st.session_state["localisation"] = None
    st.session_state["clicked_pipe"] = None

    pipe = str(st.session_state["scenario_pipe"])
    diameter = float(st.session_state["scenario_diameter"])
    position = int(st.session_state["scenario_position"])
    signature = scenario_signature(pipe, diameter, position)

    try:
        start = time.perf_counter()
        with st.spinner("Running Net3 hydraulic simulation and multi-sensor detection..."):
            normal = get_normal_data()
            observed = get_leak_data(pipe, diameter, position)
            report, residuals = detect_leak(normal, observed)
        elapsed = time.perf_counter() - start

        st.session_state["detection"] = {
            "normal": normal,
            "observed": observed,
            "report": report,
            "residuals": residuals,
            "selected_pipe": pipe,
            "diameter": diameter,
            "simulated_position_percent": position,
            "scenario_signature": signature,
            "elapsed": elapsed,
            "completed_at": datetime.now().strftime("%H:%M:%S"),
        }
        st.session_state["analysis_events"].append({
            "time": datetime.now().strftime("%H:%M:%S"),
            "event": f"Leak detection completed · Pipe {pipe}",
            "status": "Complete",
        })
        st.success(f"Leak detection completed in {elapsed:.2f} seconds.")
    except Exception as error:
        st.error(f"Leak detection failed: {error}")
        st.exception(error)


# ---------------------------------------------------------------------
# RUN LOCALISATION
# ---------------------------------------------------------------------
if run_localisation:
    detection = st.session_state["detection"]
    if detection is not None and detection.get("scenario_signature") == current_scenario_signature():
        try:
            start = time.perf_counter()
            with st.spinner("Ranking candidate pipes and estimating the within-pipe position..."):
                normal = detection["normal"]
                observed = detection["observed"]
                diameter = detection["diameter"]

                # Pipe-level ranking retains the original five-sensor method.
                library = get_fingerprint_library(diameter)
                unknown_fingerprint, valid_count = get_fingerprint(normal, observed)
                fingerprint_matrix = pd.DataFrame(library).T
                sensor_scale = fingerprint_matrix.std(axis=0).clip(lower=0.0001)

                distances = {}
                for pipe_id, fingerprint in library.items():
                    difference = (fingerprint - unknown_fingerprint) / sensor_scale
                    distances[str(pipe_id)] = float(np.sqrt(np.mean(difference ** 2)))

                ranking = pd.DataFrame({
                    "Pipe": list(distances.keys()),
                    "Distance": list(distances.values()),
                }).sort_values("Distance").reset_index(drop=True)
                ranking["Rank"] = ranking.index + 1
                best_pipe = str(ranking.iloc[0]["Pipe"])

                # Position estimation is performed for the selected simulated pipe,
                # and shown separately from the independent candidate-pipe ranking.
                position_pipe = str(detection["selected_pipe"])
                position_library = get_position_fingerprint_library(position_pipe, diameter)
                position_fingerprint, position_valid_count = get_fingerprint(
                    normal, observed, sensors=POSITION_SENSORS
                )
                estimated_fraction, position_distance = estimate_within_pipe_position(
                    position_fingerprint, position_library
                )

                pipe_info = None
                if MAP_AVAILABLE and get_pipe_information is not None:
                    try:
                        pipe_info = get_pipe_information(position_pipe)
                    except Exception:
                        pipe_info = None

                pipe_length = float(pipe_info["length"]) if pipe_info else None
                distance_from_start = estimated_fraction * pipe_length if pipe_length is not None else None
                elapsed = time.perf_counter() - start

            st.session_state["localisation"] = {
                "ranking": ranking,
                "fingerprint": unknown_fingerprint,
                "best_pipe": best_pipe,
                "position_pipe": position_pipe,
                "simulated_position_percent": detection["simulated_position_percent"],
                "position_fraction": estimated_fraction,
                "position_distance": distance_from_start,
                "pipe_length": pipe_length,
                "pipe_info": pipe_info,
                "position_fingerprint_distance": position_distance,
                "position_valid_count": position_valid_count,
                "valid_count": valid_count,
                "elapsed": elapsed,
                "completed_at": datetime.now().strftime("%H:%M:%S"),
            }
            st.session_state["clicked_pipe"] = best_pipe
            st.session_state["analysis_events"].append({
                "time": datetime.now().strftime("%H:%M:%S"),
                "event": f"Localisation completed · Top-ranked Pipe {best_pipe}",
                "status": "Complete",
            })
            st.success(f"Leak localisation completed in {elapsed:.2f} seconds.")
        except Exception as error:
            st.error(f"Leak localisation failed: {error}")
            st.exception(error)


# Refresh state after possible button actions.
detection = st.session_state["detection"]
localisation = st.session_state["localisation"]
current_signature = current_scenario_signature()
scenario_is_current = (
    detection is not None
    and detection.get("scenario_signature") == current_signature
)

if detection is not None and not scenario_is_current:
    st.warning(
        "The scenario controls no longer match the last analysis. "
        "Displayed results belong to the previous scenario. Rerun Leak Detection to refresh them."
    )


# ---------------------------------------------------------------------
# DERIVED DETECTION METRICS
# ---------------------------------------------------------------------
report = detection["report"] if detection else None
residuals = detection["residuals"] if detection else None
first_alert = first_detection_time(report) if report is not None else None
alert_detected = first_alert is not None

# Tabs
overview_tab, detection_tab, localisation_tab, network_tab, assistant_tab = st.tabs([
    "🏠 Command Centre",
    "🚨 Detection & Sensors",
    "📍 Localisation",
    "🗺️ Network Explorer",
    "🤖 AI Assistant",
])


# ---------------------------------------------------------------------
# COMMAND CENTRE
# ---------------------------------------------------------------------
with overview_tab:
    st.subheader("Network Command Centre")
    st.caption("A consolidated view of simulation, detection and localisation activity.")

    if detection is None:
        sim_status = "Ready"
        detection_status = "Pending"
        localisation_status = "Pending"
    else:
        sim_status = "Scenario changed" if not scenario_is_current else "Executed"
        detection_status = "Alert detected" if alert_detected else "No alert"
        localisation_status = (
            f"Pipe {localisation['best_pipe']}" if localisation else "Pending"
        )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Hydraulic model", "Net3", "97 nodes · 119 links")
    k2.metric("Simulation", sim_status)
    k3.metric("Leak detection", detection_status)
    k4.metric("Pipe ranking", localisation_status)

    if detection is None:
        st.markdown(
            '<div class="ag-note"><b>Ready for analysis</b><br>Choose a simulated pipe, leak diameter and position in the sidebar. Run Leak Detection, then Run Leak Localisation.</div>',
            unsafe_allow_html=True,
        )
    elif not scenario_is_current:
        st.warning("Results are from an earlier scenario. Rerun detection to synchronize the dashboard with the current controls.")
    else:
        st.markdown(
            f'<div class="ag-note"><b>Current scenario</b><br>Pipe {detection["selected_pipe"]} · '
            f'{detection["diameter"]:g} cm leak · {detection["simulated_position_percent"]}% along pipe</div>',
            unsafe_allow_html=True,
        )

    st.markdown("### Analysis workflow")
    flow_cols = st.columns(3)
    flow_cols[0].markdown("**01 · Hydraulic simulation**")
    flow_cols[0].caption("Normal baseline and leak scenario")
    flow_cols[1].markdown("**02 · Anomaly detection**")
    flow_cols[1].caption("Pressure residuals and sensor agreement")
    flow_cols[2].markdown("**03 · Leak localisation**")
    flow_cols[2].caption("Candidate pipe ranking and position estimate")

    if detection is not None and scenario_is_current:
        st.markdown("### Key scenario metrics")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Leak diameter", f'{detection["diameter"]:g} cm')
        m2.metric("Detection time", f"{first_alert:.2f} h" if alert_detected else "No alert")
        m3.metric("Sensor agreement", f'{int(report.loc[first_alert, "sensor_agreement"])}/3' if alert_detected else "N/A")
        m4.metric("Analysis runtime", f'{detection["elapsed"]:.2f} s')

    st.markdown("### Recent analysis activity")
    if st.session_state["analysis_events"]:
        events_df = pd.DataFrame(st.session_state["analysis_events"][::-1])
        st.dataframe(events_df, use_container_width=True, hide_index=True)
    else:
        st.info("No analysis events yet. Run Leak Detection to begin.")

    st.markdown("### Platform capabilities")
    cap_cols = st.columns(3)
    with cap_cols[0]:
        st.markdown("**🌐 Hydraulic digital twin**")
        st.caption("WNTR-based Net3 network simulation.")
    with cap_cols[1]:
        st.markdown("**📊 Multi-sensor analytics**")
        st.caption("Pressure residual analysis and persistent anomaly detection.")
    with cap_cols[2]:
        st.markdown("**📍 Hydraulic fingerprinting**")
        st.caption("Candidate pipe ranking and within-pipe position estimation.")


# ---------------------------------------------------------------------
# DETECTION AND SENSOR WORKSPACE
# ---------------------------------------------------------------------
with detection_tab:
    st.subheader("Leak Detection & Sensor Monitoring")

    if detection is None:
        st.info("Run Leak Detection from the sidebar to populate sensor analytics.")
    else:
        if not scenario_is_current:
            st.warning("These results belong to the previous scenario settings.")

        d1, d2, d3, d4 = st.columns(4)
        d1.metric("Leak status", "Detected" if alert_detected else "Not detected")
        d2.metric("Detection time", f"{first_alert:.2f} h" if alert_detected else "—")
        d3.metric("Sensor agreement", f'{int(report.loc[first_alert, "sensor_agreement"])}/3' if alert_detected else "—")
        d4.metric("Valid readings", f'{int(report["valid_operating_state"].sum())}' if "valid_operating_state" in report.columns else "—")

        if alert_detected:
            st.error(f"Persistent leak anomaly detected at approximately {first_alert:.2f} simulation hours.")
        else:
            st.warning("No persistent multi-sensor leak anomaly was detected using the current detector settings.")

        st.markdown("### Pressure sensor cards")
        cards = sensor_status_data(residuals, report)
        card_cols = st.columns(min(5, max(1, len(cards))))
        for index, card in enumerate(cards):
            with card_cols[index % len(card_cols)]:
                st.metric(
                    card["name"],
                    f'{card["latest"]:+.4f} m',
                    delta="Latest residual",
                    delta_color="off",
                )

        st.caption("Values above are the latest simulated pressure residuals relative to the normal baseline. These are model outputs, not live sensor telemetry.")

        st.markdown("### Interactive pressure analytics")
        available_sensors = [c for c in ["P_20", "P_15", "P_40", "P_127", "P_143"] if c in residuals.columns]
        sensor_labels = {
            "P_20": "Node 20",
            "P_15": "Node 15",
            "P_40": "Node 40",
            "P_127": "Node 127",
            "P_143": "Node 143",
        }
        selected_sensors = st.multiselect(
            "Choose sensors to display",
            options=available_sensors,
            default=[c for c in ["P_20", "P_15", "P_40"] if c in available_sensors],
            format_func=lambda value: sensor_labels.get(value, value),
            key="pressure_sensor_selection",
        )
        if selected_sensors:
            chart_df = residuals[selected_sensors].rename(columns=sensor_labels)
            st.line_chart(
                chart_df,
                x_label="Simulation time (hours)",
                y_label="Pressure residual (m)",
            )
        else:
            st.info("Select at least one pressure sensor to display the trend.")

        st.markdown("### Detection event timeline")
        timeline_items = [
            {"Stage": "Leak scenario begins", "Simulation time": "5.00 h", "Status": "Modelled"},
            {"Stage": "First detection alert", "Simulation time": f"{first_alert:.2f} h" if alert_detected else "No alert", "Status": "Detected" if alert_detected else "Not detected"},
            {"Stage": "Analysis completed", "Simulation time": f'{detection["elapsed"]:.2f} s runtime', "Status": "Complete"},
        ]
        st.dataframe(pd.DataFrame(timeline_items), use_container_width=True, hide_index=True)

        with st.expander("Open detailed time-step event log"):
            st.dataframe(report, use_container_width=True, height=360)

        st.download_button(
            "⬇️ Download Detection Report",
            data=report.to_csv().encode("utf-8"),
            file_name="aquaguard_detection_report.csv",
            mime="text/csv",
        )


# ---------------------------------------------------------------------
# LOCALISATION WORKSPACE
# ---------------------------------------------------------------------
with localisation_tab:
    st.subheader("Hydraulic Fingerprint Localisation")

    if detection is None:
        st.info("Run Leak Detection first, then run Leak Localisation.")
    elif localisation is None:
        st.info("Detection is complete. Click Run Leak Localisation in the sidebar.")
    else:
        if not scenario_is_current:
            st.warning("The displayed localisation belongs to the previously analysed scenario.")

        # Distinguish ranked pipe from selected simulated pipe.
        st.success(f"Top-ranked candidate pipe: Pipe {localisation['best_pipe']}")
        if str(localisation["position_pipe"]) != str(localisation["best_pipe"]):
            st.info(
                f"Within-pipe position below is estimated on the selected simulated Pipe "
                f"{localisation['position_pipe']}; candidate-pipe ranking is shown separately."
            )

        position_fraction = localisation.get("position_fraction")
        position_percent = position_fraction * 100 if position_fraction is not None else None
        position_distance = localisation.get("position_distance")
        pipe_length = localisation.get("pipe_length")
        pipe_info = localisation.get("pipe_info")
        simulated_position = localisation.get("simulated_position_percent")

        st.markdown("### Within-pipe position estimate")
        p1, p2, p3 = st.columns(3)
        p1.metric("Estimated position", f"{position_percent:.2f}%" if position_percent is not None else "N/A")
        p2.metric("Distance from start", f"{position_distance:.2f} m" if position_distance is not None else "N/A")
        p3.metric("Pipe length", f"{pipe_length:.2f} m" if pipe_length is not None else "N/A")

        if position_percent is not None:
            start_node = str(pipe_info["start"]) if pipe_info else "Pipe start"
            end_node = str(pipe_info["end"]) if pipe_info else "Pipe end"
            pipe_label = f'Pipe {localisation["position_pipe"]}'
            pipe_figure = make_pipe_position_figure(
                position_percent, pipe_label, start_node, end_node
            )
            st.plotly_chart(pipe_figure, use_container_width=True, config={"displayModeBar": False}, key="localisation_position_chart")

        if simulated_position is not None and position_percent is not None:
            position_error = abs(position_percent - float(simulated_position))
            st.write(
                f"**Simulation validation reference:** {float(simulated_position):.1f}% · "
                f"Absolute estimation error: **{position_error:.2f} percentage points**."
            )

        st.caption(
            "Position is estimated using the calibrated P15 + P143 pressure fingerprint curve. "
            "This is a simulation-based estimate, not a field-verified measurement."
        )

        st.markdown("### Candidate pipe ranking")
        ranking_display = localisation["ranking"].copy()
        ranking_display["Distance"] = ranking_display["Distance"].map(lambda value: f"{value:.6f}")
        st.dataframe(ranking_display, use_container_width=True, hide_index=True)
        st.caption("Lower fingerprint distance indicates a closer hydraulic fingerprint match. Candidate ranking is simulation-based.")

        st.markdown("### Five-sensor hydraulic fingerprint")
        fingerprint = localisation["fingerprint"]
        sensor_cols = st.columns(5)
        for index, sensor in enumerate(["P_20", "P_15", "P_40", "P_127", "P_143"]):
            if sensor in fingerprint.index:
                sensor_cols[index].metric(sensor.replace("P_", "Node "), f"{fingerprint[sensor]:+.5f} m")

        st.download_button(
            "⬇️ Download Localisation Report",
            data=localisation["ranking"].to_csv(index=False).encode("utf-8"),
            file_name="aquaguard_localisation_report.csv",
            mime="text/csv",
        )


# ---------------------------------------------------------------------
# NETWORK EXPLORER
# ---------------------------------------------------------------------
with network_tab:
    st.subheader("Interactive Net3 Network Explorer")
    st.caption("Original Net3 engineering coordinates · Not GPS coordinates.")

    highlight_pipe = None
    if localisation is not None:
        highlight_pipe = str(localisation["best_pipe"])
    elif detection is not None:
        highlight_pipe = str(detection["selected_pipe"])

    map_col, details_col = st.columns([3.2, 1.2])

    with map_col:
        if MAP_AVAILABLE and render_network_map is not None:
            try:
                clicked_pipe = render_network_map(
                    highlight_pipe=highlight_pipe,
                    key="aquaguard_net3_map",
                )
                if clicked_pipe is not None:
                    st.session_state["clicked_pipe"] = str(clicked_pipe)
            except Exception as error:
                st.error(f"Could not render network map: {error}")
        elif MAP_AVAILABLE and build_network_figure is not None:
            try:
                network_fig = build_network_figure(highlight_pipe=highlight_pipe)
                st.plotly_chart(network_fig, use_container_width=True, config={"scrollZoom": True}, key="network_explorer_chart")
            except Exception as error:
                st.error(f"Could not render network map: {error}")
        else:
            st.error(f"Network map unavailable: {MAP_ERROR or 'No compatible map renderer found.'}")

    with details_col:
        st.markdown("### Pipeline inspection")
        default_pipe = highlight_pipe or str(st.session_state.get("clicked_pipe") or CANDIDATE_PIPES[0])
        inspected_pipe = st.selectbox(
            "Inspect pipe",
            options=[str(p) for p in CANDIDATE_PIPES],
            index=[str(p) for p in CANDIDATE_PIPES].index(default_pipe) if default_pipe in [str(p) for p in CANDIDATE_PIPES] else 0,
            key="network_inspect_pipe",
        )
        if get_pipe_information is not None:
            try:
                info = get_pipe_information(inspected_pipe)
                st.metric("Pipe", inspected_pipe)
                st.write(f"**Start junction:** {info['start']}")
                st.write(f"**End junction:** {info['end']}")
                st.write(f"**Length:** {float(info['length']):.2f} m")
                st.write(f"**Diameter:** {float(info['diameter']):.3f} m")
                st.write(f"**Roughness:** {info['roughness']}")
            except Exception as error:
                st.warning(f"Pipe details unavailable: {error}")

    if localisation is not None and position_fraction is not None:
        st.markdown("### Estimated leak point on the selected pipe")
        st.plotly_chart(
            make_pipe_position_figure(
                position_percent,
                f'Pipe {localisation["position_pipe"]}',
                str(pipe_info["start"]) if pipe_info else "Start junction",
                str(pipe_info["end"]) if pipe_info else "End junction",
            ),
            use_container_width=True,
            config={"displayModeBar": False},
            key="network_position_schematic",
        )

    st.caption(
        "The highlighted line identifies the top-ranked candidate after localisation, "
        "or the selected simulated pipe before localisation. The position schematic "
        "shows the within-pipe estimate separately."
    )



# ---------------------------------------------------------------------
# AI WATER NETWORK ASSISTANT
# ---------------------------------------------------------------------
with assistant_tab:
    st.subheader("🤖 AquaGuard AI · Water Network Assistant")
    st.caption(
        "Ask questions about the current simulation, sensor evidence, candidate-pipe "
        "ranking and calibrated within-pipe estimate."
    )

    ai_context = build_ai_context(detection, localisation, scenario_is_current)

    status_col, clear_col = st.columns([4, 1])
    with status_col:
        if not scenario_is_current:
            st.warning(
                "The sidebar scenario differs from the last detection run. "
                "The assistant will be told that displayed results may belong to an earlier scenario."
            )
        elif detection is None:
            st.info("Run Leak Detection to give the assistant AquaGuard analysis results to discuss.")
        else:
            st.success("AquaGuard analysis context is available to the assistant.")

    with clear_col:
        if st.button("Clear chat", use_container_width=True, key="clear_ai_chat"):
            st.session_state["ai_chat_history"] = []
            st.rerun()

    st.markdown(
        '<div class="ag-note"><b>Data-grounded assistant</b><br>'
        'AquaGuard AI receives a compact summary of the dashboard results. '
        'It does not control the hydraulic simulator or independently verify field conditions.</div>',
        unsafe_allow_html=True,
    )

    if "ai_chat_history" not in st.session_state:
        st.session_state["ai_chat_history"] = []

    for message in st.session_state["ai_chat_history"]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_question = st.chat_input(
        "Ask AquaGuard about your water network...",
        key="aquaguard_ai_prompt",
    )

    if user_question:
        st.session_state["ai_chat_history"].append({
            "role": "user",
            "content": user_question,
        })

        with st.chat_message("user"):
            st.markdown(user_question)

        # Keep a short conversation window to control token use.
        conversation = st.session_state["ai_chat_history"][-10:]

        with st.chat_message("assistant"):
            try:
                with st.spinner("AquaGuard AI is analysing the available results..."):
                    answer = ask_aquaguard(
                        question=user_question,
                        context=ai_context,
                        history=conversation,
                    )
                st.markdown(answer)
                st.session_state["ai_chat_history"].append({
                    "role": "assistant",
                    "content": answer,
                })
            except Exception as error:
                st.error(f"AI assistant request failed: {error}")
                st.caption(
                    "Check your OpenRouter API key, selected model availability and free-tier limits."
                )

    st.caption(
        "Free OpenRouter models are rate-limited and may be temporarily unavailable. "
        "The assistant's answers are explanations of simulation outputs, not engineering certification."
    )


# ---------------------------------------------------------------------
# FOOTER
# ---------------------------------------------------------------------
st.divider()
st.caption(
    "AquaGuard · CODE4CLIMATE · Simulation-based hydraulic monitoring proof of concept · "
    "No live field sensors connected"
)
