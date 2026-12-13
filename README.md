# Sparky — Living AI 4-Legged Robotic Pet

A low-cost, expressive 4-legged robotic pet powered by an **Arduino Uno**, **4× SG90 micro servos**, and a **Python Localhost AI Studio** (`localhost:8090`).

## Features
- **Full `0°–180°` SG90 Kinematics:** `500–2500 µs` pulse range, `50 Hz` non-blocking gait engine, and exponential muscle-like smoothing.
- **Always-Live Natural Pet Mode:** Continuous organic breathing and randomized micro-behaviors (curious tilt, paw tap, happy mini-wag) on boot.
- **5 Walking Gaits:** Fast Diagonal Trot, 4-Beat High-Traction Crawl, Gallop Bound, Tank-Turn Pivot (Left/Right), and Side Crab Shuffle.
- **20+ Expressive Actions:** Puppy Handshake, High Five, Wave Hello, Sit, Lie Down, Play Bow, Beg Tall, Happy Dance, Wag, Dig, Hop, Stretch, Wet-Dog Shake, Spin 360°, Curious Tilt, Startle, Combo Trick, and Sleep.
- **EEPROM Calibration (No Re-Flashing):** Reassign pins (`13, 12, 11, 9`) to `FL/FR/BL/BR`, flip leg direction (`+1/-1`), and adjust center trim live from the Web UI.
- **Living AI Studio (`pet_controller.py`):** Animated Vector-style Canvas eyes, Voice Input + TTS + Web Audio robotic chirps, Webcam motion-reactive Pet Vision, Bond XP & Treats, and optional local Ollama LLM support.

## Hardware Pinout (Default)
| Leg Role | Arduino Uno Pin |
| :--- | :--- |
| Front-Left (`FL`) | Pin `13` |
| Front-Right (`FR`) | Pin `12` |
| Back-Left (`BL`) | Pin `11` |
| Back-Right (`BR`) | Pin `9` |

> **Power Note:** Power the 4 servos with an external `5V–6V` (`2A+`) supply and connect **Common GND** to the Arduino Uno `GND`.

## Quick Start
1. Open `robo_pet_quadruped/robo_pet_quadruped.ino` in **Arduino IDE** and upload to your **Arduino Uno**.
2. Install Python dependency and start the Localhost AI Studio:
   ```bash
   pip install -r requirements.txt
   python pet_controller.py
   ```
3. Open **http://localhost:8090** in your browser and click **Connect**.

## Docs
- `docs/Sparky_Product_Development_Guide.pdf`
- `docs/Sparky_AI_Robotic_Pet_Presentation.pptx`
