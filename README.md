# Aeon Pitch

Convierte un tarareo propio o una grabación local en una partitura editable de una sola voz. La aplicación de escritorio y la CLI comparten el mismo motor. El editor está en español.

**Estado P0 · prototipo desde código fuente.** Destino inicial Windows x64 con Python 3.10. Se han probado en Linux la inferencia ONNX con señales sintéticas y las exportaciones. Falta validar en Windows con micrófono físico y tarareos reales. No hay instalador ni servicio de red.

## Arranque en PowerShell

Usa CPython 3.10 x64 con Tcl/Tk y el lanzador `py`. Desde la raíz del proyecto, crea un entorno exclusivo. La primera instalación requiere Internet para obtener los paquetes.

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -c requirements-win.txt -e .
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\aeon-pitch.exe
```

Si el modelo ONNX no carga por una DLL ausente, revisa el [entorno de ejecución Visual C++ de Microsoft](https://onnxruntime.ai/docs/install/). Si falla la captura, comprueba el dispositivo de entrada predeterminado y los permisos de micrófono de Windows para aplicaciones de escritorio. La importación funciona sin acceso al micrófono.

## Primera toma

1. Ajusta el tempo en negras por minuto, el compás y la rejilla. Pulsa **Ajustar** para aplicar los tres campos. Puedes repetirlo después de transcribir.
2. Pulsa **Grabar**, tararea una frase propia y pulsa **Parar**. También puedes elegir **Importar WAV / FLAC**. Usa una voz sin acompañamiento, hasta 60 segundos, mono o estéreo, máximo 96 kHz. La grabación se detiene a los 60 segundos.
3. Selecciona una nota en la tabla o el pentagrama. Escribe la altura (por ejemplo C4, F#4 o MIDI 60), el inicio desde cero y la duración en pasos de rejilla. Con 1/8, dos pasos duran una negra. Pulsa **Corregir**. **Añadir** inserta una nota en un hueco. **Silenciar** borra la seleccionada y deja su tiempo libre. Los huecos y el final del último compás se muestran como silencios.
4. Exporta **MIDI** para reproducir en un secuenciador o **MusicXML** para continuar en un editor de partituras. La sesión solo existe en memoria. Guarda antes de cerrar o importar otra toma.

El ritmo se obtiene de los ataques y finales detectados. El tempo y el compás se introducen a mano. La rejilla se alinea con el comienzo del archivo. Cambiarla recalcula la vista a partir de los tiempos en segundos. Si dos ataques caen en el mismo paso se muestra el más intenso. El aviso indica cuántos quedan ocultos y solo se exportan las notas visibles. Antes de editar, prueba una rejilla más fina. Si aceptas consolidar la vista, **Deshacer** recupera los eventos anteriores con sus tiempos y amplitudes originales, manteniendo la rejilla actual. El historial conserva hasta 50 ediciones en memoria y se vacía al aceptar una toma nueva con notas o cerrar la aplicación. El pentagrama es una vista orientativa en clave de sol, con sostenidos y etiquetas de octava. Las alturas extremas se muestran como texto. No hay reconocimiento de tonalidad, acordes, tresillos ni reproducción interna.

## CLI y pruebas

```powershell
.\.venv\Scripts\aeon-pitch.exe .\toma.wav --bpm 96 --meter 3/4 --grid 8 --output .\idea
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

La CLI crea `idea.mid` e `idea.musicxml`. Rechaza salidas existentes, audio sin notas o rutas incompatibles. Sin argumentos abre el editor. Prueba con 30–240 BPM, compases 2/4, 3/4, 4/4 o 6/8 y rejillas 4, 8 o 16. La suite genera dos tonos de calibración sin descargar música. Las pruebas de Tk necesitan escritorio. El flujo de GitHub Actions se limita a pull requests de Windows y no publica artefactos.

## Datos y licencia

Solo **Grabar** abre el micrófono. La captura se conserva en RAM y pasa por un WAV temporal local durante el análisis. Al terminar o si falla la inferencia, el programa elimina el directorio temporal. Una terminación abrupta del proceso puede dejarlo en disco. La aplicación no sube el audio ni contiene telemetría. Usa archivos locales fuera de carpetas sincronizadas si quieres evitar la sincronización del sistema. El motor puede imprimir la ruta local en la consola. No compartas registros sin revisarlos.

Código de Aeon Pitch bajo [Apache-2.0](LICENSE). Usa [Spotify Basic Pitch 0.4.0](https://pypi.org/project/basic-pitch/0.4.0/) como dependencia, con su [licencia Apache-2.0](https://github.com/spotify/basic-pitch/blob/main/LICENSE). No se redistribuyen el modelo, las librerías, grabaciones ni instaladores en este repositorio. Consulta [arquitectura, restricciones y validación](docs/architecture.md).

Consulta la [prueba de cuantización y la lista de verificación de micrófono](docs/quantization-check.md).
