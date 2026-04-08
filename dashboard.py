import streamlit as st
import plotly.express as px
import time
from database_manager import InfluxDBManager

# 1. Cấu hình trang Dashboard rộng toàn màn hình
st.set_page_config(page_title="SWaT SCADA System", layout="wide")
st.title("SCADA SWaT Dashboard")

# Connect to Database
@st.cache_resource
def get_database_client():
    return InfluxDBManager()

db = get_database_client()

# # Create placeholders on the UI so charts can continuously update (overwrite previous ones)
col1, col2 = st.columns(2)
chart_fit101 = col1.empty()
chart_lit101 = col2.empty()
table_placeholder = st.empty()

# Query the latest data
try:
    # Get the latest 60 data points
    sql_query = """
        SELECT "time", "FIT101", "LIT101" 
        FROM "Raw_Data" 
        ORDER BY "time" DESC 
        LIMIT 60
    """
    df = db.client.query(query=sql_query, language="sql").to_pandas()

    if not df.empty:
        # Sắp xếp lại thời gian từ cũ tới mới để đường đồ thị chạy từ trái sang phải
        df = df.sort_values(by="time")

        # Vẽ biểu đồ FIT101 (Màu xanh dương)
        fig_fit = px.line(df, x="time", y="FIT101", title="Water Flow FIT101 (Gallons/min)")
        fig_fit.update_traces(line_color="blue")
        chart_fit101.plotly_chart(fig_fit, use_container_width=True)

        # Vẽ biểu đồ LIT101 (Màu cam)
        fig_lit = px.line(df, x="time", y="LIT101", title="Tank Water Level LIT101 (mm)")
        fig_lit.update_traces(line_color="orange")
        chart_lit101.plotly_chart(fig_lit, use_container_width=True)

        # Hiển thị bảng số liệu thô 5 dòng mới nhất
        st.subheader("Bảng tín hiệu Sensor hiện tại")
        table_placeholder.dataframe(df.tail(5), use_container_width=True)
    else:
        st.warning("No data available!")

except Exception as e:
    st.error(f"InfluxDB query error: {e}")

# 5. Vòng lặp cập nhật UI: Chờ 1 giây rồi tự động tải lại toàn bộ trang
time.sleep(1)
st.rerun()