from libraries import *
import serial
import re

class Wavemeter:
    integral_constant = 69280 / (419.963 - 410)

    def __init__(self):
        self.wm: HighFinesse
        self.is_connected: bool = False

    def connect(self) -> None:
        app_folder = r"C:\Program Files (x86)\Angstrom\Wavelength Meter WS6 3153"
        dll_path = os.path.join(app_folder, "Projects", "64")
        app_path = os.path.join(app_folder, "wlm_ws6.exe")
        self.wm = HighFinesse.WLM(1234, dll_path=dll_path, app_path=app_path)
    

    def is_alive(self) -> bool:
        try:
            self.get_exposure()
            return True
        except:
            return False


    def get_wavelength(self, force: bool = False):
        wl = self.wm.get_wavelength(error_on_invalid=False)
        while True:
            if type(wl) == float:
                return wl * 10**9
            else:
                if force:
                    return wl
                else:
                    time.sleep(self.get_exposure() * 4)
                wl = self.wm.get_wavelength(error_on_invalid=False)

    def get_exposure(self) -> float:
        return self.wm.get_exposure()

    def set_exposure(self, exposure_time: float) -> float:
        self.wm.set_exposure(exposure_time)
        return self.get_exposure()