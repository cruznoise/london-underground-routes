# London Underground Routes

Sistema de búsqueda de rutas óptimas en el metro de Londres utilizando algoritmos de pathfinding (A* y Dijkstra) con integración de datos en tiempo real mediante la API de Transport for London (TfL).

## Descripción

Este proyecto implementa y compara algoritmos clásicos de búsqueda de caminos aplicados a un caso real: el sistema de metro de Londres. Además de la implementación teórica, integra datos en tiempo real para ajustar las rutas según el estado actual del servicio (delays, cierres parciales, etc.).

## Características

- **Extracción de datos geoespaciales** desde archivos KML del metro de Londres
- **Implementación de algoritmos de pathfinding:**
  - A* (A-Star) con heurística de distancia haversine
  - Dijkstra clásico
- **Comparación visual** entre ambos algoritmos mostrando:
  - Nodos explorados por cada algoritmo
  - Eficiencia en tiempo de ejecución
  - Porcentaje del grafo explorado
- **Integración con TfL API** para:
  - Obtener estado en tiempo real de las líneas
  - Ajustar rutas según delays y cierres
  - Visualizar rutas con información actualizada
- **Visualización interactiva** con mapas HTML usando Folium
- **Detección automática de transbordos** entre líneas

## Estructura del Proyecto

```
london-underground-routes/
├── data/
│   ├── Nodes_London_Train.kml          # Mapa KML del metro de Londres
│   └── tramos_estaciones.csv           # Datos procesados de estaciones y conexiones
├── src/
│   ├── extract_kml.py                  # Extracción de datos del KML a CSV
│   ├── comp_astar_dijkstra.py          # Comparación A* vs Dijkstra
│   └── London_A*.py                    # A* con datos en tiempo real de TfL
├── outputs/
│   ├── comparison_map.html             # Mapa comparativo generado
│   └── realtime_route.html             # Mapa con datos en tiempo real
├── README.md
└── requirements.txt
```

## Requisitos

```
Python 3.8+
folium
requests
```

Instalar dependencias:
```bash
pip install -r requirements.txt
```

## Uso

### 1. Extracción de Datos (Opcional - ya incluido en `/data`)

```bash
python src/extract_kml.py
```

Convierte el archivo KML del metro de Londres en un CSV con:
- Coordenadas de cada estación
- Distancias entre estaciones (calculadas con fórmula haversine)
- Información de líneas y conexiones
- Detección de rutas unidireccionales (ej: ramas del aeropuerto)

### 2. Comparación A* vs Dijkstra

```bash
python src/comp_astar_dijkstra.py
```

**Entrada:**
- Estación de origen
- Estación de destino

**Salida:**
- Mapa HTML interactivo mostrando:
  - Nodos explorados solo por Dijkstra (morado)
  - Nodos explorados por ambos (amarillo)
  - Ruta óptima final (azul)
- Estadísticas comparativas:
  - Número de nodos explorados
  - Porcentaje del grafo explorado
  - Tiempo de ejecución
  - Distancia total

**Ejemplo de resultados:**
```
Métrica                        Dijkstra            A*
--------------------------------------------------------------------------------
Nodos explorados                     45             12
% del grafo explorado              15.2%           4.1%
Tiempo de ejecución (ms)            2.45           1.23
Distancia final (km)                9.29           9.29

ANALISIS:
   A* exploro 33 nodos MENOS que Dijkstra
   A* fue 73.3% mas eficiente en exploracion
   A* fue 2.0x mas rapido en tiempo de ejecucion
   Ambos encontraron la MISMA ruta optima (9.29 km)
```

<img width="1275" height="663" alt="image" src="https://github.com/user-attachments/assets/a8e6573c-d6d9-4cda-a5a7-a9a150bffde5" />


### 3. A* con Datos en Tiempo Real

```bash
python src/London_A*.py
```

**Configuración de API (opcional):**

El script puede funcionar sin credenciales (rate limit: 500 req/min) o con API key de TfL para mayor límite.

Para obtener API key:
1. Registrarse en: https://api-portal.tfl.gov.uk/
2. Suscribirse al plan "500 Requests per min" (gratuito)
3. Obtener la Primary key desde tu perfil

**Entrada:**
- Credenciales de API (opcional)
- Estación de origen
- Estación de destino

**Salida:**
- Estado actual de todas las líneas del metro
- Ruta óptima ajustada según delays/cierres
- Mapa HTML con:
  - Colores según estado de línea:
    - Azul: Servicio normal
    - Amarillo: Delays menores
    - Naranja: Delays severos
    - Rojo: Servicio muy afectado
  - Panel de información en tiempo real
  - Advertencias sobre líneas afectadas en la ruta

**Ejemplo de uso:**
```
Estado de las lineas (total: 11):
--------------------------------------------------------------------------------
  District             Part Closure
  Piccadilly           Part Closure

Total de lineas afectadas: 2

RUTA OPTIMA ENCONTRADA
Distancia ajustada: 9293.94 metros (9.29 km)
Numero de estaciones: 8
Transbordos: 1

RECORRIDO:
    1. ABBEY ROAD  (Origen)
       Linea: DLR
    2. STRATFORD HIGH STREET
    3. STRATFORD
    4. LEYTON   (TRANSBORDO)
       Cambio: DLR -> Central
    5. LEYTONSTONE
    6. SNARESBROOK
    7. SOUTH WOODFORD
    8. WOODFORD  (Destino)
```
<img width="1274" height="663" alt="image" src="https://github.com/user-attachments/assets/3939ff22-f796-4d8e-a56f-48ce50bde23a" />

## Algoritmos Implementados

