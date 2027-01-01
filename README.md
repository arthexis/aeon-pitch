# Aeon Pitch

Convierte un tarareo propio o una grabación local en una partitura editable de una sola voz. La aplicación de escritorio y la CLI comparten el mismo motor. El editor está en español.

## Windows · doble clic

Con **CPython 3.12 x64** instalado con Tcl/Tk, extrae el proyecto completo en una carpeta donde puedas escribir. Haz doble clic en **AeonPitch.bat**. Si Windows oculta las extensiones, busca el archivo por lotes AeonPitch en la raíz. Repite ese mismo doble clic para volver a abrir la aplicación.

La primera vez necesita Internet y puede tardar unos minutos. La consola muestra el progreso mientras crea `.venv` en esta carpeta e instala el proyecto y sus dependencias. Las siguientes aperturas comprueban las versiones y reutilizan el entorno sin descargar nada si sigue intacto. Los cambios de código o dependencias pueden requerir conexión de nuevo.

El lanzador no instala Python ni pide privilegios de administrador. Busca CPython 3.12 x64 mediante `py -3.12` o `python` en PATH. Si ya hay una `.venv` incompatible, cierra el programa y renombra esa carpeta para conservarla antes de volver a abrir. Si falla la preparación, lee el mensaje de la consola, comprueba la conexión y vuelve a intentarlo. El modo opcional `AeonPitch.bat --check` prepara y comprueba el entorno sin abrir la ventana.

Es un prototipo desde código fuente. El micrófono solo se activa al pulsar **Grabar**. La precisión con tarareos y ruido varía según el equipo y el ambiente. Puedes importar un archivo sin micrófono.

