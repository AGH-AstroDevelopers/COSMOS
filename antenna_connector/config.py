SERIAL_PORT = "COM4"  # COM port of the antenna board (check in Device Manager) -> here is getting data
BAUD_RATE = 115200    # must match Serial.begin() in the antenna firmware
READ_TIMEOUT_S = 1  # how long readline() waits for a line before returning empty

BACKEND_HOST = "localhost"
NETWORK_PORT = 8081
BACKEND_URL = f"http://{BACKEND_HOST}:{NETWORK_PORT}/telemetry_stream" #here is sending data
SEND_TIMEOUT_S = 0.5  # how long to wait for the server before giving up
