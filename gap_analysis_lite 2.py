import geopandas as gpd
import folium
from folium import plugins
import os

print("--- STARTING OPTIMIZED MAP GENERATION ---")
# GET SCRIPT LOCATION
script_dir = os.path.dirname(os.path.abspath(__file__))

# 1. LOAD DATA (Force paths to be relative to this script)
risk_file = os.path.join(script_dir, "Hex_High_Risk.geojson")
zones_file = os.path.join(script_dir, "Global_Strong_MPAs.geojson") # UPDATED FILENAME HERE # Or  "Analyzed_Restricted_Zones.geojson"

if not os.path.exists(risk_file):
    print(f"[ERROR] {risk_file} not found.")
    exit()

# Load Hexagons
print("Loading Risk Hexagons...")
risk_hex = gpd.read_file(risk_file)

# Load Zones (The Heavy Layer)
if os.path.exists(zones_file):
    print("Loading Protected Zones...")
    zones = gpd.read_file(zones_file)
else:
    print("[WARNING] Zones not found. creating empty layer.")
    zones = gpd.GeoDataFrame(columns=['geometry'], geometry='geometry', crs="EPSG:4326")

# ---------------------------------------------------------
# OPTIMIZATION STEP (CRITICAL FOR FILE SIZE)
# ---------------------------------------------------------
print("OPTIMIZING GEOMETRY (This dramatically reduces file size)...")

# A. SIMPLIFY ZONES (The Background)
# Tolerance 0.05 degrees is roughly 5km precision. 
# We don't need millimeter-perfect coastlines for a global map.
if not zones.empty:
    print(f"   -> Original Zone Vertices (approx): {zones.geometry.apply(lambda x: len(x.exterior.coords) if x and x.geom_type=='Polygon' else 0).sum()}")
    zones['geometry'] = zones.geometry.simplify(tolerance=0.1, preserve_topology=False) # Edit B: Aggressive Zone Smoothing Change the tolerance from 0.05 to 0.1 (approx 10km smoothing). For a global map, this is fine.
    # Drop all columns except maybe 'NAME' to save text space
    if 'NAME' in zones.columns:
        zones = zones[['NAME', 'geometry']]
    else:
        zones = zones[['geometry']]
# Filter out tiny zones (less than 0.1 degrees area)
zones = zones[zones.geometry.area > 0.1]

# B. SIMPLIFY HEXAGONS
# This shrinks the text size of the HTML significantly
risk_hex.geometry = risk_hex.geometry.simplify(0.001) #  0.001 is ~100m precision. 0.01 is ~1km precision. For a global map of 40km-wide zones, 1km precision is perfect and will slash file size by ~50-70%.

# ---------------------------------------------------------

# 2. SEPARATE MANAGED VS UNMANAGED
print("Calculating spatial overlap...")

# Ensure coordinate systems match
if not zones.empty and zones.crs != risk_hex.crs:
    zones = zones.to_crs(risk_hex.crs)

if not zones.empty:
    managed_overlap = gpd.sjoin(risk_hex, zones, how='inner', predicate='intersects')
    managed_ids = managed_overlap.index.unique()
    
    managed_risk = risk_hex[risk_hex.index.isin(managed_ids)]
    unmanaged_risk = risk_hex[~risk_hex.index.isin(managed_ids)]
else:
    managed_risk = risk_hex.iloc[0:0]
    unmanaged_risk = risk_hex.copy()

print(f"   -> Managed (Grey): {len(managed_risk)}")
print(f"   -> Unmanaged (Red): {len(unmanaged_risk)}")

# 3. BUILD MAP
print("Building Map...")
m = folium.Map(location=[10, 0], zoom_start=2, tiles="CartoDB dark_matter", prefer_canvas=True)

# Add Zones (Optimized)
if not zones.empty:
    folium.GeoJson(
        zones,
        name="Protected Areas",
        style_function=lambda x: {'fillColor': '#2c3e50', 'color': '#2c3e50', 'weight': 1, 'fillOpacity': 0.3},
        tooltip=folium.GeoJsonTooltip(fields=['NAME'], aliases=['Zone:']) if 'NAME' in zones.columns else None
    ).add_to(m)

# Add Managed Risk
if not managed_risk.empty:
    folium.GeoJson(
        managed_risk,
        name="Managed Risk",
        style_function=lambda x: {'fillColor': '#95a5a6', 'color': 'none', 'fillOpacity': 0.6},
        tooltip="Managed Risk"
    ).add_to(m)

# Add Unmanaged Risk
if not unmanaged_risk.empty:
    folium.GeoJson(
        unmanaged_risk,
        name="UNMANAGED RISK",
        style_function=lambda x: {'fillColor': '#e74c3c', 'color': '#c0392b', 'weight': 1, 'fillOpacity': 0.8},
        tooltip="UNMANAGED RISK"
    ).add_to(m)

# 4. EXPORT
output_map = "Map_Gap_Lite.html"
m.save(output_map)
print(f"\nSuccess! Saved optimized map to '{output_map}'.")
file_size = os.path.getsize(output_map) / (1024 * 1024)
print(f"File Size: {file_size:.2f} MB (Target: < 20 MB)")