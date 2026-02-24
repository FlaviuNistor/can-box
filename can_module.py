import subprocess
import os

class CanModule():
    def __init__(self, txquelen = 1000, baudrate = 1000000, dbaudrate = 5000000, sample_point = 0.750, dsample_point = 0.750):
        self.txquelen = txquelen
        self.baudrate = baudrate
        self.dbaudrate = dbaudrate
        self.queue = []
        self.module_name = ""
        self.sample_point = sample_point
        self.dsample_point = dsample_point
        self.can_status_var = False
        self.sudo_prefix = self._check_sudo_needed()

    def _check_sudo_needed(self):
        try:
            # Check if running as root (UID 0)
            if os.geteuid() == 0:
                return ""
            else:
                return "sudo "
        except AttributeError:
            return "sudo "

    def set_can_status(self, status):
        self.can_status_var = status

    def get_can_status(self):
        return self.can_status_var

    def set_module_name(self, name):
        self.module_name = name

    def get_can_module_name(self):
        return self.module_name

    def set_baudrate(self, baudrate):
        self.baudrate = baudrate

    def get_baudrate(self):
        return self.baudrate

    def set_dbaudrate(self, dbaudrate):
        self.dbaudrate = dbaudrate

    def get_dbaudrate(self):
        return self.dbaudrate

    def set_sample_point(self, sample_point):
        self.sample_point = sample_point

    def get_sample_point(self):
        try:
            result = subprocess.run(f"ip -d -s link show {self.module_name}", shell=True, capture_output=True, text=True)
        except Exception as e:
            return {
                "status": "error",
                "type": "info",
                "data": f"ip link show error: {e}"
            }
        if result.returncode == 0:
            for line in result.stdout.split('\n'):
                if 'sample-point' in line:
                    return line.split()[-1]
        else:
            return result.stderr

    def set_dsample_point(self, dsample_point):
        self.dsample_point = dsample_point

    def get_dsample_point(self):
        try:
            result = subprocess.run(f"ip -d -s link show {self.module_name}", shell=True, capture_output=True, text=True)
        except Exception as e:
            return {
                "status": "error",
                "type": "info",
                "data": f"ip link show error: {e}."
            }
        if result.returncode == 0:
            for line in result.stdout.split('\n'):
                if 'dsample-point' in line:
                    return line.split()[-1]
        else:
            return result.stderr

    def interface_up(self):
        try:
            result = subprocess.run(f"{self.sudo_prefix}ip link set {self.module_name} up type can bitrate {self.baudrate}  dbitrate {self.dbaudrate} restart-ms 1000 berr-reporting on fd on dsample-point {self.dsample_point}", shell=True, capture_output=True, text=True)
            if result.returncode != 0:
                return {
                    "status": "error",
                    "type": "info",
                    "data": f"Interface up error (exit code {result.returncode}): {result.stderr}."
                }
        except Exception as e:
            return {
                "status": "error",
                "type": "info",
                "data": f"Interface up error: {e}."
            }

        try:
            result = subprocess.run(f"{self.sudo_prefix}ifconfig {self.module_name} txqueuelen 65536", shell=True, capture_output=True, text=True)
            if result.returncode != 0:
                return {
                    "status": "error",
                    "type": "info",
                    "data": f"Txqueuelen error (exit code {result.returncode}): {result.stderr}."
                }
        except Exception as e:
            return {
                "status": "error",
                "type": "info",
                "data": f"Interface up error: {e}."
            }
        return {
                "status": "ok",
                "type": "info",
                "data": f"Interface {self.module_name} up."
		}

    def interface_down(self):
        try:
            result = subprocess.run(f"{self.sudo_prefix}ip link set {self.module_name} down", shell=True, capture_output=True, text=True)
            if result.returncode != 0:
                return {
                    "status": "error",
                    "type": "info",
                    "data": f"Interface down error (exit code {result.returncode}): {result.stderr}."
                }
        except Exception as e:
            return {
                "status": "error",
                "type": "info",
                "data": f"Interface down error: {e}."
            }
        return {
                "status": "ok",
                "type": "info",
                "data": f"Interface {self.module_name} down."
		}
