"""Main goal of this script is to receive data from antenna (through USB PORT) and deliver it (unchanged) to telemetry_server tool."""
import serial
import requests
from antenna_connector.config import SERIAL_PORT, BAUD_RATE, READ_TIMEOUT_S, BACKEND_URL, SEND_TIMEOUT_S


IGNORED_TEXTS = ("Antenna ready", "ESP-NOW init failed")# Lines the antenna prints about itself (not telemetry packets).

def send_packet(session: requests.Session, data: str) -> None:
    """Wrap data received from antenna in a dict and POST it to the telemetry server.
    A network problem must never crash the reader.py"""
    packet = {"raw_data_string": data}
    try:
        response = session.post(BACKEND_URL, json=packet, timeout=SEND_TIMEOUT_S)
        response.raise_for_status()

    except requests.exceptions.RequestException as e:
        print(f"Warning: Sending packet from antena to telemetry_server tool failed due to {e}")


def main() -> None:
    try:
        session = requests.Session()
        with serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=READ_TIMEOUT_S) as port_receiver:
            while True:
                raw_data = port_receiver.readline()
                if not raw_data.endswith(b"\n"): #skips: nothing arrived (timeout) or the line is cut off
                    continue
                
                data = raw_data.decode(errors="ignore").strip() #convert Bytes to text and remove spaces/newline on the beginning and end
                if not data or any(text in data for text in IGNORED_TEXTS): #skips empty lines and the antenna's own messages
                    continue
                
                print(data)
                send_packet(session, data)
                
    except serial.SerialException as e:
        print(f"Serial error: {e}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt: 
        print("Reader stopped.")