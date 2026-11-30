import csv
import threading
from datetime import datetime
from pathlib import Path

from servidor_clima import CIUDADES, ServidorCaido, consultar_clima

INTERVALO_SEGUNDOS = 10

CARPETA_LECTURAS = Path(__file__).resolve().parent / 'lecturas'
ARCHIVO_CSV = CARPETA_LECTURAS / ('lecturas_' + datetime.now().strftime('%Y%m%d') + '.csv')

candado = threading.Lock()


def contar_filas_existentes():  # si ya corrió hoy, parte de las filas del CSV
    if not ARCHIVO_CSV.exists():
        return 0
    with open(ARCHIVO_CSV, newline='', encoding='utf-8') as archivo:
        return max(sum(1 for _ in csv.reader(archivo)) - 1, 0)


contadores = {'lecturas': contar_filas_existentes(), 'fallas': 0}


def guardar_en_csv(lectura, origen):
    CARPETA_LECTURAS.mkdir(exist_ok=True)
    with open(ARCHIVO_CSV, 'a', newline='', encoding='utf-8') as archivo:
        escritor = csv.writer(archivo)
        if archivo.tell() == 0:  # archivo vacío: falta el encabezado
            escritor.writerow(['hora', 'ciudad', 'temperatura', 'humedad', 'origen'])
        escritor.writerow(list(lectura.values()) + [origen])


def consultar_y_registrar(ciudad, prefijo, origen):
    try:
        lectura = consultar_clima(ciudad)  # lo lento va FUERA del candado
    except ServidorCaido as error:
        with candado:
            contadores['fallas'] += 1
        print(prefijo, 'FALLA:', error)
        return
    with candado:  # un solo Lock para el CSV y los contadores
        guardar_en_csv(lectura, origen)
        contadores['lecturas'] += 1
    print(prefijo, '%s %s: %s °C, %s %%' % (
        lectura['hora'], lectura['ciudad'], lectura['temperatura'], lectura['humedad']))


class HiloMonitor(threading.Thread):

    def __init__(self):
        super().__init__(name='hilo_monitor', daemon=True)
        self.evento_parar = threading.Event()

    def run(self):
        vuelta = 0
        while not self.evento_parar.is_set():
            consultar_y_registrar(CIUDADES[vuelta % len(CIUDADES)], '[monitor]', 'automática')
            vuelta += 1
            self.evento_parar.wait(INTERVALO_SEGUNDOS)
        print('[monitor] Hilo detenido.')

    def detener(self):
        self.evento_parar.set()


def main():
    print('Estación del clima. Ciudades: ' + ', '.join(CIUDADES) + '\n'
          'Escriba una ciudad para consultarla ya, "estado" para ver los contadores o "salir".')
    por_nombre = {ciudad.lower(): ciudad for ciudad in CIUDADES}
    monitor = HiloMonitor()
    monitor.start()

    try:
        while True:
            comando = input('> ').strip().lower()
            if comando == 'salir':
                break
            elif comando == 'estado':
                with candado:
                    print('Lecturas: %d · Fallas: %d' % (contadores['lecturas'], contadores['fallas']))
            elif comando in por_nombre:
                ciudad = por_nombre[comando]
                print('[manual] Consultando ' + ciudad + '…')
                threading.Thread(name='manual_' + ciudad, target=consultar_y_registrar,
                                 args=(ciudad, '[manual]', 'manual'), daemon=True).start()
            else:
                print('Comando no reconocido.')
    except (EOFError, KeyboardInterrupt):  # Ctrl+C o Ctrl+D también cierran limpio
        print()

    monitor.detener()
    monitor.join(timeout=2)
    print('Programa terminado.')


if __name__ == '__main__':
    main()