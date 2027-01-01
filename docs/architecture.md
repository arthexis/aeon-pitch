# Arquitectura y decisiones de P0

## Plataforma

Tkinter y ttk permiten mantener en Python la interfaz, el procesamiento y las pruebas. Incluyen controles nativos y un lienzo suficiente para revisar una línea melódica. PySide6 sería útil para un editor más complejo, pero aumenta el tamaño de instalación. WinUI requeriría otra pila de desarrollo y un puente al motor. Ninguna de estas dos opciones se instala en P0.

La [distribución Basic Pitch 0.4.0](https://pypi.org/pypi/basic-pitch/0.4.0/json) declara ONNX Runtime para Windows con Python anterior a 3.11. A partir de 3.11 solicita TensorFlow anterior a 2.15.1 fuera de macOS. Elegimos CPython 3.10 x64 en un entorno exclusivo para validar ONNX sin TensorFlow. Esta versión de Python es una restricción temporal del prototipo. Antes de distribuir, migrar a una versión mantenida de Python y revisar el empaquetado de la inferencia.

El modelo ONNX se incluye en el paquete de Basic Pitch y se elige de manera explícita en cada plataforma. En Linux el paquete también instala TFLite. Sus avisos sobre CoreML o TensorFlow ausentes son esperables. NumPy 1.26.4 evita conflictos binarios con componentes antiguos. Resampy 0.4.2 importa pkg_resources, por lo que se limita setuptools. Mido y SoundFile ya son dependencias transitivas y se declaran porque se usan directamente. Sounddevice proporciona la captura de audio. En Windows sus ruedas incluyen PortAudio. El archivo de restricciones de Windows fija versiones de ejecución, no hashes ni herramientas de compilación aislada. Para regenerarlo desde un entorno con uv se usó

```
uv pip compile pyproject.toml --python-version 3.10 --python-platform windows --exclude-newer 2026-02-01 --no-header --no-annotate -o requirements-win.txt
```

## Flujo de datos

- **audio.py** abre un InputStream mono de la entrada predeterminada bajo petición. La devolución de llamada limita la cantidad de muestras. Al parar se cierra el dispositivo antes de crear el WAV. Los errores de captura se muestran sin iniciar un nuevo intento automático. Las importaciones se comprueban con SoundFile. La inferencia se ejecuta una vez por toma, en una tarea de fondo en la aplicación gráfica.
- **score.py** recibe eventos en segundos y amplitud. Redondea ambos extremos a la rejilla, garantiza un paso mínimo y conserva el evento más intenso de cada inicio. Corta una nota si llega el ataque siguiente. Es una heurística monofónica y puede confundir armónicos, vibrato o ruido con otra nota. Los pasos se expresan internamente en semicorcheas. La edición rechaza solapamientos y limita la línea a diez minutos. La altura editable va de MIDI 12 a 127.
- **staff.py** y **export.py** consumen la misma secuencia. La notación divide eventos en figuras binarias, liga fragmentos y completa compases con silencios. El MIDI tipo 0 conserva una sola nota continua por evento a 480 pulsos por negra y velocidad fija. No preserva glissandi ni prolonga la pista con el relleno final de la partitura.
- **ui.py** mantiene la sesión en RAM. El hilo de Tk consulta los resultados sin ejecutar la inferencia en el hilo gráfico. La CLI comparte el flujo, sin cargar la interfaz al recibir un archivo.

## Verificación pendiente de escritorio

1. En Windows x64 limpio, seguir el README y ejecutar la suite. Confirmar que se ejecutan también las pruebas de ventana, incluidos el aviso de colisión y Deshacer. Comprobar que el indicador de micrófono permanece apagado al iniciar y al importar.
2. Con permiso del usuario, grabar una frase propia con una pausa. Comprobar Parar, el límite automático y el cierre durante una grabación. Repetir con permiso denegado y verificar que sigue disponible la importación.
3. Cambiar una altura y una duración, añadir otra nota, silenciarla y alternar entre 3/4 y 6/8. Exportar y abrir ambos archivos en programas independientes. Revisar silencios, ligaduras, tempo y compases.
4. Repetir sin conexión una vez instaladas las dependencias. Verificar la limpieza del WAV temporal tras éxito y error. No adjuntar grabaciones ni rutas personales a incidencias.

Una prueba de tonos confirma el recorrido técnico y no estima precisión de transcripción vocal. Antes de distribuir hay que evaluar errores de octava, respiraciones y cambios de tempo con material propio autorizado, revisar las licencias del paquete final y resolver la actualización de Python.
