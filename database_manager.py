from influxdb_client_3 import InfluxDBClient3, Point
from datetime import datetime, timezone
import config
import pandas as pd


class InfluxDBManager:
    def __init__(self):
        self.client = InfluxDBClient3(
            host=config.HOST,
            token=config.TOKEN,
            database=config.DATABASE
        )

    def write_raw_data(self, fields: dict, data_time):
        point = Point(config.RAW_MEASUREMENT) \
            .tag("system", "swat_testbed") \
            .time(data_time)

        for sensor_name, value in fields.items():
            try:
                # Convert values to float so that InfluxDB interprets them as numeric data types
                point.field(sensor_name, float(value))
            except (ValueError, TypeError):
                continue

        self.client.write(record=point)

    def query_raw_data(self, limit: int = 120):
        query = f"""
            SELECT *
            FROM "{config.RAW_MEASUREMENT}"
            ORDER BY "time" DESC
            LIMIT {int(limit)}
        """
        return self.client.query(query=query, language="sql").to_pandas()

    def write_anomaly(self, error_value: float, fault: str, event_time=None):
        if event_time is None:
            event_time = datetime.now(timezone.utc)

        point = Point(config.ANOMALY_MEASUREMENT) \
            .tag("source", "ai_worker") \
            .time(event_time) \
            .field("fault", fault) \
            .field("error", float(error_value)) \
            .field("is_anomaly", 1)

        self.client.write(record=point)

    def query_anomaly_history(self, limit: int = 100):
        query = f"""
            SELECT "time", "fault", "error", "is_anomaly"
            FROM "{config.ANOMALY_MEASUREMENT}"
            ORDER BY "time" DESC
            LIMIT {int(limit)}
        """
        #  TABLE NOT FOUND
        try:
            return self.client.query(query=query, language="sql").to_pandas()
        except Exception as e:
            # Nếu InfluxDB báo lỗi không tìm thấy bảng (do AI chưa ghi lỗi nào)
            if "not found" in str(e).lower():
                # Trả về DataFrame rỗng để Dashboard hiển thị "Hệ thống bình thường"
                return pd.DataFrame()
            # Nếu là lỗi khác (mất kết nối, sai token...) thì báo lỗi bình thường
            raise e
