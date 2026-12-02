# Design System — osu! BeatmapPack Builder

Guía de identidad visual, tokens de color, tipografía y patrones de interfaz para **osu! BeatmapPack Builder** (PySide6).

---

## 1. Dirección estética: Obsidian Dark + Rosa osu!

Interfaz de escritorio sobria y de alto contraste inspirada en herramientas modernas de productividad (*Linear / Raycast*): superficies oscuras en 3 niveles con bordes finos de `1px`, jerarquía tipográfica clara y un **único acento rosa osu!** reservado para la acción principal, el foco y el estado activo.

---

## 2. Paleta de colores

### Superficies
| Token | Hex | Uso |
| :--- | :--- | :--- |
| `COLOR_BG_CANVAS` | `#0B0D11` | Fondo principal de la ventana |
| `COLOR_BG_SIDEBAR` | `#0E1015` | Sidebar izquierdo y barra de estado inferior |
| `COLOR_BG_SURFACE` | `#13161C` | Tarjetas principales, KPI strip, paneles (`border: 1px solid #1F242E`) |
| `COLOR_BG_ELEVATED` | `#1A1E27` | Hover, ítem activo del sidebar, contenedores secundarios (`border: #2A303D`) |
| `COLOR_BORDER_SUBTLE` | `#1C2029` | Divisores de layout (sidebar, status bar) |
| `COLOR_BORDER_CARD` | `#1F242E` | Borde estándar de paneles y fichas |
| `COLOR_BORDER_INPUT` | `#262C38` | Borde de inputs y botones secundarios |

### Texto
| Token | Hex | Uso |
| :--- | :--- | :--- |
| `COLOR_TEXT_PRIMARY` | `#F1F3F7` | Títulos, nombres de mapa, métricas |
| `COLOR_TEXT_SECONDARY` | `#8B93A3` | Subtítulos, nombres de audio, navegación inactiva |
| `COLOR_TEXT_MUTED` | `#5A6273` | Placeholders, atajos (`Ctrl K`), barra de estado |

### Acento principal (Rosa osu!)
| Token | Hex | Uso |
| :--- | :--- | :--- |
| `COLOR_ACCENT` | `#E65C9C` | Botón primario (`Generar Pack`, `+ Añadir dificultad`), borde de foco, indicador activo |
| `COLOR_ACCENT_HOVER` | `#F272AE` | Hover del botón primario |
| `COLOR_ACCENT_SOFT` | `#331626` | Fondo tintado en botones segmentados seleccionados |
| `COLOR_ACCENT_TEXT` | `#F472B6` | Texto destacado (enlaces rápidos, vista previa de nombre) |

### Badges de patrón (*Soft Pill*)
Fondo oscuro tintado + texto vivo de alto contraste (sin bloques sólidos chillones):
| Patrón | Nombre | Fondo | Texto |
| :--- | :--- | :--- | :--- |
| `DJ` | Dense Jack | `#16293D` | `#5CB2F5` |
| `CJ` | Chordjack | `#2A1B38` | `#C084FC` |
| `SJ` | Speedjack | `#382214` | `#FB923C` |
| `ANCHOR` | Anchor | `#143125` | `#4ADE80` |

### Estados
| Estado | Hex | Uso |
| :--- | :--- | :--- |
| `COLOR_SUCCESS` | `#22C55E` | Carpeta base lista, actualización disponible |
| `COLOR_WARNING` | `#F59E0B` | Nombre excede 160 caracteres, falta carpeta base |
| `COLOR_DANGER` | `#EF4444` | Hover de eliminar ficha y confirmación destructiva |

---

## 3. Tipografía

- **Fuente principal:** **`Inter`** (embebida en `assets/fonts/`: Regular 400, Medium 500, SemiBold 600, Bold 700), con fallback a `Segoe UI`.
- **Fuente monoespaciada:** `Cascadia Mono` / `Consolas` para contadores (`132/160`), atajos (`Ctrl K`) y versión (`v1.0.3`).
- **Estilo de escritura:** *sentence case* limpio (evitar `ALL CAPS` innecesarios), verbos activos y sin jerga técnica en mensajes al usuario.

| Nivel | Tamaño | Peso | Uso |
| :--- | :---: | :---: | :--- |
| Título de vista | `20px` | `700` | Cabecera de cada sección (`Añadir mapa`, `Mapas del pack`) |
| Título de tarjeta | `14px` | `600` | Encabezados de paneles y secciones |
| Cuerpo / Título de mapa | `13px` | `500–600` | Nombres de beatmap, inputs, navegación |
| Subtítulo / Metadata | `12px` | `400` | Descripciones, nombre de audio |
| Badges / Status bar | `11px` | `600` | Pills de patrón, contadores, barra inferior |

---

## 4. Geometría y Componentes

- **Radios por jerarquía:**
  - Contenedores y KPI strip: `10px`
  - Fichas de mapa: `8px`
  - Botones e inputs: `6px`
  - Badges de patrón y atajos: `4px`
- **Jerarquía de botones:**
  - **Primario (`PrimaryBtn`):** fondo `#E65C9C`, texto blanco (solo 1–2 acciones clave por vista).
  - **Secundario (`SecondaryBtn`):** fondo `#161922`, borde `1px solid #262C38`, texto `#D1D5DB`.
  - **Éxito (`SuccessBtn`):** fondo `#166534` / `#22C55E` (confirmaciones y actualización disponible).
  - **Peligro (`DangerBtn`):** contorno sutil con texto rojo; relleno sólido solo en hover.

---

## 5. Arquitectura de Navegación

- **Sidebar izquierdo (`225px`):** icono + `Pack Builder`, buscador rápido (`Ctrl K`), navegación (`Resumen`, `Mapas`, `Añadir mapa`, `Carpeta base`) y utilidades al pie (`Guía`, `Ajustes`).
- **Barra superior + KPI Strip:** título de la vista activa, botones de actualización y `Generar Pack`, seguidos de una tira compacta con total de mapas, distribución `DJ / CJ / SJ / ANCHOR` y estado de carpeta base.
- **Vista `Añadir mapa` con progreso en vivo:** muestra a la izquierda el buscador/formulario con vista previa del nombre final, y a la derecha el panel **"Pack en curso"** para ver cómo crece el pack sin cambiar de pestaña.
- **Barra de estado inferior (`28px`):** muestra carpeta base, cantidad de carpetas en `Songs`, mapas en el pack y crédito `Creado por DanExl · vX.Y.Z`.
