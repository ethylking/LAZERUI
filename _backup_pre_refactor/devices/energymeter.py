from libraries import *
import serial
import re

class Energiser:
    def __init__(self):
        self.em: Gentec_Maestro
        self.is_connected: bool = False

    def connect(self, com_adress: int) -> None:
        self.em = Gentec_Maestro(name="Gentec", address=f'ASRL{com_adress}::INSTR')
        print(f"connected COM{com_adress}")


    def is_alive(self) -> bool:
        try:
            _ = self.em.power.unit
            return True
        except:
            return False


    def get_wavelength(self) -> float:
        return self.em.wavelength.get()

    def set_wavelength(self, wavelength: any) -> None:
        self.em.wavelength.set(int(wavelength))

    def get_average_energy(self, n: int) -> float:
        sum = 10**11
        while sum > 10**10:
            sum = 0
            for i in range(n):
                sum += self.em.power.get()
                time.sleep(0.1)
        return sum / n

    def get_power_unit(self) -> str:
        return self.em.power.unit

    def clear_zero_offset(self) -> None:
        self.em.clear_zero_offset()

    def set_zero_offset(self) -> None:
        self.em.set_zero_offset()

    def refresh(self) -> None:
        print("start refreshed")
        self.em.set_zero_offset()
        self.em.clear_zero_offset()
        print("refreshed end")