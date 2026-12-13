# 🐾 Sparky — Low-Cost Arduino Uno Living AI Robotic Pet

> **An expressive, autonomous 4-legged AI robotic pet built with an ultra-low-cost Arduino Uno + 4× SG90 micro servos — bringing commercial-grade lifelike behaviors (normally $500–$3,000+) to a DIY budget.**

---

## Why Sparky? (Low-Cost Innovation)
Commercial AI robot pets like Sony Aibo or Loona cost hundreds to thousands of dollars. **Sparky** achieves lifelike personality, smooth locomotion, voice control, and webcam vision using only **one Arduino Uno** and **four standard SG90 9g servos**, paired with a **local Python AI Studio (`localhost:8090`)** running on any laptop.

## Key Features
- **Ultra-Low-Cost Hardware:** Just 1× Arduino Uno, 4× SG90 servos (`0°–180°`), and a `5V–6V` power supply.
- **Always-Live Natural Pet Engine:** Never sits frozen like a statue — continuously breathes and performs organic micro-behaviors (curious tilts, paw taps, happy mini-wags) even on battery without a PC.
- **Full `0°–180°` SG90 Kinematics:** `500–2500 µs` PWM range, `50 Hz` non-blocking gait engine, and exponential muscle-like smoothing.
- **5 Walking Gaits:** Fast Diagonal Trot, 4-Beat High-Traction Crawl, Gallop Bound, Tank-Turn Pivot (Left/Right), and Side Crab Shuffle.
- **20+ Expressive Actions:** Puppy Handshake, High Five, Wave Hello, Sit, Lie Down, Play Bow, Beg Tall, Happy Dance, Wag, Dig, Hop, Stretch, Wet-Dog Shake, Spin 360°, Curious Tilt, Startle, Combo Trick, and Sleep.
- **Zero-Reflash EEPROM Calibration:** Reassign pins (`13, 12, 11, 9`) to `FL/FR/BL/BR`, flip leg direction (`+1/-1`), and tune center trim live from the browser.
- **Living AI Studio (`localhost:8090`):** Vector-style animated Canvas eyes, Voice Input + TTS + Web Audio robotic chirps, Webcam motion-reactive Pet Vision, persistent Bond XP & Treats (`pet_memory.json`), and optional local Ollama LLM support.

---

## Low-Cost Hardware BOM & Pinout
| Component | Specification | Notes |
| :--- | :--- | :--- |
| **Microcontroller** | Arduino Uno (ATmega328P) | Real-time `50 Hz` servo & gait spine |
| **Actuators** | 4× TowerPro SG90 9g Micro Servos | Full `0°–180°` travel (`500–2500 µs`) |
| **Power** | External `5V–6V` (`2A+`) DC / Battery | **Common GND** connected to Uno `GND` |

| Default Leg Role | Arduino Uno Pin |
| :--- | :--- |
| Front-Left (`FL`) | Pin `13` |
| Front-Right (`FR`) | Pin `12` |
| Back-Left (`BL`) | Pin `11` |
| Back-Right (`BR`) | Pin `9` |

*(Pins can be reassigned live in the Web UI and saved to EEPROM.)*

---

## Quick Start
1. **Upload Firmware:** Open `robo_pet_quadruped/robo_pet_quadruped.ino` in **Arduino IDE**, select `Arduino Uno`, and click **Upload**.
2. **Start Localhost AI Studio:**
   ```bash
   pip install -r requirements.txt
   python pet_controller.py
   ```
3. **Connect & Play:** Open **http://localhost:8090** (or the LAN URL printed for your phone), select your COM port, and click **Connect**.

---

## Documentation & Presentation
- [Product Development Guide (PDF)](docs/Sparky_Product_Development_Guide.pdf)
- [Project Presentation (PPTX)](docs/Sparky_AI_Robotic_Pet_Presentation.pptx)

---

## Demo Videos & Assembly Diagram
![4-Leg SG90 Quadruped Assembly Diagram](media/sg90_quadruped_assembly_diagram.jpg)

- [Demo Video 1](media/sparky_demo_1.mp4)
- [Demo Video 2](media/sparky_demo_2.mp4)
- [Demo Video 3](media/sparky_demo_3.mp4)
