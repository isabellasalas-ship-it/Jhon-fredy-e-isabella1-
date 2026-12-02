import csv
import threading
from datetime import datetime
from pathlib import Path

import servidor_clima

INTERVALO_SEGUNDOS = 10

CARPETA_LECTURAS = Path(__file__).resolve().parent / "lecturas"

candado = threading.Lock()
contadores = {"lecturas": 0, "fallas": 0}

def guardar_lectura(dato, origen):
    """Guarda una lectura en el CSV y actualiza contadores. Siempre con candado."""
    hoy = datetime.now().strftime("%Y%m%d")
    CARPETA_LECTURAS.mkdir(exist_ok=True)
    archivo_csv = CARPETA_LECTURAS / f"lecturas_{hoy}.csv"
    existe = archivo_csv.exists()

    with candado:
        with open(archivo_csv, "a", newline="", encoding="utf-8") as archivo:
            escritor = csv.DictWriter(
                archivo,
                fieldnames=["hora", "ciudad", "temperatura", "humedad", "origen"]
            )
            if not existe:
                escritor.writeheader()
            escritor.writerow({
                "hora": dato["hora"],
                "ciudad": dato["ciudad"],
                "temperatura": dato["temperatura"],
                "humedad": dato["humedad"],
                "origen": origen,
            })
        contadores["lecturas"] += 1

def registrar_falla(error, prefijo):
    with candado:
        contadores["fallas"] += 1
    print(f"[{prefijo}] FALLA: {error}")

class HiloMonitor(threading.Thread):
    def __init__(self, evento_parar):
        super().__init__(name="hilo_monitor", daemon=True)
        self.evento_parar = evento_parar

    def run(self):
        indice = 0
        while not self.evento_parar.is_set():
            ciudad = servidor_clima.CIUDADES[indice]
            indice = (indice + 1) % len(servidor_clima.CIUDADES)

            try:
                dato = servidor_clima.consultar_clima(ciudad)
            except servidor_clima.ServidorCaido as error:
                registrar_falla(error, "monitor")
            else:
                guardar_lectura(dato, "automatica")
                print(f"[monitor] {dato['hora']} {dato['ciudad']}: {dato['temperatura']} °C, {dato['humedad']} %")

            # Espera con wait, NO con sleep, para que 'salir' lo despierte de inmediato
            self.evento_parar.wait(INTERVALO_SEGUNDOS)

        print("[monitor] Hilo detenido.")

def consulta_manual(ciudad):
    try:
        dato = servidor_clima.consultar_clima(ciudad)
    except servidor_clima.ServidorCaido as error:
        registrar_falla(error, "manual")
    else:
        guardar_lectura(dato, "manual")
        print(f"[manual] {dato['hora']} {dato['ciudad']}: {dato['temperatura']} °C, {dato['humedad']} %")

def main():
    print("Estación del clima. Ciudades: " + ", ".join(servidor_clima.CIUDADES))
    print('Escriba una ciudad para consultarla ya, "estado" para ver los contadores o "salir".')

    evento_parar = threading.Event()
    monitor = HiloMonitor(evento_parar)
    monitor.start()

    while True:
        comando = input("> ").strip()

        if comando == "salir":
            evento_parar.set()
            monitor.join(timeout=2)
            print("Programa terminado.")
            break

        elif comando == "estado":
            with candado:
                print(f"Lecturas: {contadores['lecturas']} · Fallas: {contadores['fallas']}")

        elif comando in servidor_clima.CIUDADES:
            print(f"[manual] Consultando {comando}…")
            # Hilo nuevo por cada consulta manual, SIN join para no bloquear
            hilo = threading.Thread(target=consulta_manual, args=(comando,), daemon=True)
            hilo.start()

        else:
            print("Comando no reconocido.")

if __name__ == "__main__":
    main()