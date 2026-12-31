# COSMOS — Mission Control

**Central Operations System for Mission Oversight and Support**

COSMOS is a mission-control tool for student CubeSat missions, developed by team **AstroDevelopers**.
It receives telemetry from a chosen source (currently a software simulator; other sources plug in through
adapters), validates and classifies it, and shows it live on a configurable web dashboard that any device
in the network can open by typing the server's address.

**Current scope:** one active source per run, live data only (nothing is stored), the `value` widget,
no authentication. The complete chain *source → telemetry server → dashboard* works end to end with the
simulator. The hardware chain *FlatSat → antenna → antenna connector → telemetry server* delivers packets
to the server, but the FlatSat adapter (packet decoder) is not written yet, so the server rejects them
with HTTP 422 for now.

> Sections marked with a triangle can be expanded and collapsed.

---

## Table of contents

1. [Features](#features)
2. [Architecture](#architecture)
3. [Quick start](#quick-start)
4. [Project structure](#project-structure)
5. [Components](#components)
   - [Telemetry server](#telemetry-server)
   - [Dashboard](#dashboard)
   - [Data sources (simulator)](#data-sources-simulator)
   - [Antenna connector](#antenna-connector)
   - [Hardware firmware (FlatSat and antenna)](#hardware-firmware-flatsat-and-antenna)
6. [Message formats](#message-formats)
7. [Adding a new telemetry source](#adding-a-new-telemetry-source)
8. [Configuration](#configuration)
9. [Testing](#testing)
10. [Design decisions](#design-decisions)
11. [Contributing](#contributing)

---

## Features

- **Live telemetry** pushed to the browser over a WebSocket (no polling).
- **One address for everything:** the telemetry server also serves the dashboard. Any device in the same
  network (computer, tablet, phone) opens `http://<server-ip>:8082`. Nothing is installed on the device.
- **Parameter catalog** (`parameters_catalog.json`): one definition of subsystems, parameters, units and
  allowed visualizations, shared by all sources.
- **Status classification** per parameter: `ok`, `warning`, `critical`, `unknown`, based on limits per source.
- **Honest data freshness:** a value that stops arriving is marked *"Not receiving data"* instead of looking live.
- **Configurable workspace:** pick parameters in the side panel, drag, resize, lock and stack widgets.
  The layout survives a page refresh (stored in the browser).
- **UTC clock with day-of-year (DOY)** and the active source with a live/idle indicator below the top bar;
  light and dark theme.
- **Pluggable sources:** a source is one adapter class; the rest of the tool does not change.
- **Resilient by design:** a slow or crashed dashboard never affects other dashboards or the source.

## Architecture

```mermaid
flowchart LR
    subgraph SRC["Telemetry source (one per run)"]
        SIM["Python simulator<br/>(or any other source adapter)"]
    end

    subgraph SRV["Telemetry server — one process, one asyncio event loop"]
        direction LR
        SS["Sources server<br/>:8081<br/>POST /telemetry_stream"]
        DSP["Dispatcher"]
        AD["Source adapter<br/>(TelemetrySource)"]
        HUB["Dashboard hub<br/>one bounded queue<br/>per dashboard"]
        DS["Dashboards server<br/>:8082<br/>page (dist) + WS /ws/connect"]
        SS --> DSP
        DSP -- "decode(raw)" --> AD
        DSP -- "publish(message)" --> HUB
        HUB --> DS
    end

    subgraph UI["Dashboard (any browser in the network)"]
        TP["TelemetryProvider<br/>latest value per parameter"]
        W["Widgets<br/>(value, ...)"]
        TP --> W
    end

    SIM -- "HTTP POST" --> SS
    DS -- "1. page and scripts (HTTP GET)" --> TP
    DS -- "2. WebSocket push" --> TP
```

| Part | Role |
|---|---|
| **Sources server** (port 8081) | Accepts raw packets from the source. Rejects broken packets with HTTP 422 and a reason. |
| **Dispatcher** | Asks the chosen source adapter to decode a raw packet into the common catalog format, then publishes it. |
| **Dashboard hub** | Keeps one bounded queue per connected dashboard and delivers every message to all of them. |
| **Dashboards server** (port 8082) | Serves the built dashboard page, the WebSocket the dashboards connect to, and a health endpoint. |

Both servers run in **one process on one event loop**, so the hub needs no locks. If either port cannot
start, the tool stops with a clear message. Having no source or no dashboard connected yet is a normal
waiting state, not an error.

Only **one source is active per run**. It is chosen once at startup (`main(source_id)`), and the server
builds only that source.

### Hardware chain

A real source (the FlatSat test platform) reaches the server through an antenna board and a small program
on the server computer. Every part only passes data on; decoding happens in the telemetry server, in a
source adapter.

```mermaid
flowchart LR
    FS["FlatSat<br/>ESP32 + sensors"]
    AN["Antenna<br/>ESP32 on USB"]
    AC["antenna_connector<br/>(Python, server computer)"]
    SRV["Telemetry server<br/>:8081"]
    AD["FlatSat adapter<br/>(decoder, TODO)"]

    FS -- "ESP-NOW (radio)" --> AN
    AN -- "USB serial<br/>one line per packet" --> AC
    AC -- "HTTP POST<br/>raw_data_string" --> SRV
    SRV -. "decode(raw)" .-> AD
```

### Diagrams

The diagrams below are written in [Mermaid](https://mermaid.js.org/) and render automatically on GitHub.
Their sources are plain text inside this file, so they are versioned together with the code.

<details>
<summary><b>Classes and responsibilities</b></summary>

```mermaid
classDiagram
    class TelemetrySource {
        <<abstract>>
        +id: str
        +name: str
        +decode(raw: dict) dict
        +get_limits() dict
    }
    class PythonSimulatorV1Source {
        +decode(raw: dict) dict
        +get_limits() dict
    }
    class Dispatcher {
        +source_id: str
        +status_message: dict
        +handle_raw(raw: dict) dict
    }
    class DashboardHub {
        -_queue_size: int
        -_clients: set
        +count_dashboards() int
        +enqueue_for_all_clients(message: dict)
        +handle(websocket, initial_message)
    }
    class _Client {
        +websocket: WebSocket
        +queue: asyncio.Queue
        +dropped: int
        +queue_package(message: dict)
    }
    class SourcesApp {
        POST /telemetry_stream
        GET /source_port_health
    }
    class DashboardsApp {
        WS /ws/connect
        GET /dashboard_port_health
        GET / (built dashboard files)
    }

    TelemetrySource <|-- PythonSimulatorV1Source
    Dispatcher --> TelemetrySource : decodes with
    Dispatcher ..> DashboardHub : publish = enqueue_for_all_clients
    DashboardHub "1" *-- "0..*" _Client : one per dashboard
    SourcesApp --> Dispatcher : handle_raw()
    DashboardsApp --> Dispatcher : status_message
    DashboardsApp --> DashboardHub : handle()
```

</details>

<details>
<summary><b>Sequence: one telemetry packet</b></summary>

```mermaid
sequenceDiagram
    autonumber
    participant S as Source (simulator)
    participant SS as Sources server :8081
    participant D as Dispatcher
    participant A as Source adapter
    participant H as Dashboard hub
    participant W as Dashboard (WebSocket)

    S->>SS: POST /telemetry_stream (raw packet)
    SS->>D: handle_raw(raw)
    D->>A: decode(raw)
    alt packet is valid
        A-->>D: catalog entries (value, unit, status, timestamp)
        D->>H: publish({type: telemetry, source, data})
        H-->>W: message from the dashboard's own queue
        SS-->>S: 200 {status: ok, parameters: N}
    else packet is broken
        A-->>D: ValueError(reason)
        SS-->>S: 422 + reason (nothing is published)
    end
```

</details>

<details>
<summary><b>Sequence: opening the dashboard from another device</b></summary>

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser (phone, tablet, PC)
    participant DS as Dashboards server :8082
    participant H as Dashboard hub

    B->>DS: GET http://server-ip:8082/
    DS-->>B: index.html + scripts and styles (built dashboard)
    Note over B: the page connects back to the address it was loaded from
    B->>DS: WebSocket /ws/connect
    DS->>H: handle(websocket, initial_message)
    H-->>B: {type: status, source}
    H-->>B: {type: telemetry, ...} (live from now on)
```

</details>

<details>
<summary><b>Sequence: a dashboard connects and disconnects</b></summary>

```mermaid
sequenceDiagram
    autonumber
    participant B as Dashboard (browser)
    participant DS as Dashboards server :8082
    participant H as Dashboard hub

    B->>DS: WebSocket /ws/connect
    DS->>H: handle(websocket, initial_message)
    H->>H: register dashboard, create its queue
    H-->>B: {type: status, source}
    loop while connected
        H-->>B: {type: telemetry, ...} (live only, no replay)
    end
    B--xDS: tab closed / refresh / network lost
    H->>H: remove dashboard first, then cancel its tasks
    Note over B: reconnects after 2 s and starts again from step 1
```

</details>

<details>
<summary><b>Server startup</b></summary>

```mermaid
flowchart TD
    A["main(source_id)"] --> B{"Ports 8081 and 8082<br/>free?"}
    B -- no --> X1["Log which port is busy<br/>exit code 1"]
    B -- yes --> C["build_source(source_id)<br/>validate source.id"]
    C -- unknown source or bad limits --> X2["Log the reason<br/>exit code 1"]
    C -- ok --> D["Create Dispatcher, Hub<br/>and both FastAPI apps<br/>(dashboards app serves dist if it exists, otherwise warns)"]
    D --> P["Print the addresses<br/>(green block in the console)"]
    P --> E["asyncio.gather(<br/>serve Sources, serve Dashboards)"]
    E -- "one server fails to start" --> X3["RuntimeError: server could not start<br/>exit code 1"]
    E -- "running; no source / no dashboard yet = normal waiting" --> F["Ctrl+C → Stopped by user"]
```

</details>

<details>
<summary><b>State: source indicator below the dashboard's top bar</b></summary>

```mermaid
stateDiagram-v2
    [*] --> NoSource : dashboard opened
    NoSource : "-" (no connection or no status yet)
    Idle : source id in grey (connected, no fresh data)
    Sending : source id in green (a parameter is fresh)

    NoSource --> Idle : status message received
    Idle --> Sending : telemetry arrives
    Sending --> Idle : no data for 5 s
    Idle --> NoSource : WebSocket closed
    Sending --> NoSource : WebSocket closed
```

</details>

## Quick start

<details>
<summary><b>Requirements and install</b></summary>

### Requirements

- Python 3.10+
- Node.js and npm, **only on the computer that builds the dashboard**. The computer that runs the server
  and the devices that open the dashboard need no Node.js.
- PlatformIO (VS Code extension), **only to flash the ESP32 boards** (FlatSat and antenna).

### Install

```powershell
# Backend (from the COSMOS/ root)
pip install fastapi "uvicorn[standard]" requests pyserial pytest httpx

# Frontend (only to build or develop the dashboard)
cd dashboard
npm install
```

</details>

<details>
<summary><b>Build the dashboard (once)</b></summary>

```powershell
cd dashboard
npx vite build
```

This creates `dashboard/dist` (the ready-to-serve page). The folder is ignored by git, so it has to be
built on each machine that runs the server, or copied there. Rebuild after every change in the frontend.
`npx vite build` only builds the page; `npm run build` runs the TypeScript type check first and then the same build.

</details>

<details>
<summary><b>Run with the simulator</b></summary>

Two terminals, both from the `COSMOS/` root (always run Python modules from the repository root):

```powershell
# 1. Telemetry server (also serves the dashboard)
python -m telemetry_server.main

# 2. Telemetry source (simulator)
python -m data_sources.python_telemetry_simulator.simulator
```

The server prints the addresses in green, for example:

```
 Open the dashboard in a browser : http://192.168.1.20:8082
 Sources send data to            : http://192.168.1.20:8081/telemetry_stream
```

Open the first address in any browser, tick a parameter (e.g. *Thermal → Temperature*) in the side panel
and a `value` widget with a live reading appears. The simulator sends to `localhost:8081` by default, so
it needs no changes when it runs on the same computer as the server.

</details>

<details>
<summary><b>Run with the hardware chain (work in progress)</b></summary>

1. Flash `hardware/antenna` and `hardware/flatsat` onto two ESP32 boards (PlatformIO, one VS Code window
   per project). Put the antenna's MAC address into `ANTENNA_MAC` in the FlatSat firmware.
2. Set `SERIAL_PORT` (the antenna's COM port) in `antenna_connector/config.py`. To list the ports:
   `python -m serial.tools.list_ports`.
3. Close any serial monitor (one program per COM port), start the server, then from the `COSMOS/` root:

```powershell
python -m antenna_connector.reader
```

The reader prints every packet it receives (for now `packet 1`, `packet 2`, ...) and forwards it to the
server. **There is no FlatSat adapter yet**, so the server answers 422 and the dashboard shows nothing
from the hardware.

</details>

<details>
<summary><b>Open the dashboard from another device (phone, tablet, second computer)</b></summary>

1. Connect the device to the **same network** as the server computer (Wi-Fi or cable). A phone hotspot
   works too and needs no internet.
2. Type the dashboard address printed by the server (`http://<server-ip>:8082`) in the device's browser.
   The IP address changes from network to network, so always read it from the server's console.
3. If the page does not open, allow the port in the Windows firewall on the server computer
   (administrator PowerShell, once):

```powershell
New-NetFirewallRule -DisplayName "COSMOS dashboard 8082" -Direction Inbound -Protocol TCP -LocalPort 8082 -Action Allow
```

Some public or campus Wi-Fi networks block communication between devices (client isolation). Then use your
own router or a phone hotspot.

</details>

<details>
<summary><b>Development mode (changing the frontend)</b></summary>

Three terminals; the dashboard is served by Vite with live reload instead of by the telemetry server:

```powershell
# 1. Telemetry server
python -m telemetry_server.main

# 2. Dashboard with live reload (http://localhost:5173)
cd dashboard
npm run dev

# 3. Telemetry source (simulator)
python -m data_sources.python_telemetry_simulator.simulator
```

Vite forwards WebSocket requests on `/ws` to the telemetry server (`vite.config.ts`), so the dashboard
code is the same in both modes. If `dist` does not exist the server prints a warning that the dashboard is
not built; its data endpoints work regardless.

</details>

<details>
<summary><b>Health checks</b></summary>

| URL | Meaning |
|---|---|
| `http://localhost:8081/source_port_health` | Sources server is up |
| `http://localhost:8082/dashboard_port_health` | Dashboards server is up; reports the number of connected dashboards |
| `http://localhost:8082/` | The dashboard page (only when `dist` is built) |

</details>

## Project structure

```
COSMOS/
├── telemetry_server/
│   ├── main.py                    # Entry point: builds the chosen source, prints addresses, starts both servers
│   ├── config.py                  # Ports, hosts, available sources, queue size, dashboard build folder
│   ├── parameters_catalog.json    # Subsystems / parameters / units / visualizations
│   ├── communication/
│   │   ├── dispatcher.py          # decode → wrap → publish
│   │   ├── sources/server.py      # FastAPI app: POST /telemetry_stream
│   │   └── dashboards/
│   │       ├── server.py          # FastAPI app: dashboard page, WebSocket /ws/connect
│   │       └── hub.py             # Per-dashboard queues and fan-out to all dashboards
│   └── data_processing/           # Shared helpers: catalog, limits, status, source base class
│       └── sources_adapters/      # Decoders: one adapter per telemetry source
│           └── python_simulator_v1/   # Adapter for the simulator
├── data_sources/
│   └── python_telemetry_simulator/    # The simulator itself (sends one packet per second)
├── antenna_connector/             # Reads the antenna's COM port and POSTs each packet to the telemetry server
│   ├── config.py                  # COM port, baud rate, timeouts, server URL
│   └── reader.py                  # Entry point: python -m antenna_connector.reader
├── hardware/                      # ESP32 firmware (PlatformIO projects)
│   ├── flatsat/                   # FlatSat: OLED + ESP-NOW sender
│   └── antenna/                   # Antenna: ESP-NOW receiver, passes packets to USB serial
├── dashboard/                     # React + TypeScript + Vite web app
│   ├── src/
│   │   ├── main.tsx, App.tsx      # Entry point; layout of the page
│   │   ├── context/               # TelemetryContext (shared types + context), TelemetryProvider (WebSocket)
│   │   ├── hooks/                 # useParameterData, useSourceStatus, usePersistentState
│   │   └── components/            # topbar, sidebar, workspace (widget frames), widgets
│   ├── vite.config.ts             # Development proxy for /ws
│   └── dist/                      # Built dashboard served by the server (created by the build, git-ignored)
└── tests/                         # pytest suite for the backend
```

## Components

### Telemetry server

Folder: `telemetry_server/`

<details>
<summary><b>Show details</b></summary>

#### Startup and shutdown

`main()` checks that both ports are free, builds the chosen source, then starts two `uvicorn.Server`
objects together with `asyncio.gather` and prints the addresses of both servers. A server that cannot start
raises `RuntimeError("<Name> server could not start (port in use?)")` and the process exits with code 1.
`Ctrl+C` stops it with the message *"Stopped by user"*.

#### HTTP and WebSocket endpoints

| Port | Endpoint | Purpose |
|---|---|---|
| 8081 | `GET /source_port_health` | Liveness of the sources server |
| 8081 | `POST /telemetry_stream` | Receive one raw packet. `200 {"status":"ok","parameters":N}` or `422` with the reason |
| 8082 | `GET /dashboard_port_health` | Liveness and number of connected dashboards |
| 8082 | `WS /ws/connect` | Live push channel to a dashboard |
| 8082 | `GET /` and all other paths | The built dashboard (files from `DASHBOARD_BUILD_DIR`); mounted last, so the endpoints above keep priority |

#### Delivery guarantees

- **Live only, no replay.** A dashboard that connects (or reconnects) receives only data that arrives
  *after* it connects. Old values are never shown as if they were current.
- **Bounded queues.** Each dashboard has its own queue (`DEFAULT_QUEUE_SIZE`, default 50). When a
  dashboard is too slow, its *oldest* messages are dropped; the newest value is the one that matters.
- **Isolation.** One dashboard failing or lagging does not influence the others or the source.

</details>

### Dashboard

Folder: `dashboard/` (React + TypeScript + Vite)

<details>
<summary><b>Show details</b></summary>

- **Address of the server.** The dashboard connects to the address it was loaded from
  (`ws://<host>:<port>/ws/connect`, or `wss://` on an https page), so there is no server address in the
  frontend code. In development, Vite forwards `/ws` to the telemetry server.
- **TelemetryProvider** (`context/TelemetryProvider.tsx`) is the only place that talks to the backend.
  It holds one WebSocket connection (automatic reconnect every 2 s) and the latest value of every
  parameter, and clears the values when the connection is lost.
- **TelemetryContext** (`context/TelemetryContext.ts`) holds the shared data types and the React context
  through which the provider hands the data to the rest of the dashboard. Widgets read it through hooks,
  without passing props through every layer in between.
- **Hooks:** `useParameterData(key)` gives one parameter's last value, whether it is arriving and how long
  ago it arrived. `useSourceStatus()` answers the same for the whole source. `usePersistentState` is
  `useState` that also keeps the value in the browser's `localStorage`.
- **Freshness** is measured by the browser's receive time, so a device with a wrong clock still shows it
  correctly. A parameter older than 5 s is shown as *Not receiving data*; the source counts as *sending*
  while any of its parameters is fresh. The threshold is the constant `STALE_AFTER_MS` (5 s) in `hooks/useParameterData.ts`.
- **Widgets:** currently `value` (reading, unit, source time in UTC, status colour: yellow = warning,
  red = critical, `--` = no data). Other visualization types listed in the catalog show a placeholder.
  `WidgetRenderer` is the one place that maps a visualization type to a widget.
- **Dots:** each widget header has a reception dot (green = data of this parameter arrives, grey = it does
  not). The source indicator below the top bar shows the source id with a green or grey dot.
- **Layout persistence:** selected widgets, positions, sizes, locks and stacking order are stored in the
  browser's `localStorage`. The layout belongs to one browser at one address; other devices start empty.

</details>

### Data sources (simulator)

Folder: `data_sources/python_telemetry_simulator/`

<details>
<summary><b>Show details</b></summary>

A program that sends one simulated packet per second (random walk of temperature, voltage, current and
attitude angles) to `POST /telemetry_stream`. It never crashes because of a network problem: if the server is
unavailable it logs a warning and sends the next packet.

```powershell
python -m data_sources.python_telemetry_simulator.simulator
```

Settings: `data_sources/python_telemetry_simulator/config.py` (`BACKEND_URL`, `SEND_INTERVAL_S`).
Alarm limits of the simulator: `status_limits.json` in the same folder.

</details>

### Antenna connector

Folder: `antenna_connector/`

<details>
<summary><b>Show details</b></summary>

The connector is a small program that runs on the **server computer**. It is the bridge between the
antenna's USB serial port (COM) and the telemetry server's network port (8081). It does not interpret the
data: decoding is the job of the source adapter in the telemetry server.

What it does, in a loop:

1. Reads one line from the antenna's COM port (`readline()`).
2. Skips lines that are incomplete (no newline: nothing arrived before the timeout, or the line was cut)
   and lines that the antenna prints about itself (`IGNORED_TEXTS`, e.g. `Antenna ready`).
3. Decodes the bytes to text and strips spaces and the line ending.
4. Sends `{"raw_data_string": "<line>"}` to `BACKEND_URL` with `POST`. A network problem (server down,
   timeout, HTTP error such as 422) only prints a warning; the reader keeps running.

```powershell
python -m antenna_connector.reader      # from the COSMOS/ root, Ctrl+C to stop
```

Notes:

- **One program per COM port.** Close any serial monitor before starting the reader (and the other way round).
  Different ports can be open in different programs at the same time.
- Opening the port usually **resets the ESP32** (DTR/RTS lines), so the antenna prints `Antenna ready` again.
  The reader skips that line.
- `could not open port 'COMx'` means the antenna is not connected or has another number.
  List the ports with `python -m serial.tools.list_ports`.
- Settings: `antenna_connector/config.py` (`SERIAL_PORT`, `BAUD_RATE`, `READ_TIMEOUT_S`, `BACKEND_URL`,
  `SEND_TIMEOUT_S`). `BAUD_RATE` must match `Serial.begin()` in the antenna firmware.

</details>

### Hardware firmware (FlatSat and antenna)

Folder: `hardware/` (two PlatformIO projects; open each in its own VS Code window)

<details>
<summary><b>Show details</b></summary>

#### FlatSat (`hardware/flatsat`)

ESP32 DevKit (30 pins) with an SSD1306 OLED (128x64, I2C, address `0x3C`; SDA = D22, SCL = D23, VCC = 3V3).
Every second it sends a test packet (`packet N`) to the antenna over ESP-NOW and shows the counter and the
link state (`OK` / `no ack`) on the OLED. The antenna's MAC address is the constant `ANTENNA_MAC`.
Real sensors and the real packet format are the next steps.

#### Antenna (`hardware/antenna`)

ESP32 that listens for ESP-NOW packets and writes the received bytes, unchanged, followed by a newline, to
USB serial (115200 baud). It also prints `Antenna ready` after start and `ESP-NOW init failed` on error.
The newline is what lets the computer tell where one packet ends. To find the MAC address of a board,
print `WiFi.macAddress()` after `WiFi.mode(WIFI_STA)`.

#### Notes

- ESP-NOW uses the Wi-Fi radio. While the radio is on, the ESP32's **ADC2 pins do not work**
  (D0, D2, D4, D12 to D15, D25 to D27). Analog sensors (light, battery voltage) must use **ADC1 pins**
  (D32 to D35, VP, VN).
- An ESP-NOW packet carries up to 250 bytes.
- Upload with the arrow in the PlatformIO bar (it builds first). If it stalls on "Connecting...", hold the
  BOOT button. With two boards connected, check the first line of the terminal (`Executing task in folder ...`)
  to be sure that the right project is being uploaded.

</details>

## Message formats

**Raw packet** (source → server): defined by the source; the adapter's `decode()` turns it into the
catalog format below. The simulator sends, for example, `thermal`, `power` and `attitude` groups.
The antenna connector sends `{"raw_data_string": "<one line from the antenna>"}`.

**Telemetry** (server → dashboard), keys are `subsystem.parameter`:

```json
{
  "type": "telemetry",
  "source": "python_simulator_v1",
  "data": {
    "thermal.temperature": { "value": 31.4, "unit": "°C", "status": "ok", "timestamp": "2026-10-26T15:59:30+00:00" },
    "power.voltage":       { "value": 11.5, "unit": "V",  "status": "warning", "timestamp": "2026-10-26T15:59:30+00:00" }
  }
}
```

`timestamp` is set by the source; the dashboard adds its own receive time for freshness checks.

**Status** (server → dashboard, once, right after a dashboard connects):

```json
{ "type": "status", "source": "python_simulator_v1" }
```

`status` values: `ok`, `warning`, `critical`, `unknown`. Limits are per source (see
`status_limits.json`): each parameter may define `warning` and/or `critical` with `low` / `high` bounds.

## Adding a new telemetry source

1. Create an adapter in `telemetry_server/data_processing/sources_adapters/<your_source>/`
   implementing the `TelemetrySource` base class (see `python_simulator_v1/source_main.py` for an example):
   - `id` / `name`,
   - `decode(raw: dict) -> dict` — convert a raw packet to catalog entries, raise `ValueError` on a bad packet,
   - `get_limits() -> dict` — status limits for this source.
2. Register it in `config.AVAILABLE_SOURCES`.
3. Start the server with its id: `main("<your_source_id>")` (or set `DEFAULT_SOURCE_ID`).
4. Make your source `POST` its packets to `http://<server>:8081/telemetry_stream`
   (for hardware: run the `antenna_connector`).

No dashboard changes are required: the dashboard only knows the catalog format.

## Configuration

Backend settings live in `telemetry_server/config.py`:

| Setting | Default | Meaning |
|---|---|---|
| `SOURCE_PORT` / `SOURCE_HOST` | `8081` / `0.0.0.0` | Where sources send packets |
| `DASHBOARD_PORT` / `DASHBOARD_HOST` | `8082` / `0.0.0.0` | Where the dashboard page and WebSocket are served |
| `DASHBOARD_BUILD_DIR` | `dashboard/dist` | Folder with the built dashboard that the server serves |
| `DEFAULT_SOURCE_ID` | `python_simulator_v1` | Source used when none is passed to `main()` |
| `AVAILABLE_SOURCES` | simulator | Map of source id → adapter class |
| `DEFAULT_QUEUE_SIZE` | `50` | Messages buffered per dashboard |

Simulator settings: `data_sources/python_telemetry_simulator/config.py` (`BACKEND_URL`, `SEND_INTERVAL_S`).
If the simulator runs on another computer than the server, set `BACKEND_HOST` there to the server's address.

Antenna connector settings: `antenna_connector/config.py`:

| Setting | Meaning |
|---|---|
| `SERIAL_PORT` | COM port of the antenna (e.g. `COM4`) |
| `BAUD_RATE` | Serial speed; must match `Serial.begin()` in the antenna firmware (115200) |
| `READ_TIMEOUT_S` | How long one `readline()` waits for a line before returning empty |
| `BACKEND_URL` | Where packets are sent (`http://localhost:8081/telemetry_stream`) |
| `SEND_TIMEOUT_S` | How long to wait for the server before giving up on one packet |

Frontend constants: `RECONNECT_DELAY_MS` in `context/TelemetryProvider.tsx` and `STALE_AFTER_MS` in
`hooks/useParameterData.ts`. The development proxy target (port 8082) is in `vite.config.ts` and must match
`DASHBOARD_PORT`.

> **Security note:** the tool has **no authentication and no encryption** (plain HTTP). Hosts default to
> `0.0.0.0`, so anyone in the same network can open the dashboard, and anyone who can reach port 8081 can
> send fake telemetry. Use only networks you trust (your own router or a hotspot with a password). If the
> source runs on the same computer as the server, set `SOURCE_HOST = "127.0.0.1"` so that port 8081 is closed
> to the network. Do not expose the ports to the internet.

## Testing

```powershell
python -m pytest tests -q
```

The suite covers the decoding and status logic, the dispatcher, both servers (including serving the built
dashboard), the dashboard hub (registration, fan-out to all dashboards, queue overflow, cleanup after
disconnect), startup behaviour (port checks, loud failure) and the full chain simulator → sources server →
dashboard. The firmware and the antenna connector are not covered by automated tests; they are checked by hand
(see *Run with the hardware chain*).

Server tests run against a **real uvicorn server on a free port** with a real WebSocket client
(`tests/live_server.py`), so connect/disconnect behaviour matches the running tool. This needs the
`websockets` package (installed with `uvicorn[standard]`).

If a built `dist` exists, the dashboards app mounts it at `/`, which would swallow routes that a test adds
after creating the app. Such tests create the app with `build_dir=NO_DASHBOARD_BUILD` (see `tests/helpers.py`).

## Design decisions

- **Two ports, one process.** Sources and dashboards are separated on purpose (different clients, different
  trust levels), but share one event loop so messages pass between them without locks or threads.
- **The server serves the dashboard.** One address for every device and nothing to install on clients,
  as in Yamcs or Open MCT. The dashboard is built once and served as plain files.
- **WebSocket for dashboards.** Telemetry is pushed continuously; one persistent channel is simpler and
  cheaper than repeated HTTP requests, and it is two-way, so it can carry other message types.
- **Stale data must not look live.** Operators make decisions from what they see; a frozen value is
  displayed as missing data. Freshness uses the receive time of the viewing device, not the source's
  timestamp, so clocks that differ do not break it.
- **One source per run.** Simpler mental model and no work wasted building sources that are not used.
- **Catalog-driven UI.** Subsystems, parameters, units and allowed widgets come from one JSON file.
- **Dumb antenna, dumb connector, smart adapter.** The antenna and the connector only pass bytes on.
  Knowledge of a packet format lives in one place (the source adapter), so changing the radio link does not
  touch the decoder, and changing the packet format does not touch the hardware chain.

## Contributing

Rules for everyone who writes code for this project.

### Language

Everything is written in **English**: code, identifiers, comments, commit messages, branch names,
issues and pull requests.

### Branches

**Every issue is done on its own branch. Never work directly on `main`.**

```powershell
git checkout main
git pull
git checkout -b <short-name-of-the-issue>      # e.g. line-chart-widget
# ... work, commit ...
git push -u origin <short-name-of-the-issue>
```

- One branch per issue, and one issue per branch, so a change can be reviewed and reverted on its own.
- Changes reach `main` only when the work on the issue is finished (through a pull request).
- Before merging, run the tests: `python -m pytest tests -q`, and build the dashboard if you changed
  the frontend (`npx vite build` in `dashboard`).

## Team

**AstroDevelopers**