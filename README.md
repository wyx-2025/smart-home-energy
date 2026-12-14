# Smart Home Energy & Comfort Automation

Group 7 · Final project · a web-based system that coordinates the electrical devices of a simulated home under a limited household power capacity, while keeping occupied rooms comfortable.

- **Backend:** Python, FastAPI, SQLite, and a deterministic simulation engine → details in [backend/README.md](backend/README.md)
- **Frontend:** Flutter Web → details in [frontend/README.md](frontend/README.md)
- **Testing / simulation interface:** the Simulation panel at http://127.0.0.1:8000/#/simulation (Section 4), plus the OpenAPI page at http://127.0.0.1:8000/docs

## Quick start

Requirements: [uv](https://docs.astral.sh/uv/getting-started/installation/) (installs Python 3.12+ automatically). [Flutter 3.50+](https://docs.flutter.dev/get-started/install) is needed only if `frontend/build/web` is not included. Full instructions: [Section 5](#5-how-to-run).

```bash
# 1. build the web client (skip if frontend/build/web already exists)
cd frontend
flutter pub get
flutter build web --no-web-resources-cdn
cd ..

# 2. install and start the backend (creates the database and seed data automatically)
cd backend
uv sync
uv run uvicorn app.main:app
```

Open http://127.0.0.1:8000 (web application) and http://127.0.0.1:8000/#/simulation (testing interface).

## Contents

1. [Problem & Scope](#1-problem--scope)
2. [System Architecture & Domain Model](#2-system-architecture--domain-model)
3. [Behavior Specification](#3-behavior-specification)
4. [Testing Guide](#4-testing-guide)
5. [How to Run](#5-how-to-run)
6. [Appendix: seed household, API, refinements](#6-appendix)

This specification describes the system as implemented. Behaviors follow the November 6 proposal; where the implementation refines it, the refinement is stated in place and listed in Appendix 6.3. Section numbers such as (P6.3) refer to the proposal. The user interface is in Traditional Chinese; Chinese button labels are quoted with an English translation.

## 1. Problem & Scope

### 1.1 Problem

Household appliances operate independently, with no coordination between them. When several high-power devices run at the same time, total demand can exceed the household's supply capacity, tripping the main breaker and cutting power to the entire home. Residents also face a recurring trade-off between thermal comfort and staying within capacity, which they currently resolve manually by guessing which devices to switch off.

The system models a smart home whose devices are coordinated by a central controller. The controller tracks aggregate power demand against a fixed household capacity. When demand would exceed that capacity, the controller applies a deterministic, priority-based policy instead of allowing the overload. The policy takes into account device class, user-assigned priority, and which rooms are occupied. Where capacity permits, the controller keeps each room near its target temperature.

### 1.2 Target users

| User | What they do | Where in the web app |
| --- | --- | --- |
| Residents of a single household (primary) | Configure rooms, devices, residents and daily routines; assign device priorities and comfort targets; switch devices; manage the deferred queue, priority holds and schedules; monitor states and power | Dashboard, Configuration |
| Evaluators (TA) and developers (secondary) | Pause and step the simulated clock, change the environment, inject faults, change capacity, load scenario presets, reset, and compare with the controller disabled | Simulation panel, API docs at /docs |

### 1.3 Major features

| Feature | Implemented behavior | Spec |
| --- | --- | --- |
| Household configuration | Create, edit and delete rooms, devices and residents; edit routines; set capacity and the outdoor temperature profile. Stored in SQLite and kept across restarts. | 3.11 |
| Live monitoring | Total demand against capacity with a load bar, outdoor temperature, simulated time, every room's temperature and occupancy, every device's status and power, the deferred queue, schedules, warnings, notifications, decision log, and history charts of the last 240 simulated minutes. All updates are pushed over WebSocket. | 3.9 |
| Load management | Every switch-on or level change goes to the controller, which grants, throttles, queues or refuses according to a fixed allocation order. | 3.3 |
| Deferred queue control | Residents see the queue (power, request time, time waited) and can move an entry to the front, order it to run immediately, or cancel it. | 3.4 |
| Climate control | Rooms drift toward the outdoor temperature; thermostats drive air conditioners and heaters toward each room's target; the outdoor temperature follows a daily cycle. | 3.5, 3.6 |
| Occupancy tracking | Residents move by daily routine or manually; a room stays effectively occupied for a 5-minute grace period after the last resident leaves. | 3.7 |
| Room priority holds | A time-bounded hold makes a room count as occupied even when nobody is in it. | 3.7 |
| Scheduled operation | A device can be scheduled to start at a simulated time; the start goes through the same capacity check. | 3.8 |
| Fault handling | A faulted device draws no power and ignores requests; the freed capacity is redistributed and a notification is issued. | 3.10 |
| Warnings, notifications, decision log | High load, load management active and overload warnings; notifications that name the cause; a log entry for every automated action. | 3.9 |
| Simulation and testing panel | Clock control, outdoor temperature pinning, moving residents, faults and repairs, temporary capacity, controller-disabled mode with breaker reset, 8 scenario presets, reset to the seed state. | 3.12, 4 |

### 1.4 Scope

**In scope** (P4): a single household with multiple rooms; configurable devices with operating levels, priority classes, priorities and interruptibility; a fixed household power capacity; a simulated clock with adjustable speed and manual stepping; a daily outdoor temperature cycle and a simplified indoor temperature model; simulated resident occupancy with daily routines; room priority holds; scheduled device operation; device faults; the load-management policy and the user-controllable deferred queue; warnings, notifications and a decision log; a simulation panel with scenario presets, reset, and a controller-disabled comparison mode.

**Intentionally out of scope** (P4):

- integration with real hardware, sensors or IoT protocols;
- real presence detection;
- multiple households;
- user accounts and authentication;
- electricity pricing and billing;
- solar generation and battery storage;
- predictive or learning-based scheduling, including automatic inference of resident routines to create priority holds;
- physically accurate thermal modelling.

## 2. System Architecture & Domain Model

The system consists of a Flutter web client and a Python backend built on FastAPI. The backend is the sole owner of system state; the client renders that state and submits requests (P5.1). The client talks to the backend through REST for configuration and commands, and receives every state change over one WebSocket connection. The REST interface also has automatically generated OpenAPI documentation at /docs, which serves as a secondary testing interface.

```mermaid
flowchart TB
  subgraph Client["Flutter web client (browser)"]
    D[Monitoring dashboard]
    CF[Configuration pages]
    SP[Simulation panel]
    RC[REST + WebSocket clients]
  end
  subgraph Backend["FastAPI backend"]
    API["API layer: REST endpoints and WebSocket /ws"]
    SVC["Simulation service: lock, clock loop, persist, broadcast"]
    subgraph Engine["Simulation engine (pure Python)"]
      CL[Clock and scheduler]
      OC[Occupancy tracker]
      CM[Climate and thermostats]
      LM["Load manager: allocation policy (3.3)"]
      LG[Decision log and warnings]
    end
    DB[("SQLite configuration")]
    SC["Scenario loader: seed + 8 presets"]
  end
  RC -- "REST commands" --> API
  API -- "WebSocket: full state after every change" --> RC
  API --> SVC
  SVC --> Engine
  SVC --> DB
  SC --> Engine
```

Commands travel down as REST requests; every resulting state change travels back up over the WebSocket, so all open pages always show the same state.

### 2.1 Components and responsibilities

| Layer | Component (code location) | Responsibility |
| --- | --- | --- |
| Client | Monitoring dashboard (frontend/lib/features/dashboard) | Shows household power, warnings, history charts, rooms, devices, queue, schedules, notifications and decision log; device switches, queue actions, holds, schedules |
| Client | Configuration pages (frontend/lib/features/config) | Rooms, devices, residents and routines, household capacity and outdoor profile; form validation before sending |
| Client | Simulation panel (frontend/lib/features/simulation) | Testing interface for the TA: clock, scenarios, reset, outdoor temperature, residents, faults, capacity, controller, breaker |
| Client | API and state layer (frontend/lib/core) | REST client, WebSocket client with automatic reconnect every 2 s, shared state (Riverpod), JSON models |
| Backend | API layer (backend/app/api) | Maps HTTP and WebSocket requests to service calls; no business logic; turns engine errors into HTTP 400/404 |
| Backend | Simulation service (backend/app/services) | Holds the single engine instance; serialises every command behind a lock; runs the clock loop; persists configuration changes; broadcasts the new state |
| Backend | Simulation engine (backend/app/engine) | Pure Python, no web or database dependency. Clock and scheduler, occupancy tracker, climate model and thermostats, load manager, decision log |
| Backend | Configuration store (backend/app/db, SQLite + alembic) | Persists household, rooms, devices, residents and routines only |
| Backend | Scenario loader (backend/app/scenarios) | Builds a state from the seed dataset or from one of the 8 named scenario presets |

The engine modules map to the proposal as follows: Clock and scheduler = engine.py + scheduler.py (P5.1); Occupancy tracker = occupancy.py (P6.7); Climate model = climate.py + thermostat.py (P6.5, P6.6); Load manager = load\_manager.py + status.py (P5.2, P6.3, P6.9, P6.10); Decision log = events.py (P6.8).

### 2.2 Interaction: how a request flows

1. The resident presses a control in the browser; the client sends a REST request (for example POST /api/devices/kettle/level).
2. The API layer validates the request format (HTTP 422 on a malformed body) and calls the simulation service.
3. The service takes the lock, so the request never interleaves with a clock tick, and calls the matching engine command.
4. The engine applies its rules and reallocates power. A rule violation raises a domain error; the service returns HTTP 400 (or 404 for an unknown id) and nothing changes.
5. If the command changed configuration, the service writes it to SQLite.
6. The service broadcasts the full new state to every WebSocket client; all open pages redraw from it.

While the clock is running, a background loop wakes every 0.1 s, runs the ticks that are due (real time elapsed × speed, with fractions carried to the next frame) under the same lock, and broadcasts once per batch. At speed 120 that is about 12 ticks and one broadcast per frame.

### 2.3 Desired and granted state

Each device has two operating levels (P5.2):

- a desired level d, set by residents, thermostats or schedules;
- a granted level g, set only by the load manager.

Whenever demand, capacity, occupancy, priority holds or device availability change, the load manager recomputes the granted levels of all devices from scratch. It then compares the result with the previous allocation and attributes every reduction to the events that triggered the recomputation. This separation keeps configuration management independent of control logic, and allows the allocation policy to be tested in isolation.

### 2.4 Domain entities

| Entity | Attributes | Persisted |
| --- | --- | --- |
| Household | capacity C (kW); outdoor mode (profile or manual); profile minimum and maximum (°C); manual temperature; controller enabled; breaker tripped | capacity and profile only |
| Room | id, name; target temperature T\* (16–30 °C); current temperature T; heat-leak coefficient k (default 0.02 per minute, 0–1) | yes (except current T) |
| Device | id, name, room, type; class (essential, comfort, deferrable, on-demand); power per level (kW); priority 1–5; interruptible; run duration (deferrable and on-demand); climate mode and rate per level (comfort); runtime: desired level d, granted level g, remaining minutes, start time, faulted, status | specification only |
| Resident | id, name, current location (room or away) | yes (initial location) |
| RoutineEntry | resident, time of day, location (room or away) | yes |
| PriorityHold | room, optional start time, end time | no |
| Schedule | id, device, start time, level | no |
| Warning | kind (high load, load management active, overload), severity, message | no |
| Notification | id, simulated time, kind, severity, message, affected devices or rooms | no |
| LogEntry | simulated time, action, affected device or room, cause, relevant values | no |

Relationships: a Household has many Rooms; a Room has many Devices (at most one heater and one air conditioner) and at most one PriorityHold; a Resident has many RoutineEntries and is located in zero or one Room; a Schedule refers to one Device; the deferred queue is an ordered list of Device ids.

Configuration is persisted in SQLite (tables household, room, device, resident, routine). Runtime state (clock, temperatures, levels, queue, holds, schedules, faults, warnings, notifications, log) is held in memory. On first start the database is created and filled with the seed household; afterwards the engine is rebuilt from the stored configuration on every start.

## 3. Behavior Specification

All rules below are deterministic: the system contains no randomness, so identical initial states and identical inputs always produce identical results (P6.1). Symbols: C = household capacity (kW); d = desired level; g = granted level; Σg = total granted power (kW); T = room temperature; T\* = room target temperature.

### 3.1 Simulated time (P6.1)

One tick represents one simulated minute. The clock can run automatically at an adjustable speed (0 < speed ≤ 120 simulated minutes per real second), or be advanced manually by 1–1440 ticks. Resident and evaluator commands are processed immediately when received, even while the clock is paused, and each command ends with a reallocation. After start-up, reset and every scenario load the clock is paused. Each tick is processed in the following fixed order:

1. Advance the clock by one minute (running deferrable and on-demand devices count down their remaining run time).
2. Fire due timers: routine moves, scheduled starts, priority-hold start and end, vacancy grace expiry, and completion of deferrable and on-demand runs.
3. Update the outdoor temperature.
4. Update room temperatures, using the granted levels of the previous allocation.
5. Recompute thermostat demand.
6. Run the load manager.
7. Update warnings, notifications and the decision log, and broadcast the new state.

The simulated time is shown as "Day N HH:MM"; Day 1 starts at 00:00.

### 3.2 Device classes and states (P6.2)

| Class | Behavior | Levels | Seed examples |
| --- | --- | --- | --- |
| Essential | Always on at a fixed level; never curtailed; cannot be switched by residents | 1 | Refrigerator, Router & lighting |
| Comfort | Heater or air conditioner with three levels (low, medium, high). A resident switch only enables or disables thermostat control; the thermostat chooses the desired level | 3 | Living room, Bedroom and Study AC |
| Deferrable | Runs for a fixed duration and can be postponed into the queue | 1 | Washing machine, Dishwasher, EV charger |
| On-demand | Runs for a fixed duration and is only useful immediately, so it is either started or refused | 1 | Electric kettle, Oven |

A device's status is derived from its desired level d and granted level g:

| Status | Condition | Applies to |
| --- | --- | --- |
| Off | d = 0 | All |
| Idle | Enabled, but room within target band, so d = 0 | Comfort |
| Running | g = d > 0 | All |
| Throttled | 0 < g < d | Comfort |
| Suspended | d > 0, g = 0 | Comfort |
| Deferred | d > 0, g = 0, waiting in queue | Deferrable |
| Faulted | Injected fault; g = 0; requests ignored | All |

Additional rules:

- A refused on-demand request is an event, not a state: the device remains Off and the resident is notified.
- Deferrable and on-demand devices return to Off when their run duration completes.
- A deferrable or on-demand device that is Running is called committed.
- A repeated switch-on request for a device that is already running or queued is ignored.
- Requests are rejected with an error (HTTP 400) when the device is faulted, when it is essential, when the level does not exist, or while the main breaker is tripped.

### 3.3 Allocation policy (P6.3)

On every run, the load manager starts with no power granted. It then grants power in the order below. Each step takes only what fits within the remaining capacity C − Σg.

1. Essential devices: full desired level.
2. Committed devices: full level. These are not curtailed by the policy, subject to the overload rule in 3.10.
3. Comfort devices in effectively occupied rooms: low level.
4. New on-demand requests: full level or refused, in request order.
5. Devices ordered to run immediately: full level, in order of the resident's action. A device that does not fit remains queued, and its run-immediately order persists.
6. Comfort devices in effectively occupied rooms: raised toward their desired level, one level per device per pass, until no further raise fits.
7. Deferred devices: started in queue order. If the device at the head of the queue does not fit, no device behind it is started.
8. Comfort devices in unoccupied rooms: raised from zero toward their desired level, one level per device per pass, until no further raise fits.

Within a step, devices are ordered by: (1) number of residents present in the room, descending; (2) distance between room temperature and target, descending; (3) device priority, descending; (4) device ID, ascending.

**Reserve for idle comfort devices.** A comfort device that is enabled but Idle (its thermostat is off inside the hysteresis band, 3.5) will switch on again within minutes. If a deferrable or on-demand device started in that window, it would become committed and could hold the power for hours. So when steps 4, 5 and 7 start a new device, they keep power reserved for every enabled, Idle comfort device in an effectively occupied room whose standby level (3.5) is above zero:

- steps 4 and 5 (new on-demand requests, run immediately) reserve the device's low level, because these steps may reduce occupied rooms to their minimum level;
- step 7 (deferred devices) reserves the device's standby level, because deferred devices rank below occupied rooms.

The reserved power is not granted to anyone; it only limits what new devices may start. A refusal message reports the available power after the reserve.

As a consequence, the measures applied when demand exceeds capacity happen in the order the proposal lists (P3): comfort devices in unoccupied rooms lose power first, then deferrable devices are postponed, then comfort devices in occupied rooms are reduced to their minimum level; if the shortfall remains, the request is refused. Curtailed devices are restored automatically by the next reallocation once capacity is available or occupancy changes their priority.

After each allocation the result is compared with the previous one. Every reduction of a comfort device is attributed to the triggering event and reported in one notification, for example "Climate control in Study lowered: power needed for Electric kettle."

### 3.4 Deferred queue (P6.4)

A deferrable device that requests to start is appended to the end of the queue; if the allocation can start it immediately it leaves the queue at once, otherwise it waits with status Deferred. Queue entries show the power required, request time and time waited. A resident may:

- move an entry to the front;
- order it to run immediately (step 5 of 3.3), which may lower comfort devices in occupied rooms to their minimum level; the response reports whether it actually started;
- cancel it, which returns the device to Off.

A deferred device stays queued until it starts, is cancelled, is removed by a fault, or is deleted. There is no automatic time limit. Ordering a device that is not queued to run immediately is rejected.

### 3.5 Climate model (P6.5)

Each tick, the temperature T of each room is updated as:

```math
T_{t+1} = T_t + k\,(T_{out} - T_t) + \sum_j s_j\, r_j(g_j)
```

Here k is the room's heat-leak coefficient (default 0.02 per minute), s = +1 for heaters and −1 for air conditioners, and r(g) is the rate of device j at its granted level, in °C per minute. The default AC rates are 0.1, 0.2 and 0.3 °C/min at low, medium and high. All rooms are updated simultaneously from the previous temperatures.

For example, at an outdoor temperature of 35 °C, an AC throttled to low holds a room at the equilibrium temperature 35 − 0.1/0.02 = 30 °C.

Each enabled comfort device follows a thermostat with error e = T − T\* for cooling, and e = T\* − T for heating:

- The device turns on when e ≥ 0.5, and turns off (status Idle) when e ≤ −0.5. Between these values it keeps its previous state.
- While on, its desired level is the lowest level whose rate r covers the required rate q, or the highest level if none does:

```math
q = k\,(T_{out} - T) + \frac{\max(e, 0)}{\tau}\ \text{(cooling)},\qquad q = k\,(T - T_{out}) + \frac{\max(e, 0)}{\tau}\ \text{(heating)},\qquad \tau = 10\ \text{min}
```

The first term cancels the heat exchanged with the outdoors and the second closes the error within about τ minutes. Because the level accounts for the outdoor temperature, a room with enough capacity returns to its target and then cycles within the hysteresis band (24.5–25.5 °C for a 25 °C target) instead of settling above the target.

- The **standby level** of an Idle device is the level that would hold the room at its target: the lowest level with r ≥ k (T_out − T\*) for cooling (k (T\* − T_out) for heating), or 0 when that value is ≤ 0. The allocation policy uses it to reserve power (3.3).

For example, at an outdoor temperature of 31 °C the Study (k = 0.02, target 25 °C) needs 0.02 × 6 = 0.12 °C/min at its target, so the AC holds the target at medium (0.2 °C/min); low (0.1 °C/min) would not be enough.

A room may contain at most one heater and one air conditioner. Target temperatures must be between 16 and 30 °C; k must be between 0 and 1.

### 3.6 Outdoor temperature (P6.6)

In profile mode, the outdoor temperature follows a daily cycle:

```math
T_{out}(t) = \bar{T} + A\cos\left(\frac{2\pi\,(t - 840)}{1440}\right),\quad \bar{T} = \frac{T_{max} + T_{min}}{2},\quad A = \frac{T_{max} - T_{min}}{2}
```

Here t is minutes since midnight; the peak occurs at 14:00 and the minimum at 02:00. With the seed profile (26–34 °C) the outdoor temperature is 30.0 °C at 08:00 and 34.0 °C at 14:00.

Setting a value from the simulation panel (−30 to 50 °C) switches to manual mode, which pins the temperature until the profile is resumed. Scenario presets may change the profile parameters or pin a manual value. Reset restores profile mode with the seed parameters.

### 3.7 Occupancy, routines and holds (P6.7)

Each room is in one of three occupancy states:

| State | Condition |
| --- | --- |
| Occupied | At least one resident is present |
| Vacating | No residents present, and the grace timer is running |
| Vacant | No residents present, and the grace timer has expired |

If the last resident leaves at time t, the room becomes Vacant at t + 5 minutes. A resident entering a Vacating room cancels the timer. A room is effectively occupied if it is Occupied or Vacating, or if a priority hold on it is active. Effective occupancy is what the allocation policy uses; tie-breaking uses the number of residents actually present.

Routines:

- Residents move according to their daily routines (each entry = time of day + room or away). The routine repeats every simulated day.
- A manual move overrides a resident's routine until that resident's next routine entry.
- Moves are instantaneous and trigger reallocation.

Holds:

- A hold has an optional start time (omitted = now) and a required end time, both HH:MM. Each time means its next occurrence, so a hold may cross midnight (22:00–06:00).
- A hold whose end equals its start is rejected, because its length cannot be determined.
- A room has at most one hold; a new hold replaces the existing one, and cancelling a hold ends it immediately. Replacing an active hold ends it at that moment: if the new hold has not started yet and the room is empty, the room becomes Vacating.
- When a hold ends on an empty room, the room becomes Vacating, with the grace timer starting at the hold's end.
- Occupancy never turns a comfort device off directly. It only changes the device's position in the allocation order.

### 3.8 Scheduled operation

A resident can schedule a device to start at the next occurrence of a simulated time HH:MM, with a level (default 1). When the time arrives, the start goes through the same path and capacity check as a manual request: an on-demand device may be refused, a deferrable device may be queued. The scheduled start of a faulted device is skipped and a notification is issued. Schedules can be deleted before they fire.

### 3.9 Warnings, notifications and the decision log (P6.8)

Warnings are conditions that become active and later clear:

| Warning | Becomes active | Clears |
| --- | --- | --- |
| High load | Σg ≥ 0.9 C | Σg < 0.85 C |
| Load management active | Any device is Throttled, Suspended or Deferred | No device is in those states |
| Overload (critical) | Σg > C (only in the situations of 3.10) | Σg ≤ C |

Notifications are one-time events. One is issued when:

| Event | Kind | Example message |
| --- | --- | --- |
| A request is refused | refused | Oven refused: needs 2.00 kW, only 1.55 kW available. |
| A device is interrupted | interrupted | EV charger interrupted: capacity 3.00 kW is below the committed load. |
| A device faults | faulted | Study AC faulted: 1.40 kW released and redistributed. |
| A device is repaired | repaired | Study AC repaired and turned off. |
| A scheduled start is skipped | schedule\_skipped | Scheduled start of Electric kettle skipped: the device is faulted. |
| An allocation reduces comfort devices (see below) | climate\_lowered | Climate control in Bedroom and Living room lowered: power needed for Washing machine. |
| The breaker trips (controller disabled) | breaker\_tripped (critical) | Main breaker tripped: demand 7.45 kW exceeded capacity 6.00 kW with the controller disabled. |

A climate\_lowered notification is issued only when the reallocation was triggered by an event: a resident or evaluator command (a request, queue action, hold, move, fault, repair, capacity or configuration change) or a timer (routine move, scheduled start, hold start or end, vacancy expiry, run completion). When a tick changes nothing but temperatures, a resulting reduction is written to the decision log (action lower\_climate) without a notification, so that the same message does not repeat every few minutes.

A notification names the affected devices or rooms and the triggering cause. All warnings, notifications and automated actions are written to the decision log with the simulated time, the action, the target, the cause and the values involved, for example: defer · washer · "Washing machine postponed: not enough capacity" · required\_kw 1.8, total\_kw 5.65, capacity\_kw 6.0.

### 3.10 Exceptional situations (P6.9)

**Device fault.** A faulted device is granted no power, ignores requests, and triggers reallocation. Specifically:

- A committed device that faults loses its remaining run.
- A deferred device that faults leaves the queue.
- A scheduled start of a faulted device is skipped.
- A repaired device returns to Off.

**Capacity reduced below committed load.** If essential load plus committed load exceeds the capacity, the controller interrupts interruptible committed devices. It interrupts them in ascending priority, and among equal priorities, the most recently started first, until the load fits. An interrupted deferrable device returns to the front of the queue with its remaining run time. An interrupted on-demand device returns to Off. Non-interruptible committed devices are never interrupted.

**Essential and non-interruptible load exceeds capacity.** All other devices are granted no power, and the Overload warning becomes active. The controller cannot resolve this situation, and the breaker is not simulated while the controller is enabled.

**Configuration changes at runtime.** These apply at the next allocation:

- Deleting a device removes it from the queue and releases its power.
- Edited power levels take effect.
- Deleting a room that still contains devices, residents or routine entries is rejected.

### 3.11 Configuration and validation

Configuration (household capacity and outdoor profile, rooms, devices, residents, routines) is edited on the Configuration page, stored in SQLite and kept across restarts. Device fields depend on the class: comfort devices need a climate mode (heating or cooling) and one rate per level; deferrable and on-demand devices need a run duration. Loading a scenario does not change the stored configuration; reset rewrites it with the seed household.

Invalid input is rejected with an error message and leaves the state unchanged. The client checks forms before sending, and the backend checks again:

| Input | Rule | Response |
| --- | --- | --- |
| Capacity | must be > 0 kW | HTTP 400 |
| Target temperature | 16–30 °C | HTTP 400 |
| Priority hold | end must differ from start | HTTP 400 |
| Run immediately | device must be queued | HTTP 400 |
| Switch request | device not faulted, not essential, level exists, breaker not tripped | HTTP 400 |
| Delete room | no devices, residents or routine entries in it | HTTP 400 |
| Unknown id | room, device, resident or scenario must exist | HTTP 404 |
| Format | HH:MM times, step 1–1440 minutes, speed 0–120, outdoor −30–50 °C, levels ≥ 0 | HTTP 422 |

### 3.12 Controller-disabled mode (P6.10)

When the controller is disabled from the simulation panel, every device is granted its desired level unconditionally. If Σg > C, the main breaker trips: all devices are granted no power, non-essential devices return to Off, the queue is cleared, and a critical notification is issued. While the breaker is tripped, switch requests are rejected. Resetting the breaker from the panel restores power: essential devices resume, and all other devices stay Off. Re-enabling the controller resumes normal allocation.

## 4. Testing Guide

Every behavior in Section 3 can be reproduced from the web application alone, mostly through the Simulation panel at http://127.0.0.1:8000/#/simulation. The expected values below were recorded by running each test against the implemented backend; because the system is deterministic, the TA should see exactly the same numbers. The same tests also exist as automated tests (backend/tests/scenarios/test\_presets.py and backend/tests/engine).

### 4.1 How to use the testing interface

- **Load a scenario:** Simulation panel → card “測試情境” (Test scenarios) → choose a scenario in the drop-down → “載入情境” (Load). Every scenario starts from the seed household with the clock paused.
- **Advance time:** card “時鐘” (Clock) → “前進 1 / 10 / 60 分” (step 1 / 10 / 60 minutes), or “繼續” (resume) with the speed slider.
- **Move residents:** card “移動住戶” → pick a room or “出門” (away) for each resident.
- **Switch devices, queue, holds, schedules:** Monitoring dashboard (“監看”). Each device row has a switch; the queue panel has “移到最前” (move to front), “立即執行” (run now) and “取消排隊” (cancel); each room card has “保留” (priority hold).
- **Observe:** the dashboard shows total power / capacity, the warnings bar, each device's status chip and power, each room's temperature and occupancy, the queue, notifications (newest first) and the decision log. The same data is available as JSON at GET /api/state and GET /api/log.
- **Reset to the known state:** “重置回種子家庭” (Reset to seed household) on the Simulation panel. Reset also restores the stored configuration.

Power figures are Σg / C in kW. Status names are those of 3.2; the dashboard shows them in Chinese (Off 關閉, Idle 待機, Running 運轉中, Throttled 降檔, Suspended 暫停供電, Deferred 排隊中, Faulted 故障).

### 4.2 Coverage

| Behavior (Section 3) | Tests |
| --- | --- |
| 3.1 Simulated time | T15 |
| 3.2 Device classes and states | T1, T2, T3, T5, T6, T9 |
| 3.3 Allocation policy | T1, T2, T3, T5, T10, T19 |
| 3.4 Deferred queue | T1, T3, T7, T17, T19 |
| 3.5 Climate model and thermostat | T6, T9, T19, T20 |
| 3.6 Outdoor temperature | T14 |
| 3.7 Occupancy, routines and holds | T4, T5, T11, T21 |
| 3.8 Scheduled operation | T12 |
| 3.9 Warnings, notifications, log | T1, T2, T3, T6, T7, T8, T10, T12, T13, T20 |
| 3.10 Exceptional situations | T6, T7, T13, T17 |
| 3.11 Configuration and validation | T16, T18 |
| 3.12 Controller-disabled mode | T8 |

### 4.3 Scenario tests (presets 1–8)

#### T1 · Evening return — the controller queues instead of overloading

**Initial condition:** load scenario 1 “Evening return”. 18:00, outdoor pinned at 33 °C, every room at 30 °C, both residents away. Power 0.25 / 6.00 kW (essential devices only).

**Test actions:**

1. Move Alex to Living room and Sam to Bedroom.
2. On the dashboard switch on, in this order: Living room AC, Bedroom AC, Oven, Washing machine, EV charger.
3. Step 30 minutes.

**Expected behavior:**

- After step 2: Living room AC Running at high (2.0 kW), Bedroom AC Running at high (1.4 kW), Oven Running (2.0 kW). Washing machine and EV charger Deferred; queue = Washing machine, EV charger.
- Total 5.65 / 6.00 kW: never above capacity. Warnings: High load (5.65 ≥ 5.4) and Load management active.
- Decision log: “Washing machine postponed: not enough capacity” and “EV charger postponed: not enough capacity” with required\_kw, total\_kw and capacity\_kw.
- After step 3 (18:30): the Oven has finished (Off); the Washing machine started from the queue (log “Washing machine started from queue”); EV charger still Deferred (head of queue does not fit). Both rooms have cooled to about 25.1 °C, so both ACs run at medium (Living room 1.4 kW, Bedroom 1.0 kW); total 4.45 kW; High load cleared.

#### T2 · Kettle near capacity — unoccupied rooms give way first

**Initial condition:** load scenario 2. 15:00, outdoor 35 °C. Alex in Living room, Sam in Bedroom, Study empty. Three ACs Running at high; total 5.05 / 6.00 kW.

**Test actions:**

1. Switch on the Electric kettle (1.8 kW, 3 minutes).
2. Step 3 minutes.

**Expected behavior:**

- After step 1: kettle Running; Study AC Suspended (desired high, granted 0) because the Study is unoccupied; Living room and Bedroom ACs keep high. Total 5.45 kW.
- Notification: “Climate control in Study lowered: power needed for Electric kettle.” Warnings: High load, Load management active.
- After step 2: kettle Off (run finished); Study AC Running at high again; total 5.05 kW; warnings cleared.

#### T3 · Heatwave — move to front and run immediately

**Initial condition:** load scenario 3. 13:00, heatwave profile 30–40 °C (outdoor 39.83 °C). Alex in Living room, Sam in Study, Bedroom under a priority hold until 22:00. Three ACs Running at high; total 5.05 kW. Queue = EV charger, Washing machine (both Deferred).

**Test actions:**

1. In the queue panel press “移到最前” (move to front) on the Washing machine.
2. Press “立即執行” (run now) on the Washing machine.

**Expected behavior:**

- After step 1: queue = Washing machine, EV charger. The washer is still Deferred (1.8 kW does not fit in the remaining 0.95 kW).
- After step 2: the washer is Running (1.8 kW) and leaves the queue. Living room AC and Bedroom AC are Throttled to medium (1.4 and 1.0 kW); Study AC stays at high. Total 5.85 / 6.00 kW. No AC loses power completely.
- Notification: “Climate control in Bedroom and Living room lowered: power needed for Washing machine.” Warnings: High load, Load management active (EV charger still Deferred).

#### T4 · Moving between rooms — 5-minute vacancy grace

**Initial condition:** load scenario 4. 09:00. Sam in Study with the Study AC on (Running at high, 1.4 kW); Alex away.

**Test actions:**

1. Move Sam to Living room.
2. Step 4 minutes.
3. Step 1 minute.

**Expected behavior:**

- After step 1: Living room Occupied; Study Vacating (still effectively occupied).
- After step 2 (09:04): Study still Vacating.
- After step 3 (09:05): Study Vacant. The Study AC is not switched off by the change of occupancy; with enough capacity it keeps running (at 09:05 the room is 26.9 °C and the AC is still at high, 1.4 kW).

#### T5 · Bedroom priority hold

**Initial condition:** load scenario 5. 21:00, capacity 2.6 kW, outdoor 32 °C. Both residents in the Living room. Living room AC Running at high (2.0 kW); Bedroom AC Suspended (empty room, no capacity left). Total 2.25 / 2.60 kW.

**Test actions:**

1. On the Bedroom card press “保留” (hold), leave the start empty, set end 23:00, confirm.
2. Cancel the hold (“取消保留”).
3. Step 5 minutes.

**Expected behavior:**

- After step 1: Bedroom effectively occupied (hold active until Day 1 23:00). Bedroom AC gets low (0.6 kW, Throttled); Living room AC drops to medium (1.4 kW, Throttled), because occupied rooms first all get their low level. Notification: “Climate control in Living room lowered: power needed for Bedroom AC.”
- After step 2: the hold ends, but the empty Bedroom is Vacating (5-minute grace until 21:05), so it is still effectively occupied: Bedroom AC stays at low and Living room AC at medium.
- After step 3 (21:05): the grace period expires and the Bedroom is Vacant. Bedroom AC Suspended, Living room AC back at high (2.0 kW); notification “Climate control in Bedroom lowered: power needed for Living room AC.” The Bedroom has cooled slightly during the hold and grace (29.0 → 28.8 °C) and now starts to warm; the Living room cools (29.0 → 28.3 °C).

#### T6 · AC fault in an occupied room

**Initial condition:** load scenario 6. 14:00, capacity 3.0 kW, outdoor 35 °C. Sam in Study, Study AC Running at high (1.4 kW); Washing machine Deferred. Total 1.65 kW.

**Test actions:**

1. Simulation panel → “故障與修復” → “故障” (fault) on Study AC.
2. Try to switch the Study AC on from the dashboard.
3. Step 10 minutes.
4. Press “修復” (repair) on Study AC.

**Expected behavior:**

- After step 1: Study AC Faulted (0 kW). The freed 1.4 kW lets the Washing machine start at once (Running, 1.8 kW); total 2.05 kW; Load management active clears. Notification: “Study AC faulted: 1.40 kW released and redistributed.”
- Step 2 is rejected with an error message (the device is faulted).
- After step 3: the Study warms from 30.0 to about 30.9 °C.
- After step 4: Study AC Off; notification “Study AC repaired and turned off.”

#### T7 · Capacity drop — interruption of committed devices

**Initial condition:** load scenario 7. 10:00. EV charger (3.3 kW, priority 1, interruptible) and Washing machine (1.8 kW, priority 2) both Running; total 5.35 / 6.00 kW.

**Test actions:**

1. Step 20 minutes.
2. Card “用電與控制器” → temporary capacity 3 → “套用” (apply).
3. Try capacity 0.

**Expected behavior:**

- After step 2: the lower-priority EV charger is interrupted and returns to the front of the queue (Deferred) with 100 minutes remaining; the Washing machine keeps running (40 minutes remaining). Total 2.05 / 3.00 kW. Notification: “EV charger interrupted: capacity 3.00 kW is below the committed load.”
- Step 3 is blocked by the form (“必須大於 0”); sent directly to the API it returns HTTP 400 “capacity must be > 0”.

#### T8 · Same evening without the controller — breaker trip

**Initial condition:** load scenario 8 — identical to scenario 1 but with the load controller disabled (switch “負載控制器” off).

**Test actions:**

1. Move Alex to Living room and Sam to Bedroom.
2. Switch on Living room AC, Bedroom AC, Oven, Washing machine (same order as T1).
3. Try to switch on the EV charger.
4. Press “重設總開關” (reset breaker).
5. Switch the load controller back on.

**Expected behavior:**

- The two ACs and the Oven are granted unconditionally. Switching on the Washing machine makes demand 7.45 kW > 6.00 kW: the main breaker trips.
- Total 0 kW; all non-essential devices Off; queue empty; critical notification “Main breaker tripped: demand 7.45 kW exceeded capacity 6.00 kW with the controller disabled.” The household card shows “總開關已跳脱”.
- Step 3 is rejected: the breaker must be reset first.
- After step 4: essential devices resume (0.25 kW); others stay Off.
- After step 5: normal allocation resumes; repeating T1 now queues instead of tripping. Comparing T1 and T8 shows the effect of the controller.

### 4.4 Supplementary tests

Start each of these with “重置回種子家庭” (reset) unless a scenario is named. The seed state is Day 1 08:00, paused, capacity 6.0 kW, outdoor profile 26–34 °C (30.0 °C at 08:00), all rooms at 28 °C, Alex in Kitchen, Sam in Study, total 0.25 kW.

#### T9 · Thermostat levels and the climate model

**Initial condition:** seed state.

**Test actions:** switch on the Study AC; step 10 minutes three times.

**Expected behavior:** at 08:00 the Study is 28 °C, 3 °C above target, so the AC runs at high (1.4 kW). At 08:10 the Study is 25.8 °C and the AC is at medium (1.0 kW): medium is the lowest level that outweighs the outdoor heat at the target (3.5). At 08:20 the Study is 24.8 °C, still at medium; it switches off (Idle) at 24.5 °C or below and is Idle at 08:30 (25.2 °C), then switches on again at 25.5 °C. From then on the Study stays between about 24.5 and 25.5 °C. The other rooms warm toward the outdoor temperature (28.0 → 29.0 °C by 08:30).

#### T10 · Refused on-demand request

**Initial condition:** scenario 5 (capacity 2.6 kW, total 2.25 kW).

**Test actions:** switch on the Oven (2.0 kW).

**Expected behavior:** a pop-up says the request was refused; the Oven stays Off. Notification: “Oven refused: needs 2.00 kW, only 1.55 kW available.” (1.55 = capacity minus essential load minus the Living room AC's protected low level.)

#### T11 · Routines and manual moves

**Initial condition:** seed state (Alex's routine: 07:00 Kitchen, 08:30 away, 18:00 Living room, 22:30 Bedroom; Sam's: 08:00 Study, 12:00 Kitchen, 13:00 Study, 19:00 Living room, 23:00 Bedroom).

**Test actions:** move Sam to Living room manually; step 30 minutes.

**Expected behavior:** at 08:30 Alex leaves (location away) by routine, so the Kitchen becomes Vacating. Sam stays in the Living room, because a manual move overrides the routine until Sam's next entry (12:00 Kitchen).

#### T12 · Scheduled start and skipped schedule

**Initial condition:** seed state.

**Test actions:** in the dashboard “排程” card add Dishwasher at 08:10 and Electric kettle at 08:05; inject a fault into the Electric kettle; step 10 minutes.

**Expected behavior:** at 08:05 the kettle's start is skipped with the notification “Scheduled start of Electric kettle skipped: the device is faulted.” At 08:10 the Dishwasher starts (Running, 1.5 kW; total 1.75 kW).

#### T13 · Non-interruptible load above capacity — Overload warning

**Initial condition:** seed state.

**Test actions:** switch on the Oven and the Dishwasher (both non-interruptible; total 3.75 kW); set the temporary capacity to 2.0 kW.

**Expected behavior:** neither device is interrupted. Total 3.75 / 2.00 kW; warnings High load and Overload (critical). The breaker does not trip because the controller is enabled.

#### T14 · Outdoor temperature pinning

**Initial condition:** seed state (outdoor 30.0 °C, profile).

**Test actions:** card “室外溫度” → pin 38 → “釘選”; then “恢復每日曲線”.

**Expected behavior:** after pinning, outdoor 38.0 °C (manual mode, “手動釘選”); after resuming, 30.0 °C again (profile mode, “每日曲線”). Values outside −30–50 °C are blocked by the form.

#### T15 · Clock speed, pause and resume

**Initial condition:** seed state (paused at 08:00).

**Test actions:** set the speed slider to 60; press “繼續” (resume); wait about 2 seconds; press “暫停” (pause).

**Expected behavior:** the clock advances about 60 simulated minutes per second (around 10:00 after 2 s) and stops when paused. The header clock and all panels update live without reloading the page.

#### T16 · Invalid input

**Initial condition:** seed state.

**Test actions and expected behavior:** each of the following is rejected with an error message and nothing changes.

| Action | Where | Result |
| --- | --- | --- |
| Room target 35 °C | Configuration → 房間 | form error “不能大於 30”; API: HTTP 400 |
| Household capacity 0 | Configuration → 家庭 | form error “必須大於 0”; API: HTTP 400 |
| Delete room Kitchen | Configuration → 房間 | error: the room still has devices (HTTP 400) |
| Hold with start 22:00 and end 22:00 | Dashboard → Bedroom → 保留 | error: end must be after start (HTTP 400) |
| Run now on a device that is not queued | API POST /api/queue/oven/run-now | HTTP 400 “Oven is not in the deferred queue” |
| Switch the Refrigerator off | API POST /api/devices/fridge/level {"level":0} | HTTP 400: essential devices are always on |
| Step 0 minutes, speed 500 | API /api/sim/step, /api/sim/speed | HTTP 422 |

#### T17 · Deleting or cancelling a queued device

**Initial condition:** scenario 6 (Washing machine Deferred).

**Test actions:** press “取消排隊” on the Washing machine (or delete the device on Configuration → 裝置).

**Expected behavior:** the queue becomes empty and Load management active clears; the washer is Off (or gone when deleted).

#### T18 · Persistence and reset

**Initial condition:** seed state.

**Test actions:**

1. Configuration → 房間 → add a room “Guest Room” with target 24 °C.
2. Stop the backend (Ctrl+C) and start it again; reload the page.
3. Load any scenario.
4. Press “重置回種子家庭”.

**Expected behavior:** after step 2 the Guest Room is still listed (configuration is stored in SQLite) and the clock is back at 08:00, paused (runtime state is not stored). Loading a scenario in step 3 shows the scenario's rooms but does not delete the Guest Room from the database. After step 4 the configuration is the seed household again and the Guest Room is gone.

#### T19 · Power reserved for an idle AC

**Initial condition:** seed state (Sam in the Study, Study at 28 °C, total 0.25 kW).

**Test actions:**

1. Switch on the Study AC; step 10 minutes three times (08:30).
2. Card “用電與控制器” → temporary capacity 2.5 → “套用” (apply).
3. Switch on the Electric kettle (1.8 kW).
4. Switch on the Washing machine (1.8 kW).
5. Step 4 minutes.

**Expected behavior:**

- After step 1: the Study is 25.2 °C, inside the hysteresis band, so the Study AC is Idle (待機, 0 kW). Total 0.25 kW.
- After step 3: the kettle is refused although 2.5 − 0.25 = 2.25 kW is unused, because the Study AC's low level (0.6 kW) is reserved: it will switch on again within minutes (3.3). Notification: “Electric kettle refused: needs 1.80 kW, only 1.65 kW available.”
- After step 4: the Washing machine is Deferred (queue = Washing machine); total still 0.25 kW. A deferred device must leave the Study AC's standby level free: at 30.5 °C outdoors the room needs 0.02 × 5.5 = 0.11 °C/min at its target, more than low (0.1), so medium (1.0 kW) is reserved and only 2.5 − 0.25 − 1.0 = 1.25 kW is available.
- After step 5 (08:34): the Study reaches 25.6 °C and its AC switches on at medium (Running, 1.0 kW). Total 1.25 kW; the Washing machine is still Deferred. Without the reserve, the washer would have started at 08:30 and kept 1.8 kW for 60 minutes, leaving the occupied Study's AC without power.

#### T20 · Temperature-only reductions are logged without a notification

**Initial condition:** seed state.

**Test actions:**

1. Set the temporary capacity to 2.0 kW.
2. Switch on the Study AC and the Bedroom AC.
3. Step 30 minutes, then 3 minutes, then 1 minute.
4. Set the temporary capacity to 1.5 kW.

**Expected behavior:**

- After step 2: Study AC Running at high (1.4 kW); Bedroom AC Suspended, because the Bedroom is empty and ranks after the occupied Study. Total 1.65 kW.
- At 08:30: the Study AC is Idle (Study 25.2 °C), so the Bedroom AC uses the freed power and runs at medium (1.0 kW). Total 1.25 kW. 08:33: unchanged.
- At 08:34: the Study reaches 25.6 °C and its AC switches on at medium (1.0 kW); the Bedroom AC is Throttled to low (0.6 kW). Total 1.85 kW; warnings High load and Load management active. Nothing but temperatures changed on this tick, so no notification appears; the decision log shows “lower\_climate · ac\_bedroom” with cause “power needed for Study AC”, from\_level 2, to\_level 1 (3.9).
- After step 4: the Bedroom AC is Suspended. This reduction was caused by an event, so a notification appears: “Climate control in Bedroom lowered: capacity changed to 1.50 kW.” Total 1.25 kW; High load clears.

#### T21 · Replacing an active priority hold

**Initial condition:** seed state (08:00; nobody in the Bedroom, room card shows “沒人”).

**Test actions:**

1. On the Bedroom card press “保留”, leave the start empty, set end 12:00, confirm.
2. Press “修改保留” (change hold), set start 20:00 and end 22:00, confirm.
3. Step 4 minutes.
4. Step 1 minute.

**Expected behavior:**

- After step 1: the card shows “保留中” (hold active until 12:00); the Bedroom is effectively occupied.
- After step 2: the active hold ends now and the new one waits until 20:00 (“預約保留”). Because the room is empty, it becomes Vacating (“剛離開”) and stays effectively occupied for the 5-minute grace period (3.7).
- After step 3 (08:04): still Vacating.
- After step 4 (08:05): Vacant (“沒人”); the card shows “沒人，冷暖氣優先度較低”. The scheduled 20:00–22:00 hold is still listed.
- For comparison: replacing an active hold with another hold that starts immediately keeps the room effectively occupied without a grace period.

## 5. How to Run

The whole system runs from one address, http://127.0.0.1:8000: the backend serves the API, the WebSocket and the built web client. No database setup or data import is needed.

### 5.1 Install dependencies

| Tool | Version | Purpose |
| --- | --- | --- |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | 0.5 or later | Runs the backend; downloads Python 3.12+ automatically |
| [Flutter SDK](https://docs.flutter.dev/get-started/install) | 3.50 or later (Dart 3.14) | Builds the web client. Not needed if the submission already contains frontend/build/web |
| Google Chrome | any recent version | Opens the web application |

Install uv:

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Open a new terminal afterwards and check with `uv --version` (and `flutter --version` if Flutter is used).

Unzip the submission (or `git clone https://github.com/wyx-2025/smart-home-energy.git`) and open a terminal in the smart-home-energy folder. Then install the project's packages:

```bash
cd backend
uv sync              # creates the virtual environment and installs FastAPI, SQLModel, alembic, ...
cd ..
```

### 5.2 Build the web client (skip if frontend/build/web exists)

```bash
cd frontend
flutter pub get
flutter build web --no-web-resources-cdn
cd ..
```

--no-web-resources-cdn bundles Flutter's rendering engine, so the application itself runs without internet access. The only exception is fonts: the build does not include fonts for Chinese characters, so when the page loads, the browser downloads Noto Sans TC from Google Fonts (fonts.gstatic.com). Internet access is needed only for this font download. Without it, the page still works, but Chinese labels appear as empty boxes; English text and numbers display normally.

### 5.3 Configure (optional)

The defaults work without changes. Settings can be overridden with environment variables or a backend/.env file:

| Variable | Default | Meaning |
| --- | --- | --- |
| SMARTHOME\_DATABASE\_URL | sqlite:///./data/smarthome.db | SQLite file for the configuration |
| SMARTHOME\_WEB\_DIR | ../frontend/build/web | Folder of the built web client |
| SMARTHOME\_CORS\_ORIGINS | \["\*"\] | Origins allowed to call the API (development mode) |

### 5.4 Start the system and initialise data

```bash
cd backend
uv run uvicorn app.main:app
```

The system is ready when the terminal shows "Uvicorn running on http://127.0.0.1:8000". On the first start the backend creates backend/data/smarthome.db, applies the database migrations and writes the seed household (Appendix 6.1). On later starts it loads the stored configuration. The clock starts paused at Day 1 08:00. Stop the system with Ctrl+C.

To return to the initial data at any time, press “重置回種子家庭” (reset) on the Simulation panel, or stop the backend and delete backend/data/smarthome.db.

### 5.5 Access the web application and the testing interface

| Address | Content |
| --- | --- |
| http://127.0.0.1:8000 | Web application (monitoring dashboard) |
| http://127.0.0.1:8000/#/config | Configuration pages |
| http://127.0.0.1:8000/#/simulation | Testing / simulation interface (Section 4) |
| http://127.0.0.1:8000/docs | OpenAPI documentation; every endpoint can be called from here |

A green “已連線” (connected) light in the top-right corner means the page is receiving live updates.

### 5.6 Automated tests (optional)

```bash
cd backend && uv run pytest        # 225 tests: engine, database, scenarios, API
cd frontend && flutter test        # 119 tests: models, API client, every page
```

### 5.7 Troubleshooting

| Symptom | Fix |
| --- | --- |
| The page shows only the message “frontend not built” | Run 5.2, then reload the page |
| Red “已斷線” (disconnected) light | The backend is not running; start it (5.4). The page reconnects automatically |
| “address already in use” | Another program uses port 8000; stop it or run uvicorn with --port 8001 |
| uv or flutter: command not found | Open a new terminal after installing; for Flutter add its bin folder to PATH |
| Chinese labels show as empty boxes | The browser could not download the Chinese font (5.2). Connect to the internet and reload the page; English text and numbers are not affected |

### 5.8 Packaging the submission (for the team)

```bash
cd frontend && flutter build web --no-web-resources-cdn && cd ..
uv run python tools/make_submission_zip.py
```

This writes smart-home-energy.zip with every tracked source file plus the built web client, so the TA only needs uv (Flutter is optional).

## 6. Appendix

### 6.1 Seed household

The seed household (backend/app/scenarios/seed.json) is the state after the first start and after every reset. Capacity 6.0 kW; outdoor profile 26–34 °C; clock Day 1 08:00, paused; every room at 28 °C with k = 0.02.

| Device | Room | Class | Power (kW) | Run time | Interruptible | Priority |
| --- | --- | --- | --- | --- | --- | --- |
| Refrigerator | Kitchen | Essential | 0.15 | — | — | — |
| Router & lighting | Living room | Essential | 0.10 | — | — | — |
| Living room AC | Living room | Comfort (cooling 0.1 / 0.2 / 0.3 °C/min) | 0.8 / 1.4 / 2.0 | — | — | 4 |
| Bedroom AC | Bedroom | Comfort (cooling 0.1 / 0.2 / 0.3 °C/min) | 0.6 / 1.0 / 1.4 | — | — | 4 |
| Study AC | Study | Comfort (cooling 0.1 / 0.2 / 0.3 °C/min) | 0.6 / 1.0 / 1.4 | — | — | 3 |
| Washing machine | Kitchen | Deferrable | 1.8 | 60 min | Yes | 2 |
| Dishwasher | Kitchen | Deferrable | 1.5 | 90 min | No | 3 |
| EV charger | Living room | Deferrable | 3.3 | 120 min | Yes | 1 |
| Electric kettle | Kitchen | On-demand | 1.8 | 3 min | Yes | 1 |
| Oven | Kitchen | On-demand | 2.0 | 30 min | No | 4 |

| Room | Target |
| --- | --- |
| Living room | 25 °C |
| Kitchen | 26 °C |
| Bedroom | 25 °C |
| Study | 25 °C |

| Resident | Starts in | Daily routine |
| --- | --- | --- |
| Alex | Kitchen | 07:00 Kitchen · 08:30 away · 18:00 Living room · 22:30 Bedroom |
| Sam | Study | 08:00 Study · 12:00 Kitchen · 13:00 Study · 19:00 Living room · 23:00 Bedroom |

### 6.2 REST and WebSocket API

All state-changing endpoints return the full new state. Interactive documentation: http://127.0.0.1:8000/docs.

| Group | Endpoints |
| --- | --- |
| Monitoring | GET /api/state · GET /api/notifications?after\_id= · GET /api/log?limit= · WebSocket /ws (full state on connect and after every change) · GET /health |
| Configuration (persisted) | PUT /api/household · PUT, DELETE /api/rooms/{id} · PUT, DELETE /api/devices/{id} · PUT, DELETE /api/residents/{id} · PUT /api/residents/{id}/routine |
| Resident actions | POST /api/devices/{id}/level · POST /api/queue/{id}/front · POST /api/queue/{id}/run-now · DELETE /api/queue/{id} · PUT, DELETE /api/rooms/{id}/hold · POST /api/schedules · DELETE /api/schedules/{id} |
| Simulation panel | POST /api/sim/pause, /resume, /step · PUT /api/sim/speed · PUT, DELETE /api/sim/outdoor · POST /api/sim/residents/{id}/move · POST /api/sim/devices/{id}/fault, /repair · PUT /api/sim/capacity · PUT /api/sim/controller · POST /api/sim/breaker/reset · GET /api/sim/scenarios · POST /api/sim/scenarios/{name} · POST /api/sim/reset |

### 6.3 Refinements made during implementation

| Topic | Proposal | Implemented |
| --- | --- | --- |
| Comfort device switch | Controlled by a thermostat once enabled by a resident | The resident's switch enables or disables thermostat control; the level is always chosen by the thermostat |
| Priority hold times | Hold whose end is not after its start is rejected | Times are the next occurrence of HH:MM, so a hold may cross midnight; only end = start is rejected |
| Breaker trip | All devices granted no power | Non-essential devices also return to Off and the queue is cleared; requests are rejected until the breaker is reset |
| Essential devices | Always on | Requests to switch them are rejected with an error |
| Scenario presets | Start from the seed state, clock paused | Loading a preset replaces only the running simulation; the stored configuration changes only on reset |
| Seed values | Illustrative | Final values in 6.1 (outdoor profile 26–34 °C, rooms at 28 °C) |
| Language | — | Notifications and the decision log are in English; the user interface and error messages are in Traditional Chinese |
| Thermostat level | Low if e < 1, medium if 1 ≤ e < 2, high if e ≥ 2 | Lowest level whose rate covers the outdoor heat exchange plus the error (3.5). The proposal's rule left rooms up to 2 °C above target in hot weather and changed level every few minutes |
| Reserve for idle comfort devices | — | New deferrable and on-demand starts keep power for Idle comfort devices in occupied rooms (3.3), so a long run cannot start during a thermostat's off phase and starve the room |
| climate\_lowered notifications | Issued whenever an allocation reduces a comfort device | Issued only when the reallocation was triggered by an event; temperature-only reductions are logged (3.9) |
| Replacing a hold | A new hold replaces the existing one | Replacing an active hold ends it, so an empty room passes through the grace period (3.7) |

### 6.4 Technology

Backend: Python 3.12+, FastAPI, uvicorn, SQLModel (SQLite), alembic, pydantic-settings; tests with pytest. Frontend: Flutter 3.50 / Dart 3.14 web, flutter\_riverpod, go\_router, http, web\_socket\_channel, fl\_chart. The repository README files (backend/README.md, frontend/README.md) describe the code structure in more detail.
