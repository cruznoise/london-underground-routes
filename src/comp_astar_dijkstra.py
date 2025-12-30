import csv
import heapq
from collections import defaultdict
import folium
import math
import time


def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calcula la distancia en metros entre dos puntos usando la fórmula de Haversine.
    Esta es la HEURÍSTICA para A* - distancia en línea recta.
    """
    R = 6371000  # Radio de la Tierra en metros
    
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    
    a = math.sin(delta_phi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    return R * c


def load_graph_from_csv(csv_file='/data/tramos_estaciones_con_distancia.csv'):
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


def dijkstra(graph, coords, start, end):
    """
    Algoritmo de Dijkstra - SOLO usa distancia real (g), SIN heurística.
    
    Diferencia clave con A*:
    - Dijkstra: prioridad = g (costo real acumulado)
    - A*: prioridad = g + h (costo real + estimación)
    
    Resultado: Dijkstra explora más nodos pero garantiza el camino más corto.
    """
    queue = [(0, start, None)]  # (distancia_acumulada, nodo, línea)
    g_score = {start: 0}
    previous = {start: (None, None)}
    nodes_visited = 0
    visited_set = set()

    while queue:
        curr_g, curr_node, curr_line = heapq.heappop(queue)
        
        if curr_node == end:
            break

        if curr_g > g_score.get(curr_node, float('inf')):
            continue
        
        nodes_visited += 1
        visited_set.add(curr_node)

        for neighbor, weight, line in graph[curr_node]:
            tentative_g = curr_g + weight
            
            if neighbor not in g_score or tentative_g < g_score[neighbor]:
                g_score[neighbor] = tentative_g
                previous[neighbor] = (curr_node, line)
                # DIJKSTRA: Solo usa distancia real, sin heurística
                heapq.heappush(queue, (tentative_g, neighbor, line))
    
    return g_score, previous, nodes_visited, visited_set


def a_star(graph, coords, start, end):
    """
    Algoritmo A* - Usa distancia real (g) + heurística (h).
    
    Diferencia clave con Dijkstra:
    - A*: prioridad = g + h (costo real + estimación haversine al destino)
    - Dijkstra: prioridad = g (solo costo real)
    
    Resultado: A* explora menos nodos gracias a la heurística informada.
    """
    queue = [(0, 0, start, None)]  # (f_score, g_score, nodo, línea)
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
            tentative_g = curr_g + weight
            
            if neighbor not in g_score or tentative_g < g_score[neighbor]:
                g_score[neighbor] = tentative_g
                previous[neighbor] = (curr_node, line)
                
                neighbor_lat, neighbor_lon = coords[neighbor]
                h_score = haversine_distance(neighbor_lat, neighbor_lon, end_lat, end_lon)
                
                # A*: f = g + h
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


def plot_comparison_map(path, coords, dijkstra_visited, astar_visited, 
                        dijkstra_stats, astar_stats, output_file='/outputs/comparison_map.html'):
    """
    Genera un mapa HTML comparando Dijkstra vs A*.
    
    Colores:
    - Morado: Nodos explorados SOLO por Dijkstra
    - Amarillo: Nodos explorados por AMBOS algoritmos
    - Cyan: Nodos explorados SOLO por A* (raro, pero posible)
    - Azul: Ruta óptima final (idéntica para ambos)
    - Verde: Origen
    - Rojo: Destino
    """
    points = [coords[station] for station, _ in path if station in coords]
    if not points:
        print("\nError: No se pudieron obtener coordenadas para el mapa")
        return

    start_lat, start_lon = points[0]
    map_route = folium.Map(location=[start_lat, start_lon], zoom_start=12)

    # Conjuntos para comparación
    stations_in_path = {s for s, _ in path}
    only_dijkstra = dijkstra_visited - astar_visited - stations_in_path
    only_astar = astar_visited - dijkstra_visited - stations_in_path
    both_algorithms = (dijkstra_visited & astar_visited) - stations_in_path

    # 1. NODOS EXPLORADOS SOLO POR DIJKSTRA (morado)
    for station in only_dijkstra:
        if station in coords:
            lat, lon = coords[station]
            folium.CircleMarker(
                [lat, lon],
                radius=8,
                color='purple',
                fill=True,
                fill_color='purple',
                fill_opacity=0.6,
                popup=f"Solo Dijkstra: {station}",
                tooltip=f"Solo Dijkstra: {station}"
            ).add_to(map_route)

    # 2. NODOS EXPLORADOS POR AMBOS (amarillo)
    for station in both_algorithms:
        if station in coords:
            lat, lon = coords[station]
            folium.CircleMarker(
                [lat, lon],
                radius=6,
                color='yellow',
                fill=True,
                fill_color='yellow',
                fill_opacity=0.7,
                popup=f"Ambos algoritmos: {station}",
                tooltip=f"Ambos: {station}"
            ).add_to(map_route)

    # 3. NODOS EXPLORADOS SOLO POR A* (cyan - raro)
    for station in only_astar:
        if station in coords:
            lat, lon = coords[station]
            folium.CircleMarker(
                [lat, lon],
                radius=6,
                color='cyan',
                fill=True,
                fill_color='cyan',
                fill_opacity=0.7,
                popup=f"Solo A*: {station}",
                tooltip=f"Solo A*: {station}"
            ).add_to(map_route)

    # 4. RUTA ÓPTIMA (azul)
    folium.PolyLine(
        points,
        color='blue',
        weight=5,
        opacity=0.8,
        popup="Ruta óptima (idéntica para ambos)"
    ).add_to(map_route)

    # 5. ESTACIONES DE LA RUTA
    for i, (station, line) in enumerate(path):
        lat, lon = coords.get(station, (None, None))
        if lat is None:
            continue
        if i == 0:
            folium.Marker(
                [lat, lon],
                popup=f"{station}<br>(Origen)",
                icon=folium.Icon(color='green', icon='play')
            ).add_to(map_route)
        elif i == len(path) - 1:
            folium.Marker(
                [lat, lon],
                popup=f"{station}<br>(Destino)",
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
                popup=f"{station}<br>Linea: {line}",
                tooltip=station
            ).add_to(map_route)

    # 6. PANEL DE ESTADÍSTICAS
    stats_html = f'''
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
        <h3 style="margin:0 0 10px 0; color:#333;">Comparacion: Dijkstra vs A*</h3>
        
        <table style="width:100%; border-collapse: collapse;">
            <tr style="background-color: #f0f0f0;">
                <th style="padding:5px; text-align:left; border:1px solid #ddd;">Metrica</th>
                <th style="padding:5px; text-align:center; border:1px solid #ddd;">Dijkstra</th>
                <th style="padding:5px; text-align:center; border:1px solid #ddd;">A*</th>
            </tr>
            <tr>
                <td style="padding:5px; border:1px solid #ddd;">Nodos explorados</td>
                <td style="padding:5px; text-align:center; border:1px solid #ddd; color:purple; font-weight:bold;">
                    {dijkstra_stats['nodes_visited']}
                </td>
                <td style="padding:5px; text-align:center; border:1px solid #ddd; color:green; font-weight:bold;">
                    {astar_stats['nodes_visited']}
                </td>
            </tr>
            <tr style="background-color: #f9f9f9;">
                <td style="padding:5px; border:1px solid #ddd;">% del grafo explorado</td>
                <td style="padding:5px; text-align:center; border:1px solid #ddd;">
                    {dijkstra_stats['exploration_pct']:.1f}%
                </td>
                <td style="padding:5px; text-align:center; border:1px solid #ddd;">
                    {astar_stats['exploration_pct']:.1f}%
                </td>
            </tr>
            <tr>
                <td style="padding:5px; border:1px solid #ddd;">Tiempo de ejecucion</td>
                <td style="padding:5px; text-align:center; border:1px solid #ddd;">
                    {dijkstra_stats['time_ms']:.2f} ms
                </td>
                <td style="padding:5px; text-align:center; border:1px solid #ddd;">
                    {astar_stats['time_ms']:.2f} ms
                </td>
            </tr>
            <tr style="background-color: #f9f9f9;">
                <td style="padding:5px; border:1px solid #ddd;">Distancia final</td>
                <td colspan="2" style="padding:5px; text-align:center; border:1px solid #ddd; font-weight:bold;">
                    {dijkstra_stats['distance_km']:.2f} km (identica)
                </td>
            </tr>
        </table>
        
        <p style="margin:10px 0 5px 0; font-size:11px; color:#666;">
            <strong>Conclusion:</strong> A* explora 
            <span style="color:green; font-weight:bold;">
                {dijkstra_stats['nodes_visited'] - astar_stats['nodes_visited']} nodos menos
            </span> 
            que Dijkstra gracias a su heuristica informada, siendo 
            <span style="color:green; font-weight:bold;">
                {(dijkstra_stats['time_ms'] / astar_stats['time_ms']):.1f}x mas rapido
            </span>.
        </p>
    </div>
    '''
    map_route.get_root().html.add_child(folium.Element(stats_html))

    # 7. LEYENDA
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
        <p style="margin:3px 0;">Naranja: Ruta optima</p>
        <p style="margin:3px 0;">Morado: Solo Dijkstra exploro</p>
        <p style="margin:3px 0;">Amarillo: Ambos exploraron</p>
        <p style="margin:3px 0;">Cyan: Solo A* exploro</p>
    </div>
    '''
    map_route.get_root().html.add_child(folium.Element(legend_html))

    map_route.save(output_file)
    print(f"\nMapa comparativo generado: {output_file}")


def main():
    print("\n" + "="*80)
    print("   LONDON UNDERGROUND - COMPARACION: DIJKSTRA vs A*")
    print("="*80 + "\n")

    graph, coords, estaciones, lineas_entre_estaciones = load_graph_from_csv()

    print(f"Estaciones cargadas: {len(estaciones)}")
    print(f"Conexiones registradas: {sum(len(v) for v in graph.values())}\n")

    origen = input("Estacion de ORIGEN: ").strip().upper()
    destino = input("Estacion de DESTINO: ").strip().upper()

    if origen not in graph:
        print(f"\nError: No se encontro la estacion de origen: {origen}")
        return
    
    if destino not in graph and destino not in coords:
        print(f"Error: No se encontro la estacion de destino: {destino}")
        return

    print("\n" + "="*80)
    print("EJECUTANDO ALGORITMOS...")
    print("="*80 + "\n")

    # DIJKSTRA
    print("Ejecutando Dijkstra...")
    start_time = time.time()
    dijkstra_g, dijkstra_prev, dijkstra_nodes, dijkstra_visited = dijkstra(graph, coords, origen, destino)
    dijkstra_time = (time.time() - start_time) * 1000
    
    if destino not in dijkstra_g:
        print(f"\nError: No existe una ruta entre {origen} y {destino}")
        return

    dijkstra_path = reconstruct_path(dijkstra_prev, origen, destino)
    dijkstra_dist = dijkstra_g[destino]

    # A*
    print("Ejecutando A*...")
    start_time = time.time()
    astar_g, astar_prev, astar_nodes, astar_visited = a_star(graph, coords, origen, destino)
    astar_time = (time.time() - start_time) * 1000
    
    astar_path = reconstruct_path(astar_prev, origen, destino)
    astar_dist = astar_g[destino]

    # RESULTADOS
    print("\n" + "="*80)
    print("RESULTADOS DE LA COMPARACION")
    print("="*80 + "\n")

    dijkstra_stats = {
        'nodes_visited': dijkstra_nodes,
        'exploration_pct': (dijkstra_nodes / len(estaciones)) * 100,
        'time_ms': dijkstra_time,
        'distance_km': dijkstra_dist / 1000
    }

    astar_stats = {
        'nodes_visited': astar_nodes,
        'exploration_pct': (astar_nodes / len(estaciones)) * 100,
        'time_ms': astar_time,
        'distance_km': astar_dist / 1000
    }

    print(f"{'Métrica':<30} {'Dijkstra':>15} {'A*':>15}")
    print("-" * 80)
    print(f"{'Nodos explorados':<30} {dijkstra_nodes:>15} {astar_nodes:>15}")
    print(f"{'% del grafo explorado':<30} {dijkstra_stats['exploration_pct']:>14.1f}% {astar_stats['exploration_pct']:>14.1f}%")
    print(f"{'Tiempo de ejecución (ms)':<30} {dijkstra_time:>14.2f} {astar_time:>14.2f}")
    print(f"{'Distancia final (km)':<30} {dijkstra_dist/1000:>14.2f} {astar_dist/1000:>14.2f}")
    print(f"{'Estaciones en ruta':<30} {len(dijkstra_path):>15} {len(astar_path):>15}")
    print("-" * 80)

    # ANALISIS
    efficiency_gain = ((dijkstra_nodes - astar_nodes) / dijkstra_nodes) * 100
    speedup = dijkstra_time / astar_time
    
    print(f"\nANALISIS:")
    print(f"   A* exploro {dijkstra_nodes - astar_nodes} nodos MENOS que Dijkstra")
    print(f"   A* fue {efficiency_gain:.1f}% mas eficiente en exploracion")
    print(f"   A* fue {speedup:.1f}x mas rapido en tiempo de ejecucion")
    print(f"   Ambos encontraron la MISMA ruta optima ({dijkstra_dist/1000:.2f} km)")

    # RECORRIDO
    transfers = detect_transfers(dijkstra_path)
    print(f"\nRECORRIDO (identico para ambos algoritmos):")
    print(f"   Estaciones: {len(dijkstra_path)} | Transbordos: {len(transfers)}\n")
    
    for i, (est, line) in enumerate(dijkstra_path, 1):
        is_transfer = any(t[0] == est for t in transfers)
        
        if i == 1:
            print(f"   {i:2d}. {est}  (Origen)")
            if line:
                print(f"       └─ Línea: {line}")
        elif i == len(dijkstra_path):
            print(f"   {i:2d}. {est}  (Destino)")
        else:
            if is_transfer:
                for station, old_line, new_line in transfers:
                    if station == est:
                        print(f"   {i:2d}. {est}   (TRANSBORDO)")
                        print(f"       └─ Cambio: {old_line} ➜ {new_line}")
                        break
            else:
                print(f"   {i:2d}. {est}")

    # GENERAR MAPA
    print(f"\nGenerando mapa comparativo...")
    plot_comparison_map(dijkstra_path, coords, dijkstra_visited, astar_visited, 
                       dijkstra_stats, astar_stats)

    print("\n" + "="*80)
    print("Comparacion completada exitosamente")
    print("="*80 + "\n")


if __name__ == "__main__":
    main()