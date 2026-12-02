import matplotlib.pyplot as plt
import numpy as np
import re

# Имя файла (измените при необходимости)
filename = "energy_vs_wavelength.txt"

wavelength = []
energy = []

with open(filename, 'r') as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        # Разделяем по любому количеству пробелов/табуляций
        parts = re.split(r'\s+', line)
        if len(parts) != 2:
            print(f"Пропущена строка (не 2 колонки): {line}")
            continue
        # Заменяем запятую на точку в обеих частях
        wl_str = parts[0].replace(',', '.')
        en_str = parts[1].replace(',', '.')
        try:
            wl = float(wl_str)
            en = float(en_str)
            wavelength.append(wl)
            energy.append(en)
        except ValueError as e:
            print(f"Ошибка преобразования в строке: {line} -> {e}")
            continue

# Преобразуем в массивы numpy
wavelength = np.array(wavelength)
energy = np.array(energy)

# Строим график
plt.figure(figsize=(8, 6))
plt.plot(wavelength, energy, 'ro-', markersize=4, linewidth=1.5, label='Energy vs Wavelength')
plt.xlabel('Wavelength (nm)', fontsize=12)
plt.ylabel('Energy (mJ)', fontsize=12)
plt.title('Energy Dependence on Wavelength', fontsize=14)
plt.grid(True, linestyle='--', alpha=0.6)
plt.legend(loc='best')

# Сохраняем с высоким разрешением (300 DPI)
plt.savefig('energy_vs_wavelength.png', dpi=300, bbox_inches='tight')

# Показываем график
plt.show()