### A* (A-Star)

Algoritmo de búsqueda informada que utiliza:
- **g(n)**: Costo real acumulado desde el origen hasta el nodo n
- **h(n)**: Heurística (distancia haversine en línea recta hasta el destino)
- **f(n) = g(n) + h(n)**: Función de evaluación total

**Ventajas:**
- Explora menos nodos que Dijkstra gracias a la heurística
- Más rápido en tiempo de ejecución
- Garantiza encontrar el camino más corto (con heurística admisible)

**Heurística utilizada:**
```python
def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calcula la distancia en línea recta entre dos puntos en la Tierra
    usando la fórmula de Haversine.
    """
    R = 6371000  # Radio de la Tierra en metros
    # ... cálculo de distancia
    return distancia_en_metros
```

### Dijkstra

Algoritmo clásico de búsqueda de camino más corto que:
- Solo utiliza **g(n)** (costo real acumulado)
- No usa heurística
- Garantiza encontrar el camino más corto

**Diferencia clave con A*:**
```python
# Dijkstra: prioridad = g (solo distancia real)
heapq.heappush(queue, (tentative_g, neighbor, line))

# A*: prioridad = g + h (distancia real + estimación)
f_score = tentative_g + h_score
heapq.heappush(queue, (f_score, tentative_g, neighbor, line))
```

## Integración con TfL API

### Endpoints utilizados

**Estado de líneas:**
```
GET https://api.tfl.gov.uk/Line/Mode/tube/Status
```

Retorna el estado actual de todas las líneas del metro con:
- Nivel de severidad (1-10, donde 10 = servicio normal)
- Descripción del estado
- Razón del delay/cierre

### Ajuste dinámico de rutas

El algoritmo aplica penalizaciones a las distancias según la severidad:

```python
def calculate_delay_penalty(line_name, line_status):
    severity = line_status[line_name]['severity']
    
    if severity <= 4:      # Servicio muy afectado
        return 2.5         # +150% distancia
    elif severity <= 6:    # Delays severos
        return 1.8         # +80% distancia
    elif severity <= 9:    # Delays menores
        return 1.3         # +30% distancia
    else:                  # Servicio normal
        return 1.0         # Sin penalización
```

Esto hace que el algoritmo **prefiera rutas alternativas** cuando una línea tiene problemas.

## Datos del Proyecto

### Fuente de datos

- **Mapa KML**: Estructura del metro de Londres con coordenadas geográficas
- **API de TfL**: Transport for London Unified API
  - Documentación: https://api.tfl.gov.uk/
  - Rate limit (sin credenciales): 500 requests/min
  - Datos disponibles: Estado de líneas, arribos, disrupciones, etc.

### Procesamiento de datos

El script `extract_kml.py` procesa el KML y genera un CSV con:

| Campo | Descripción |
|-------|-------------|
| linea | Línea del metro (ej: Central, District) |
| nombre_origen | Estación de origen |
| nombre_destino | Estación de destino |
| distancia_m | Distancia en metros (calculada con haversine) |
| lat_origen, lon_origen | Coordenadas del origen |
| lat_destino, lon_destino | Coordenadas del destino |
| bidireccional | Si la conexión es bidireccional (true/false) |

**Casos especiales manejados:**
- Rutas unidireccionales en ramales del aeropuerto (Heathrow)
- Normalización de nombres de estaciones
- Cálculo preciso de distancias usando coordenadas geográficas

## Visualizaciones

Todos los scripts generan mapas HTML interactivos usando Folium:

### Mapa comparativo (A* vs Dijkstra)
- Nodos de diferentes colores según qué algoritmo los exploró
- Panel de estadísticas comparativas
- Leyenda explicativa

### Mapa en tiempo real
- Rutas coloreadas según estado de servicio
- Panel con información actualizada
- Advertencias sobre líneas afectadas

## Resultados y Conclusiones

### Eficiencia de A* vs Dijkstra

En pruebas con rutas de ~9-10 km:
- A* explora **~70% menos nodos** que Dijkstra
- A* es **~2x más rápido** en tiempo de ejecución
- Ambos encuentran la **misma ruta óptima**

### Impacto de datos en tiempo real

El sistema ajusta dinámicamente las rutas cuando:
- Hay cierres parciales de líneas
- Existen delays significativos
- Se reportan disrupciones en el servicio

Esto permite sugerir rutas más confiables al considerar el estado actual del sistema.

## Posibles Mejoras Futuras

- [ ] Modelo de Machine Learning para predecir delays basándose en datos históricos
- [ ] Considerar tiempo de trasbordos entre líneas
- [ ] Integrar datos de ocupación de trenes
- [ ] Expandir a otros sistemas de transporte (buses, DLR, Overground)
- [ ] API REST para consultas programáticas
- [ ] Interfaz web interactiva

## Tecnologías Utilizadas

- **Python 3.8+**: Lenguaje principal
- **Folium**: Visualización de mapas interactivos
- **Requests**: Consumo de API REST
- **Heapq**: Implementación de colas de prioridad para algoritmos
- **CSV/XML**: Procesamiento de datos geoespaciales
- **TfL Unified API**: Datos en tiempo real del metro de Londres

## Autor

Luis Ángel Cruz Tenorio

## Licencia

Este proyecto es de código abierto y está disponible bajo la licencia MIT.

## Referencias

- [Transport for London - Unified API](https://api.tfl.gov.uk/)
- [Algoritmo A*](https://en.wikipedia.org/wiki/A*_search_algorithm)
- [Algoritmo de Dijkstra](https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm)
- [Fórmula de Haversine](https://en.wikipedia.org/wiki/Haversine_formula)
