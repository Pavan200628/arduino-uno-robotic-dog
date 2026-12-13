<div align="center">

# 🐾 Sparky — Low-Cost Arduino Uno Living AI Robotic Pet

**A $15 DIY 4-legged AI robotic pet with Always-Live organic breathing, 5 walking gaits, 20+ puppy tricks, animated eyes, voice control, and webcam vision.**

[![Arduino Uno](https://img.shields.io/badge/Hardware-Arduino%20Uno-00979D?style=for-the-badge&logo=arduino&logoColor=white)](robo_pet_quadruped/robo_pet_quadruped.ino)
[![Python 3.11+](https://img.shields.io/badge/AI%20Studio-Python%203.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](pet_controller.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e?style=for-the-badge)](LICENSE)
[![GitHub Stars](https://img.shields.io/github/stars/Pavan200628/arduino-uno-robotic-dog?style=for-the-badge&color=f59e0b)](https://github.com/Pavan200628/arduino-uno-robotic-dog/stargazers)

[Quick Start](#-quick-start) • [Demo Videos](#-demo-videos--assembly) • [Features](#-features) • [Hardware & Wiring](#-hardware--pinout) • [Roadmap](#-future-expansion)

<br/>

![Sparky Live Demo](media/sparky_demo.gif)

</div>

---

## 💡 Why Sparky? (Commercial Pets vs. Sparky)

Commercial AI robotic pets cost **$450 to $3,000+**. **Sparky** brings expressive, autonomous, voice-and-vision-enabled robotics to anyone with **1× Arduino Uno** and **4× SG90 micro servos**:

| Robot Pet | Actuators & Compute | AI, Voice & Vision | Approx. Cost |
| :--- | :--- | :--- | :--- |
| **Sony Aibo** | Custom 22-DOF + Cloud AI | Yes | ~$2,899 |
| **Loona Petbot** | Custom Wheel/Leg + Screen | Yes | ~$450 |
| **Sparky (This Repo)** | **Arduino Uno + 4× SG90 + Laptop Studio** | **Yes (Localhost, Offline-Ready)** | **~$12–$15** |

---

## 🎥 Demo Videos & Assembly

![4-Leg SG90 Quadruped Assembly Diagram](media/sg90_quadruped_assembly_diagram.jpg)

* 🎬 **[Demo Video 1 — Movement & Testing](media/sparky_demo_1.mp4)**
* 🎬 **[Demo Video 2 — Walking & Actions](media/sparky_demo_2.mp4)**
* 🎬 **[Demo Video 3 — Full Showcase](media/sparky_demo_3.mp4)**

---

## ✨ Features

### 1. Embedded Spine (`robo_pet_quadruped.ino`)
* **Always-Live Natural Pet Engine:** Never frozen like a statue — continuously breathes (`±5.5°`) and performs randomized micro-behaviors (curious weight tilts, paw taps, happy mini-wags, sniff leans) even when running on battery without a PC.
* **Full `0°–180°` SG90 Kinematics:** Uses `500–2500 µs` pulse range, `50 Hz` (`20 ms`) non-blocking loop, and exponential muscle-like smoothing.
* **5 Walking Gaits:** Fast Diagonal Trot (`F/B`), 4-Beat High-Traction Crawl (`CR/CB`), Gallop Bound (`GA`), Tank-Turn Pivot (`L/R`), and Side Crab Shuffle (`SL/SR`).
* **20+ Expressive Actions:** Puppy Handshake (`HS`), High Five (`HI5`), Wave (`H`), Sit (`SIT`), Lie Down (`LIE`), Play Bow (`BOW`), Beg Tall (`BEG`), Happy Dance (`D`), Wag (`SW`), Dig (`DIG`), Hop (`JU`), Stretch (`ST`), Wet-Dog Shake (`WK`), Spin 360° (`SP`), Curious Tilt (`CUR`), Shy (`SH`), Startle (`STR`), Combo Trick (`TRK`), and Sleep (`Z`).
* **Zero-Reflash EEPROM Calibration:** Reassign pins (`13, 12, 11, 9`) to `FL/FR/BL/BR`, flip leg direction (`+1/-1`), and tune center trim directly from the Web UI.

### 2. Laptop Living AI Studio (`pet_controller.py` on `localhost:8090`)
* **Vector-Style Animated Eyes:** Real-time blinking, pupil tracking, heart eyes, sleepy lids, and mood colors.
* **Voice & Sound:** Web Speech API mic input + TTS voice output + synthesized Web Audio robotic chirps.
* **Webcam Pet Vision:** Detects motion in front of your laptop camera and triggers physical greetings.
* **Persistent Bond & Care:** Pet head, give treats, play ball, and earn Bond XP/Levels (`pet_memory.json`).
* **Offline-First AI:** Works 100% offline with built-in NLP, and automatically upgrades to **Ollama** (`localhost:11434`) when available.

#### Localhost Web & Keyboard Controls
| Control Group | Available Controls |
| :--- | :--- |
| **Walking D-Pad** | Trot Fwd (`F`), Trot Back (`B`), Crawl Fwd (`CR`), Crawl Back (`CB`), Turn Left (`L`), Turn Right (`R`), Side Left (`SL`), Side Right (`SR`), Stop (`S`) |
| **Keyboard Shortcuts** | `W` / `A` / `S` / `D` or **Arrow Keys** to walk, **`Space`** to stop |
| **Pet Actions** | Handshake (`HS`), High Five (`HI5`), Wave (`H`), Sit (`SIT`), Lie Down (`LIE`), Play Bow (`BOW`), Beg (`BEG`), Dance (`D`), Wag (`SW`), Hop (`JU`), Stretch (`ST`), Wet Shake (`WK`), Spin 360° (`SP`), Combo Trick (`TRK`), Sleep (`Z`) |
| **AI & Care** | **🧠 Auto AI**, **👁️ Vision**, **🫳 Pet**, **🍖 Treat**, **🎾 Play**, **🎤 Voice**, **🔊 TTS**, Chat Input |
| **EEPROM Calibration** | **Wiggle Pin (`13/12/11/9`)**, **Pin Map (`FL/FR/BL/BR`)**, **Flip Dir**, **Center Trim (`-30°..+30°`)**, **Speed**, **Stride**, **Live `-90°..+90°` Sliders** |

---

## 🔧 Hardware & Pinout

| Component | Specification | Notes |
| :--- | :--- | :--- |
| **Microcontroller** | Arduino Uno (ATmega328P) | Real-time `50 Hz` servo & gait controller |
| **Servos** | 4× TowerPro SG90 9g (`0°–180°`) | 1 servo per leg (`FL, FR, BL, BR`) |
| **Power** | External `5V–6V` (`2A+`) DC / Battery | Connect **Common GND** to Arduino `GND` |

| Default Leg Role | Arduino Uno Pin |
| :--- | :--- |
| Front-Left (`FL`) | Pin `13` |
| Front-Right (`FR`) | Pin `12` |
| Back-Left (`BL`) | Pin `11` |
| Back-Right (`BR`) | Pin `9` |

> **Tip:** You don't need to rewire if your pins are swapped — use the **Wiggle Pin** & **Save Pin Map to EEPROM** buttons in the Web UI!

---

## 🚀 Quick Start

1. **Upload Firmware:**
   * Open `robo_pet_quadruped/robo_pet_quadruped.ino` in **Arduino IDE**.
   * Select **Board:** `Arduino Uno` and your **COM Port**, then click **Upload**.
2. **Launch Localhost AI Studio:**
   ```bash
   git clone https://github.com/Pavan200628/arduino-uno-robotic-dog.git
   cd arduino-uno-robotic-dog
   pip install -r requirements.txt
   python pet_controller.py
   ```
3. **Connect & Play:**
   * Open **http://localhost:8090** (or the LAN URL printed for your phone).
   * Select your COM port and click **Connect**.

---

## 📄 Documentation & Presentation
* 📘 **[Product Development Guide (PDF)](docs/Sparky_Product_Development_Guide.pdf)** — Full architecture, BOM, firmware protocol, QA, and commercialization guide.
* 📊 **[Project Presentation (PPTX)](docs/Sparky_AI_Robotic_Pet_Presentation.pptx)** — 10-slide showcase deck (advantages, applications, future expansion).

---

## 🗺️ Future Expansion
* **Wireless Mobility:** ESP32 + 2S Li-Po + BMS for untethered roaming
* **On-Board Sensors:** HC-SR04 Ultrasonic / VL53L0X LiDAR, MPU6050 IMU, Capacitive Touch
* **Hardware Face & Audio:** SSD1306 I2C OLED eyes + DFPlayer Mini speaker
* **8-DOF / 12-DOF Upgrade:** Hip + knee MG90S metal-gear legs for stairs & carpets

---

<div align="center">
If you like this low-cost robotic pet project, please give it a ⭐ **Star** on GitHub!
</div>
