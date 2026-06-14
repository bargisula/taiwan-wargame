// 台海總覽地圖示範兵力（與 Dashboard 共用的展示資料）
// 純展示用途，非模擬輸出。
export const DEMO_UNITS = [
  // ROC 陸軍
  { unit_id:'roc_6',     name:'第6軍團',  side:'ROC', unit_type:'GROUND',      echelon:'DIVISION',  latitude:25.10, longitude:121.35, strength:0.90, morale:0.85, ammo:0.75 },
  { unit_id:'roc_10',    name:'第10軍團', side:'ROC', unit_type:'GROUND',      echelon:'DIVISION',  latitude:24.20, longitude:120.55, strength:0.85, morale:0.80, ammo:0.70 },
  { unit_id:'roc_8',     name:'第8軍團',  side:'ROC', unit_type:'GROUND',      echelon:'DIVISION',  latitude:22.65, longitude:120.35, strength:0.80, morale:0.75, ammo:0.65 },
  { unit_id:'roc_armor', name:'裝甲旅',   side:'ROC', unit_type:'ARMORED',     echelon:'BRIGADE',   latitude:24.75, longitude:121.05, strength:0.85, morale:0.82, ammo:0.80 },
  { unit_id:'roc_ad',    name:'防空旅',   side:'ROC', unit_type:'AIR_DEFENSE', echelon:'BRIGADE',   latitude:25.30, longitude:121.60, strength:0.80, morale:0.78, ammo:0.70 },
  { unit_id:'roc_air',   name:'空軍聯隊', side:'ROC', unit_type:'AIR',         echelon:'BRIGADE',   latitude:23.60, longitude:120.45, strength:0.75, morale:0.80, ammo:0.60 },
  { unit_id:'roc_arty',  name:'砲兵群',   side:'ROC', unit_type:'ARTILLERY',   echelon:'REGIMENT',  latitude:23.10, longitude:120.60, strength:0.80, morale:0.77, ammo:0.55 },
  { unit_id:'roc_eng',   name:'工兵群',   side:'ROC', unit_type:'ENGINEER',    echelon:'BATTALION', latitude:25.00, longitude:121.20, strength:0.70, morale:0.75, ammo:0.60 },
  // ROC 海軍
  { unit_id:'roc_f124',  name:'第124艦隊 (左營)',       side:'ROC', unit_type:'NAVAL',          echelon:'FLEET',    latitude:22.704, longitude:120.280, strength:0.80, morale:0.82, ammo:0.75 },
  { unit_id:'roc_f146',  name:'第146艦隊 (澎湖/馬公)',  side:'ROC', unit_type:'NAVAL',          echelon:'FLEET',    latitude:23.565, longitude:119.586, strength:0.75, morale:0.80, ammo:0.70 },
  { unit_id:'roc_f168',  name:'第168艦隊 (蘇澳)',       side:'ROC', unit_type:'NAVAL',          echelon:'FLEET',    latitude:24.600, longitude:121.851, strength:0.78, morale:0.81, ammo:0.72 },
  { unit_id:'roc_f131',  name:'第131艦隊 (基隆)',       side:'ROC', unit_type:'NAVAL',          echelon:'FLEET',    latitude:25.128, longitude:121.742, strength:0.82, morale:0.85, ammo:0.78 },
  { unit_id:'roc_sub',   name:'第256戰隊 (潛艦)',       side:'ROC', unit_type:'SUBMARINE',      echelon:'SQUADRON', latitude:22.550, longitude:120.180, strength:0.85, morale:0.88, ammo:0.80 },
  { unit_id:'roc_mine',  name:'第192艦隊 (佈雷)',       side:'ROC', unit_type:'NAVAL_MINELAYER', echelon:'FLEET',    latitude:22.850, longitude:120.380, strength:0.70, morale:0.78, ammo:0.65 },
  // PLA
  { unit_id:'pla_73',      name:'第73集團軍', side:'PLA', unit_type:'GROUND',      echelon:'DIVISION', latitude:25.80, longitude:119.80, strength:1.0, morale:0.90, ammo:1.0 },
  { unit_id:'pla_71',      name:'第71集團軍', side:'PLA', unit_type:'GROUND',      echelon:'DIVISION', latitude:24.00, longitude:119.00, strength:0.95, morale:0.88, ammo:1.0 },
  { unit_id:'pla_amph',    name:'兩棲師',     side:'PLA', unit_type:'AMPHIBIOUS',  echelon:'DIVISION', latitude:25.10, longitude:119.50, strength:0.90, morale:0.85, ammo:0.90 },
  { unit_id:'pla_airborne',name:'空降旅',     side:'PLA', unit_type:'GROUND',      echelon:'BRIGADE',  latitude:26.30, longitude:119.30, strength:0.85, morale:0.87, ammo:0.85 },
  { unit_id:'pla_air',     name:'空軍師',     side:'PLA', unit_type:'AIR',         echelon:'DIVISION', latitude:26.00, longitude:119.60, strength:0.95, morale:0.90, ammo:0.85 },
  { unit_id:'pla_missile', name:'火箭軍旅',   side:'PLA', unit_type:'MISSILE',     echelon:'BRIGADE',  latitude:23.00, longitude:118.60, strength:0.90, morale:0.92, ammo:0.80 },
  { unit_id:'pla_rocket',  name:'火箭炮團',   side:'PLA', unit_type:'ROCKET_ARTILLERY', echelon:'REGIMENT', latitude:25.50, longitude:119.00, strength:0.90, morale:0.88, ammo:0.90 },
];
