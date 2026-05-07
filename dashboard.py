import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from database_manager import InfluxDBManager
import config

# ──────────────────────────────────────────────
# Page Config
# ──────────────────────────────────────────────
st.set_page_config(
    page_title="SWaT SCADA Monitoring",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ──────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────
PRIMARY_SENSORS = ["FIT101", "LIT101"]

# Danh sách các sensor liên tục (continuous) có sẵn trong hệ thống SWaT
CONTINUOUS_SENSORS = [
    "FIT101", "LIT101", "AIT202", "AIT203", "FIT201",
    "DPIT301", "FIT301", "LIT301",
    "AIT401", "AIT402", "FIT401", "LIT401",
    "AIT501", "AIT502", "AIT503", "AIT504",
    "FIT501", "FIT502", "FIT503", "FIT504",
    "PIT501", "PIT502", "PIT503",
    "FIT601",
]

# Bảng màu cho các chart bổ sung
CHART_COLORS = [
    "#4CAF50", "#E91E63", "#9C27B0", "#00BCD4",
    "#FF5722", "#607D8B", "#795548", "#3F51B5",
    "#009688", "#CDDC39", "#FF9800", "#673AB7",
]

# ──────────────────────────────────────────────
# Custom CSS
# ──────────────────────────────────────────────
st.markdown("""
<style>
    /* Header */
    .main-title {
        text-align: center;
        padding: 0.5rem 0;
    }

    /* Ẩn hamburger menu và footer mặc định */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    /* Đẹp hơn cho dataframe */
    .stDataFrame {
        border-radius: 8px;
    }
</style>
""", unsafe_allow_html=True)

# ──────────────────────────────────────────────
# Title
# ──────────────────────────────────────────────
st.title("SCADA SWaT Monitoring Dashboard")

# ──────────────────────────────────────────────
# Database Client (cached)
# ──────────────────────────────────────────────
@st.cache_resource
def get_database_client():
    return InfluxDBManager()

db = get_database_client()

# ──────────────────────────────────────────────
# Sidebar — Sensor Selector
# ──────────────────────────────────────────────
with st.sidebar:
    st.header("Sensor Settings")

    st.markdown("**Primary Sensors** (always displayed):")
    st.markdown("- `FIT101` — Water Flow")
    st.markdown("- `LIT101` — Tank Level")

    st.divider()

    st.subheader("Additional Sensors")
    extra_sensors = st.multiselect(
        "Select sensors to monitor:",
        options=[s for s in CONTINUOUS_SENSORS if s not in PRIMARY_SENSORS],
        default=[],
        help="Choose additional sensors to display charts",
    )




# ──────────────────────────────────────────────
# Helper: tạo chart cho 1 sensor
# ──────────────────────────────────────────────
def _make_sensor_chart(df, sensor_name, color, title=None, height=350):
    """Tạo Plotly line chart cho 1 sensor."""
    if sensor_name not in df.columns:
        return None

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["time"],
        y=df[sensor_name],
        mode="lines",
        line=dict(color=color, width=2),
        name=sensor_name,
    ))
    fig.update_layout(
        title=title or sensor_name,
        xaxis_title="Time",
        yaxis_title="Value",
        uirevision=sensor_name.lower(),   # giữ zoom/pan khi refresh
        template="plotly_white",
        height=height,
        margin=dict(l=40, r=20, t=50, b=40),
    )
    return fig


