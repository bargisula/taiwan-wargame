import yaml
import json

def convert_infrastructure():
    try:
        with open("infrastructure_island_chain.yaml", "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except FileNotFoundError:
        print("找不到 infrastructure_island_chain.yaml，請確保檔案在同一個資料夾。")
        return

    features = []

    for fid, info in data['facilities'].items():
        if 'side' not in info:
            continue  # 跳過台灣本島設施（沒有 side 欄位）
        marker_color = "#ff0000" if info['side'] == "PLA" else "#0000ff"
        if info['side'] == "PHILIPPINES": marker_color = "#00ff00"
        if info['side'] == "JAPAN": marker_color = "#3b82f6"

        feature = {
            "type": "Feature",
            "properties": {
                "id": fid,
                "name": info.get("name", ""),
                "name_en": info.get("name_en", ""),
                "country": info.get("country", ""),
                "side": info.get("side", ""),
                "category": info.get("category", "MILITARY"),
                "sub_category": info.get("sub_category", ""),
                "territory_id": info.get("territory_id", ""),
                "strategic_value": info.get("strategic_value", 0),
                "hardness": info.get("hardness", 0),
                "capacity": info.get("capacity", ""),
                "notes": info.get("notes", ""),
                "marker-color": marker_color,
                "marker-size": "medium",
            },
            "geometry": {
                "type": "Point",
                "coordinates": [info["lng"], info["lat"]]
            }
        }
        features.append(feature)

    geojson_output = {
        "type": "FeatureCollection",
        "features": features
    }

    with open("facilities.geojson", "w", encoding="utf-8") as f:
        json.dump(geojson_output, f, ensure_ascii=False, indent=2)

    print(f"成功產出: facilities.geojson（共 {len(features)} 個設施）")

if __name__ == "__main__":
    convert_infrastructure()
