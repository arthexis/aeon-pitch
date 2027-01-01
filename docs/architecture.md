# Arquitectura y decisiones de P0

## Plataforma

Tkinter y ttk permiten mantener en Python la interfaz, el procesamiento y las pruebas. Incluyen controles nativos y un lienzo suficiente para revisar una línea melódica. PySide6 sería útil para un editor más complejo, pero aumenta el tamaño de instalación. WinUI requeriría otra pila de desarrollo y un puente al motor. Ninguna de estas dos opciones se instala en P0.

### Python 3.12 y ONNX

El destino de Aeon Pitch es CPython 3.12 x64 con Tk en Windows. El [paquete oficial de Spotify 0.4.0](https://pypi.org/project/basic-pitch/0.4.0/) enumera compatibilidad hasta 3.11. En Windows declara TensorFlow desde Python 3.11 y lo limita a versiones anteriores a 2.15.1. No hay rueda compatible de esa serie para CPython 3.12 x64 en Windows. El extra ONNX por sí solo no elimina el requisito de TensorFlow.

`tools/launch.py` descarga el archivo fuente 0.4.0 de PyPI, comprueba su SHA-256 antes de extraerlo en un directorio temporal y prepara allí la versión local `0.4.0+aeon.onnx.1`. Solo modifica el pyproject de la dependencia, con una nota de modificación. Declara ONNX Runtime obligatorio y acota el requisito predeterminado de TensorFlow a Python 3.11. No modifica el código de inferencia, los pesos, LICENSE ni NOTICE. No se redistribuye la dependencia en el repositorio. La compatibilidad del conjunto se comprueba en Aeon Pitch y no implica soporte oficial de Spotify para 3.12.

El lanzador instala ambos proyectos locales en una misma resolución de pip con las restricciones de `requirements-win.txt`. Una instalación directa con `pip install .` sin preparar la versión local de Basic Pitch no basta. NumPy 1.26.4 y ONNX Runtime 1.21.1 tienen ruedas para 3.12. Resampy 0.4.2 importa pkg_resources, por lo que se conserva setuptools anterior a 81. Las restricciones fijan las versiones de ejecución de Windows, no los entornos de construcción aislados.

La marca de preparación se escribe en `.venv` tras una instalación y un `pip check` satisfactorios. Se calcula sobre el código de la aplicación, el preparador, pyproject y las restricciones. En cada apertura se comprueban la marca, las versiones instaladas y la coherencia de dependencias. Windows CI invoca el batch desde fuera de la carpeta, prueba un fallo de preparación, el arranque limpio y la reutilización con el índice de pip desactivado. Después ejecuta la suite contra el paquete instalado, incluidas las pruebas Tk y la CLI con audio sintético.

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

Una prueba de tonos confirma el recorrido técnico y no estima precisión de transcripción vocal. Antes de distribuir hay que evaluar errores de octava, respiraciones y cambios de tempo con material propio autorizado, revisar las licencias del paquete final.
