# Revisor de Equipo — Triaje Inicial de Seguridad para Windows 11

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/UI-PySide6%20(Qt6%20Fluent)-41CD52?logo=qt&logoColor=white)
![Platform](https://img.shields.io/badge/Windows-11%20x64%20Portable-0078D4?logo=windows&logoColor=white)

Aplicación de escritorio **portable** con interfaz gráfica moderna para **Windows 11**, diseñada para realizar **triaje inicial de seguridad (*live response*)** y detectar software, persistencia, artefactos de ejecución o conexiones de red sospechosas a partir de una fecha configurable.

> **⚠️ AVISO DE TRIAJE RÁPIDO / LIVE RESPONSE**  
> Esta herramienta ejecuta una inspección en vivo del sistema para evaluación rápida de incidentes. **No sustituye una adquisición forense formal**: cuando se requiera evidencia con validez pericial, debe realizarse una imagen bit a bit de disco, captura de memoria RAM y análisis *offline*.

---

## Descarga directa (llegar y usar)

No necesitas instalar Python ni dependencias para usar la aplicación en Windows 11 (x64):

1. Descarga **`RevisorEquipo.exe`** (y opcionalmente **`SHA256SUMS.txt`**) desde la última versión publicada en GitHub Releases:  
   👉 **[Descargar última versión (Releases)](https://github.com/educhile1/revisorequipo/releases/latest)**
2. Copia `RevisorEquipo.exe` a una carpeta local o directamente a una **unidad USB externa** para llevarlo contigo entre equipos.
3. Haz doble clic en **`RevisorEquipo.exe`** (o **Ejecutar como administrador** para acceder también a `Security 1102`, `C:\Windows\Prefetch` y rutas de procesos `SYSTEM`).

*(Opcional) Verifica la integridad del binario en PowerShell:*
```powershell
Get-FileHash .\RevisorEquipo.exe -Algorithm SHA256
```

---

## Características principales

### Interfaz y usabilidad
- **Estilo Windows 11 Fluent** con alternancia entre **Tema Oscuro** y **Tema Claro**.
- **Selector de fecha (`Revisar desde`):** formato `AAAA-MM-DD` con calendario desplegable, valor predeterminado de 30 días atrás y accesos rápidos (`7d`, `30d`, `90d`).
- **Ejecución asíncrona (`QThread`):** barra de progreso en tiempo real y botón **Cancelar** para detener consultas pesadas sin congelar la interfaz.
- **Control de privilegios UAC:** muestra si se ejecuta como **Administrador** o **Usuario Estándar** e incluye el botón **Relanzar como Administrador**.
- **Filtrado y portapapeles:** buscador instantáneo en todas las columnas por pestaña, filtros por categoría y botón **Copiar hallazgo**.
- **Exportación portable (ideal para USB):** guarda reportes en **`.json`**, **`.txt`** o **`.csv`** (UTF-8 con BOM `utf-8-sig` compatible con Excel) eligiendo la carpeta destino.

### Pestañas de análisis (5 secciones)

| Pestaña | Artefactos y fuentes inspeccionadas |
| :--- | :--- |
| **1. Resumen y Sistema** | Hostname, versión y compilación de Windows, usuarios locales, miembros del grupo **Administradores** (`SID S-1-5-32-544`) y alertas de borrado de registros (**Evento `1102`** en `Security` y **`104`** en `System`). |
| **2. Software y MSI** | Programas instalados en Registro (`HKLM` 64-bit, `HKLM\WOW6432Node` y `HKCU`) con marcado de entradas recientes, además de eventos `MsiInstaller` (**IDs `1033` y `11707`**) desde la fecha indicada. |
| **3. Persistencia** | Claves `Run` y `RunOnce` (`HKLM`, `WOW6432Node`, `HKCU`), creación de nuevos servicios (**Evento `7045`** en `System`) y tareas programadas activas ajenas a `\Microsoft\*`. |
| **4. Ejecución y Archivos** | Archivos `.pf` en `C:\Windows\Prefetch` modificados desde la fecha y binarios/scripts recientes (`.exe`, `.dll`, `.ps1`, `.bat`, `.vbs`, `.msi`) en `C:\Users\Public`, `%TEMP%`, `%APPDATA%` y `%LOCALAPPDATA%\Programs` con timeouts y límite de archivos por ruta. |
| **5. Red** | Conexiones TCP activas en estado `ESTABLISHED` con IP/puerto local y remoto, `PID`, nombre del proceso y ruta del ejecutable. |

---

## Privilegios: Administrador vs. Usuario Estándar

La aplicación funciona sin privilegios elevados, pero ciertas fuentes de Windows restringen el acceso cuando no se ejecuta como Administrador:

| Recurso / Sección | Usuario Estándar | Administrador |
| :--- | :--- | :--- |
| Registro de eventos `Security` (Evento `1102`) | Restringido (muestra aviso) | Acceso completo |
| `C:\Windows\Prefetch` (`.pf`) | Restringido (muestra aviso) | Acceso completo |
| Rutas ejecutables de procesos `SYSTEM` / protegidos | Parcial (`Acceso restringido`) | Visibilidad ampliada |
| Registro (`Uninstall`, `Run`/`RunOnce`), `System`/`Application` logs, tareas y rutas de usuario | Acceso normal | Acceso completo |

---

## Estructura del proyecto

```text
revisorequipo/
├── run_app.py                     # Punto de entrada de la UI
├── build_exe.ps1                  # Script de compilación a .exe único (Windows x64)
├── requirements.txt               # Dependencias Python
├── README.md
├── src/
│   └── revisorequipo/
│       ├── __init__.py
│       ├── models.py              # Modelos de datos (dataclasses)
│       ├── utils.py               # UAC, FILETIME, subprocesos cancelables
│       ├── engine.py              # Motor de orquestación del triaje
│       ├── exporters.py           # Exportadores JSON, TXT y CSV
│       ├── collectors/
│       │   ├── eventlog.py        # Consultas XPath wevtutil + parser XML
│       │   ├── system_info.py     # Sistema, usuarios, admins y eventos 1102/104
│       │   ├── software.py        # Registro Uninstall + MsiInstaller 1033/11707
│       │   ├── persistence.py     # Run/RunOnce, servicios 7045 y tareas
│       │   ├── execution.py       # Prefetch y archivos/scripts recientes
│       │   └── network.py         # Conexiones TCP ESTABLISHED
│       └── ui/
│           ├── theme.py           # Temas QSS Windows 11 (oscuro y claro)
│           ├── table_model.py     # Modelos de tabla y filtros
│           ├── worker.py          # Hilo QThread asíncrono
│           └── main_window.py     # Ventana principal PySide6
└── tests/
    └── test_triage.py             # Pruebas unitarias y UI headless
```

---

## Instalación y ejecución (desarrollo)

**Requisitos:** Windows 11 (o Windows 10) x64 y Python 3.11 o superior.

1. Clonar el repositorio:
   ```powershell
   git clone https://github.com/educhile1/revisorequipo.git
   cd revisorequipo
   ```

2. Crear un entorno virtual e instalar dependencias:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install --upgrade pip
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
   *(Si `python` no está en el `PATH`, indique la ruta a su `python.exe`, por ejemplo `$env:LOCALAPPDATA\Programs\Python\Python311\python.exe`.)*

3. Ejecutar la aplicación desde código fuente:
   ```powershell
   .\.venv\Scripts\python.exe run_app.py
   ```

---

## Compilación a un único `.exe` portable

Ejecute el script incluido:

```powershell
.\build_exe.ps1
```

O invoque PyInstaller manualmente:

```powershell
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name RevisorEquipo --paths src run_app.py
```

El binario portable quedará en `dist\RevisorEquipo.exe`. Puede copiarse a una unidad USB externa y ejecutarse directamente en el equipo analizado sin instalar Python ni dependencias.

---

## Pruebas automatizadas

Para ejecutar las pruebas unitarias, de recolección y de interfaz gráfica (en modo *headless* `offscreen`):

```powershell
$env:QT_QPA_PLATFORM="offscreen"
$env:PYTHONPATH="src"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
