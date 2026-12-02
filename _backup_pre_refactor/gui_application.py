from PyQt6.QtWidgets import QMainWindow, QApplication, QMessageBox
from PyQt6 import QtWidgets, uic, QtCore
from PyQt6.QtCore import pyqtSignal, QThread, pyqtSlot
import libraries
import sys
import random
import pyqtgraph as pg
from spectramaker import Spectramaker
from utils.math.data_processor import DataProcessor
import os
from devices.brokhorst_controller import BronkhorstController
from devices.bnc505_controller import BNC505Controller
import time

from threads.workers import ExperimentWorker, SimpleWorker

Design, _ = uic.loadUiType('gui_window.ui')

class MainWindow(QMainWindow, Design):

    def __init__(self):
        super().__init__()
        self.sm = Spectramaker()
        self.bnc505 = BNC505Controller(port='COM22')

        self.setupUi(self)
        self._init_ui_components()
        self._setup_ui()
        self._setup_plots()
        self._connect_signals()

        self.current_oscilloscope_data = None
        self.current_folder_path = None
        self.wavelengths = []
        self.intensities = []

        self.current_worker = None
        self.simple_worker = None

        self.bronkhorst_devices = {}
        self.bronkhorst_threads = []
        self.bronkhorst_timer = QtCore.QTimer(self)
        self.bronkhorst_timer.timeout.connect(self.update_bronkhorst_readings)
        self.bronkhorst_timer.start(1000)

        self.current_blocked_button = None

    def _init_ui_components(self):
        self.wavemeterConnectButton = self.wavemeterConnectButton
        self.energymeterConnectButton = self.energymeterConnectButton
        self.dyeLazerConnectButton = self.dyeLazerConnectButton
        self.oscilloscopeConnectButton = self.oscilloscopeConnectButton
        self.getEnergyProfilePushButton = self.getEnergyProfilePushButton
        self.getSpectrumPushButton = self.getSpectrumPushButton
        self.warningWindowLineEdit = self.warningWindowLineEdit
        self.wavelengthStartSpinBox = self.wavelengthStartSpinBox
        self.wavelengthEndSpinBox = self.wavelengthEndSpinBox
        self.filenameLineEdit = self.filenameLineEdit
        self.folderLineEdit = self.folderLineEdit
        self.refreshRateSpinBox = self.refreshRateSpinBox
        self.wavelengthStepSpinBox = self.wavelengthStepSpinBox
        self.goHomeButton = self.goHomeButton
        self.wavemeterWavelengthLineEdit = self.wavemeterWavelengthLineEdit
        self.wavemeterWavelengthLineEdit_2 = self.wavemeterWavelengthLineEdit_2
        self.calibrationWavelengthLineEdit = self.calibrationWavelengthLineEdit
        self.calibrationWavelengthLineEdit_2 = self.calibrationWavelengthLineEdit_2
        self.recalibrateButton = self.recalibrateButton
        self.goToSpinBoxDye = self.goToSpinBoxDye
        self.goToPushButtonDye = self.goToPushButtonDye
        self.averageCountSpinBox = self.averageCountSpinBox
        self.InspecEnergy = self.InspecEnergy
        self.goToSpinBoxOPO = self.goToSpinBoxOPO
        self.goToPushButtonOPO = self.goToPushButtonOPO
        self.opoLazerConnectButton = self.opoLazerConnectButton
        self.UseDyeLazerRadioButton = self.UseDyeLazerRadioButton
        self.UseOPOLazerRadioButton = self.UseOPOLazerRadioButton
        self.Steps_MotorX = self.Steps_MotorX
        self.Steps_MotorZ = self.Steps_MotorZ
        self.GoSteps_MotorX = self.GoSteps_MotorX
        self.GoSteps_MotorZ = self.GoSteps_MotorZ
        self.FirstHarmonicEnergy = self.FirstHarmonicEnergy
        self.EnergyAccurace = self.EnergyAccurace
        self.FrequencySpinBox = self.FrequencySpinBox
        self.loadOscilloscopeFileButton = self.loadOscilloscopeFileButton
        self.plotFullSpectrumButton = self.plotFullSpectrumButton
        self.leftBoundarySpinBox = self.leftBoundarySpinBox
        self.rightBoundarySpinBox = self.rightBoundarySpinBox
        self.baselineComboBox = self.baselineComboBox

        self.heLine = self.heLine
        self.HeBox = self.HeBox
        self.O2Line = self.O2Line
        self.O2Box = self.O2Box
        self.O2XeHeLine = self.O2XeHeLine
        self.O2XeHeBox = self.O2XeHeBox
        self.HebarLine = self.HebarLine
        self.HebarBox = self.HebarBox

    def _setup_ui(self):
        self.setWindowTitle("Autospectromizer")
        self.show_warning_message('no messages')

        buttons = [
            self.wavemeterConnectButton,
            self.energymeterConnectButton,
            self.dyeLazerConnectButton,
            self.opoLazerConnectButton,
            self.oscilloscopeConnectButton,
            self.bncConnectButton,
            self.Potok
        ]
        for button in buttons:
            button.setStyleSheet("background-color: red;")

        self.Steps_MotorX.setRange(-1000, 1000)
        self.Steps_MotorZ.setRange(-1000, 1000)

        self.leftBoundarySpinBox.setRange(-0.001, 0.001)
        self.leftBoundarySpinBox.setDecimals(9)
        self.leftBoundarySpinBox.setSingleStep(1e-7)

        self.rightBoundarySpinBox.setRange(-0.001, 0.001)
        self.rightBoundarySpinBox.setDecimals(9)
        self.rightBoundarySpinBox.setSingleStep(1e-7)

        self.bncDelaySpinBox.setDecimals(6)
        self.bncDelaySpinBox.setRange(0.0, 1000000.0)
        self.bncDelaySpinBox.setSingleStep(0.1)

        self.bncWidthSpinBox.setDecimals(6)
        self.bncWidthSpinBox.setRange(0.0, 1000000.0)
        self.bncWidthSpinBox.setSingleStep(0.1)

        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.update_global)
        self.setMinimumSize(400, 400)
        self.setMaximumSize(1800, 800)
        self.timer.start(1000)
        self.refreshRateSpinBox.setValue(self.timer.interval())

        self.progressBar = QtWidgets.QProgressBar()
        self.progressBar.setVisible(False)
        self.cancelButton = QtWidgets.QPushButton("Отмена")
        self.cancelButton.clicked.connect(self.cancel_operation)
        self.cancelButton.setVisible(False)

        self.spinboxes_limits_init()
        self.browseFolderButton = QtWidgets.QPushButton("Choose folder...")
        self.browseFolderButton.setMaximumWidth(90)
        self.browseFolderButton.clicked.connect(self._browse_folder)

        parent = self.folderLineEdit.parentWidget()
        layout = parent.layout() if parent else None
        if isinstance(layout, QtWidgets.QFormLayout):
            layout.addRow(self.browseFolderButton)
        elif layout is not None:
            layout.addWidget(self.browseFolderButton)

    def _browse_folder(self):
        start_dir = self.folderLineEdit.text().strip()
        if not start_dir or not os.path.isdir(start_dir):
            start_dir = os.path.join(os.path.expanduser("~"), "Desktop")

        folder = QtWidgets.QFileDialog.getExistingDirectory(
            self, "Choose folder for results", start_dir
        )
        if folder:
            self.folderLineEdit.setText(folder)


    def connect_all_bronkhorst(self):
        devices_config = [
            ('he', 3, self.heLine, self.HeBox),
            ('hebar', 6, self.O2Line, self.O2Box),
            ('o2', 9, self.O2XeHeLine, self.O2XeHeBox),
            ('o2xe', 27, self.HebarLine, self.HebarBox),
        ]
        self.progressBar.setVisible(True)
        self.progressBar.setRange(0, 0)
        self.warningWindowLineEdit.setText("Подключение расходомеров...")
        self.Potok.setEnabled(False)

        def bronkhorst_connect_all():
            controllers = {}
            for key, address, _, _ in devices_config:
                try:
                    ctrl = BronkhorstController('COM12', address)
                    if ctrl.connect():
                        controllers[key] = ctrl
                    else:
                        raise Exception(f"Не удалось подключить {key}")
                except Exception as e:
                    print(f"Ошибка {key}: {e}")
            if not controllers:
                raise Exception("Не удалось подключить ни одного расходомера")
            return controllers

        self.simple_worker = SimpleWorker(bronkhorst_connect_all)
        self.simple_worker.finished.connect(self.on_all_bronkhorst_connected)
        self.simple_worker.error.connect(lambda e: self.on_bronkhorst_error("все", e))
        self.simple_worker.start()

    def on_all_bronkhorst_connected(self, result):
        self.progressBar.setVisible(False)
        self.Potok.setEnabled(True)
        if result:
            self.bronkhorst_devices = result
            self.warningWindowLineEdit.setText("Все расходомеры подключены")
            self.Potok.setStyleSheet("background-color: green;")
            self.update_bronkhorst_readings()
        else:
            self.warningWindowLineEdit.setText("Ошибка подключения расходомеров")
        self.simple_worker = None

    def on_bronkhorst_error(self, device_key, error_msg):
        self.progressBar.setVisible(False)
        self.Potok.setEnabled(True)
        self.warningWindowLineEdit.setText(f"Ошибка {device_key}: {error_msg}")
        self.simple_worker = None

    def update_bronkhorst_readings(self):
        box_map = {
            'he': self.heLine,
            'hebar': self.O2Line,
            'o2': self.O2XeHeLine,
            'o2xe': self.HebarLine,
        }
        for key, device in self.bronkhorst_devices.items():
            if device.is_connected:
                value = device.get_measure_value()
                if value is not None:
                    box = box_map.get(key)
                    if box:
                        box.setText(f"{value:.3f}")

    def set_bronkhorst_setpoint(self, device_key, setpoint_value):
        device = self.bronkhorst_devices.get(device_key)
        if not device or not device.is_connected:
            self.warningWindowLineEdit.setText(f"{device_key} не подключён")
            return

        def setpoint_job():
            if device.set_setpoint_value(setpoint_value):
                return f"Уставка {setpoint_value:.3f} установлена"
            else:
                raise Exception("Ошибка установки уставки")

        thread = SimpleWorker(setpoint_job)
        thread.finished.connect(lambda res: self.warningWindowLineEdit.setText(f"{device_key}: {res}"))
        thread.error.connect(lambda e: self.warningWindowLineEdit.setText(f"{device_key} ошибка: {e}"))

        def cleanup():
            if thread in self.bronkhorst_threads:
                self.bronkhorst_threads.remove(thread)
            thread.deleteLater()

        thread.finished.connect(cleanup)
        thread.error.connect(cleanup)
        thread.start()
        self.bronkhorst_threads.append(thread)


    def _setup_plots(self):
        pg.setConfigOptions(background='w', foreground='k', antialias=True)
        self.oscilloscopePlotWidget.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding,
                                                  QtWidgets.QSizePolicy.Policy.Expanding)
        self.intensityPlotWidget.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding,
                                               QtWidgets.QSizePolicy.Policy.Expanding)

        self.oscilloscopePlot = pg.PlotWidget(self.oscilloscopePlotWidget)
        self.oscilloscopePlot.setLabel('left', 'Amplitude', 'V')
        self.oscilloscopePlot.setLabel('bottom', 'Time', 's')
        self.oscilloscopePlot.showGrid(x=True, y=True, alpha=0.4)
        self.oscilloscopeCurve = self.oscilloscopePlot.plot(
            pen=pg.mkPen("#239400", width=2.9, cosmetic=True)
        )

        self.leftBoundaryLine = pg.InfiniteLine(
            pos=0, angle=90,
            pen=pg.mkPen('#d00000', width=2, style=QtCore.Qt.PenStyle.DashLine),
            movable=True,
        )
        self.rightBoundaryLine = pg.InfiniteLine(
            pos=0, angle=90,
            pen=pg.mkPen('#d00000', width=2, style=QtCore.Qt.PenStyle.DashLine),
            movable=True,
        )
        self.oscilloscopePlot.addItem(self.leftBoundaryLine)
        self.oscilloscopePlot.addItem(self.rightBoundaryLine)

        self.intensityPlot = pg.PlotWidget(self.intensityPlotWidget)
        self.intensityPlot.setLabel('left', 'Intencity', 'a.u.')
        self.intensityPlot.setLabel('bottom', 'Wavelength', 'nm')
        self.intensityPlot.showGrid(x=True, y=True, alpha=0.4)
        self.intensityCurve = self.intensityPlot.plot(
            pen=pg.mkPen('#0b50c8', width=2.2, cosmetic=True),
            symbol='o',
            symbolSize=8,
            symbolPen=pg.mkPen('#0b50c8', width=1.5),
            symbolBrush=pg.mkBrush('#0b50c8'),
        )

        oscilloscope_layout = QtWidgets.QVBoxLayout(self.oscilloscopePlotWidget)
        oscilloscope_layout.addWidget(self.oscilloscopePlot)

        intensity_layout = QtWidgets.QVBoxLayout(self.intensityPlotWidget)
        intensity_layout.addWidget(self.intensityPlot)

    def calculate_integral(self, x, y):
        left_bound = self.leftBoundarySpinBox.value()
        right_bound = self.rightBoundarySpinBox.value()
        baseline_type = self.baselineComboBox.currentText()
        return DataProcessor.calculate_integral_with_bounds(x, y, left_bound, right_bound, baseline_type)

    def update_integration(self):
        if hasattr(self, 'current_x') and hasattr(self, 'current_y'):
            intensity = self.calculate_integral(self.current_x, self.current_y)
            self.plot_baseline_if_needed()
            baseline_type = self.baselineComboBox.currentText()
            self.warningWindowLineEdit.setText(f"Интеграл: {intensity:.6e} (baseline: {baseline_type})")

    def plot_baseline_if_needed(self):
        if hasattr(self, 'baseline_curve'):
            self.oscilloscopePlot.removeItem(self.baseline_curve)
        left_bound = self.leftBoundarySpinBox.value()
        right_bound = self.rightBoundarySpinBox.value()
        baseline_type = self.baselineComboBox.currentText()
        mask = (self.current_x >= left_bound) & (self.current_x <= right_bound)
        x_filtered = self.current_x[mask]
        y_filtered = self.current_y[mask]
        if len(x_filtered) == 0:
            return
        baseline = DataProcessor._calculate_baseline(x_filtered, y_filtered, baseline_type)
        if baseline is not None:
            self.baseline_curve = self.oscilloscopePlot.plot(
                x_filtered, baseline,
                pen=pg.mkPen('r', style=QtCore.Qt.PenStyle.DashLine)
            )

    def load_oscilloscope_file(self):
        try:
            file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
                self, "Выберите файл осциллографа", "", "Text Files (*.txt);;All Files (*)"
            )
            if not file_path:
                return
            x_data, y_data, wavelength = DataProcessor.load_oscilloscope_data(file_path)
            self.current_x = x_data
            self.current_y = y_data
            self.current_oscilloscope_data = (x_data, y_data, wavelength)
            self.current_folder_path = os.path.dirname(file_path)
            self.folderLineEdit.setText(self.current_folder_path)

            self.oscilloscopeCurve.setData(x_data, y_data)
            self.oscilloscopePlot.addItem(self.leftBoundaryLine, ignoreExists=True)
            self.oscilloscopePlot.addItem(self.rightBoundaryLine, ignoreExists=True)

            self.set_auto_plot_bounds(x_data, y_data)
            self.set_smart_integration_bounds(x_data, y_data)

            filename = os.path.basename(file_path)
            self.warningWindowLineEdit.setText(f"Файл загружен: {filename}, λ={wavelength} нм")
        except Exception as e:
            self.warningWindowLineEdit.setText(str(e))

    def set_auto_plot_bounds(self, x_data, y_data):
        x_min, x_max, y_min, y_max = DataProcessor.get_auto_plot_bounds(x_data, y_data)
        self.oscilloscopePlot.setXRange(x_min, x_max, padding=0)
        self.oscilloscopePlot.setYRange(y_min, y_max, padding=0)

    def set_smart_integration_bounds(self, x_data, y_data):
        left_bound, right_bound = DataProcessor.get_smart_integration_bounds(x_data, y_data)
        self.leftBoundarySpinBox.blockSignals(True)
        self.rightBoundarySpinBox.blockSignals(True)
        self.leftBoundarySpinBox.setValue(left_bound)
        self.rightBoundarySpinBox.setValue(right_bound)
        self.leftBoundarySpinBox.blockSignals(False)
        self.rightBoundarySpinBox.blockSignals(False)
        self.leftBoundaryLine.setValue(left_bound)
        self.rightBoundaryLine.setValue(right_bound)

    def on_left_boundary_changed(self, line):
        value = line.value()
        self.leftBoundarySpinBox.blockSignals(True)
        self.leftBoundarySpinBox.setValue(value)
        self.leftBoundarySpinBox.blockSignals(False)
        self.update_integration()

    def on_right_boundary_changed(self, line):
        value = line.value()
        self.rightBoundarySpinBox.blockSignals(True)
        self.rightBoundarySpinBox.setValue(value)
        self.rightBoundarySpinBox.blockSignals(False)
        self.update_integration()

    @pyqtSlot()
    def get_spectrum(self):
        if not self.sm.oscilloscope.is_connected:
            self.warningWindowLineEdit.setText("Осциллограф не подключен!")
            return
        if not self.filenameLineEdit.text():
            self.warningWindowLineEdit.setText("Пустое имя файла!")
            return
        if self.current_worker and self.current_worker.isRunning():
            self.warningWindowLineEdit.setText("Эксперимент уже выполняется")
            return

        folder = self.folderLineEdit.text().strip()
        if not folder:
            folder = QtWidgets.QFileDialog.getExistingDirectory(
                self, "Choose folder for results"
            )
            if not folder:
                self.warningWindowLineEdit.setText("Папка не выбрана!")
                return
            self.folderLineEdit.setText(folder)
        self.getSpectrumPushButton.setEnabled(False)
        self.getEnergyProfilePushButton.setEnabled(False)
        self.progressBar.setVisible(True)
        self.progressBar.setRange(0, 0)
        self.cancelButton.setVisible(True)

        use_opo = self.UseOPOLazerRadioButton.isChecked()
        method_name = "get_spectrum_by_motor" if use_opo else "get_spectrum"
        params = {
            'wavelength_min': self.wavelengthStartSpinBox.value(),
            'wavelength_max': self.wavelengthEndSpinBox.value(),
            'average_count': self.averageCountSpinBox.value(),
            'wavelength_step': self.wavelengthStepSpinBox.value(),
            'folder': folder,
            'inspect_energy': self.InspecEnergy.isChecked(),
            'energy_limit': self.EnergyAccurace.value() / 1000,
        }

        self.current_worker = ExperimentWorker(self.sm, method_name, params)
        self.current_worker.progress.connect(self.warningWindowLineEdit.setText)
        self.current_worker.error.connect(self.on_experiment_error)
        self.current_worker.finished.connect(self.on_experiment_finished)
        self.current_worker.pause_requested.connect(self.on_pause_requested)
        self.current_worker.start()

    @pyqtSlot()
    def get_energy(self):
        if not self.sm.printer.is_connected:
            self.warningWindowLineEdit.setText("Мотор не подключен!")
            return
        if not self.sm.energymeter.is_connected:
            self.warningWindowLineEdit.setText("Энергомер не подключен!")
            return
        if not self.filenameLineEdit.text():
            self.warningWindowLineEdit.setText("Пустое имя файла!")
            return
        if self.current_worker and self.current_worker.isRunning():
            self.warningWindowLineEdit.setText("Эксперимент уже выполняется")
            return
        folder = self.folderLineEdit.text().strip()
        if not folder:
            folder = QtWidgets.QFileDialog.getExistingDirectory(
                self, "Choose folder for results"
            )
            if not folder:
                self.warningWindowLineEdit.setText("Папка не выбрана!")
                return
            self.folderLineEdit.setText(folder)

        self.getEnergyProfilePushButton.setEnabled(False)
        self.getSpectrumPushButton.setEnabled(False)
        self.progressBar.setVisible(True)
        self.progressBar.setRange(0, 0)
        self.cancelButton.setVisible(True)

        use_opo = self.UseOPOLazerRadioButton.isChecked()
        if use_opo:
            method_name = "get_energy_profile_by_motor"
            params = {
                'wavelength_min': self.wavelengthStartSpinBox.value(),
                'wavelength_max': self.wavelengthEndSpinBox.value(),
                'average_count': self.averageCountSpinBox.value(),
                'wavelength_step': self.wavelengthStepSpinBox.value(),
                'folder': folder,
                'first_harmonic_energy': self.FirstHarmonicEnergy.isChecked(),
                'energy_limit': self.EnergyAccurace.value() / 1000,
            }
        else:
            method_name = "get_energy_profile"
            params = {
                'wavelength_min': self.wavelengthStartSpinBox.value(),
                'wavelength_max': self.wavelengthEndSpinBox.value(),
                'average_count': self.averageCountSpinBox.value(),
                'wavelength_step': self.wavelengthStepSpinBox.value(),
                'folder': self.folderLineEdit.text(),
                'first_harmonic_energy': self.FirstHarmonicEnergy.isChecked(),
                'energy_limit': self.EnergyAccurace.value() / 1000,
            }

        self.current_worker = ExperimentWorker(self.sm, method_name, params)
        self.current_worker.progress.connect(self.warningWindowLineEdit.setText)
        self.current_worker.error.connect(self.on_experiment_error)
        self.current_worker.finished.connect(self.on_experiment_finished)
        self.current_worker.start()

    @pyqtSlot()
    def plot_spectrum_from_integration(self):
        try:
            if self.current_folder_path is None:
                folder_path = self.folderLineEdit.text()
                if not folder_path or not os.path.exists(folder_path):
                    self.warningWindowLineEdit.setText("Укажите корректный путь к папке!")
                    return
                self.current_folder_path = folder_path
            if self.current_worker and self.current_worker.isRunning():
                self.warningWindowLineEdit.setText("Обработка файлов уже выполняется")
                return

            left_bound = self.leftBoundarySpinBox.value()
            right_bound = self.rightBoundarySpinBox.value()
            baseline_type = self.baselineComboBox.currentText()
            if left_bound >= right_bound:
                self.warningWindowLineEdit.setText("Левая граница должна быть меньше правой!")
                return

            self.plotFullSpectrumButton.setEnabled(False)
            self.progressBar.setVisible(True)
            self.progressBar.setRange(0, 0)
            self.cancelButton.setVisible(True)

            def process_files():
                return DataProcessor.process_spectrum_files(
                    self.current_folder_path, left_bound, right_bound, baseline_type
                )

            self.current_worker = SimpleWorker(process_files)
            self.current_worker.finished.connect(self.on_spectrum_processed)
            self.current_worker.error.connect(self.on_experiment_error)
            self.current_worker.start()

        except Exception as e:
            self.warningWindowLineEdit.setText(f"Ошибка: {str(e)}")

    def on_pause_requested(self, message):
        reply = QMessageBox.question(
            self, "Пауза", message,
            QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel
        )
        if reply == QMessageBox.StandardButton.Ok:
            if self.current_worker:
                self.current_worker.resume()
        else:
            # Отмена из паузы — останавливаем
            if self.current_worker:
                self.current_worker.stop()
            self.warningWindowLineEdit.setText("Эксперимент прерван пользователем")

    def on_experiment_finished(self):
        self.progressBar.setVisible(False)
        self.cancelButton.setVisible(False)
        self.getSpectrumPushButton.setEnabled(True)
        self.getEnergyProfilePushButton.setEnabled(True)
        self.current_worker = None
        self.warningWindowLineEdit.setText("Эксперимент завершён!")

    def on_spectrum_processed(self, result):
        wavelengths, intensities = result
        self.progressBar.setVisible(False)
        self.plotFullSpectrumButton.setEnabled(True)
        self.cancelButton.setVisible(False)
        self.current_worker = None
        if wavelengths and intensities:
            self.intensityCurve.setData(wavelengths, intensities)
            self.intensityPlot.autoRange()
            self.spectrum_data = (wavelengths, intensities)
            self.warningWindowLineEdit.setText(f"Спектр построен: {len(wavelengths)} точек")
        else:
            self.warningWindowLineEdit.setText("Не удалось обработать файлы!")

    @pyqtSlot(str)
    def on_experiment_error(self, error_message):
        self.progressBar.setVisible(False)
        self.cancelButton.setVisible(False)
        self.getSpectrumPushButton.setEnabled(True)
        self.getEnergyProfilePushButton.setEnabled(True)
        self.current_worker = None
        self.warningWindowLineEdit.setText(f"Ошибка: {error_message}")

    @pyqtSlot()
    def cancel_operation(self):
        if self.current_worker and self.current_worker.isRunning():
            self.current_worker.stop()

        if self.simple_worker and self.simple_worker.isRunning():
            self.simple_worker.terminate()
            self.simple_worker.wait()
            self.simple_worker = None
            if self.current_blocked_button:
                self.current_blocked_button.setEnabled(True)
                self.current_blocked_button = None
            self.plotFullSpectrumButton.setEnabled(True)

        self.progressBar.setVisible(False)
        self.cancelButton.setVisible(False)

    def _run_simple_task(self, target, button, progress_message, success_callback=None):
            if button:
                button.setEnabled(False)
                self.current_blocked_button = button
            self.progressBar.setVisible(True)
            self.progressBar.setRange(0, 0)
            self.cancelButton.setVisible(True)
            self.warningWindowLineEdit.setText(progress_message)
            self.simple_worker = SimpleWorker(target)
            self.simple_worker.finished.connect(lambda res: self._on_simple_finished(res, button, success_callback))
            self.simple_worker.error.connect(lambda e: self._on_simple_error(e, button))
            self.simple_worker.start()

    def _on_simple_finished(self, result, button, success_callback):
        self.current_blocked_button = None
        self.progressBar.setVisible(False)
        self.cancelButton.setVisible(False)
        if button:
            button.setEnabled(True)
        if result:
            self.warningWindowLineEdit.setText(str(result))
        if success_callback:
            success_callback()
        self.simple_worker = None

    def _on_simple_error(self, error_msg, button):
        self.current_blocked_button = None
        self.progressBar.setVisible(False)
        self.cancelButton.setVisible(False)
        if button:
            button.setEnabled(True)
        self.warningWindowLineEdit.setText(f"Ошибка: {error_msg}")
        self.simple_worker = None

    def _connect_signals(self):
        self.wavemeterConnectButton.clicked.connect(
            lambda: self._run_simple_task(
                self._connect_wavemeter,
                self.wavemeterConnectButton,
                "Подключение измерителя длины волны...",
                lambda: self.wavemeterConnectButton.setStyleSheet("background-color: green;")
            )
        )
        self.energymeterConnectButton.clicked.connect(
            lambda: self._run_simple_task(
                self._connect_energymeter,
                self.energymeterConnectButton,
                "Подключение энергомера...",
                lambda: self.energymeterConnectButton.setStyleSheet("background-color: green;")
            )
        )
        self.dyeLazerConnectButton.clicked.connect(
            lambda: self._run_simple_task(
                self._connect_motor,
                self.dyeLazerConnectButton,
                "Подключение мотора...",
                lambda: self.dyeLazerConnectButton.setStyleSheet("background-color: green;")
            )
        )
        self.opoLazerConnectButton.clicked.connect(
            lambda: self._run_simple_task(
                self._connect_motor2,
                self.opoLazerConnectButton,
                "Подключение мотора 2...",
                lambda: self.opoLazerConnectButton.setStyleSheet("background-color: green;")
            )
        )
        self.oscilloscopeConnectButton.clicked.connect(
            lambda: self._run_simple_task(
                self._connect_oscilloscope,
                self.oscilloscopeConnectButton,
                "Подключение осциллографа...",
                lambda: self.oscilloscopeConnectButton.setStyleSheet("background-color: green;")
            )
        )

        self.GoSteps_MotorX.clicked.connect(
            lambda: self._run_simple_task(
                lambda: self._go_motor_x(self.Steps_MotorX.value()),
                self.GoSteps_MotorX,
                "Движение мотором X..."
            )
        )
        self.GoSteps_MotorZ.clicked.connect(
            lambda: self._run_simple_task(
                lambda: self._go_motor_z(self.Steps_MotorZ.value()),
                self.GoSteps_MotorZ,
                "Движение мотором Z..."
            )
        )
        self.goHomeButton.clicked.connect(
            lambda: self._run_simple_task(
                self._go_home,
                self.goHomeButton,
                "Возврат моторов в начальное положение...",
                lambda: self.goHomeButton.setStyleSheet("background-color: green;")
            )
        )
        self.goToPushButtonDye.clicked.connect(
            lambda: self._run_simple_task(
                lambda: self._goto_wavelength(self.goToSpinBoxDye.value()),
                self.goToPushButtonDye,
                "Перемещение на длину волны..."
            )
        )
        self.goToPushButtonOPO.clicked.connect(
            lambda: self._run_simple_task(
                lambda: self._goto_wavelength_by_motor(self.goToSpinBoxOPO.value(),
                                                      self.EnergyAccurace.value() / 1000),
                self.goToPushButtonOPO,
                "Перемещение motor 2..."
            )
        )
        self.recalibrateButton.clicked.connect(
            lambda: self._run_simple_task(
                self._recalibrate,
                self.recalibrateButton,
                "Перекалибровка..."
            )
        )
        self.bncConnectButton.clicked.connect(
            lambda: self._run_simple_task(
                self._connect_bnc,
                self.bncConnectButton,
                "Подключение BNC 505...",
                lambda: self.bncConnectButton.setStyleSheet("background-color: green;")
            )
        )
        self.setBncDelayButton.clicked.connect(self._set_bnc_delay)
        self.setBncWidthButton.clicked.connect(self._set_bnc_width)
        self.bncStateCheckBox.stateChanged.connect(self._set_bnc_state)

        self.Potok.clicked.connect(self.connect_all_bronkhorst)
        self.HeBox.valueChanged.connect(lambda val: self.set_bronkhorst_setpoint('he', val))
        self.O2Box.valueChanged.connect(lambda val: self.set_bronkhorst_setpoint('hebar', val))
        self.O2XeHeBox.valueChanged.connect(lambda val: self.set_bronkhorst_setpoint('o2', val))
        self.HebarBox.valueChanged.connect(lambda val: self.set_bronkhorst_setpoint('o2xe', val))

        self.getSpectrumPushButton.clicked.connect(self.get_spectrum)
        self.getEnergyProfilePushButton.clicked.connect(self.get_energy)
        self.plotFullSpectrumButton.clicked.connect(self.plot_spectrum_from_integration)
        self.loadOscilloscopeFileButton.clicked.connect(self.load_oscilloscope_file)

        self.leftBoundarySpinBox.valueChanged.connect(self.leftBoundaryLine.setValue)
        self.rightBoundarySpinBox.valueChanged.connect(self.rightBoundaryLine.setValue)
        self.leftBoundaryLine.sigPositionChanged.connect(self.on_left_boundary_changed)
        self.rightBoundaryLine.sigPositionChanged.connect(self.on_right_boundary_changed)
        self.leftBoundarySpinBox.valueChanged.connect(self.update_integration)
        self.rightBoundarySpinBox.valueChanged.connect(self.update_integration)
        self.baselineComboBox.currentIndexChanged.connect(self.update_integration)

    def _connect_wavemeter(self):
        self.sm.wavemeter.connect()
        self.sm.wavemeter.is_connected = True
        return "Измеритель длины волны подключен!"

    def _connect_energymeter(self):
        for i in range(6, 15):
            try:
                self.sm.energymeter.connect(i)
                self.sm.energymeter.is_connected = True
                return f"Энергомер подключен на COM{i}!"
            except:
                continue
        raise Exception("Энергомер не подключен!")

    def _connect_motor(self):
        if self.sm.printer.connect():
            self.sm.printer.is_connected = True
            return "Мотор подключен!"
        raise Exception("Мотор не подключен: сбой соединения")

    def _connect_motor2(self):
        self.sm.motor.connect()
        self.sm.motor.is_connected = True
        return "Motor 2 connected!"

    def _connect_oscilloscope(self):
        self.sm.oscilloscope.connect()
        self.sm.oscilloscope.is_connected = True
        return "Осциллограф подключен!"

    def _go_motor_x(self, steps):
        self.sm.printer.go_relative(2, steps)
        return f"Мотор X перемещен на {steps} шагов"

    def _go_motor_z(self, steps):
        self.sm.printer.go_relative(1, steps)
        return f"Мотор Z перемещен на {steps} шагов"

    def _go_home(self):
        if self.UseOPOLazerRadioButton.isChecked():
            self.sm.motor.go_home(1)
            self.sm.motor.go_home(2)
        elif self.UseDyeLazerRadioButton.isChecked():
            self.sm.printer.go_home(1)
            self.sm.printer.go_home(2)
        return "Моторы в начальном положении!"

    def _goto_wavelength(self, wavelength):
        self.sm.go_wavelength(wavelength, True)
        return f"Перемещение на длину волны {wavelength} завершено"

    def _goto_wavelength_by_motor(self, wavelength, energy_limit):
        self.sm.go_to_wavelength_by_motor(wavelength, energy_limit)
        return "Перемещение motor 2 завершено"

    def _recalibrate(self):
        real_text = self.wavemeterWavelengthLineEdit_2.text()
        cal_text = self.calibrationWavelengthLineEdit_2.text()
        if not self.sm.wavemeter.is_connected or not self.sm.motor.is_connected:
            raise Exception("Оборудование не подключено!")
        if real_text in ['under', 'over'] or cal_text == 'no calibration here':
            raise Exception("Некорректные данные для калибровки")
        real_wl = int(float(real_text) * 1000)
        cal_wl = int(float(cal_text) * 1000)
        diff = real_wl - cal_wl
        with open("full_calibration_OPO.txt", 'r') as f:
            lines = f.readlines()
        with open("temp_calibration_OPO.txt", 'w') as f:
            for line in lines:
                parts = line.strip().split('\t')
                wl = (int(float(parts[0].replace(',', '.')) * 1000) + diff) / 1000
                f.write(f"{str(wl)[:7]}\t{parts[1]}\t{parts[2]}\n")
        os.remove('full_calibration_OPO.txt')
        os.rename('temp_calibration_OPO.txt', 'full_calibration_OPO.txt')
        return "Перекалибровка завершена"

    def update_global(self):
        self.pushButton.setText("Random button")
        n = random.random()
        if n < 0.33:
            self.pushButton.setStyleSheet("background-color: green;")
        elif n > 0.66:
            self.pushButton.setStyleSheet("background-color: yellow;")
        else:
            self.pushButton.setStyleSheet("background-color: blue;")
        if self.sm.wavemeter.is_connected:
            wavelength = str(self.sm.wavemeter.get_wavelength(force=True))[:7]
            self.wavemeterWavelengthLineEdit.setText(wavelength)
            self.wavemeterWavelengthLineEdit_2.setText(wavelength)

    @pyqtSlot()
    def change_frequency(self):
        pass

    @pyqtSlot()
    def change_refresh_rate(self):
        self.timer.setInterval(self.refreshRateSpinBox.value())

    @pyqtSlot()
    def show_warning_message(self, message: str):
        self.warningWindowLineEdit.setText(message)
        self.warningWindowLineEdit.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)

    def translate_to_wavelength(self, x: int) -> str:
        if self.UseDyeLazerRadioButton.isChecked():
            fname = "full_calibration.txt"
        elif self.UseOPOLazerRadioButton.isChecked():
            fname = "full_calibration_OPO.txt"
        else:
            return "нет калибровки"
        with open(fname, 'r') as file:
            for line in file:
                motor_1 = int(line.strip().split('\t')[2])
                if motor_1 == x:
                    return line.strip().split('\t')[0].replace(',', '.')
        return "нет калибровки"

    def spinboxes_limits_init(self):
        k = 0
        if self.UseDyeLazerRadioButton.isChecked():
            fname = "full_calibration.txt"
            target_box = self.goToSpinBoxDye
        elif self.UseOPOLazerRadioButton.isChecked():
            fname = "full_calibration_OPO.txt"
            target_box = self.goToSpinBoxOPO
        else:
            return
        with open(fname, 'r') as file:
            for line in file:
                wavelength = float(line.strip().split('\t')[0].replace(',', '.'))
                if k == 0:
                    target_box.setMinimum(wavelength)
                    self.wavelengthStartSpinBox.setMinimum(wavelength)
                    self.wavelengthEndSpinBox.setMinimum(wavelength)
                    k += 1
            target_box.setMaximum(wavelength)
            self.wavelengthStartSpinBox.setMaximum(wavelength)
            self.wavelengthEndSpinBox.setMaximum(wavelength)

    def _connect_bnc(self):
        if self.bnc505.connect():
            return "BNC 505 успешно подключен!"
        raise Exception("Не удалось подключиться к BNC 505")

    def _set_bnc_delay(self):
        if not self.bnc505.is_connected:
            self.warningWindowLineEdit.setText("BNC 505 не подключен!")
            return
        try:
            val_us = self.bncDelaySpinBox.value()
            self.bnc505.set_delay(4, val_us * 1e-6)
            self.warningWindowLineEdit.setText(f"Задержка BNC установлена: {val_us} мкс")
        except Exception as e:
            self.warningWindowLineEdit.setText(f"Ошибка BNC: {e}")

    def _set_bnc_width(self):
        if not self.bnc505.is_connected:
            self.warningWindowLineEdit.setText("BNC 505 не подключен!")
            return
        try:
            val_us = self.bncWidthSpinBox.value()
            self.bnc505.set_width(4, val_us * 1e-6)
            self.warningWindowLineEdit.setText(f"Ширина BNC установлена: {val_us} мкс")
        except Exception as e:
            self.warningWindowLineEdit.setText(f"Ошибка BNC: {e}")

    def _set_bnc_state(self, state):
        if not self.bnc505.is_connected:
            return
        try:
            is_enabled = bool(state)
            self.bnc505.set_state(4, is_enabled)
            status = "ВКЛ" if is_enabled else "ВЫКЛ"
            self.warningWindowLineEdit.setText(f"Канал 4 BNC: {status}")
        except Exception as e:
            self.warningWindowLineEdit.setText(f"Ошибка BNC: {e}")

if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle(QtWidgets.QStyleFactory.create('Fusion'))
    window = MainWindow()
    window.show()
    app.exec()