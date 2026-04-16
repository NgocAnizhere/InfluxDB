import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from datetime import datetime, timedelta, timezone
from database_manager import InfluxDBManager
import config

st.set_page_config(page_title="SWaT SCADA System", layout="wide")
st.title("SCADA SWaT Dashboard")


@st.cache_resource
def get_database_client():

    return InfluxDBManager()

db = get_database_client()


@st.fragment(run_every=2)
def sensor_charts():
    df = db.query_raw_data(limit=120)
    if df.empty:
        st.warning("No data available!")
        return

    df = df.sort_values(by="time")

    col1, col2 = st.columns(2)

    with col1:
        fig_fit = go.Figure()
        fig_fit.add_trace(go.Scatter(x=df["time"], y=df["FIT101"], mode="lines", line=dict(color="blue")))
        fig_fit.update_layout(title="Water Flow FIT101 (Gallons/min)", uirevision="fit101")
        st.plotly_chart(fig_fit, use_container_width=True)

    with col2:
        fig_lit = go.Figure()
        fig_lit.add_trace(go.Scatter(x=df["time"], y=df["LIT101"], mode="lines", line=dict(color="orange")))
        fig_lit.update_layout(title="Tank Water Level LIT101 (mm)", uirevision="lit101")
        st.plotly_chart(fig_lit, use_container_width=True)

    st.subheader("Current Sensor Signals Table")
    st.dataframe(df.tail(5), use_container_width=True)


# @st.fragment(run_every=2)
# def anomaly_panel():
#     st.subheader("Anomaly History")
#     anomaly_df = db.query_anomaly_history(limit=50)
#
#     if anomaly_df.empty:
#         st.success("The system is Normal")
#         st.dataframe(pd.DataFrame(columns=["time", "fault", "error", "is_anomaly"]), use_container_width=True)
#         return
#
#     anomaly_df = anomaly_df.sort_values(by="time", ascending=False)
#     latest_time = pd.to_datetime(anomaly_df["time"].iloc[0], utc=True).to_pydatetime()
#     now_utc = datetime.now(timezone.utc)
#
#     if latest_time >= now_utc - timedelta(seconds=config.ALERT_WINDOW_SECONDS):
#         st.error("WARNING: An anomaly has been detected!")
#         st.markdown(
#             """
#             <audio autoplay>
#               <source src="https://actions.google.com/sounds/v1/alarms/beep_short.ogg" type="audio/ogg">
#             </audio>
#             """,
#             unsafe_allow_html=True,
#         )
#     else:
#         st.warning("There was an anomaly in the past, but there are currently no new errors.")
#
#     st.dataframe(anomaly_df, use_container_width=True)

@st.fragment(run_every=2)
def anomaly_panel():
    st.subheader("Anomaly History")
    # Lấy dữ liệu từ InfluxDB
    anomaly_df = db.query_anomaly_history(limit=50)

    if anomaly_df.empty:
        st.success("Hệ thống đang hoạt động bình thường (Normal)")
        # Cập nhật tiêu đề cột cho bảng trống để đồng nhất giao diện
        st.dataframe(pd.DataFrame(columns=["time", "Attack"]), use_container_width=True)
        return

    # 1. Sắp xếp theo thời gian mới nhất
    anomaly_df = anomaly_df.sort_values(by="time", ascending=False)

    # 2. Chỉ trích xuất 2 cột 'time' và 'is_anomaly', sau đó đổi tên 'is_anomaly' thành 'Attack'
    # Sử dụng .copy() để tránh cảnh báo SettingWithCopyWarning của Pandas
    display_df = anomaly_df[["time", "is_anomaly"]].copy()
    display_df = display_df.rename(columns={"is_anomaly": "Attack"})

    # 3. Logic cảnh báo (vẫn giữ nguyên dựa trên mốc thời gian của dòng đầu tiên)
    latest_time = pd.to_datetime(display_df["time"].iloc[0], utc=True).to_pydatetime()
    now_utc = datetime.now(timezone.utc)

    if latest_time >= now_utc - timedelta(seconds=config.ALERT_WINDOW_SECONDS):
        st.error("CẢNH BÁO: Phát hiện tấn công xâm nhập!")
        # Phần code audio alert của bạn giữ nguyên ở đây...
        st.markdown(
            """
            <audio autoplay>
              <source src="https://actions.google.com/sounds/v1/alarms/emergency_it_is_happening.ogg" type="audio/ogg">
            </audio>
            """,
            unsafe_allow_html=True
        )

    # 4. Hiển thị bảng đã lọc và đổi tên
    st.dataframe(display_df, use_container_width=True)

sensor_charts()
anomaly_panel()