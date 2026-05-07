import time
import numpy as np
import pandas as pd
import tensorflow as tf
import keras
from keras.layers import Dense
import csv

import config
from database_manager import InfluxDBManager
from processing import ScadaPreprocessor

# 1. Monkey-Patch trực tiếp vào Keras Dense Layer để vá lỗi ở cấp độ Runtime
original_dense_init = Dense.__init__


def patched_dense_init(self, *args, **kwargs):
    # Cắt bỏ tham số lỗi trước khi gọi hàm khởi tạo gốc
    kwargs.pop('quantization_config', None)
    original_dense_init(self, *args, **kwargs)


# Áp dụng patch
Dense.__init__ = patched_dense_init


def compute_reconstruction_error(model, window_input: np.ndarray) -> float:
    pred = model.predict_on_batch(window_input)
    mse = np.mean(np.square(window_input - pred), axis=(1, 2))
    return float(mse[-1])


def run_worker():
    db = InfluxDBManager()
    preprocessor = ScadaPreprocessor()

    # 2. Load model bình thường, không cần custom_objects nữa
    model = keras.models.load_model(
        config.MODEL_PATH,
        compile=False
    )

    print("[AI Worker] Started.")
    print(f"[AI Worker] Threshold: {config.ANOMALY_THRESHOLD}")

    while True:
        # try:
        #     raw_df = db.query_raw_data(limit=config.TIME_STEPS)
        #     if raw_df.empty or len(raw_df) < config.TIME_STEPS:
        #         print("[AI Worker] Waiting for enough raw data...")
        #         time.sleep(config.WORKER_POLL_SECONDS)
        #         continue
        #
        #     raw_df = raw_df.sort_values(by="time")
        #     transformed = preprocessor.preprocess(raw_df)
        #     window = transformed[-config.TIME_STEPS:]
        #     window_input = np.expand_dims(window, axis=0)
        #
        #     error_value = compute_reconstruction_error(model, window_input)
        try:
            # Tính toán số lượng records cần thiết (120 + 5 - 1 = 124)
            required_records = config.TIME_STEPS + config.ROLLING_WINDOW - 1

            # Lấy dư ra 4 records để lấp đầy rolling window
            raw_df = db.query_raw_data(limit=required_records)

            # Chặn inference nếu DB chưa tích luỹ đủ 124 bản ghi
            if raw_df.empty or len(raw_df) < required_records:
                print(f"[AI Worker] Waiting for enough raw data (need {required_records} records)...")
                time.sleep(config.WORKER_POLL_SECONDS)
                continue

            raw_df = raw_df.sort_values(by="time")

            # Tiền xử lý toàn bộ tập dữ liệu (DSP & Scaling)
            transformed = preprocessor.preprocess(raw_df)

            # Chỉ lấy đúng 120 steps cuối cùng (đã mượt) đẩy vào model ML
            window = transformed[-config.TIME_STEPS:]
            window_input = np.expand_dims(window, axis=0)

            error_value = compute_reconstruction_error(model, window_input)
            print(f"[AI Worker] Latest reconstruction error: {error_value:.6f}")

###########################
            with open('inference_errors_log.csv', 'a', newline='') as f:
                writer = csv.writer(f)
                # Lưu thời gian và error_value
                writer.writerow([pd.to_datetime(raw_df["time"].iloc[-1]), error_value])
###########################

            if error_value > config.ANOMALY_THRESHOLD:
                event_time = pd.to_datetime(raw_df["time"].iloc[-1]).to_pydatetime()
                fault = f"LSTM reconstruction error vượt ngưỡng ({error_value:.6f} > {config.ANOMALY_THRESHOLD})"
                db.write_anomaly(error_value=error_value, fault=fault, event_time=event_time)
                print(f"[AI Worker] Anomaly detected at {event_time} | error={error_value:.6f}")

            time.sleep(config.WORKER_POLL_SECONDS)

        except KeyboardInterrupt:
            print("[AI Worker] Stopped by user.")
            break
        except Exception as e:
            print(f"[AI Worker] Error: {e}")
            time.sleep(config.WORKER_POLL_SECONDS)


if __name__ == "__main__":
    run_worker()