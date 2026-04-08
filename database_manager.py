# db_manager.py
from influxdb_client_3 import InfluxDBClient3, Point
import config


class InfluxDBManager:
    def __init__(self):
        self.client = InfluxDBClient3(
            host=config.HOST,
            token=config.TOKEN,
            database=config.DATABASE
        )

    def write_raw_data(self, fields: dict, data_time):
        point = Point("Raw_Data") \
            .tag("system", "swat_testbed") \
            .time(data_time)

        for sensor_name, value in fields.items():
            try:
                # Convert values to float so that InfluxDB interprets them as numeric data types
                point.field(sensor_name, float(value))
            except (ValueError, TypeError):
                continue

        self.client.write(record=point)