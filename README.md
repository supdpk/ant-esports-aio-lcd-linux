# Ant Esports ICE Chroma LCD Display Linux Driver

A lightweight, performance-optimized Python daemon and systemd service to enable the digital temperature and CPU load display on the **Ant Esports ICE Chroma 240/360 ARGB** AIO liquid CPU coolers under Linux.

This driver communicates directly with the cooler's built-in USB controller (`1a86:5722`) using the Turing Smart Screen (Revision A) serial protocol.

---

## Features

- **Automated HW Detection**: Auto-detects the CPU temperature path under `/sys/class/hwmon` (supporting AMD `k10temp` and Intel `coretemp`).
- **Software Rotation**: Rotates the display contents (90, 180, or 270 degrees) entirely in software, avoiding bugs in firmware-level rotation commands and allowing the pump block to be mounted in any orientation.
- **Minimalist Monochrome Theme**: Features a clean black-and-white text-only layout showing CPU temperature (with dynamic `°C` suffix) and CPU load.
- **Ultra-Fast Updates**: Pushes the entire active pixel buffer in a single write operation, resulting in instantaneous, wipe-free refreshes in less than 5ms.
- **Active Area Cropping**: Automatically crops the active center square to reduce serial bandwidth usage by 62.5%, preventing USB controller buffer overflow.
- **systemd Integration**: Automatically starts up as a systemd user service on boot.

---

## Prerequisites

Before running the driver, ensure your system meets the following requirements:

### 1. Hardware Permissions (udev rule)
Create a udev rule to allow standard users to write to the cooler's USB serial device (`/dev/ttyACM0`):

1. Create `/etc/udev/rules.d/99-ant-esports-cooler.rules`:
   ```udev
   SUBSYSTEM=="tty", ATTRS{idVendor}=="1a86", ATTRS{idProduct}=="5722", MODE="0666"
   ```
2. Reload and trigger the rule:
   ```bash
   sudo udevadm control --reload-rules && sudo udevadm trigger
   ```

### 2. Software Dependencies
- **Python 3.9+**
- **uv** (recommended Python package installer/runner)
- Python packages: `pyserial`, `Pillow`, `numpy`

---

## Installation & Setup

1. Clone this repository:
   ```bash
   git clone https://github.com/<your-username>/ant-esports-ice-chroma-display.git
   cd ant-esports-ice-chroma-display
   ```

2. Copy the systemd user service template to your user service directory:
   ```bash
   mkdir -p ~/.config/systemd/user/
   cp ant-esports-cooler.service ~/.config/systemd/user/
   ```

3. Reload systemd, enable and start the service:
   ```bash
   systemctl --user daemon-reload
   systemctl --user enable ant-esports-cooler.service
   systemctl --user start ant-esports-cooler.service
   ```

---

## Service Management

- **Check Status**:
  ```bash
  systemctl --user status ant-esports-cooler.service
  ```
- **View Logs**:
  ```bash
  journalctl --user -u ant-esports-cooler.service -f
  ```
- **Restart**:
  ```bash
  systemctl --user restart ant-esports-cooler.service
  ```

---

## Customization

You can customize rotation, brightness, or update intervals by editing the service file:

1. Open `~/.config/systemd/user/ant-esports-cooler.service`.
2. Modify the `ExecStart` arguments:
   - `--rotate`: Rotation angle (e.g., `0`, `90` for right rotation, `180`, `270` for left rotation).
   - `--brightness`: LCD brightness level (`0` to `100`).
   - `--interval`: Update rate in seconds (defaults to `0.001` for real-time responsiveness).
3. Reload and restart:
   ```bash
   systemctl --user daemon-reload
   systemctl --user restart ant-esports-cooler.service
   ```
