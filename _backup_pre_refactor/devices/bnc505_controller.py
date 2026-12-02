import pyvisa
import pyvisa.constants
import time

class BNC505Controller:
    def __init__(self, port='COM22', baudrate=9600):
        self.port = port
        self.baudrate = baudrate
        self.inst = None
        self.is_connected = False
        self.rm = None

    def connect(self):
        try:
            self.rm = pyvisa.ResourceManager('@py')
            com_num = self.port.replace('COM', '')
            visa_addr = f'ASRL{com_num}::INSTR'
            
            self.inst = self.rm.open_resource(visa_addr)
            self.inst.baud_rate = self.baudrate
            self.inst.timeout = 1000
            self.inst.read_termination = '\r\n'
            self.inst.write_termination = '\r\n'
            
            self.inst.flush(pyvisa.constants.VI_READ_BUF_DISCARD | pyvisa.constants.VI_WRITE_BUF_DISCARD)
            self.inst.write('*IDN?')
            time.sleep(0.1)
            
            resp = self.inst.read().strip()
            if resp.lower() == '*idn?':
                resp = self.inst.read().strip()
                
            if "505" in resp or resp.startswith("505"):
                self.is_connected = True
                return True
            self.is_connected = False
            return False
        except Exception as e:
            print(f"Ошибка подключения BNC 505: {e}")
            self.is_connected = False
            return False

    def _query(self, cmd):
        if not self.is_connected: return None
        self.inst.flush(pyvisa.constants.VI_READ_BUF_DISCARD | pyvisa.constants.VI_WRITE_BUF_DISCARD)
        self.inst.write(cmd)
        time.sleep(0.05)
        try:
            resp1 = self.inst.read().strip()
            if resp1.lower() == cmd.lower():
                return self.inst.read().strip()
            return resp1
        except pyvisa.errors.VisaIOError:
            return None

    def _write(self, cmd):
        if not self.is_connected: return
        self.inst.flush(pyvisa.constants.VI_READ_BUF_DISCARD | pyvisa.constants.VI_WRITE_BUF_DISCARD)
        self.inst.write(cmd)
        time.sleep(0.05)
        try:
            self.inst.read()
        except pyvisa.errors.VisaIOError:
            pass

    def set_delay(self, channel, delay_sec):
        self._write(f':PULS{channel}:DEL {delay_sec}')

    def get_delay(self, channel):
        val = self._query(f':PULS{channel}:DEL?')
        return float(val) if val else None

    def set_width(self, channel, width_sec):
        self._write(f':PULS{channel}:WIDT {width_sec}')

    def get_width(self, channel):
        val = self._query(f':PULS{channel}:WIDT?')
        return float(val) if val else None

    def set_state(self, channel, enabled: bool):
        state = 'ON' if enabled else 'OFF'
        self._write(f':PULS{channel}:STAT {state}')

    def get_state(self, channel):
        return self._query(f':PULS{channel}:STAT?')

    def set_polarity(self, channel, polarity='NORM'):
        self._write(f':PULS{channel}:POL {polarity}')

    def disconnect(self):
        if self.inst:
            self.inst.close()
        if self.rm:
            self.rm.close()
        self.is_connected = False