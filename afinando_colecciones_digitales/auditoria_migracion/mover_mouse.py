import pyautogui
import time

# Mueve el mouse 1 píxel a la derecha y regresa cada 60 segundos
try:
    while True:
        pyautogui.moveRel(60, 0)
        pyautogui.moveRel(-60, 0)
        print("Moviendo")
        time.sleep(60)
except KeyboardInterrupt:
    print("Script detenido.")
