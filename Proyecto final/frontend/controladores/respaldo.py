import json
import threading
from datetime import datetime
from pathlib import Path

from controladores.comunicacion import Comunicacion, ErrorComunicacion

INTERVALO_RESPALDO_MINUTOS = 10

CARPETA_RESPALDOS = Path(__file__).resolve().parent.parent / 'backups'


class HiloRespaldo(threading.Thread):

    def __init__(self):
        super().__init__(name='hilo_respaldo', daemon=True)
        self.comunicacion = Comunicacion()
        self.evento_parar = threading.Event()

    def run(self):
        while not self.evento_parar.is_set():
            self.respaldar()
            self.evento_parar.wait(INTERVALO_RESPALDO_MINUTOS * 10)
        print('[respaldo] Hilo detenido.')

    def respaldar(self):
        datos = self.obtener_datos()
        if datos is None:
            return
        self.guardar_archivo(datos)

    def obtener_datos(self):
        try:
            return {
                'copia_hecha_el': datetime.now().isoformat(timespec='seconds'),
                'productos': self.comunicacion.listar('productos'),
                'ventas': self.comunicacion.listar('ventas'),
                'detalles': self.comunicacion.listar('detalles'),
            }
        except ErrorComunicacion as error:
            print('[respaldo] No se pudo hacer la copia:', error)
            return None

    def guardar_archivo(self, datos):
        CARPETA_RESPALDOS.mkdir(exist_ok=True)
        nombre = 'backup_' + datetime.now().strftime('%Y%m%d_%H%M%S') + '.json'
        with open(CARPETA_RESPALDOS / nombre, 'w', encoding='utf-8') as archivo:
            json.dump(datos, archivo, indent=4, ensure_ascii=False)
        print('[respaldo] Copia guardada en', nombre)

    def detener(self):
        self.evento_parar.set()
