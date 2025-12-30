"""
Codigo para la extracción de las distancias de los nodos del mapa del metro de Londres (KML)
y su exportación en formato CSV para la visualización de distancias y coordenadas de las interestaciones

Para mayor entendimiento y función, leer readme.md

"""
import xml.etree.ElementTree as ET # Para leer el KML (XML)
import pandas as pd                # Para manejar los datos y crear el CSV
import re                          # Para extraer nombres de las cadenas de texto
import numpy as np                 # Para usar valores nulos (NaN)
import math                        # Para los cálculos de distancia

def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calcula la distancia haversine entre dos puntos en la tierra (en metros).
    """
    R = 6371000  # Radio de la Tierra en metros

    phi_1 = math.radians(lat1)
    phi_2 = math.radians(lat2)

    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = math.sin(delta_phi / 2.0)**2 + \
        math.cos(phi_1) * math.cos(phi_2) * \
        math.sin(delta_lambda / 2.0)**2
    
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    meters = R * c  # Distancia en metros
    return meters

print("Iniciando el procesamiento del archivo KML con cálculo de distancia...")

# --- 1. Definir el namespace del KML ---
ns = {'kml': 'http://www.opengis.net/kml/2.2'}
segments = []

kml_file_to_parse = 'Nodes London Train.kml' 

# --- 2. Parsear (leer) el archivo KML ---
try:
    tree = ET.parse(kml_file_to_parse) 
    root = tree.getroot()

    print(f"Leyendo archivo '{kml_file_to_parse}'...")
    
    for placemark in root.findall('.//kml:Placemark', ns):
        try:
            style_url_node = placemark.find('kml:styleUrl', ns)
            name_node = placemark.find('kml:name', ns)
            coords_node = placemark.find('.//kml:coordinates', ns)

            if style_url_node is None or name_node is None or coords_node is None:
                continue

            linea = style_url_node.text.strip().lstrip('#')
            name_text = name_node.text.strip()
            coords_text = coords_node.text.strip()

            # --- 3. Limpiar los datos extraídos ---
            
            # A. Extraer origen y destino
            match = re.search(r'(.*)\s+to\s+([\w\s\(\)&\-\.,\']+)$', name_text)
            if match:
                origen_bruto = match.group(1).strip()
                nombre_destino = match.group(2).strip()
                if origen_bruto.startswith(linea + " - "):
                    nombre_origen = origen_bruto.replace(linea + " - ", "").strip()
                else:
                    nombre_origen = origen_bruto
            else:
                continue
            
            # B. Extraer las coordenadas
            all_coords = [c.strip() for c in re.split(r'\s+', coords_text) if c.strip()]
            if not all_coords:
                continue
            
            orig_coords = all_coords[0].split(',') 
            dest_coords = all_coords[-1].split(',') 
            
            lon_origen = float(orig_coords[0])
            lat_origen = float(orig_coords[1])
            lon_destino = float(dest_coords[0])
            lat_destino = float(dest_coords[1])

            # --- 4. CALCULAR DISTANCIA ---
            distancia_m = haversine_distance(lat_origen, lon_origen, lat_destino, lon_destino)

            segments.append({
                'linea': linea,
                'nombre_origen': nombre_origen,
                'nombre_destino': nombre_destino,
                'lat_origen': lat_origen,
                'lon_origen': lon_origen,
                'lat_destino': lat_destino,
                'lon_destino': lon_destino,
                'distancia_m': distancia_m 
            })

        except Exception as e:
            print(f"Error procesando un tramo: {name_text}. Error: {e}")
            continue
    
    print(f"Se encontraron {len(segments)} segmentos en el KML.")

    # --- 5. Crear el DataFrame ---
    df = pd.DataFrame(segments)
    
    df['sentido'] = pd.NA # Añadir columna 'sentido' vacía

    # --- 6. Añadir la columna 'bidireccional' ---
    print("Añadiendo columna 'bidireccional'...")
    df['bidireccional'] = True

    # Aplicar la excepción del aeropuerto
    cond1 = (df['linea'] == 'Piccadilly') & \
            (df['nombre_origen'].str.contains('Hatton Cross', na=False)) & \
            (df['nombre_destino'].str.contains('Heathrow Terminal 4', na=False))
    
    cond2 = (df['linea'] == 'Piccadilly') & \
            (df['nombre_origen'].str.contains('Heathrow Terminal 4', na=False)) & \
            (df['nombre_destino'].str.contains('Heathrow Terminals 2 & 3', na=False))

    df.loc[cond1 | cond2, 'bidireccional'] = False
    print("Excepciones unidireccionales aplicadas.")
    
    # --- 7. Reordenar y guardar el archivo CSV ---
    column_order = [
        'linea', 'sentido', 'nombre_origen', 'nombre_destino', 'distancia_m', 
        'lat_origen', 'lon_origen', 'lat_destino', 'lon_destino', 'bidireccional'
    ]
    
    existing_cols_ordered = [col for col in column_order if col in df.columns]
    df_final = df[existing_cols_ordered]
    
    output_filename = 'tramos_estaciones_con_distancia.csv'
    # Usamos utf-8-sig para mejor compatibilidad con acentos en Excel
    df_final.to_csv(output_filename, index=False, encoding='utf-8-sig') 

    print(f"\n¡Éxito! Archivo '{output_filename}' guardado con {len(df_final)} filas.")
    print("\nVerificación de los tramos marcados como unidireccionales:")
    print(df_final[df_final['bidireccional'] == False][['linea', 'nombre_origen', 'nombre_destino', 'distancia_m', 'bidireccional']])

except FileNotFoundError:
    print(f"Error: No se encontró el archivo '{kml_file_to_parse}'.")
    print("Asegúrate de que el archivo KML esté en la misma carpeta que este script.")
except Exception as e:
    print(f"Ocurrió un error inesperado: {e}")


"""
Codigo realizado y escrito por Luis Angel Cruz Tenorio.
Github: https://github.com/cruznoise
"""