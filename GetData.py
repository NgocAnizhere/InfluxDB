import pandas as pd
import time
from database_manager import InfluxDBManager


def start_historical_ingestion(csv_file_path: str):

    df = pd.read_csv(csv_file_path)
    df.columns = df.columns.str.strip()

    # Timestamp
    #  SWaT: 22/12/2015 4:00:00 PM
    print("Parsing timestamps from the dataset...")
    df['Timestamp'] = df['Timestamp'].astype(str).str.strip()
    df['Timestamp'] = pd.to_datetime(df['Timestamp'], format="%d/%m/%Y %I:%M:%S %p")

    db = InfluxDBManager()

    print(f"Starting to push historical data into Raw_Data...")

    for index, row in df.iterrows():
        try:
            current_time = row['Timestamp']

            row_data = row.to_dict()
            row_data.pop('Timestamp', None)
            row_data.pop('Normal/Attack', None)

            db.write_raw_data(fields=row_data, data_time=current_time)

            if index % 10 == 0:
                print(f"Record {index} | Timestamp: {current_time}")

            time.sleep(1)

        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error at row {index}: {e}")


if __name__ == "__main__":
    start_historical_ingestion("data/test_v4.csv")