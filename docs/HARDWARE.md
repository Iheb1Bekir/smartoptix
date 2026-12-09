# Hardware: ESP32 vehicle node

The hardware part of SmartOptix is a **proof-of-concept vehicle node**. Three identical ESP32
boards stand for three vehicles. They auction a task every 10 seconds over ESP-NOW, a
peer-to-peer Wi-Fi protocol that needs no access point. Each board shows its state on a 16×2 LCD
and lights its LED when it wins.

> **Sources.** This page is derived from the firmware in `firmware/vehicle_node/`. The project
> materials contain no photos, schematics or bill of materials for the prototype, so the wiring
> below is what the code expects, not a record of the original build. The firmware was compiled
> during the recovery but **not run on boards** (none were available).

## 1. Parts (per node)

| Part | Notes |
| --- | --- |
| ESP32 development board | PlatformIO board `esp32dev` (ESP32-WROOM-32 class). |
| 16×2 character LCD with I²C backpack | I²C address `0x27`. Some backpacks use `0x3F`: change `LCD_ADDRESS` in `main.cpp`. |
| Onboard LED | GPIO 2 on most `esp32dev` boards. On when the node wins an auction. |
| USB cable | Power, flashing and serial monitor (115200 baud). |

A demo needs three nodes.

## 2. Wiring

The firmware calls `lcd.init()` without custom pins, so the LCD uses the ESP32's default I²C pins.

| LCD backpack | ESP32 pin |
| --- | --- |
| GND | GND |
| VCC | 5V / VIN (most 16×2 modules need 5 V for a readable display) |
| SDA | GPIO 21 |
| SCL | GPIO 22 |

```mermaid
flowchart LR
    subgraph ESP32["ESP32 DevKit"]
        G21["GPIO 21 (SDA)"]
        G22["GPIO 22 (SCL)"]
        V5["5V / VIN"]
        GND["GND"]
        LED["GPIO 2: onboard LED"]
    end
    subgraph LCD["16x2 LCD + I2C backpack (0x27)"]
        SDA
        SCL
        VCC
        LGND["GND"]
    end
    G21 --- SDA
    G22 --- SCL
    V5 --- VCC
    GND --- LGND
```

> **Voltage note.** A backpack powered from 5 V usually pulls SDA and SCL up to 5 V, which is
> above the ESP32's 3.3 V I/O rating. It often works on the bench, but an I²C level shifter (or
> removing the backpack's pull-ups) is the safe choice for anything that has to last.

## 3. Behaviour

| Phase | LCD line 1 | LCD line 2 | Serial monitor |
| --- | --- | --- | --- |
| Boot | `SmartOptix V<n>` | `Initializing...` | Banner and the board's **MAC address** |
| Auction (every 10 s) | `V<n>: BIDDING` then `WAITING` | `Bid: <value>` | `=== NEW AUCTION STARTED ===`, own bid, bids received |
| Result (3 s) | `V<n>: WINNER!` or `LOSER` | `Tasks: <count>` | `=== AUCTION RESULTS ===` |

- **Bid** = random value in [10, 50) + 2.5 × tasks already won. The lowest bid wins, and ties go
  to the lowest vehicle ID. The fairness term spreads wins across the nodes over time.
- **Decision.** A node decides once it holds all three bids, or after 3 s with the bids it has.
  Then it broadcasts a `WINNER` message. A node still waiting adopts the announced winner.
- **Packet.** One 28-byte structure: `int senderID`, `float bid`, `char messageType[20]`
  (`"BID"` or `"WINNER"`).

The state machine is drawn in [ARCHITECTURE.md §B.5](ARCHITECTURE.md#b5-firmware-auction).

## 4. Build and flash

The project is a standard PlatformIO project with one environment per vehicle. The environment
sets `VEHICLE_ID` at compile time.

```powershell
pip install platformio
cd firmware/vehicle_node
pio run -e vehicle1 -e vehicle2 -e vehicle3            # build all three
pio run -e vehicle2 -t upload --upload-port COM5       # flash one board
pio device monitor -b 115200 --port COM5               # watch it bid
```

- Platform `espressif32@6.12.0` (Arduino-ESP32 core 2.0.x) and the library
  `marcoschwartz/LiquidCrystal_I2C@^1.1.4` are pinned in `platformio.ini`, and PlatformIO
  downloads them on the first build.
- Build size: 13.5 % of RAM (44,268 bytes) and 57.9 % of flash.
- **Addressing.** The firmware sends to `vehicle2_MAC` and `vehicle3_MAC`, which default to the
  ESP-NOW broadcast address `FF:FF:FF:FF:FF:FF`. That default works for a three-board demo
  because every board hears every other one. Do not replace it with unicast MACs without adding
  an entry for vehicle 1: vehicles 2 and 3 would never send to it.

## 5. Prototype versus designed platform

| | Prototype (this repository) | Designed platform (report §3.3) |
| --- | --- | --- |
| Compute | ESP32 (dual-core Xtensa, 520 KB SRAM) | Raspberry Pi 4 class (quad Cortex-A72, 4 GB RAM) |
| Radio | ESP-NOW over 2.4 GHz Wi-Fi | ITS-G5 / IEEE 802.11p at 5.9 GHz, 150–250 m |
| Sensors | None | GPS, 6-axis IMU, battery monitor |
| Coordination | One-hop auction between 3 nodes | Multi-hop GSWG consensus, pheromones, DLLR routing |
| Output | LCD and LED | Vehicle actuation |

The prototype shows the core idea, **vehicles agreeing on a task winner without a central
server**, on cheap hardware. Porting the decision logic to the designed platform, and adding the
sensing and multi-hop layers, is future work.
