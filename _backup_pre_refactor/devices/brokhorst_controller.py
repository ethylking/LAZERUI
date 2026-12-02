import propar
import time
from typing import Optional, List, Dict, Union

class BronkhorstController:
    
    DEVICE_CONFIG = {
        'DMFC': {
            'process': 1,
            'measure_param': 0,
            'setpoint_param': 1,
            'measure_dtype': propar.PP_TYPE_INT16,
            'setpoint_dtype': propar.PP_TYPE_INT16,
            'scale': 32000.0
        },
        'DEPC': {
            'process': 1,
            'measure_param': 0,
            'setpoint_param': 1,
            'measure_dtype': propar.PP_TYPE_INT16,
            'setpoint_dtype': propar.PP_TYPE_INT16,
            'scale': 32000.0
        },
        'DSCM-D': {
            'process': 1,
            'measure_param': 8,
            'setpoint_param': 9,
            'measure_dtype': propar.PP_TYPE_FLOAT,
            'setpoint_dtype': propar.PP_TYPE_FLOAT,
            'scale': 1.0
        },
    }
    
    def __init__(self, port: str, device_address: int, baudrate: int = 38400):
        self.port = port
        self.device_address = device_address
        self.baudrate = baudrate
        self._master_instr = None
        self._device_instr = None
        self._device_info = None
        
        self.process = 1
        self.measure_param = 0
        self.setpoint_param = 1
        self.measure_dtype = propar.PP_TYPE_INT16
        self.setpoint_dtype = propar.PP_TYPE_INT16
        self.scale = 32000.0
        
        self.max_value = None
        self.unit = None
        
        self.PP_TYPE_INT16 = propar.PP_TYPE_INT16
        self.PP_TYPE_FLOAT = propar.PP_TYPE_FLOAT
        self.PP_TYPE_INT8  = propar.PP_TYPE_INT8
    
    @staticmethod
    def scan_devices(port: str, baudrate: int = 38400) -> List[Dict]:
        try:
            m = propar.instrument(comport=port, address=128, baudrate=baudrate)
            return m.master.get_nodes()
        except Exception as e:
            print(f"Scan error: {e}")
            return []
    
    def connect(self) -> bool:
        try:
            self._master_instr = propar.instrument(
                comport=self.port,
                address=128,
                baudrate=self.baudrate
            )
            master = self._master_instr.master
            
            nodes = master.get_nodes()
            for node in nodes:
                if node['address'] == self.device_address:
                    self._device_info = node
                    break
            else:
                print(f"Device {self.device_address} not found.")
                self.disconnect()
                return False
            
            dev_type = self._device_info['type']
            print(f"Device: addr {self.device_address}, type {dev_type}, S/N {self._device_info['serial']}")
            
            if dev_type in self.DEVICE_CONFIG:
                cfg = self.DEVICE_CONFIG[dev_type]
                self.process = cfg['process']
                self.measure_param = cfg['measure_param']
                self.setpoint_param = cfg['setpoint_param']
                self.measure_dtype = cfg['measure_dtype']
                self.setpoint_dtype = cfg['setpoint_dtype']
                self.scale = cfg['scale']
            else:
                print(f"Unknown type '{dev_type}', using default DMFC settings.")
            
            self._device_instr = propar.instrument(
                comport=self.port,
                address=self.device_address,
                baudrate=self.baudrate
            )
            
            self._init_measurement_mode()
            self._read_device_info()
            
            return True
        except Exception as e:
            print(f"Connection error: {e}")
            self.disconnect()
            return False
    
    def _init_measurement_mode(self):
        try:
            self._device_instr.write(self.process, 4, self.PP_TYPE_INT8, 0)
            self._device_instr.write(self.process, 2, self.PP_TYPE_INT16, 0)
            print("Measurement mode initialized.")
        except Exception as e:
            print(f"Init warning: {e}")
    
    def _read_device_info(self):
        try:
            self.max_value = self._device_instr.readParameter(21)
            self.unit = self._device_instr.readParameter(22)
            self.unit_name = self._device_instr.readParameter(115)
            if self.max_value is not None:
                unit_str = self.unit_name if self.unit_name else f"code {self.unit}"
                print(f"Max: {self.max_value} {unit_str}")
        except Exception as e:
            print(f"Device info read error: {e}")
    
    def disconnect(self):
        self._device_instr = None
        self._master_instr = None
        print("Disconnected")
    
    @property
    def is_connected(self) -> bool:
        return self._device_instr is not None
    
    def _read_raw(self, param: int, dtype) -> Optional[Union[int, float]]:
        if not self._device_instr:
            return None
        try:
            return self._device_instr.read(self.process, param, dtype)
        except Exception as e:
            print(f"Read param {param} error: {e}")
            return None
    
    def _write_raw(self, param: int, dtype, value) -> bool:
        if not self._device_instr:
            return False
        try:
            return self._device_instr.write(self.process, param, dtype, value)
        except Exception as e:
            print(f"Write param {param} error: {e}")
            return False
    
    def get_measure_raw(self) -> Optional[float]:
        return self._read_raw(self.measure_param, self.measure_dtype)
    
    def get_measure_percent(self) -> Optional[float]:
        raw = self.get_measure_raw()
        if raw is None:
            return None
        if self.measure_dtype == self.PP_TYPE_INT16:
            return (raw / self.scale) * 100.0
        else:
            if self.max_value and self.max_value > 0:
                return (raw / self.max_value) * 100.0
            else:
                return raw
    
    def get_measure_value(self) -> Optional[float]:
        raw = self.get_measure_raw()
        if raw is None:
            return None
        if self.measure_dtype == self.PP_TYPE_INT16:
            if self.max_value:
                return (raw / 32000.0) * self.max_value
            else:
                return raw
        else:
            return raw
    
    def get_setpoint_raw(self) -> Optional[float]:
        return self._read_raw(self.setpoint_param, self.setpoint_dtype)
    
    def get_setpoint_percent(self) -> Optional[float]:
        raw = self.get_setpoint_raw()
        if raw is None:
            return None
        if self.setpoint_dtype == self.PP_TYPE_INT16:
            return (raw / self.scale) * 100.0
        else:
            if self.max_value and self.max_value > 0:
                return (raw / self.max_value) * 100.0
            else:
                return raw
    
    def get_setpoint_value(self) -> Optional[float]:
        raw = self.get_setpoint_raw()
        if raw is None:
            return None
        if self.setpoint_dtype == self.PP_TYPE_INT16:
            if self.max_value:
                return (raw / 32000.0) * self.max_value
            else:
                return raw
        else:
            return raw
    
    def set_setpoint_percent(self, percent: float) -> bool:
        if not (0 <= percent <= 100):
            print("Setpoint must be 0-100%")
            return False
        if self.setpoint_dtype == self.PP_TYPE_INT16:
            raw = int((percent / 100.0) * self.scale)
        else:
            if self.max_value:
                raw = (percent / 100.0) * self.max_value
            else:
                print("Unknown max value, cannot set setpoint in %.")
                return False
        return self._write_raw(self.setpoint_param, self.setpoint_dtype, raw)
    
    def set_setpoint_value(self, value: float) -> bool:
        if self.setpoint_dtype == self.PP_TYPE_INT16:
            if self.max_value:
                raw = int((value / self.max_value) * self.scale)
                return self._write_raw(self.setpoint_param, self.setpoint_dtype, raw)
            else:
                print("Unknown max value.")
                return False
        else:
            return self._write_raw(self.setpoint_param, self.setpoint_dtype, value)
    
    def wink(self, seconds: int = 9) -> bool:
        if not self._device_instr:
            return False
        try:
            self._device_instr.wink(seconds)
            print(f"Winking {seconds} sec.")
            return True
        except Exception as e:
            print(f"Wink error: {e}")
            return False
    
    def get_info(self) -> Dict:
        info = {
            'address': self.device_address,
            'type': self._device_info['type'] if self._device_info else None,
            'serial': self._device_info['serial'] if self._device_info else None,
            'max_value': self.max_value,
            'unit_code': self.unit,
            'unit_name': getattr(self, 'unit_name', None),
        }
        return info