import geopandas as gpd
import pandas as pd
import os

# --- 1. SETUP PATHS ---
script_dir = os.path.dirname(os.path.abspath(__file__))
parent_data_folder = os.path.join(script_dir, "WDPA_WDOECM_Dec2025_Public_all_shp")

files_to_check = [
    os.path.join(parent_data_folder, "WDPA_WDOECM_Dec2025_Public_all_shp_0", "WDPA_WDOECM_Dec2025_Public_all_shp-polygons.shp"),
    os.path.join(parent_data_folder, "WDPA_WDOECM_Dec2025_Public_all_shp_1", "WDPA_WDOECM_Dec2025_Public_all_shp-polygons.shp"),
    os.path.join(parent_data_folder, "WDPA_WDOECM_Dec2025_Public_all_shp_2", "WDPA_WDOECM_Dec2025_Public_all_shp-polygons.shp")
]

# --- 2. FILTERS ---
pssa_names = [
    "Great Barrier Reef", "Sabana", "Malpelo", "Florida Keys", 
    "Wadden", "Paracas", "Western European", "Torres Strait", 
    "Canary", "Galapagos", "Baltic", "Papahānaumokuākea", 
    "Bonifacio", "Saba Bank", "Jomard", "Tubbataha",
    "Dogger", "Helcom", "Ospar", "North Sea"
]

# Strict IUCN Categories (I-IV)
strict_categories = ['Ia', 'Ib', 'II', 'III', 'IV']

strong_mpas = []

print("--- STARTING ROBUST EXTRACTION ---")
print("Scanning for MARINE zones (using Fallback Logic)...")

for file_path in files_to_check:
    if os.path.exists(file_path):
        print(f"\nProcessing: {os.path.basename(os.path.dirname(file_path))}...")
        try:
            # Load file (read only columns we might need to save RAM, if pyogrio supports it)
            gdf = gpd.read_file(file_path, engine="pyogrio")
            
            # FORCE UPPERCASE COLUMNS
            gdf.columns = gdf.columns.str.upper()

            # --- ROBUST MARINE FILTER ---
            if 'MARINE' in gdf.columns:
                # Standard Method: 0=Land, 1=Coastal, 2=Marine
                gdf['MARINE'] = pd.to_numeric(gdf['MARINE'], errors='coerce')
                marine_subset = gdf[gdf['MARINE'].isin([1, 2])]
                print(f"  -> Used 'MARINE' column filter.")
                
            elif 'GIS_M_AREA' in gdf.columns:
                # Fallback Method: If it has marine area > 0, it's marine.
                gdf['GIS_M_AREA'] = pd.to_numeric(gdf['GIS_M_AREA'], errors='coerce')
                marine_subset = gdf[gdf['GIS_M_AREA'] > 0.0]
                print(f"  -> 'MARINE' column missing. Used 'GIS_M_AREA' > 0 instead.")
                
            else:
                # Emergency Fallback: No marine data found, keep everything (RISKY)
                # But we filter heavily by IUCN/Name later, so it might be okay.
                print("  -> Warning: No Marine columns found. Checking all rows...")
                marine_subset = gdf

            # FILTER 1: PSSA Names (Search inside the marine subset)
            pattern = "|".join(pssa_names)
            matches_name = marine_subset[marine_subset['NAME'].str.contains(pattern, case=False, na=False)]
            
            # FILTER 2: Strict IUCN Categories (Search inside the marine subset)
            if 'IUCN_CAT' in marine_subset.columns:
                matches_iucn = marine_subset[marine_subset['IUCN_CAT'].isin(strict_categories)]
            else:
                matches_iucn = gpd.GeoDataFrame() # Empty if column missing

            # Combine
            combined = pd.concat([matches_name, matches_iucn])
            
            # Deduplicate
            if 'WDPAID' in combined.columns:
                combined = combined.drop_duplicates(subset=['WDPAID'])
            
            if not combined.empty:
                print(f"  -> Found {len(combined)} zones.")
                strong_mpas.append(combined)
            else:
                print("  -> No matching zones in this file.")
                
        except Exception as e:
            print(f"  -> Error: {e}")

# --- 3. SAVE ---
if strong_mpas:
    print("\nMerging layers...")
    final_layer = pd.concat(strong_mpas, ignore_index=True)
    
    # Tagging
    final_layer['type'] = 'Strict MPA'
    final_layer.loc[final_layer['NAME'].str.contains(pattern, case=False, na=False), 'type'] = 'PSSA'
    
    output = "Global_Strong_MPAs.geojson"
    final_layer.to_file(output, driver="GeoJSON")
    print(f"Success! Saved {len(final_layer)} zones to '{output}'.")
else:
    print("\nNo zones found.")