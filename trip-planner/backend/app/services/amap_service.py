"""高德地图服务封装 - 直接调用REST API"""

from typing import List, Dict, Any, Optional
import httpx
from ..config import get_settings
from ..models.schemas import Location, POIInfo, WeatherInfo


class AmapService:
    """高德地图服务封装类"""

    def __init__(self):
        settings = get_settings()
        self.api_key = settings.amap_api_key
        self.base_url = "https://restapi.amap.com"

        if not self.api_key:
            raise ValueError("高德地图API Key未配置，请在.env文件中设置AMAP_API_KEY")

    def _request(self, path: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """发送请求"""
        params["key"] = self.api_key
        with httpx.Client(timeout=30) as client:
            resp = client.get(f"{self.base_url}{path}", params=params)
            return resp.json()

    def search_poi(self, keywords: str, city: str, citylimit: bool = True) -> List[POIInfo]:
        """搜索POI"""
        try:
            data = self._request("/v3/place/text", {
                "keywords": keywords,
                "city": city,
                "citylimit": str(citylimit).lower(),
                "extensions": "all"
            })

            if data.get("status") == "1":
                pois = []
                for poi in data.get("pois", []):
                    loc = poi.get("location", "116.397128,39.916527").split(",")
                    # tel/address可能是字符串或列表，统一处理
                    tel = poi.get("tel", "")
                    if isinstance(tel, list):
                        tel = tel[0] if tel else ""
                    address = poi.get("address", "")
                    if isinstance(address, list):
                        address = address[0] if address else ""
                    pois.append(POIInfo(
                        id=poi.get("id", ""),
                        name=poi.get("name", ""),
                        type=poi.get("type", ""),
                        address=address,
                        location=Location(
                            longitude=float(loc[0]),
                            latitude=float(loc[1])
                        ),
                        tel=tel
                    ))
                return pois
            return []
        except Exception as e:
            print(f"[ERROR] POI搜索失败: {e}")
            return []

    def get_poi_photos(self, poi_id: str) -> List[str]:
        """获取POI图片列表"""
        try:
            data = self._request("/v3/place/detail", {"id": poi_id, "extensions": "all"})

            if data.get("status") == "1" and data.get("pois"):
                photos = data["pois"][0].get("photos", [])
                return [p.get("url", "") for p in photos if p.get("url")]
            return []
        except Exception as e:
            print(f"[ERROR] 获取POI图片失败: {e}")
            return []

    def get_weather(self, city: str) -> List[WeatherInfo]:
        """查询天气"""
        try:
            data = self._request("/v3/weather/weatherInfo", {
                "city": city,
                "extensions": "all"
            })

            if data.get("status") == "1":
                weather_list = []
                for item in data.get("forecasts", []):
                    for cast in item.get("casts", []):
                        weather_list.append(WeatherInfo(
                            date=cast.get("date", ""),
                            day_weather=cast.get("dayweather", ""),
                            night_weather=cast.get("nightweather", ""),
                            day_temp=int(cast.get("daytemp", 0)),
                            night_temp=int(cast.get("nighttemp", 0)),
                            wind_direction=cast.get("winddirection", ""),
                            wind_power=cast.get("windpower", "")
                        ))
                return weather_list
            return []
        except Exception as e:
            print(f"[ERROR] 天气查询失败: {e}")
            return []

    def plan_route(
        self,
        origin_address: str,
        destination_address: str,
        origin_city: Optional[str] = None,
        destination_city: Optional[str] = None,
        route_type: str = "walking"
    ) -> Dict[str, Any]:
        """规划路线"""
        try:
            # 先地理编码获取坐标
            origin_loc = self.geocode(origin_address, origin_city)
            dest_loc = self.geocode(destination_address, destination_city)

            if not origin_loc or not dest_loc:
                return {}

            origin = f"{origin_loc.longitude},{origin_loc.latitude}"
            destination = f"{dest_loc.longitude},{dest_loc.latitude}"

            path_map = {
                "walking": "/v3/direction/walking",
                "driving": "/v3/direction/driving",
                "transit": "/v3/direction/transit/integrated"
            }
            path = path_map.get(route_type, "/v3/direction/walking")

            params = {"origin": origin, "destination": destination}
            if route_type == "transit":
                if origin_city:
                    params["city"] = origin_city

            data = self._request(path, params)

            if data.get("status") == "1":
                return data.get("route", {})
            return {}
        except Exception as e:
            print(f"[ERROR] 路线规划失败: {e}")
            return {}

    def geocode(self, address: str, city: Optional[str] = None) -> Optional[Location]:
        """地理编码"""
        try:
            params = {"address": address}
            if city:
                params["city"] = city

            data = self._request("/v3/geocode/geo", params)

            if data.get("status") == "1" and data.get("geocodes"):
                loc_str = data["geocodes"][0].get("location", "116.397128,39.916527")
                lng, lat = loc_str.split(",")
                return Location(longitude=float(lng), latitude=float(lat))
            return None
        except Exception as e:
            print(f"[ERROR] 地理编码失败: {e}")
            return None

    def get_poi_detail(self, poi_id: str) -> Dict[str, Any]:
        """获取POI详情"""
        try:
            data = self._request("/v3/place/detail", {"id": poi_id})

            if data.get("status") == "1" and data.get("pois"):
                return data["pois"][0]
            return {}
        except Exception as e:
            print(f"[ERROR] 获取POI详情失败: {e}")
            return {}


# 全局服务实例
_amap_service = None


def get_amap_service() -> AmapService:
    """获取高德地图服务实例(单例模式)"""
    global _amap_service

    if _amap_service is None:
        _amap_service = AmapService()

    return _amap_service