# ──────────────────────────────────────────────
# Fragment 1: Sensor Charts (auto-refresh)
# ──────────────────────────────────────────────
@st.fragment(run_every=config.WORKER_POLL_SECONDS)
def sensor_charts():
    df = db.query_raw_data(limit=config.TIME_STEPS)

    if df.empty:
        st.warning("Waiting for sensor data...")
        return

    df = df.sort_values(by="time")

    # ── Primary Sensors ──
    st.subheader("Primary Sensors")
    col1, col2 = st.columns(2)

    with col1:
        fig = _make_sensor_chart(
            df, "FIT101", "#2196F3",
            title="Water Flow — FIT101 (Gallons/min)",
        )
        if fig:
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        fig = _make_sensor_chart(
            df, "LIT101", "#FF9800",
            title="Tank Water Level — LIT101 (mm)",
        )
        if fig:
            st.plotly_chart(fig, use_container_width=True)

    # ── Additional Sensors (user‑selected) ──
    if extra_sensors:
        st.subheader("Additional Sensors")

        for i in range(0, len(extra_sensors), 2):
            cols = st.columns(2)
            for j, col in enumerate(cols):
                idx = i + j
                if idx < len(extra_sensors):
                    sensor = extra_sensors[idx]
                    color = CHART_COLORS[idx % len(CHART_COLORS)]
                    with col:
                        fig = _make_sensor_chart(
                            df, sensor, color,
                            title=f"{sensor}",
                            height=300,
                        )
                        if fig:
                            st.plotly_chart(fig, use_container_width=True)
                        else:
                            st.info(f"Sensor `{sensor}` not found in data")

    # ── Raw data table ──
    st.subheader("Latest Sensor Readings")
    st.dataframe(df.tail(5), use_container_width=True)


# ──────────────────────────────────────────────
# Fragment 2: Anomaly Panel (auto-refresh)
# ──────────────────────────────────────────────
@st.fragment(run_every=config.WORKER_POLL_SECONDS)
def anomaly_panel():
    st.subheader("Anomaly Detection")

    anomaly_df = db.query_anomaly_history(limit=50)

    # ── Không có anomaly nào ──
    if anomaly_df.empty:
        st.success("System is Normal — No anomalies detected")
        st.dataframe(
            pd.DataFrame(columns=["time", "error", "Attack"]),
            use_container_width=True,
        )
        return

    # ── Sắp xếp mới nhất trước ──
    anomaly_df = anomaly_df.sort_values(by="time", ascending=False)

    display_df = anomaly_df[["time", "error", "is_anomaly"]].copy()
    display_df = display_df.rename(columns={"is_anomaly": "Attack"})

    # ────────────────────────────────────────────
    # BUG FIX — Logic cảnh báo
    #
    # Code cũ so sánh anomaly timestamp (year 2015) với datetime.now() (year 2026)
    # → Điều kiện KHÔNG BAO GIỜ TRUE → dashboard không bao giờ báo đỏ.
    #
    # Fix: So sánh thời gian anomaly mới nhất với thời gian raw data mới nhất.
    # Nếu khoảng cách ≤ ALERT_WINDOW_SECONDS → nghĩa là AI Worker vừa
    # phát hiện anomaly trong dữ liệu mới nhất → cảnh báo ACTIVE.
    # ────────────────────────────────────────────
    latest_anomaly_time = pd.to_datetime(anomaly_df["time"].iloc[0], utc=True)

    # Lấy timestamp raw data mới nhất để so sánh
    raw_df = db.query_raw_data(limit=1)
    is_active_alert = False

    if not raw_df.empty:
        latest_raw_time = pd.to_datetime(raw_df["time"].iloc[0], utc=True)
        time_diff = abs((latest_raw_time - latest_anomaly_time).total_seconds())
        is_active_alert = time_diff <= config.ALERT_WINDOW_SECONDS

    # ── Hiển thị cảnh báo ──
    if is_active_alert:
        st.error("CRITICAL: ANOMALY DETECTED — The system is being attacked!")

        # CSS flash nền đỏ
        flash_css = """
            <style>
            @keyframes flashBackground {
                0%   { background-color: transparent; }
                50%  { background-color: rgba(255, 0, 0, 0.35); }
                100% { background-color: transparent; }
            }
            [data-testid="stAppViewContainer"], .stApp {
                animation: flashBackground 1s infinite !important;
            }
            </style>
        """
        st.markdown(flash_css, unsafe_allow_html=True)
    else:
        st.warning("Past anomalies detected, but no current active alerts.")

    # ── Bảng anomaly history ──
    st.dataframe(display_df, use_container_width=True)


# ──────────────────────────────────────────────
# Render
# ──────────────────────────────────────────────
sensor_charts()
anomaly_panel()