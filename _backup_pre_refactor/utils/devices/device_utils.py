from devices.motor import Motor
from devices.printer_controller import PrinterController
from devices.brokhorst_controller import BronkhorstController
from devices.bnc505_controller import BNC505Controller
from devices.energymeter import Energiser
from devices.oscilloscope import Oscilloscope
from devices.wavemeter import Wavemeter

import time

class DevicesUtils:
    def __init__(self):
        self.printer: PrinterController = PrinterController("COM8", 115200, 1)
        self.wavemeter: Wavemeter = Wavemeter()
        self.energymeter: Energiser = Energiser()
        self.oscilloscope: Oscilloscope = Oscilloscope()
        self.bnc: BNC505Controller = BNC505Controller()
        self.potokomer: BronkhorstController = BronkhorstController('COM12', 9)
        self.motor: Motor = Motor()
        self.max_wavelength = 450
        self.step = 500
        self.frequency = 5

    def get_average_wavelength(self):
            average_energy = 0
            for i in range(5):
                average_energy += self.wavemeter.get_wavelength()
                time.sleep(0.5)
            return average_energy / 5

    def set_frequency(self, frequency):
            self.frequency = frequency

    def save_parameters(self, file_wavelength: str, file_energy: str) -> None:
        self.energymeter.refresh()
        time.sleep(1)
        print('saving energy ', self.energymeter.get_average_energy(10))
        wavelength = str(self.wavemeter.get_wavelength()).replace('.', ',')[0:7]
        file_wavelength.write(f'{self.motor.get_position(1)}/{wavelength}/{self.motor.get_position(2)}/1\n')
        file_energy.write(f'{wavelength}\t{self.energymeter.get_average_energy(20)}\n')

    def go_until(self, id: int, target_wavelength: float, step: int = 10) -> None:
        current_wavelength = 400
        if current_wavelength > target_wavelength:
            direction = -1
        else:
            direction = 1
        difference = direction * (target_wavelength - current_wavelength)
        while difference > 0:
            if difference > 2:
                self.printer.go_relative(id, direction*700)
            elif difference > 0.2:
                self.printer.go_relative(id, direction*100)
            else:
                self.printer.go_relative(id, direction*15)
            self.printer.wait_for_free(1)
            time.sleep(0.2)
            self.printer.get_steps_position(2)
            print(f'Текущая длина волны: {self.wavemeter.get_wavelength()}')
            current_wavelength = self.wavemeter.get_wavelength()
            difference = direction * (target_wavelength - current_wavelength)


    def go_relative_with_check(self, id: int, steps: int, target_wavelenght: float):
                step_number = 1
                if(abs(steps) <= 4000 and id !=1):
                    step_number = 5
                elif (abs(steps) > 4000 and id !=1 and abs(steps) <= 12000): 
                    step_number = 20
                elif(abs(steps) > 12000 and id !=1):
                    step_number = 50
                if not self.printer.is_connected:
                    print("Устройство не подключено!")
                    return
                step_tmp = steps/step_number
            
                while (abs(step_tmp) <= abs(steps)):
                    mm_distance = -(steps/step_number) * self.printer.mm_to_steps
                    axis = "Z" if id == 1 else "X"
                    self.printer.set_position(axis, mm_distance, speed=50, relative=True)
                    if (abs(step_tmp) > 5000):
                        time.sleep(2.5)
                    elif(abs(step_tmp) > 750):
                        time.sleep(1.75)
                    elif(abs(step_tmp) > 350):
                        time.sleep(0.9)
                    else:
                        time.sleep(0.2)
                    current_wavelenght = self.wavemeter.get_wavelength()
                    
                    if (abs(target_wavelenght - current_wavelenght) < 0.5 and abs(target_wavelenght - current_wavelenght) > 0.1):
                        break
                    step_tmp += steps/step_number


    def energy_peak_check(self, energy_limit: float):
        RUDE_LIMIT = energy_limit * 0.1 
        PRECISE_LIMIT = energy_limit * 0.6 

        COARSE_TEST_STEP = 50
        BIG_STEP = 200 
        MEDIUM_STEP = 10 
        FINE_STEP = 6 
        MIN_JUMP = 6 
        MAX_ITERATIONS = 200

        def measure():
            time.sleep(0.5)
            return self.energymeter.get_average_energy(20) * 1000

        e0 = measure()
        self.printer.go_relative(1, COARSE_TEST_STEP)
        time.sleep(2)
        e1 = measure()

        if e1 > e0:
            direction = 1
            current_energy = e1
        else:
            direction = -1
            self.printer.go_relative(1, -COARSE_TEST_STEP)
            time.sleep(2)
            self.printer.go_relative(1, direction * COARSE_TEST_STEP)
            time.sleep(2)
            current_energy = measure()

        consecutive_drops = 0
        prev_energy = current_energy

        for _ in range(MAX_ITERATIONS):
            if current_energy < RUDE_LIMIT:
                step = BIG_STEP
            elif current_energy < PRECISE_LIMIT:
                step = MEDIUM_STEP
            else:
                step = FINE_STEP

            self.printer.go_relative(1, direction * step)
            time.sleep(2)
            new_energy = measure()

            if new_energy < current_energy:
                consecutive_drops += 1
                if consecutive_drops >= 2:

                    self.printer.go_relative(1, -direction * 2 * step)
                    time.sleep(2)
                    current_energy = measure()
                    break
            else:
                consecutive_drops = 0

            current_energy = new_energy
            prev_energy = current_energy
        else:
            print("Достигнут лимит итераций, останов.")
            return

        consecutive_drops = 0
        energies = [current_energy] 

        for _ in range(MAX_ITERATIONS):
            self.printer.go_relative(1, direction * FINE_STEP)
            time.sleep(2)
            new_energy = measure()
            energies.append(new_energy)

            if new_energy < current_energy:
                consecutive_drops += 1
                if consecutive_drops >= 2:
                    energies.pop() 
                    energies.pop() 
                    self.printer.go_relative(1, -direction * 2 * FINE_STEP)
                    time.sleep(2)
                    current_energy = measure()
                    break
            else:
                consecutive_drops = 0

            current_energy = new_energy
        else:
            print("Точная подстройка не завершена за лимит итераций.")
            return

        if len(energies) >= 3:
            E0, E1, E2 = energies[-3], energies[-2], energies[-1]
            denom = 2.0 * (E2 - 2.0 * E1 + E0)
            if abs(denom) > 1e-12 and denom < 0:
                dx_from_first = FINE_STEP * (1.0 - (E2 - E0) / denom)
                dx_to_peak = dx_from_first - 2.0 * FINE_STEP
                max_dx = 5 * FINE_STEP
                if abs(dx_to_peak) > max_dx:
                    dx_to_peak = max_dx if dx_to_peak > 0 else -max_dx
            else:
                dx_to_peak = 0.0
        else:
            dx_to_peak = 0.0

        if abs(dx_to_peak) >= MIN_JUMP:
            self.printer.go_relative(1, direction * dx_to_peak)
            time.sleep(2)
            final_energy = measure()
            print(f"Перемещение в пик: dx={dx_to_peak:.2f}, энергия={final_energy:.2f}")
        else:
            final_energy = measure()
            print(f"Шаг слишком мал (dx={dx_to_peak:.2f}), движение не выполнялось. Текущая энергия={final_energy:.2f}")