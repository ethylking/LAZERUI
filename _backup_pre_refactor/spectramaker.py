from utils.devices.device_utils import DevicesUtils
from typing import Optional, Callable

import os
import time
import math

class Spectramaker:
    def __init__(self):
        self.devicesUtils = DevicesUtils()
        self.printer = self.devicesUtils.printer
        self.wavemeter = self.devicesUtils.wavemeter
        self.energymeter = self.devicesUtils.energymeter
        self.oscilloscope = self.devicesUtils.oscilloscope
        self.bnc = self.devicesUtils.bnc
        self.potokomer = self.devicesUtils.potokomer
        self.motor = self.devicesUtils.motor
        self.max_wavelength = self.devicesUtils.max_wavelength
        self.step = self.devicesUtils.step
        self.frequency = self.devicesUtils.frequency

    def go_wavelength(self, wavelength_goal: float, using_BBO_motor: bool,
                  stop_check_callback: Optional[Callable[[], bool]] = None) -> None:
        if not self.printer.is_connected:
            print("Принтер не подключен!")
            return

        current_wavelength = self.wavemeter.get_wavelength()
        if not isinstance(current_wavelength, float):
            print("Некорректное значение длины волны!")
            return

        diff = abs(wavelength_goal - current_wavelength)

        if diff > 1.0:
            if diff > 4.0:
                n = int(math.ceil(diff / 4.0))
            else:
                n = int(math.ceil(diff))
            n = max(2, n)

            print(f"Дробим шаг {diff:.2f} нм на {n} подшагов")
            for i in range(n):
                if stop_check_callback and stop_check_callback():
                    print("Перемещение по длине волны прервано")
                    return

                cur = self.wavemeter.get_wavelength()
                if not isinstance(cur, float):
                    time.sleep(0.5)
                    cur = self.wavemeter.get_wavelength()
                    if not isinstance(cur, float):
                        continue

                remaining = wavelength_goal - cur
                if abs(remaining) < 0.01:
                    return

                sub_goal = cur + remaining / (n - i)
                self._go_wavelength_single(sub_goal, using_BBO_motor, stop_check_callback)

                if stop_check_callback and stop_check_callback():
                    return
            return

        self._go_wavelength_single(wavelength_goal, using_BBO_motor, stop_check_callback)


    def _go_wavelength_single(self, wavelength_goal: float, using_BBO_motor: bool,
                          stop_check_callback: Optional[Callable[[], bool]] = None) -> None:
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

        while abs(wavelength_goal - current_wavelength) > 0.01:
            if stop_check_callback and stop_check_callback():
                print("Перемещение по длине волны прервано")
                return

            found_current = False
            found_target = False

            for wavelength_val, steps_1, steps_2 in calibration_data:
                if abs(wavelength_val - current_wavelength) < 0.001:
                    current_steps_1 = steps_1
                    current_steps_2 = steps_2
                    found_current = True
                if abs(wavelength_val - wavelength_goal) < 0.001:
                    target_steps_1 = steps_1
                    target_steps_2 = steps_2
                    found_target = True

            z_steps = target_steps_1 - current_steps_1
            x_steps = target_steps_2 - current_steps_2

            if z_steps != 0 and using_BBO_motor:
                self.printer.go_relative(1, z_steps)
            if x_steps != 0:
                self.devicesUtils.go_relative_with_check(2, x_steps, wavelength_goal)

            if abs(z_steps) > 400 or abs(x_steps) > 600:
                time.sleep(5)
            else:
                time.sleep(2)

            while True:
                if stop_check_callback and stop_check_callback():
                    print("Ожидание стабилизации длины волны прервано")
                    return
                current_wavelength = self.wavemeter.get_wavelength()
                time.sleep(0.5)
                wavelength_tmp = self.wavemeter.get_wavelength()
                if (isinstance(current_wavelength, float)
                        and isinstance(wavelength_tmp, float)
                        and abs(wavelength_tmp - current_wavelength) < 0.01):
                    current_wavelength = wavelength_tmp
                    break

        print(f"Перемещение на длину волны {wavelength_goal}: "
            f"Z-мотор на {z_steps} шагов, X-мотор на {x_steps} шагов")

    def get_spectrum(self,
                progress_callback: Optional[Callable[[str], None]] = None,
                pause_check_callback: Optional[Callable[[], bool]] = None,
                stop_check_callback: Optional[Callable[[], bool]] = None,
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

        spectrumFolder = folder
        os.makedirs(spectrumFolder, exist_ok=True)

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

        file_cal = open(f'{spectrumFolder}\\calibration_file.txt', 'w')
        res_file = open(f'{spectrumFolder}\\{wavelength_min}-{wavelength_max}_energy_profile.txt', 'w')
        target_wavelength = wavelength_min

        while (target_wavelength >= wavelength_min and target_wavelength <= (wavelength_max + 0.001)):
            if stop_check_callback and stop_check_callback():
                print("Снятие спектра прервано")
                break
            if pause_check_callback and pause_check_callback():
                while pause_check_callback():
                    if stop_check_callback and stop_check_callback():
                        break
                    time.sleep(0.1)
                if stop_check_callback and stop_check_callback():
                    break
            if progress_callback:
                progress_callback(f"Настройка {target_wavelength} нм")

            self.energymeter.set_wavelength(target_wavelength/2)
            tmp_setPoint = self.potokomer.get_setpoint_value()
            self.potokomer.set_setpoint_value(0.0)
            self.bnc.set_state(0)
            self.go_wavelength(target_wavelength, True, stop_check_callback=stop_check_callback)
            if stop_check_callback and stop_check_callback():
                self.potokomer.set_setpoint_value(tmp_setPoint)
                self.bnc.set_state(1)
                break
            self.devicesUtils.energy_peak_check(energy_limit)
            self.potokomer.set_setpoint_value(tmp_setPoint)
            self.bnc.set_state(1)
            print(f"Перемещение на длину волны {target_wavelength} успешно")
            current_wavelenght = self.wavemeter.get_wavelength()
            time.sleep(1)
            self.oscilloscope.run_acquision()
            wavelength_str = str(current_wavelenght)[:7].replace('.', ',')
            self.oscilloscope.save_file(f'{spectrumFolder}\\{wavelength_str}.txt')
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
                       pause_check_callback: Optional[Callable[[], bool]] = None,
                       stop_check_callback: Optional[Callable[[], bool]] = None) -> None:
        if not self.printer.is_connected:
            print("Принтер не подключен!")
            return
        if not self.energymeter.is_connected:
            print("Энергомер не подключен!")
            return

        os.makedirs(folder, exist_ok=True)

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
            if stop_check_callback and stop_check_callback():
                print("Профиль энергии прерван")
                break
            if pause_check_callback and pause_check_callback():
                while pause_check_callback():
                    if stop_check_callback and stop_check_callback():
                        break
                    time.sleep(0.1)
                if stop_check_callback and stop_check_callback():
                    break
            if progress_callback:
                progress_callback(f"Настройка {target_wavelength} нм")

            self.energymeter.set_wavelength(target_wavelength/2)
            if first_harmonic_energy == 0:
                self.go_wavelength(target_wavelength, True, stop_check_callback=stop_check_callback)
                if stop_check_callback and stop_check_callback():
                    break
                self.devicesUtils.energy_peak_check(energy_limit)
            else:
                self.go_wavelength(target_wavelength, False, stop_check_callback=stop_check_callback)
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
                              pause_check_callback: Optional[Callable[[], bool]] = None,
                              stop_check_callback: Optional[Callable[[], bool]] = None):
        if not self.motor.is_connected:
            print("Мотор не подключен")
            return

        # --- Часть 1: подстройка по длине волны (первый мотор) ---
        step = 35
        current_wavelength = self.wavemeter.get_wavelength()
        accurate_measure = 500 < current_wavelength < 520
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

            if (up and new_wavelength < current_wavelength) or (down and new_wavelength > current_wavelength):
                break

        # --- Часть 2: поиск пика энергии (второй мотор) ---
        # Начинаем без предварительного прыжка — сразу с текущей позиции.
        # Определяем начальное направление сканирования.
        # Сделаем крошечный тестовый шаг, чтобы понять, куда энергия растёт.
        self.energymeter.refresh()
        e0 = self.energymeter.get_average_energy(5)
        self.motor.go_relative(2, 10)   # пробный шаг в положительную сторону
        time.sleep(0.2)
        self.energymeter.refresh()
        e1 = self.energymeter.get_average_energy(5)
        self.motor.go_relative(2, -10)  # возвращаем обратно
        time.sleep(0.2)

        if e1 > e0:
            right_way_z = True
            print("Начальное направление Z: положительное")
        else:
            right_way_z = False
            print("Начальное направление Z: отрицательное")

        # Параметры для фаз
        COARSE_STEP = 200
        FINE_STEP = 8
        COARSE_THRESHOLD = energy_limit * 0.1   # переход к точному поиску
        FINE_THRESHOLD = energy_limit * 0.75    # порог "пиковой" зоны
        LOW_THRESHOLD = energy_limit * 0.05     # почти ноль для детекта убегания
        MAX_NO_GROWTH = 5   # число шагов без роста энергии для разворота на грубом этапе
        MAX_STABLE = 5      # число одинаковых измерений для выхода

        # Фаза 1: грубый поиск
        print("Фаза 1: грубый поиск пика")
        no_growth_count = 0
        prev_energy = 0
        while True:
            if pause_check_callback and pause_check_callback():
                while pause_check_callback():
                    time.sleep(0.1)

            curr_energy = self.energymeter.get_average_energy(20)
            print(f"Грубый поиск, энергия: {curr_energy:.6e}")

            if curr_energy >= COARSE_THRESHOLD:
                print("Обнаружен рост энергии, переходим к точному поиску")
                break

            # Проверяем, растёт ли энергия
            if curr_energy <= prev_energy:
                no_growth_count += 1
            else:
                no_growth_count = 0
            prev_energy = curr_energy

            if no_growth_count >= MAX_NO_GROWTH:
                print("Энергия не растёт, разворачиваемся")
                right_way_z = not right_way_z
                no_growth_count = 0
                prev_energy = 0

            step_z = COARSE_STEP if right_way_z else -COARSE_STEP
            self.motor.go_relative(2, step_z)
            time.sleep(0.1)

        # Фаза 2: точный поиск максимума
        print("Фаза 2: точный поиск пика")
        energy_1 = 0
        energy_2 = 0
        low_energy_count = 0
        in_high_zone = False
        stable_count = 0
        prev_energy_fine = -1

        while True:
            if pause_check_callback and pause_check_callback():
                while pause_check_callback():
                    time.sleep(0.1)

            curr_energy = self.energymeter.get_average_energy(20)
            print(f"Точный поиск, энергия: {curr_energy:.6e}")

            # --- Защита от убегания ---
            if curr_energy >= FINE_THRESHOLD:
                in_high_zone = True
                low_energy_count = 0
            elif in_high_zone and curr_energy < LOW_THRESHOLD:
                low_energy_count += 1
            else:
                low_energy_count = 0

            if low_energy_count >= 5:
                print("Потерян высокий сигнал, разворачиваемся")
                right_way_z = not right_way_z
                energy_1 = 0
                energy_2 = 0
                in_high_zone = False
                low_energy_count = 0
                prev_energy_fine = -1
                stable_count = 0
                # продолжаем точный поиск в обратном направлении

            # --- Защита от застывания ---
            if abs(curr_energy - prev_energy_fine) < 1e-12:
                stable_count += 1
            else:
                stable_count = 0
            prev_energy_fine = curr_energy

            if stable_count >= MAX_STABLE:
                print("Энергия стабильна, считаем что пик достигнут")
                break

            # Логика поиска максимума (как у вас)
            if curr_energy > FINE_THRESHOLD:
                # Когда мы в зоне высоких энергий, ищем проход через пик
                if energy_1 < energy_2 and curr_energy < energy_1 and energy_2 > 0:
                    print("Пик пройден")
                    break
                energy_2 = energy_1
                energy_1 = curr_energy
                step_z = FINE_STEP
            else:
                # Если энергия ниже fine-порога, двигаемся мелким шагом (или можно чуть крупнее)
                step_z = FINE_STEP * 2  # чуть быстрее, пока не войдём в зону пика

            if not right_way_z:
                step_z = -step_z
            self.motor.go_relative(2, step_z)
            time.sleep(0.1)

        if abs(self.wavemeter.get_wavelength() - wavelength) > 0.1:
            tmp_setPoint = self.potokomer.get_setpoint_value()
            self.potokomer.set_setpoint_value(0.0)
            self.bnc.set_state(0)
            self.go_to_wavelength_by_motor(wavelength, energy_limit,
                                        progress_callback=progress_callback,
                                        pause_check_callback=pause_check_callback,
                                        stop_check_callback=stop_check_callback)

            self.potokomer.set_setpoint_value(tmp_setPoint)
            self.bnc.set_state(1)
        return step_z

    def get_spectrum_by_motor(self,
                         thread=None,
                         progress_callback: Optional[Callable[[str], None]] = None,
                         pause_check_callback: Optional[Callable[[], bool]] = None,
                         stop_check_callback: Optional[Callable[[], bool]] = None,
                         **kwargs) -> None:
        wavelength_min = kwargs.get('wavelength_min', 0)
        wavelength_max = kwargs.get('wavelength_max', 0)
        average_count = kwargs.get('average_count', 100)
        wavelength_step = kwargs.get('wavelength_step', 0.0)
        folder = kwargs.get('folder', "data")
        inspect_energy = kwargs.get('inspect_energy', 0)
        first_harmonic_energy = kwargs.get('first_harmonic_energy', 0)
        energy_limit = kwargs.get('energy_limit', 0.00003)

        dropboxFolder = folder
        os.makedirs(dropboxFolder, exist_ok=True)
        if not os.path.isdir(dropboxFolder):
            os.mkdir(dropboxFolder)

        self.oscilloscope.set_acquire_average_mode()
        self.oscilloscope.set_acquire_count(average_count)
        count = self.oscilloscope.get_acquire_count()
        wavelength_cur = wavelength_min
        time.sleep(5)

        file_path = f'{dropboxFolder}\\{wavelength_min}-{wavelength_max}_energy_profile.txt'
        z_step = 0
        with open(file_path, 'w') as res_file:
            while (wavelength_max + 0.01) > wavelength_cur:
                if stop_check_callback and stop_check_callback():
                    print("Спектр по мотору прерван")
                    break
                if thread is not None:
                    pass
                else:
                    if pause_check_callback and pause_check_callback():
                        while pause_check_callback():
                            if stop_check_callback and stop_check_callback():
                                break
                            time.sleep(0.1)
                        if stop_check_callback and stop_check_callback():
                            break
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
                            if stop_check_callback and stop_check_callback():
                                thread.mutex.unlock()
                                break
                            thread.condition.wait(thread.mutex)
                        thread.mutex.unlock()
                        if stop_check_callback and stop_check_callback():
                            break
                        energy_limit *= 0.9
                        self.motor.go_relative(2, -z_step)
                    else:
                        if progress_callback:
                            progress_callback("ПАУЗА: Достигнут диапазон 315 нм. Передвиньте зеркало и нажмите 'Продолжить'.")
                        if pause_check_callback:
                            while pause_check_callback():
                                if stop_check_callback and stop_check_callback():
                                    break
                                time.sleep(0.1)
                            if stop_check_callback and stop_check_callback():
                                break
                        energy_limit *= 0.9
                        self.motor.go_relative(2, -z_step)

                self.oscilloscope.run_acquision()
                time.sleep(0.2)
                try:
                    self.oscilloscope.save_file(f'{dropboxFolder}\\{str(wavelength)[:7]}.txt')
                except Exception as e:
                    print(f"Ошибка при сохранении файла")
                    import traceback
                    traceback.print_exc()
                    raise
                wavelength_str = str(wavelength)[:7].replace('.', ',')
                energy = self.energymeter.get_average_energy(20) * 1000
                if inspect_energy != 0:
                    res_file.write(f'{wavelength_str}\t{energy}\n')
                print('got on ', wavelength)
                z_step = self.go_to_wavelength_by_motor(wavelength_cur, energy_limit,
                                                        progress_callback=progress_callback,
                                                        pause_check_callback=pause_check_callback,
                                                        stop_check_callback=stop_check_callback)
                time.sleep(2)

    def get_energy_profile_by_motor(self, n) -> None:
        file_1 = open(f'spectrum_5\\energy_profile.txt', 'w')
        file = open('spectrum_5\\calibration_file.txt', 'r')
        self.motor.go_home(1)
        self.motor.go_home(2)
        for line in file:
            wave = line.strip().split('\t')[0].replace(',', '.')
            motor_1 = int(line.strip().split('\t')[1])
            motor_2 = int(line.strip().split('\t')[2])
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