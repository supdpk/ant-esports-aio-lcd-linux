#!/usr/bin/env python3
import sys
import os
import time
import argparse
import signal
from PIL import Image, ImageDraw, ImageFont

# Add local library path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from library.lcd.lcd_comm import Orientation
from library.lcd.lcd_comm_rev_a import LcdCommRevA

# CPU Load calculation (pure Python, parsing /proc/stat)
prev_total = 0
prev_idle = 0

def get_cpu_usage():
    try:
        with open("/proc/stat", "r") as f:
            line = f.readline()
        parts = line.split()
        parts = [float(x) for x in parts[1:5]]
        total = sum(parts)
        idle = parts[3]
        return total, idle
    except Exception:
        return 0, 0

def get_cpu_load():
    global prev_total, prev_idle
    total, idle = get_cpu_usage()
    if total == 0:
        return 0
    diff_total = total - prev_total
    diff_idle = idle - prev_idle
    prev_total = total
    prev_idle = idle
    if diff_total <= 0:
        return 0
    usage = 100.0 * (1.0 - (diff_idle / diff_total))
    return int(max(0, min(100, usage)))

# CPU Temperature path resolution
def find_cpu_temp_path():
    hwmon_dirs = []
    if not os.path.exists("/sys/class/hwmon"):
        return None
        
    for d in os.listdir("/sys/class/hwmon"):
        if d.startswith("hwmon"):
            path = os.path.join("/sys/class/hwmon", d)
            name_file = os.path.join(path, "name")
            if os.path.exists(name_file):
                try:
                    with open(name_file, "r") as f:
                        name = f.read().strip()
                    hwmon_dirs.append((name, path))
                except Exception:
                    pass
                
    for name, path in hwmon_dirs:
        if name in ["k10temp", "coretemp"]:
            for f in os.listdir(path):
                if f.startswith("temp") and f.endswith("_label"):
                    try:
                        with open(os.path.join(path, f), "r") as fl:
                            label = fl.read().strip()
                        if label in ["Tctl", "Package id 0"]:
                            input_file = f.replace("_label", "_input")
                            full_path = os.path.join(path, input_file)
                            if os.path.exists(full_path):
                                print(f"Found CPU temp sensor: {name} ({label}) at {full_path}")
                                return full_path
                    except Exception:
                        pass
            
            fallback = os.path.join(path, "temp1_input")
            if os.path.exists(fallback):
                print(f"Found CPU temp sensor fallback: {name} (temp1_input) at {fallback}")
                return fallback

    for name, path in hwmon_dirs:
        fallback = os.path.join(path, "temp1_input")
        if os.path.exists(fallback):
            print(f"Fallback to generic temp sensor: {name} at {fallback}")
            return fallback

    return None

def read_cpu_temp(path):
    if not path or not os.path.exists(path):
        return 35
    try:
        with open(path, "r") as f:
            val = f.read().strip()
        return int(float(val) / 1000.0)
    except Exception:
        return 35

