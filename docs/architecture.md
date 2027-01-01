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

## Mediciones de audio

Prueba local de referencia con CPython 3.12 en Linux y los dos tonos sintéticos de 2,4 s de `tests/test_audio.py`. En el proceso inicial, importar Basic Pitch tomó 1,355 s, construir la primera sesión ONNX 0,060 s e inferir 0,900 s. Recrear la sesión cuatro veces añadió entre 0,025 y 0,069 s por ejecución. Las cinco inferencias con la misma sesión tardaron entre 0,030 y 0,046 s cada una. Estos valores dependen del procesador, las cachés de disco y la entrada. No permiten estimar el tiempo de una grabación por su cantidad de notas.

Por ello se conserva una sesión ONNX por proceso con carga diferida. El editor hace el trabajo en un único hilo auxiliar después de Parar o Importar. En otro proceso, con la nueva implementación y el mismo WAV, la primera transcripción tardó 1,59 s y las siguientes 0,03 s cada una, sin ventana ni captura. La prueba de Windows `test_synthetic_capture_cold_and_warm` imprime el recorrido completo desde Parar en una captura simulada hasta el dibujo en Tk. No hay precarga, envío de grabaciones ni telemetría.

El reloj monotónico separa cierre de captura y WAV temporal (o preparación de archivo), carga del motor, inferencia, cálculo de niveles, espera del hilo gráfico y cuantización con dibujo. Las cifras se redondean a centésimas de segundo. El tiempo de captura en vivo se calcula aparte, dividiendo las muestras recibidas entre la frecuencia de entrada.

Durante la toma se examinan los bloques nuevos cada 60 ms. La barra de RMS de −72 a 0 dBFS tiene subida rápida y caída gradual. Se presentan RMS y pico sin suavizar con suelo de −90 dBFS. La indicación de saturación se activa a −0,1 dBFS. Tras 0,5 s sin bloques se avisa de la ausencia de muestras. El nivel por nota se mide en el intervalo original, antes de cuantizar, promediando canales para estéreo. No se suprimen segmentos de audio. Basta con retener las detecciones crudas y su RMS en memoria para cambiar el umbral sin conservar otra copia de la voz.

La reproducción escribe bloques de hasta 1024 muestras mono en el dispositivo de salida. Cada nota usa una sinusoide con rampas de 5 ms y límites absolutos en muestras para evitar deriva acumulativa. La parada se comprueba entre bloques, por lo que la latencia real también depende del controlador. La prueba automática usa una salida simulada. Comprobar en hardware real la respuesta del medidor, el umbral en una habitación con ruido, el volumen de escucha y la latencia de parada.
