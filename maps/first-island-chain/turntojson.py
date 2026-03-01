import yaml
import json

def convert_infrastructure():
    # 1. 讀取你之前的 infrastructure.yaml
    try:
        with open("infrastructure.yaml", "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except FileNotFoundError:
        print("找不到 infrastructure.yaml，請確保檔案在同一個資料夾。")
        return

    features = []

    # 2. 遍歷所有設施，轉換為 GeoJSON Feature
    for fid, info in data['facilities'].items():
        # 設定點的顏色 (SimpleStyle 規範)
        # PLA = 紅色, US/Japan = 藍色, Philippines = 綠色
        marker_color = "#ff0000" if info['side'] == "PLA" else "#0000ff"
        if info['side'] == "PHILIPPINES": marker_color = "#00ff00"

        feature = {
            "type": "Feature",
            "properties": {
                "id": fid,
                "name": info['name'],
                "category": info['category'],
                "side": info['side'],
                "marker-symbol": "airport" if "AFB" in fid else "harbor", # 圖示
                "marker-color": marker_color, # 顏色
                "marker-size": "medium"
            },
            "geometry": {
                "type": "Point",
                "coordinates": [info['lng'], info['lat']] # GeoJSON 是 [經度, 緯度]
            }
        }
        features.append(feature)

    # 3. 封裝成 FeatureCollection
    geojson_output = {
        "type": "FeatureCollection",
        "features": features
    }

    # 4. 儲存檔案
    with open("facilities.geojson", "w", encoding="utf-8") as f:
        json.dump(geojson_output, f, ensure_ascii=False, indent=2)

    print("成功產出: facilities.geojson")

if __name__ == "__main__":
    convert_infrastructure()