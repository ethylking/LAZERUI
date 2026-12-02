from libraries import *
import serial
import re


class Oscilloscope:
    def __init__(self):
        self.osc: Oscilloscope
        self.is_connected = False

    def connect(self) -> None:
        rm = pyvisa.ResourceManager()
        my_instrument = rm.open_resource('USB0::0x0957::0x17A4::MY52103114::INSTR')
        my_instrument.read_termination = '\n'
        my_instrument.write_termination = '\n'
        print(my_instrument.query('*IDN?'))
        self.osc = my_instrument
    

    def is_alive(self) -> bool:
        try:
            self.osc.query('*IDN?')
            return True
        except:
            return False
        

    def get_acquire_count(self) -> int:
        return int(self.osc.query(':ACQuire:COUNt?'))

    def set_acquire_count(self, count: int) -> None:
        self.osc.write(f':ACQuire:COUNt {count}')

    def set_acquire_normal_mode(self) -> None:
        self.osc.write(':ACQuire:TYPE NORMal')

    def set_acquire_average_mode(self) -> None:
        self.osc.write(':ACQuire:TYPE AVERage')

    def get_acquire_mode(self) -> str:
        return self.osc.query(':ACQuire:TYPE?')

    def set_channel_status(self, id: int, status: int) -> None:
        self.osc.write(f':CHANnel{id}:DISPlay {status}')

    def get_channel_status(self, id: int) -> int:
        return int(self.osc.query(f':CHANnel{id}:DISPlay?'))

    def get_channel_scale(self, id: int) -> int:
        return int(float(self.osc.query(f':CHANnel{id}:SCALe?')) * 1000)

    def set_channel_scale(self, id: int, scale: int) -> None:
        self.osc.write(f':CHANnel{id}:SCALe {scale}')

    def refresh(self) -> None:
        self.osc.write(':DISPlay:CLEar')

    def set_timebase(self, timebase: float) -> None:
        self.osc.write(f':TIMebase:DELay {timebase}')

    def get_timebase(self) -> str:
        return self.osc.query(':TIMebase:DELay?')

    def set_timescale(self, timescale: float) -> None:
        self.osc.write(f':TIMebase:SCALe {timescale}')

    def get_timescale(self) -> float:
        return float(self.osc.query(':TIMebase:SCALe?'))

    def wait_for_osc_ready(self, max_wait=120.0):
        original_timeout = self.osc.timeout
        self.osc.timeout = 500
        t0 = time.time()
        while True:
            try:
                reply = self.osc.query('*OPC?')
                if reply.strip() == '1':
                    break
            except pyvisa.VisaIOError:
                pass
            if time.time() - t0 > max_wait:
                raise TimeoutError(f"Осциллограф не ответил на *OPC? за {max_wait} с")
            time.sleep(0.05)
        self.osc.timeout = original_timeout

    def run_acquision(self) -> None:
        self.osc.write(':WAVeform:SOURce CHANnel1')
        self.osc.write(':WAVeform:FORMat ASCII')
        self.osc.write(':WAVeform:POINts 2000')
        self.osc.write(':DIGitize CHANnel1')
        self.wait_for_osc_ready()

    def save_usb(self, filename: str) -> None:
        self.osc.write(':SAVE:WAVeform:FOMat CSV')
        self.osc.write(f":SAVE:WAVeform:STARt \'{filename}_{datetime.today().strftime(r'%Y_%m_%d_%H_%M_%S')}\'")

    def get_x_axis(self) -> list:
        increment = float(self.osc.query(':WAVeform:XINCrement?'))
        x_start = float(self.osc.query(':WAVeform:XORigin?'))
        points_number = int(self.osc.query(':WAVeform:POINts?'))
        x_axis = [x_start + increment * i for i in range(points_number)]
        return x_axis

    def get_y_axis(self) -> list:
        y_axis = self.osc.query(':WAVeform:DATA?')[11:].strip().split(',')
        y_axis = [float(i) for i in y_axis]
        return y_axis

    def save_file(self, filename: str) -> None:
        file = open(filename, 'w')
        x_axis = self.get_x_axis()
        y_axis = self.get_y_axis()
        for i in range(len(x_axis)):
            file.write(f'{x_axis[i]}\t{y_axis[i]}\n')
        file.close()
