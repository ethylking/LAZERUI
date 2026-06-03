from utils.devices.device_utils import DevicesUtils
from typing import Optional, Callable

import os
import time

class Spectramaker:
    def __init__(self):
        self.devicesUtils = DevicesUtils()
        self.printer = self.devicesUtils.printer
        self.wavemeter = self.devicesUtils.wavemeter
        self.energymeter = self.devicesUtils.energymeter
        self.oscilloscope = self.devicesUtils.oscilloscope
        self.motor = self.devicesUtils.motor
        self.max_wavelength = self.devicesUtils.max_wavelength
        self.step = self.devicesUtils.step
        self.frequency = self.devicesUtils.frequency

    def go_wavelength(self, wavelength_goal: float, using_BBO_motor: bool) -> None:
        if not self.printer.is_connected:
            print("Принтер не подключен!")
            return

        current_wavelength = self.wavemeter.get_wavelength()
        if not isinstance(current_wavelength, float):
            print("Некорректное значение длины волны!")
            return

        calibration_data = []
        with open("full_calibration.txt", 'r') as file:
            for line in file:
                parts = line.strip().split('\t')
                wavelength = float(parts[0].replace(',', '.'))
                motor_1_steps = int(parts[1])
                motor_2_steps = int(parts[2])
                calibration_data.append((wavelength, motor_1_steps, motor_2_steps))
        x_steps = 0
        z_steps = 0
        current_steps_1 = 0
        current_steps_2 = 0
        target_steps_1 = 0
        target_steps_2 = 0
        found_current = False
        found_target = False
        while (abs(wavelength_goal - current_wavelength) > 0.01):
            for wavelength_val, steps_1, steps_2 in calibration_data:
                if abs(wavelength_val - current_wavelength) < 0.001:
                    current_steps_1 = steps_1
                    current_steps_2 = steps_2
                    found_current = True
                if abs(wavelength_val - wavelength_goal) < 0.001:
                    target_steps_1 = steps_1
                    target_steps_2 = steps_2
                    found_target = True

            if not found_current or not found_target:
                print("Текущая или целевая длина волны не найдена в калибровочном файле!")
                return

            z_steps = target_steps_1 - current_steps_1
            x_steps = target_steps_2 - current_steps_2

            if z_steps != 0 and using_BBO_motor == True:
                self.printer.go_relative(1, z_steps)
            if x_steps != 0:
                self.devicesUtils.go_relative_with_check(2, x_steps, wavelength_goal)
            x_steps = 0
            z_steps = 0
            if(z_steps > 400 or x_steps > 600):
                time.sleep(5)
            else:
                time.sleep(2)
            while (True):
                current_wavelength = self.wavemeter.get_wavelength()
                time.sleep(0.5)
                wavelength_tmp = self.wavemeter.get_wavelength()
                if (type(current_wavelength) == float and type(wavelength_tmp) == float and abs(wavelength_tmp - current_wavelength) < 0.01):
                    break
        print(f"Перемещение на длину волны {wavelength_goal}: Z-мотор на {z_steps} шагов, X-мотор на {x_steps} шагов")

    def get_spectrum(self,
                progress_callback: Optional[Callable[[str], None]] = None,
                pause_check_callback: Optional[Callable[[], bool]] = None,
                **kwargs) -> None:
        wavelength_min = kwargs.get('wavelength_min', 0)
        wavelength_max = kwargs.get('wavelength_max', 0)
        average_count = kwargs.get('average_count', 100)
        wavelength_step = kwargs.get('wavelength_step', 0.0)
        folder = kwargs.get('folder', "data")
        inspect_energy = kwargs.get('inspect_energy', 0)
        first_harmonic_energy = kwargs.get('first_harmonic_energy', 0)
        energy_limit = kwargs.get('energy_limit', 0.00003)

        if not self.printer.is_connected:
            print("Принтер не подключен!")
            return
        if not self.oscilloscope.is_connected:
            print("Осциллограф не подключен!")
            return

        dropboxFolder = f"C:\\Users\\219-PC\\Dropbox\\МФД\\Vladislav\\Изопрен\\Масс-спектры\\бутадиен\\{folder}"
        if not os.path.isdir(dropboxFolder):
            os.mkdir(dropboxFolder)

        self.oscilloscope.set_acquire_average_mode()
        self.oscilloscope.set_acquire_count(average_count)
        self.printer.go_home(1)
        self.printer.go_home(2)
        count = self.oscilloscope.get_acquire_count()

        calibration_data = []
        with open(f'full_calibration.txt', 'r') as file:
            for line in file:
                parts = line.strip().split('\t')
                wavelength = float(parts[0].replace(',', '.'))
                motor_1_steps = int(parts[1])
                motor_2_steps = int(parts[2])
                calibration_data.append((wavelength, motor_1_steps, motor_2_steps))

        file_cal = open(f'{dropboxFolder}\\calibration_file.txt', 'w')
        res_file = open(f'{dropboxFolder}\\{wavelength_min}-{wavelength_max}_energy_profile.txt', 'w')
        target_wavelength = wavelength_min

        while (target_wavelength >= wavelength_min and target_wavelength <= (wavelength_max + 0.001)):
            if pause_check_callback and pause_check_callback():
                while pause_check_callback():
                    time.sleep(0.1)
            if progress_callback:
                progress_callback(f"Настройка {target_wavelength} нм")

            self.energymeter.set_wavelength(target_wavelength/2)
            self.go_wavelength(target_wavelength, True)
            self.devicesUtils.energy_peak_check(energy_limit)
            print(f"Перемещение на длину волны {target_wavelength} успешно")
            current_wavelenght = self.wavemeter.get_wavelength()
            time.sleep(1)
            self.oscilloscope.run_acquision()
            time.sleep(count / self.frequency + 2)
            wavelength_str = str(current_wavelenght)[:7].replace('.', ',')
            self.oscilloscope.save_file(f'{dropboxFolder}\\{wavelength_str}.txt')
            energy = self.energymeter.get_average_energy(20) * 1000
            if inspect_energy != 0:
                res_file.write(f'{wavelength_str}\t{energy}\n')
            print(f'Получен спектр на длине волны {target_wavelength}')
            target_wavelength += wavelength_step

        file_cal.close()
        res_file.close()


    def get_energy_profile(self,
                       wavelength_min: float,
                       wavelength_max: float,
                       average_count: int = 100,
                       wavelength_step: float = 0.,
                       folder: str = "data",
                       first_harmonic_energy: int = 0,
                       energy_limit: float = 0.00003,
                       progress_callback: Optional[Callable[[str], None]] = None,
                       pause_check_callback: Optional[Callable[[], bool]] = None) -> None:
        if not self.printer.is_connected:
            print("Принтер не подключен!")
            return
        if not self.energymeter.is_connected:
            print("Энергомер не подключен!")
            return

        if not os.path.isdir(folder):
            os.mkdir(folder)

        calibration_data = []
        with open(f'full_calibration.txt', 'r') as file:
            for line in file:
                parts = line.strip().split('\t')
                wavelength = float(parts[0].replace(',', '.'))
                motor_1_steps = int(parts[1])
                motor_2_steps = int(parts[2])
                calibration_data.append((wavelength, motor_1_steps, motor_2_steps))

        res_file = open(f'{folder}\\{wavelength_min}-{wavelength_max}_energy_profile.txt', 'w')
        file_cal = open(f'{folder}\\calibration_file.txt', 'w')
        target_wavelength = wavelength_min

        while (target_wavelength >= wavelength_min and target_wavelength <= (wavelength_max + 0.001)):
            if pause_check_callback and pause_check_callback():
                while pause_check_callback():
                    time.sleep(0.1)
            if progress_callback:
                progress_callback(f"Настройка {target_wavelength} нм")

            self.energymeter.set_wavelength(target_wavelength/2)
            if first_harmonic_energy == 0:
                self.go_wavelength(target_wavelength, True)
                self.devicesUtils.energy_peak_check(energy_limit)
            else:
                self.go_wavelength(target_wavelength, False)
            print(f"Перемещение на длину волны {target_wavelength} успешно")
            current_wavelenght = self.wavemeter.get_wavelength()
            time.sleep(1)
            wavelength_str = str(current_wavelenght)[:7].replace('.', ',')
            time.sleep(1)
            energy = self.energymeter.get_average_energy(20) * 1000
            res_file.write(f'{wavelength_str}\t{energy}\n')
            print(f'Получена энергия на длине волны {target_wavelength}')
            target_wavelength += wavelength_step

        file_cal.close()
        res_file.close()


    def go_to_wavelength_by_motor(self,
                              wavelength: float,
                              energy_limit: float,
                              progress_callback: Optional[Callable[[str], None]] = None,
                              pause_check_callback: Optional[Callable[[], bool]] = None):
        if not self.motor.is_connected:
            print("Мотор не подключен")
            return

        print("here")
        step = 35
        current_wavelength = self.wavemeter.get_wavelength()
        accurate_measure = False
        if 500 < current_wavelength < 520:
            accurate_measure = True
        self.motor.go_relative(1, step)
        time.sleep(2)

        if accurate_measure:
            for_test_current_wavelength = self.devicesUtils.get_average_wavelength()
        else:
            for_test_current_wavelength = self.wavemeter.get_wavelength()

        new_wavelength = wavelength
        diff_wavelength = abs(new_wavelength - current_wavelength)
        right_way = True
        if abs(new_wavelength - for_test_current_wavelength) > diff_wavelength:
            right_way = False

        up = new_wavelength > current_wavelength
        down = new_wavelength < current_wavelength
        total_step = 0

        while abs(diff_wavelength) > 0.01:
            if pause_check_callback and pause_check_callback():
                while pause_check_callback():
                    time.sleep(0.1)
            if progress_callback:
                progress_callback(f"Двигаем мотор, осталось {diff_wavelength:.2f} нм")

            if accurate_measure:
                current_wavelength = self.devicesUtils.get_average_wavelength()
            else:
                current_wavelength = self.wavemeter.get_wavelength()
            diff_wavelength = abs(new_wavelength - current_wavelength)

            if diff_wavelength > 100:
                step = 10000
            elif diff_wavelength > 20:
                step = 1500
            elif diff_wavelength >= 5:
                step = 500
            elif diff_wavelength >= 1:
                step = 250
            elif diff_wavelength >= 0.15:
                step = 50
            else:
                step = 10

            if not right_way:
                step = -step
            total_step += step

            print("Первый мотор шагает на ", step, "Разница в длинах волн ", diff_wavelength)
            self.motor.go_relative(1, step)
            time.sleep(1)

            if (up and (new_wavelength < current_wavelength)) or (down and (new_wavelength > current_wavelength)):
                break

        total_step = abs(total_step)
        current_energy = self.energymeter.get_average_energy(10)
        energy_1 = 0
        energy_2 = 0
        z_step = 0
        self.energymeter.refresh()
        if not right_way:
            total_step = -total_step
        self.motor.go_relative(2, total_step/6)

        while True:
            if pause_check_callback and pause_check_callback():
                while pause_check_callback():
                    time.sleep(0.1)

            currrent_energy = self.energymeter.get_average_energy(20)
            if currrent_energy >= 0 and currrent_energy < energy_limit * 0.1:
                z_step = 200
                print("Ищем, ", z_step)
            elif currrent_energy > energy_limit * 0.1 and currrent_energy < energy_limit * 0.75:
                z_step = 15
                print("Ищем, ", z_step)
            elif currrent_energy > energy_limit * 0.75:
                z_step = 8
                print(f"Поиск пика энергии, энергия: {currrent_energy}")
                if energy_1 < energy_2 and currrent_energy < energy_1 and energy_2 > 0:
                    break
                energy_2 = energy_1
                energy_1 = currrent_energy

            if not right_way:
                z_step = -z_step
            self.motor.go_relative(2, z_step)

        right_way = True

        if abs(self.wavemeter.get_wavelength() - wavelength) > 0.1:
            self.go_to_wavelength_by_motor(wavelength, energy_limit,
                                        progress_callback=progress_callback,
                                        pause_check_callback=pause_check_callback)
        return z_step

    def get_spectrum_by_motor(self,
                         thread=None,
                         progress_callback: Optional[Callable[[str], None]] = None,
                         pause_check_callback: Optional[Callable[[], bool]] = None,
                         **kwargs) -> None:
        wavelength_min = kwargs.get('wavelength_min', 0)
        wavelength_max = kwargs.get('wavelength_max', 0)
        average_count = kwargs.get('average_count', 100)
        wavelength_step = kwargs.get('wavelength_step', 0.0)
        folder = kwargs.get('folder', "data")
        inspect_energy = kwargs.get('inspect_energy', 0)
        first_harmonic_energy = kwargs.get('first_harmonic_energy', 0)
        energy_limit = kwargs.get('energy_limit', 0.00003)

        dropboxFolder = f"C:\\Users\\219-PC\\Dropbox\\МФД\\Vladislav\\Изопрен\\Масс-спектры\\бутадиен\\{folder}"
        if not os.path.isdir(dropboxFolder):
            os.mkdir(dropboxFolder)

        self.oscilloscope.set_acquire_average_mode()
        self.oscilloscope.set_acquire_count(average_count)
        count = self.oscilloscope.get_acquire_count()
        wavelength_cur = wavelength_min
        time.sleep(5)

        res_file = open(f'{dropboxFolder}\\{wavelength_min}-{wavelength_max}_energy_profile.txt', 'w')
        z_step = 0  # инициализируем

        while (wavelength_max + 0.01) > wavelength_cur:
            # Поддержка старого механизма thread
            if thread is not None:
                pass
            else:
                # Новая логика с колбэками
                if pause_check_callback and pause_check_callback():
                    while pause_check_callback():
                        time.sleep(0.1)
                if progress_callback:
                    progress_callback(f"Обработка {wavelength_cur} нм")

            self.energymeter.refresh()
            wavelength_cur += wavelength_step
            time.sleep(1)
            wavelength = self.devicesUtils.get_average_wavelength()

            if wavelength + wavelength_step >= 633 and wavelength - wavelength_step <= 633:
                print("вызвана пауза")
                if thread:
                    thread.pause()
                    thread.pause_requested.emit("Достигнут диапазон 315 нм. Передвиньте зеркало и нажмите 'Продолжить'.")
                    thread.mutex.lock()
                    while thread.paused:
                        thread.condition.wait(thread.mutex)
                    thread.mutex.unlock()
                    energy_limit *= 0.9
                    self.motor.go_relative(2, -z_step)
                else:
                    if progress_callback:
                        progress_callback("ПАУЗА: Достигнут диапазон 315 нм. Передвиньте зеркало и нажмите 'Продолжить'.")
                    if pause_check_callback:
                        while pause_check_callback():
                            time.sleep(0.1)
                    energy_limit *= 0.9
                    self.motor.go_relative(2, -z_step)

            self.oscilloscope.run_acquision()
            time.sleep(count / self.frequency + 1.5)
            self.oscilloscope.save_file(f'{dropboxFolder}\\{str(wavelength)[:7]}.txt')
            wavelength_str = str(wavelength)[:7].replace('.', ',')
            energy = self.energymeter.get_average_energy(20) * 1000
            if inspect_energy != 0:
                res_file.write(f'{wavelength_str}\t{energy}\n')
            print('got on ', wavelength)
            z_step = self.go_to_wavelength_by_motor(wavelength_cur, energy_limit,
                                                    progress_callback=progress_callback,
                                                    pause_check_callback=pause_check_callback)
            time.sleep(2)

        res_file.close()

    def get_energy_profile_by_motor(self, n) -> None:
        file_1 = open(f'spectrum_5\\energy_profile.txt', 'w')
        file = open('spectrum_5\\calibration_file.txt', 'r')
        self.motor.go_home(1)
        self.motor.go_home(2)
        for line in file:
            wave = line.strip().split('\t')[0].replace(',', '.')
            motor_1 = int(line.strip().split('\t')[1])
            motor_2 = int(line.strip().split('\t')[2])
            # if float(wave) < 588.63:
            #     continue
            # if float(wave) > 599.251:
            #     continue
            self.motor.go_absolute(1, motor_1)
            self.motor.go_absolute(2, motor_2)
            self.energymeter.refresh()
            time.sleep(1)
            wavelength = self.wavemeter.get_wavelength()
            self.energymeter.set_wavelength(wavelength / 2)
            energy = self.energymeter.get_average_energy(30)
            file_1.write(f'{wavelength}\t{energy * 1000}\n')

        file.close()
        file_1.close()

