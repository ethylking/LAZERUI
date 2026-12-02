import pyvisa
import pyvisa.constants
import time

def test_bnc505_perfect(port='COM22'):
    rm = pyvisa.ResourceManager('@py')
    visa_addr = f'ASRL{port.replace("COM", "")}::INSTR'

    print(f"Подключение к {port}...")
    inst = rm.open_resource(visa_addr)
    inst.baud_rate = 9600
    inst.timeout = 1000
    inst.read_termination = '\r\n'
    inst.write_termination = '\r\n'

    # --- 1. ОТКЛЮЧАЕМ ЭХО (Echo OFF) ---
    print("Отключение эха...")
    # Пробуем разные команды отключения эха, которые используются в BNC
    for echo_cmd in [':SYST:COMM:ECHO OFF', ':SYST:ECHO OFF', 'ECHO 0']:
        try:
            inst.write(echo_cmd)
            time.sleep(0.1)
            inst.read() # Вычитываем эхо от самой этой команды, если оно есть
        except pyvisa.errors.VisaIOError:
            pass # Если таймаут, значит эхо уже отключилось

    # Очищаем буферы перед началом
    inst.flush(pyvisa.constants.VI_READ_BUF_DISCARD | pyvisa.constants.VI_WRITE_BUF_DISCARD)

    # --- 2. УМНАЯ ФУНКЦИЯ ЧТЕНИЯ ---
    def query_smart(cmd):
        inst.write(cmd)
        time.sleep(0.15) # Даем прибору время ответить
        
        responses = []
        try:
            # Читаем всё, что есть в буфере
            while inst.bytes_in_buffer > 0:
                responses.append(inst.read().strip())
        except pyvisa.errors.VisaIOError:
            pass
        
        # Отфильтровываем эхо (если оно вдруг осталось)
        clean_responses = [r for r in responses if r and r.lower() != cmd.lower()]
        
        if clean_responses:
            return clean_responses[0]
        elif responses:
            return "<ТОЛЬКО ЭХО>"
        else:
            return "<НЕТ ОТВЕТА>"

    # --- 3. ТЕСТИРУЕМ ПАРАМЕТРЫ ---
    print("\n[1] Проверка связи:")
    print(f"  *IDN? -> {query_smart('*IDN?')}")

    print("\n[2] Чтение параметров канала 1 (T1):")
    cmds = [':PULS1:STAT?', ':PULS1:WIDT?', ':PULS1:DEL?', ':PULS1:POL?']
    for cmd in cmds:
        print(f"  {cmd:<15} -> {query_smart(cmd)}")

    # --- 4. ТЕСТ ЗАПИСИ ---
    print("\n[3] Тест записи (устанавливаем задержку 2.5 мкс):")
    print(f"  Старая задержка: {query_smart(':PULS1:DEL?')}")
    
    # Устанавливаем новое значение (без знака вопроса)
    inst.write(':PULS1:DEL 2.5e-6')
    time.sleep(0.2)
    
    print(f"  Новая задержка:  {query_smart(':PULS1:DEL?')}")

    # --- 5. БЛОКИРОВКА КНОПОК ---
    print("\n[4] Блокировка кнопок (Remote Mode):")
    inst.write(':SYST:REM')
    time.sleep(0.1)
    print("  Команда ':SYST:REM' отправлена. Проверьте кнопки на приборе.")

    inst.close()

if __name__ == '__main__':
    test_bnc505_perfect('COM22')