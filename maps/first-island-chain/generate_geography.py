import geopandas as gpd
import pandas as pd
import os

def generate_first_island_chain():
    print("正在從 Natural Earth 下載行政區劃數據 (約 15MB)...")
    # 直接讀取 Natural Earth 託管在 GitHub 的數據快照
    url = "https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_1_states_provinces.zip"
    
    try:
        world = gpd.read_file(url)
    except Exception as e:
        print(f"下載失敗: {e}，請檢查網路連線。")
        return

    print("正在過濾目標區域...")
    
    # 1. 定義篩選邏輯
    targets = {
        "CN": {
            "provinces": ["Fujian", "Zhejiang", "Guangdong"],
            "side": "PLA",
            "mapping": {
                "Fujian": "CN_FUJIAN",
                "Zhejiang": "CN_ZHEJIANG",
                "Guangdong": "CN_GUANGDONG"
            }
        },
        "JP": {
            "provinces": ["Okinawa", "Kagoshima"],
            "side": "US_JAPAN",
            "mapping": {
                "Okinawa": "JP_OKINAWA",
                "Kagoshima": "JP_KAGOSHIMA"
            }
        },
        "PH": {
            "provinces": ["Cagayan Valley", "Ilocos", "Cordillera", "Batanes"],
            "side": "PHILIPPINES",
            "mapping": {
                "Cagayan Valley": "PH_NORTH_LUZON",
                "Ilocos": "PH_NORTH_LUZON",
                "Cordillera": "PH_NORTH_LUZON",
                "Batanes": "PH_NORTH_LUZON"
            }
        }
    }

    # 2. 篩選並處理屬性
    subset_list = []
    for iso, info in targets.items():
        # 篩選國家與省份名稱
        res = world[(world['iso_a2'] == iso) & (world['name'].isin(info['provinces']))].copy()
        
        # 映射規格書要求的 properties
        res['country'] = iso
        res['side'] = info['side']
        res['name_local'] = res['name_local'] # 保留原始在地名稱
        res['territory_id'] = res['name'].map(info['mapping'])
        
        # 只保留需要的欄位
        res = res[['name', 'name_local', 'country', 'territory_id', 'side', 'geometry']]
        subset_list.append(res)

    combined = pd.concat(subset_list)

    # 3. 地理簡化與裁剪 (Bounding Box)
    # 規格：SW (18.0, 110.0), NE (34.0, 132.0)
    print("正在進行地理裁剪與簡化...")
    combined = combined.cx[110.0:132.0, 18.0:34.0]
    
    # 簡化精度，確保檔案體積小於 2MB (0.005 是一個平衡點)
    combined['geometry'] = combined['geometry'].simplify(0.005, preserve_topology=True)

    # 4. 輸出檔案
    output_path = "geography.geojson"
    combined.to_file(output_path, driver='GeoJSON')
    
    file_size = os.path.getsize(output_path) / (1024 * 1024)
    print(f"成功產出: {output_path}")
    print(f"最終區域數量: {len(combined)}")
    print(f"檔案大小: {file_size:.2f} MB")

if __name__ == "__main__":
    generate_first_island_chain()