Si el modelo ONNX no carga por una DLL ausente, revisa el [entorno de ejecución Visual C++ de Microsoft](https://onnxruntime.ai/docs/install/). Si falla la captura, comprueba el dispositivo de entrada predeterminado y los permisos de micrófono de Windows para aplicaciones de escritorio. La importación funciona sin acceso al micrófono.

## Primera toma

1. Ajusta el tempo en negras por minuto, el compás y la rejilla. Pulsa **Ajustar** para aplicar los tres campos. Puedes repetirlo después de transcribir.
2. Pulsa **Grabar**, tararea una frase propia y pulsa **Parar**. También puedes elegir **Importar WAV / FLAC**. Usa una voz sin acompañamiento, hasta 60 segundos, mono o estéreo, máximo 96 kHz. La grabación se detiene a los 60 segundos.
3. Selecciona una nota en la tabla o el pentagrama. Escribe la altura (por ejemplo C4, F#4 o MIDI 60), el inicio desde cero y la duración en pasos de rejilla. Con 1/8, dos pasos duran una negra. Pulsa **Corregir**. **Añadir** inserta una nota en un hueco. **Silenciar** borra la seleccionada y deja su tiempo libre. Los huecos y el final del último compás se muestran como silencios.
4. Pulsa **Oír nota** para escuchar la selección sin esperar el silencio inicial, o **Reproducir todo** para escuchar las notas visibles con sus duraciones y pausas al tempo aplicado. **Detener** interrumpe la salida. Se sintetizan tonos locales a partir de la partitura, sin reproducir la voz.
5. Exporta **MIDI** para reproducir en un secuenciador o **MusicXML** para continuar en un editor de partituras. La sesión solo existe en memoria. Guarda antes de cerrar o importar otra toma.

El ritmo se obtiene de los ataques y finales detectados. El tempo y el compás se introducen a mano. La rejilla se alinea con el comienzo del archivo. Cambiarla recalcula la vista a partir de los tiempos en segundos. Si dos ataques caen en el mismo paso se muestra el más intenso. El aviso indica cuántos quedan ocultos y solo se exportan las notas visibles. Antes de editar, prueba una rejilla más fina. Si aceptas consolidar la vista, **Deshacer** recupera los eventos anteriores con sus tiempos y amplitudes originales, manteniendo la rejilla actual. El historial conserva hasta 50 ediciones en memoria y se vacía al aceptar una toma nueva con notas o cerrar la aplicación. El pentagrama es una vista orientativa en clave de sol, con sostenidos y etiquetas de octava. Las alturas extremas se muestran como texto. No hay reconocimiento de tonalidad, acordes ni tresillos.

## Nivel de entrada y ruido

La barra de volumen sigue el RMS de la señal y decae al bajar la voz. El pico numérico permite detectar transitorios. Ambos usan dBFS, donde 0 es el máximo digital. La otra barra muestra segundos y muestras recibidas hasta 60 s. **Silencio** indica muestras casi nulas. **Sin muestras** significa que no llegan datos, sin diagnosticar una desconexión.

El control **Umbral RMS** empieza en **Sin filtro**. Para calibrarlo, deja un instante de silencio al grabar y compara el RMS del ambiente con el de tu tarareo más suave. Si el fondo ronda −55 dBFS y la voz suave −35, prueba −50. Un valor más cercano a cero descarta más detecciones. Baja el umbral si faltan notas.

El filtro compara la energía media de cada intervalo detectado con ese límite. No cambia la ganancia, la confianza de Basic Pitch ni la grabación. Puede ocultar notas débiles y dejar pasar ruidos fuertes. La aplicación conserva las detecciones originales y sus niveles en memoria para recalcular sin volver a grabar. **Toma original** quita el filtro y restaura las detecciones. Se pide confirmación para reemplazar ediciones y se puede deshacer.

**Ver en 1/16** vuelve a cuantizar sin borrar detecciones. Si quedan ataques en el mismo paso, el aviso muestra su cantidad y la rejilla. La exportación y la reproducción usan la misma lista visible. Si ya consolidaste una edición, utiliza Deshacer o Toma original antes de afinar la rejilla.

Al parar se indica la fase en curso y el tiempo transcurrido. La primera toma carga el modelo local, las siguientes lo reutilizan. Consulta [mediciones y límites](docs/architecture.md#mediciones-de-audio).

## CLI y pruebas

```powershell
.\.venv\Scripts\aeon-pitch.exe .\toma.wav --bpm 96 --meter 3/4 --grid 8 --output .\idea
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

La CLI crea `idea.mid` e `idea.musicxml`. Rechaza salidas existentes, audio sin notas o rutas incompatibles. Sin argumentos abre el editor. Prueba con 30–240 BPM, compases 2/4, 3/4, 4/4 o 6/8 y rejillas 4, 8 o 16. La suite genera dos tonos de calibración sin descargar música. Las pruebas de Tk necesitan escritorio. El flujo de GitHub Actions se limita a pull requests de Windows y no publica artefactos.

## Datos y licencia

Solo **Grabar** abre el micrófono. La captura se conserva en RAM y pasa por un WAV temporal local durante el análisis. Al terminar o si falla la inferencia, el programa elimina el directorio temporal. Una terminación abrupta del proceso puede dejarlo en disco. La aplicación no sube el audio ni contiene telemetría. Usa archivos locales fuera de carpetas sincronizadas si quieres evitar la sincronización del sistema. El motor puede imprimir la ruta local en la consola. No compartas registros sin revisarlos.

Código de Aeon Pitch bajo [Apache-2.0](LICENSE). Usa una adaptación local de los metadatos de [Spotify Basic Pitch 0.4.0](https://pypi.org/project/basic-pitch/0.4.0/) como dependencia, con su [licencia Apache-2.0](https://github.com/spotify/basic-pitch/blob/main/LICENSE). No se redistribuyen el modelo, las librerías, grabaciones ni instaladores en este repositorio. Consulta [arquitectura, restricciones y validación](docs/architecture.md).

Consulta la [prueba de cuantización y la lista de verificación de micrófono](docs/quantization-check.md).
