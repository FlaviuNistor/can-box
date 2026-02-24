import time
from flask import Flask, render_template
from flask_socketio import SocketIO, emit
import os
import subprocess
import RPi.GPIO as GPIO
import can_module
import signal


VERSION = "0.0.1"

gpio = 26
GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)
GPIO.setup(gpio,GPIO.OUT)
GPIO.output(gpio,GPIO.LOW)

can = can_module.CanModule()
# Global variable to track candump process
candump_process = None


def process_request(request):
    global candump_process
    command = request.get("command")
    
    if command == "configureHW":
        name = request.get("payload", {}).get("name", "")
        id_baudrate = request.get("payload", {}).get("id_baudrate", "")
        data_baudrate = request.get("payload", {}).get("data_baudrate", "")
        can.set_module_name(name)
        can.set_baudrate(id_baudrate)
        can.set_dbaudrate(data_baudrate)
        response = can.interface_down()
        emit("response", response)
        response = can.interface_up()
        emit("response", response)
        return {
            "status": "ok",
            "type": "info",
            "data": "Configuration of " + name + " finished successfully.",
        } 

    elif command == "add2queue":
        frame = request.get("payload", {}).get("frame", "")
        can.queue.append(frame)
        return {
            "status": "ok",
            "type": "info",
            "data": "Frame " + frame + " added to queue.",
        }

    elif command == "sendQueue":
        for frame in can.queue:
            try:
                result = subprocess.run(f"cansend {can.get_can_module_name()} {frame}", shell=True, capture_output=True, text=True)
            except Exception as e:
                return {
                    "status": "error",
                    "type": "info",
                    "data": f"cansend error: {e}"
            }
            time.sleep(0.1)
            if result.returncode != 0:
                return {
                    "status": "error",
                    "type": "info",
                    "data": "cansend error for frame:" + frame + ".",
                }
            with open("candump.log", "r") as f:
                lines = f.readlines()
                rec = lines[-1].strip() if lines else ""
            # Send response after each frame
            emit("response", {
                "status": "ok",
                "type": "receivedFrame",
                "data": rec,
            })
        return {
            "status": "ok",
            "type": "info",
            "data": "Complete queue sent on bus.",
        }

    elif command == "turnOnLED":
        GPIO.output(gpio, GPIO.HIGH)
        return {
            "status": "ok",
            "type": "info",
            "data": "LED turned ON.",
        }

    elif command == "clearSendList":
        can.queue.clear()
        return {
            "status": "ok",
            "type": "info",
            "data": "Queue cleared.",
        }

    elif command == "startCandump":
        if candump_process is not None and candump_process.poll() is None:
            return {
                "status": "error",
                "type": "info",
                "data": "Candump is already running.",
            }
        try:
            # Start candump process in background and create new process group
            candump_process = subprocess.Popen(
                f"candump {can.get_can_module_name()} -x -t z -e > candump.log",
                shell=True,
                stderr=subprocess.PIPE,
                preexec_fn=os.setpgrp  
            )
            return {
                "status": "ok",
                "type": "info",
                "data": f"Candump started (PID: {candump_process.pid}).",
            }
        except Exception as e:
            return {
                "status": "error",
                "type": "info",
                "data": f"Failed to start candump: {e}",
            }

    elif command == "stopCandump":
        if candump_process is None or candump_process.poll() is not None:
            return {
                "status": "error",
                "type": "info",
                "data": "Candump is not running.",
            }
        try:
            # Send SIGTERM to the process and wait up to 2 sec for it to terminate
            # Force kill if it doesn't stop ###
            candump_process.terminate()
            try:
                candump_process.wait(timeout=2)
            except subprocess.TimeoutExpired: 
                candump_process.kill()
                candump_process.wait()
            candump_process = None
            return {
                "status": "ok",
                "type": "info",
                "data": "Candump stopped.",
            }
        except Exception as e:
            return {
                "status": "error",
                "type": "info",
                "data": f"Failed to stop candump: {e}",
            }

    elif command == "getCandumpStatus":
        if candump_process is None or candump_process.poll() is not None:
            status = "stopped"
        else:
            status = f"running (PID: {candump_process.pid})"
        return {
            "status": "ok",
            "type": "info",
            "data": f"Candump status: {status}",
        }

    return {
        "status": "error",
        "type": "info",
        "data": f"Unknown command: {command}"
    }


app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")


@app.route("/")
def index():
    return render_template("index.html", version=VERSION)


@socketio.on("connect")
def on_connect():
    print("[WS] Client connected")


@socketio.on("disconnect")
def on_disconnect():
    global candump_process
    print("[WS] Client disconnected")
    GPIO.output(gpio, GPIO.LOW)
    if candump_process is not None and candump_process.poll() is None:
        try:
            candump_process.terminate()
            candump_process.wait(timeout=2)
        except:
            candump_process.kill()
            candump_process.wait()
        candump_process = None
    try:
        if os.path.exists("candump.log"):
            os.remove("candump.log")
    except Exception as e:
        print(f"[WS] Failed to delete candump.log: {e}")


@socketio.on("command")
def on_command(data):
    try:
        response = process_request(data)
        emit("response", response)
    except Exception as e:
        emit("response", {
            "status": "error",
            "data": str(e)
        })


if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, allow_unsafe_werkzeug=True)