# Frame rendering (with software-only rotation to avoid hardware orientation quirks)
def render_frame(temp, load, rotation_angle=0):
    # Canvas is always 320x480 (portrait)
    img = Image.new("RGB", (320, 480), (0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    cx, cy = 160, 240
    
    # Text rendering
    temp_str = str(temp)
    script_dir = os.path.dirname(os.path.abspath(__file__))
    try:
        font_temp = ImageFont.truetype(os.path.join(script_dir, "res/fonts/roboto/Roboto-Bold.ttf"), 45)
        font_unit = ImageFont.truetype(os.path.join(script_dir, "res/fonts/roboto/Roboto-Regular.ttf"), 22)
        font_sub = ImageFont.truetype(os.path.join(script_dir, "res/fonts/roboto/Roboto-Bold.ttf"), 8)
        font_load = ImageFont.truetype(os.path.join(script_dir, "res/fonts/roboto-mono/RobotoMono-Regular.ttf"), 8)
    except IOError:
        font_temp = ImageFont.load_default()
        font_unit = ImageFont.load_default()
        font_sub = ImageFont.load_default()
        font_load = ImageFont.load_default()
        
    left, top, right, bottom = font_temp.getbbox(temp_str)
    w_temp = right - left
    h_temp = bottom - top
    
    unit_str = "°C"
    left, top, right, bottom = font_unit.getbbox(unit_str)
    w_unit = right - left
    h_unit = bottom - top
    
    w_total = w_temp + 2 + w_unit
    
    tx = cx - w_total // 2 + 15
    ty = cy - h_temp // 2 - 10
    
    # Draw values - Monochrome (shifted 15px right)
    draw.text((tx, ty), temp_str, font=font_temp, fill=(255, 255, 255))
    draw.text((tx + w_temp + 2, ty + 5), unit_str, font=font_unit, fill=(180, 180, 180))
    
    # CPU TEMP label (shifted 15px right)
    left, top, right, bottom = font_sub.getbbox("CPU TEMP")
    w_sub = right - left
    draw.text((cx - w_sub // 2 + 15, cy + 40), "CPU TEMP", font=font_sub, fill=(150, 150, 150))
    
    # LOAD percentage label (shifted 15px right)
    load_str = f"{load}% LOAD"
    left, top, right, bottom = font_load.getbbox(load_str)
    w_load = right - left
    draw.text((cx - w_load // 2 + 15, cy - 65), load_str, font=font_load, fill=(180, 180, 180))
    
    # Handle software rotation (90, 180, 270) inside the active 320x320 square
    if rotation_angle in [90, 180, 270]:
        square = img.crop((0, 80, 320, 400))
        if rotation_angle == 90:
            rotated_square = square.rotate(270)
        elif rotation_angle == 180:
            rotated_square = square.rotate(180)
        elif rotation_angle == 270:
            rotated_square = square.rotate(90)
        img.paste(rotated_square, (0, 80))
        
    return img

# Shutdown handling
running = True
def sig_handler(signum, frame):
    global running
    print("\nStopping daemon gracefully...")
    running = False

signal.signal(signal.SIGINT, sig_handler)
signal.signal(signal.SIGTERM, sig_handler)

def main():
    parser = argparse.ArgumentParser(description="Ant Esports ICE Chroma 240 Temperature Display Daemon")
    parser.add_argument("--port", type=str, default="/dev/ttyACM0", help="Serial port device path")
    parser.add_argument("--rotate", type=str, default="0", help="Rotation angle (0, 90, 180, 270 or portrait, landscape...)")
    parser.add_argument("--brightness", type=int, default=25, help="Brightness level (0-100)")
    parser.add_argument("--interval", type=float, default=0.001, help="Refresh interval in seconds")
    args = parser.parse_args()
    
    print("Starting Ant Esports LCD daemon...")
    temp_path = find_cpu_temp_path()
    if not temp_path:
        print("Warning: Could not detect CPU temperature path. Using generic fallback.")
        
    # Map rotate argument to degree angle
    rotate_str = str(args.rotate).lower()
    rotate_map = {
        "0": 0,
        "portrait": 0,
        "90": 90,
        "landscape": 90,
        "180": 180,
        "reverse_portrait": 180,
        "270": 270,
        "reverse_landscape": 270,
    }
    rotation_angle = rotate_map.get(rotate_str, 0)
    print(f"Software Rotation Angle: {rotation_angle} degrees")
    
    # Prime CPU load counter
    get_cpu_load()
    time.sleep(0.1)
    
    lcd = None
    while running:
        try:
            if not lcd:
                print(f"Connecting to display at {args.port}...")
                # Always initialize in PORTRAIT 320x480 on hardware level
                lcd = LcdCommRevA(com_port=args.port, display_width=320, display_height=480)
                lcd.InitializeComm()
                lcd.SetOrientation(Orientation.PORTRAIT)
                lcd.SetBrightness(args.brightness)
                print("Display connected successfully! Clearing screen...")
                
                # Clear entire screen once on startup
                clear_img = Image.new("RGB", (320, 480), (0, 0, 0))
                lcd.DisplayPILImage(clear_img)
                print("Screen cleared.")
                
            # Fetch metrics
            temp = read_cpu_temp(temp_path)
            load = get_cpu_load()
            
            # Render frame
            img = render_frame(temp, load, rotation_angle)
            
            # Crop to active 240x240 center square
            crop_box = (40, 120, 280, 360)
            x_offset, y_offset = 40, 120
            cropped_img = img.crop(crop_box)
            
            # Send only the active rectangle to display
            lcd.DisplayPILImage(cropped_img, x=x_offset, y=y_offset)
            
        except Exception as e:
            print(f"Error communicating with display: {e}")
            if lcd:
                try:
                    lcd.closeSerial()
                except Exception:
                    pass
                lcd = None
            print("Retrying connection in 5 seconds...")
            time.sleep(5)
            continue
            
        time.sleep(args.interval)
        
    if lcd:
        try:
            black_img = Image.new("RGB", (320, 480), (0, 0, 0))
            lcd.DisplayPILImage(black_img)
            lcd.closeSerial()
        except Exception:
            pass
    print("Daemon stopped.")

if __name__ == "__main__":
    main()
