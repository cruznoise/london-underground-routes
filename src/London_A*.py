import csv
import heapq
from collections import defaultdict
import folium
import math
import requests
import time
from datetime import datetime


def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calcula la distancia en metros entre dos puntos usando la fórmula de Haversine.
    """
    R = 6371000  # Radio de la Tierra en metros
    
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    
    a = math.sin(delta_phi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    return R * c


def load_graph_from_csv(csv_file='/Londres/data/tramos_estaciones_con_distancia.csv'):
    """Carga el grafo desde el CSV."""
    graph = defaultdict(list)
    coords = {}
    estaciones = set()
    lineas_entre_estaciones = defaultdict(set)

    with open(csv_file, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            origen = row['nombre_origen'].strip().upper()
            destino = row['nombre_destino'].strip().upper()
            distancia = float(row['distancia_m'])
            bidireccional = row['bidireccional'].strip().lower() == 'true'
            linea = row['linea'].strip()

            lat_o, lon_o = float(row['lat_origen']), float(row['lon_origen'])
            lat_d, lon_d = float(row['lat_destino']), float(row['lon_destino'])

            graph[origen].append((destino, distancia, linea))
            lineas_entre_estaciones[(origen, destino)].add(linea)

            if bidireccional:
                graph[destino].append((origen, distancia, linea))
                lineas_entre_estaciones[(destino, origen)].add(linea)
            
            coords[origen] = (lat_o, lon_o)
            coords[destino] = (lat_d, lon_d)

            estaciones.add(origen)
            estaciones.add(destino)

    return graph, coords, sorted(estaciones), lineas_entre_estaciones


def get_line_status(app_id=None, app_key=None):
    """
    Obtiene el estado actual de todas las líneas del metro de Londres.
    
    Returns:
        dict: {line_name: {'status': str, 'severity': int, 'reason': str}}
    """
    url = "https://api.tfl.gov.uk/Line/Mode/tube/Status"
    
    params = {}
    if app_id and app_key:
        params = {'app_id': app_id, 'app_key': app_key}
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        line_status = {}
        for line in data:
            line_name = line.get('name', '').lower()
            status_list = line.get('lineStatuses', [])
            
            if status_list:
                status_info = status_list[0]
                line_status[line_name] = {
                    'status': status_info.get('statusSeverityDescription', 'Unknown'),
                    'severity': status_info.get('statusSeverity', 10),
                    'reason': status_info.get('reason', '')
                }
            else:
                line_status[line_name] = {
                    'status': 'Good Service',
                    'severity': 10,
                    'reason': ''
                }
        
        return line_status
    
    except requests.exceptions.RequestException as e:
        print(f"\nAdvertencia: No se pudo obtener el estado de las lineas: {e}")
        print("Continuando con datos estaticos...\n")
        return {}


def get_line_arrivals(line_id, app_id=None, app_key=None):
    """
    Obtiene los tiempos de llegada en tiempo real para una línea específica.
    
    Args:
        line_id: ID de la línea (ej: 'bakerloo', 'piccadilly')
    
    Returns:
        list: Lista de arribos con estación, tiempo estimado, etc.
    """
    url = f"https://api.tfl.gov.uk/Line/{line_id}/Arrivals"
    
    params = {}
    if app_id and app_key:
        params = {'app_id': app_id, 'app_key': app_key}
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        arrivals = []
        for arrival in data:
            arrivals.append({
                'station': arrival.get('stationName', ''),
                'destination': arrival.get('destinationName', ''),
                'current_location': arrival.get('currentLocation', ''),
                'expected_arrival': arrival.get('expectedArrival', ''),
                'time_to_station': arrival.get('timeToStation', 0)
            })
        
        return arrivals
    
    except requests.exceptions.RequestException as e:
        print(f"Advertencia: No se pudo obtener datos de arribos para {line_id}: {e}")
        return []


def calculate_delay_penalty(line_name, line_status):
    """
    Calcula una penalización de distancia basada en el estado de la línea.
    
    Severidad TfL (menor número = peor servicio):
    - 1-4: Servicio severamente afectado
    - 5-9: Retrasos menores
    - 10: Good Service
    
    Returns:
        float: Factor multiplicador para la distancia (1.0 = sin penalización)
    """
    if not line_status or line_name.lower() not in line_status:
        return 1.0
    
    severity = line_status[line_name.lower()]['severity']
    
    # Mapeo de severidad a penalización
    if severity <= 4:
        return 2.5  # Servicio severamente afectado: +150% distancia
    elif severity <= 6:
        return 1.8  # Retrasos severos: +80% distancia
    elif severity <= 9:
        return 1.3  # Retrasos menores: +30% distancia
    else:
        return 1.0  # Good service: sin penalización


def a_star_with_realtime(graph, coords, start, end, line_status=None):
    """
  
    Aplica penalizaciones a las distancias basándose en:
    - Estado actual de las líneas (delays, suspensiones)
    - Información de arribos en tiempo real
    """
    queue = [(0, 0, start, None)]
    g_score = {start: 0}
    previous = {start: (None, None)}
    end_lat, end_lon = coords[end]
    nodes_visited = 0
    visited_set = set()

    while queue:
        f_score, curr_g, curr_node, curr_line = heapq.heappop(queue)
        
        if curr_node == end:
            break

        if curr_g > g_score.get(curr_node, float('inf')):
            continue
        
        nodes_visited += 1
        visited_set.add(curr_node)

        for neighbor, weight, line in graph[curr_node]:
            # Aplicar penalización por delays en tiempo real
            delay_factor = calculate_delay_penalty(line, line_status) if line_status else 1.0
            adjusted_weight = weight * delay_factor
            
            tentative_g = curr_g + adjusted_weight
            
            if neighbor not in g_score or tentative_g < g_score[neighbor]:
                g_score[neighbor] = tentative_g
                previous[neighbor] = (curr_node, line)
                
                neighbor_lat, neighbor_lon = coords[neighbor]
                h_score = haversine_distance(neighbor_lat, neighbor_lon, end_lat, end_lon)
                
                f_score_neighbor = tentative_g + h_score
                heapq.heappush(queue, (f_score_neighbor, tentative_g, neighbor, line))
    
    return g_score, previous, nodes_visited, visited_set


def reconstruct_path(previous, start, end):
    """Reconstruye el camino desde start hasta end."""
    path = []
    current = end
    while current:
        prev_node, line = previous.get(current, (None, None))
        path.append((current, line))
        current = prev_node
    path.reverse()
    return path if path and path[0][0] == start else []


def detect_transfers(path):
    """Detecta transbordos (cambios de línea)."""
    transfers = []
    for i in range(1, len(path)):
        current_station, current_line = path[i]
        prev_station, prev_line = path[i-1]
        if prev_line and current_line and prev_line != current_line:
            transfers.append((current_station, prev_line, current_line))
    return transfers


def plot_realtime_route(path, coords, visited_nodes, line_status, 
                        output_file='/Londres/outputs/realtime_route.html'):
    """
    Genera un mapa HTML con la ruta considerando datos en tiempo real.
    """
    points = [coords[station] for station, _ in path if station in coords]
    if not points:
        print("\nError: No se pudieron obtener coordenadas para el mapa")
        return

    start_lat, start_lon = points[0]
    map_route = folium.Map(location=[start_lat, start_lon], zoom_start=12)

    # Nodos explorados
    stations_in_path = {s for s, _ in path}
    
    for station in visited_nodes:
        if station in coords and station not in stations_in_path:
            lat, lon = coords[station]
            folium.CircleMarker(
                [lat, lon],
                radius=6,
                color='yellow',
                fill=True,
                fill_color='yellow',
                fill_opacity=0.5,
                popup=f"Explorado: {station}",
                tooltip=f"Explorado: {station}"
            ).add_to(map_route)

    # Ruta óptima con colores según estado de línea
    for i in range(len(path) - 1):
        station1, line1 = path[i]
        station2, line2 = path[i + 1]
        
        if station1 in coords and station2 in coords:
            coord1 = coords[station1]
            coord2 = coords[station2]
            
            # Color basado en el estado de la línea
            line_color = 'blue'
            line_weight = 5
            
            if line_status and line1 and line1.lower() in line_status:
                severity = line_status[line1.lower()]['severity']
                if severity <= 4:
                    line_color = 'red'
                    line_weight = 6
                elif severity <= 6:
                    line_color = 'orange'
                    line_weight = 6
                elif severity <= 9:
                    line_color = 'yellow'
            
            folium.PolyLine(
                [coord1, coord2],
                color=line_color,
                weight=line_weight,
                opacity=0.8,
                popup=f"Linea: {line1}"
            ).add_to(map_route)

    # Estaciones de la ruta
    for i, (station, line) in enumerate(path):
        lat, lon = coords.get(station, (None, None))
        if lat is None:
            continue
        
        # Info de estado de línea
        line_info = ""
        if line_status and line and line.lower() in line_status:
            status = line_status[line.lower()]['status']
            line_info = f"<br>Estado: {status}"
        
        if i == 0:
            folium.Marker(
                [lat, lon],
                popup=f"{station}<br>(Origen){line_info}",
                icon=folium.Icon(color='green', icon='play')
            ).add_to(map_route)
        elif i == len(path) - 1:
            folium.Marker(
                [lat, lon],
                popup=f"{station}<br>(Destino){line_info}",
                icon=folium.Icon(color='red', icon='stop')
            ).add_to(map_route)
        else:
            folium.CircleMarker(
                [lat, lon],
                radius=5,
                color='orange',
                fill=True,
                fill_color='orange',
                fill_opacity=0.9,
                popup=f"{station}<br>Linea: {line}{line_info}",
                tooltip=station
            ).add_to(map_route)

    # Panel de información en tiempo real
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    affected_lines = []
    if line_status:
        for line_name, status_info in line_status.items():
            if status_info['severity'] < 10:
                affected_lines.append(f"{line_name.title()}: {status_info['status']}")
    
    affected_lines_html = "<br>".join(affected_lines) if affected_lines else "Todas las lineas operando normalmente"
    
    info_html = f'''
    <div style="position: fixed; 
                top: 10px; left: 10px; 
                background-color: white; 
                border: 2px solid #333; 
                z-index: 9999; 
                font-size: 13px;
                padding: 15px;
                border-radius: 8px;
                box-shadow: 0 0 15px rgba(0,0,0,0.4);
                max-width: 350px;">
        <h3 style="margin:0 0 10px 0; color:#333;">Ruta con Datos en Tiempo Real</h3>
        <p style="margin:5px 0;"><strong>Actualizado:</strong> {current_time}</p>
        <p style="margin:5px 0;"><strong>Origen:</strong> {path[0][0]}</p>
        <p style="margin:5px 0;"><strong>Destino:</strong> {path[-1][0]}</p>
        <p style="margin:5px 0;"><strong>Estaciones:</strong> {len(path)}</p>
        <hr style="margin: 10px 0;">
        <p style="margin:5px 0; font-size:12px;"><strong>Estado de Lineas:</strong></p>
        <p style="margin:5px 0; font-size:11px;">{affected_lines_html}</p>
    </div>
    '''
    map_route.get_root().html.add_child(folium.Element(info_html))

    # Leyenda
    legend_html = '''
    <div style="position: fixed; 
                bottom: 10px; right: 10px; 
                background-color: white; 
                border: 2px solid #333; 
                z-index: 9999; 
                font-size: 12px;
                padding: 12px;
                border-radius: 8px;
                box-shadow: 0 0 15px rgba(0,0,0,0.4);">
        <p style="margin:0 0 8px 0; font-weight:bold; color:#333;">Leyenda</p>
        <p style="margin:3px 0;">Verde: Origen | Rojo: Destino</p>
        <p style="margin:3px 0;">Azul: Servicio normal</p>
        <p style="margin:3px 0;">Amarillo: Retrasos menores</p>
        <p style="margin:3px 0;">Naranja: Retrasos severos</p>
        <p style="margin:3px 0;">Rojo: Servicio muy afectado</p>
    </div>
    '''
    map_route.get_root().html.add_child(folium.Element(legend_html))

    map_route.save(output_file)
    print(f"\nMapa con datos en tiempo real generado: {output_file}")


def main():
    print("\n" + "="*80)
    print("   LONDON UNDERGROUND - A* CON DATOS EN TIEMPO REAL (TfL API)")
    print("="*80 + "\n")

    graph, coords, estaciones, lineas_entre_estaciones = load_graph_from_csv()

    print(f"Estaciones cargadas: {len(estaciones)}")
    print(f"Conexiones registradas: {sum(len(v) for v in graph.values())}\n")
    print("Nota: Puedes usar la API sin credenciales (rate limit: 500 req/min)")
    use_api_key = input("Tienes API key de TfL? (s/n): ").strip().lower() == 's'
    
    app_id = None
    app_key = None
    
    if use_api_key:
        app_id = input("App ID: ").strip()
        app_key = input("App Key: ").strip()

    origen = input("\nEstacion de ORIGEN: ").strip().upper()
    destino = input("Estacion de DESTINO: ").strip().upper()

    if origen not in graph:
        print(f"\nError: No se encontro la estacion de origen: {origen}")
        return
    
    if destino not in graph and destino not in coords:
        print(f"Error: No se encontro la estacion de destino: {destino}")
        return

    print("\n" + "="*80)
    print("OBTENIENDO DATOS EN TIEMPO REAL DE TfL API...")
    print("="*80 + "\n")

    # Obtener estado de líneas
    print("Consultando estado de lineas del metro...")
    line_status = get_line_status(app_id, app_key)
    
    if line_status:
        print(f"\nEstado de las lineas (total: {len(line_status)}):")
        print("-" * 80)
        
        affected_count = 0
        for line_name, status_info in sorted(line_status.items()):
            status = status_info['status']
            if status_info['severity'] < 10:
                print(f"  {line_name.title():<20} {status}")
                affected_count += 1
        
        if affected_count == 0:
            print("  Todas las lineas operando con servicio normal")
        else:
            print(f"\nTotal de lineas afectadas: {affected_count}")
    else:
        print("No se pudo obtener el estado de las lineas")
    
    print("\n" + "="*80)
    print("CALCULANDO RUTA OPTIMA CON CONSIDERACIONES EN TIEMPO REAL...")
    print("="*80 + "\n")

    start_time = time.time()
    g_score, previous, nodes_visited, visited_set = a_star_with_realtime(
        graph, coords, origen, destino, line_status
    )
    execution_time = (time.time() - start_time) * 1000
    
    if destino not in g_score:
        print(f"\nError: No existe una ruta entre {origen} y {destino}")
        return

    path = reconstruct_path(previous, origen, destino)
    transfers = detect_transfers(path)
    total_dist = g_score[destino]

    # Resultados
    print("="*80)
    print("RUTA OPTIMA ENCONTRADA")
    print("="*80)
    print(f"\nDistancia ajustada: {round(total_dist, 2)} metros ({round(total_dist/1000, 2)} km)")
    print(f"Numero de estaciones: {len(path)}")
    print(f"Transbordos: {len(transfers)}")
    print(f"Nodos explorados: {nodes_visited}")
    print(f"Tiempo de ejecucion: {execution_time:.2f} ms\n")
    
    print("RECORRIDO:")
    for i, (est, line) in enumerate(path, 1):
        is_transfer = any(t[0] == est for t in transfers)
        
        # Info de estado de línea
        line_note = ""
        if line_status and line and line.lower() in line_status:
            status = line_status[line.lower()]['status']
            if line_status[line.lower()]['severity'] < 10:
                line_note = f" (ATENCION: {status})"
        
        if i == 1:
            print(f"   {i:2d}. {est}  (Origen)")
            if line:
                print(f"       Linea: {line}{line_note}")
        elif i == len(path):
            print(f"   {i:2d}. {est}  (Destino)")
        else:
            if is_transfer:
                for station, old_line, new_line in transfers:
                    if station == est:
                        print(f"   {i:2d}. {est}   (TRANSBORDO)")
                        print(f"       Cambio: {old_line} -> {new_line}{line_note}")
                        break
            else:
                print(f"   {i:2d}. {est}")

    # Generar mapa
    print(f"\nGenerando mapa con datos en tiempo real...")
    plot_realtime_route(path, coords, visited_set, line_status)

    print("\n" + "="*80)
    print("Calculo completado")
    print("="*80 + "\n")


if __name__ == "__main__":
    main()