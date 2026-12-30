"""高德地图服务封装 - 直接调用REST API"""

import re
from typing import List, Dict, Any, Optional
import httpx
from ..config import get_settings
from ..models.schemas import Location, POIInfo, WeatherInfo

_COORD_RE = re.compile(r"^\s*-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?\s*$")
_ROUTE_TYPE_NAMES = {"walking": "步行", "driving": "驾车", "transit": "公交/地铁"}


def _parse_polyline(text: str) -> List[List[float]]:
    """解析高德 polyline 字符串 'lng,lat;lng,lat' → [[lng, lat], ...]"""
    points: List[List[float]] = []
    for seg in str(text or "").split(";"):
        seg = seg.strip()
        if not seg or "," not in seg:
            continue
        try:
            lng_s, lat_s = seg.replace(" ", "").split(",")[:2]
            points.append([round(float(lng_s), 6), round(float(lat_s), 6)])
        except (TypeError, ValueError):
            continue
    return points


def _format_duration(seconds: int) -> str:
    minutes = int(round(max(0, seconds) / 60))
    if minutes < 1:
        return "不到1分钟"
    if minutes < 60:
        return f"{minutes}分钟"
    hours, rem = divmod(minutes, 60)
    return f"{hours}小时{rem}分钟" if rem else f"{hours}小时"


def _format_distance(meters: float) -> str:
    if meters < 1000:
        return f"{int(round(meters))}m"
    return f"{meters / 1000:.1f}km"


class AmapService:
    """高德地图服务封装类"""

    def __init__(self):
        settings = get_settings()
        self.api_key = settings.amap_api_key
        self.base_url = "https://restapi.amap.com"

        if not self.api_key:
            raise ValueError("高德地图API Key未配置，请在.env文件中设置AMAP_API_KEY")

        # 复用持久连接池（线程安全），避免每次请求重建 TLS 握手
        self._client = httpx.Client(
            timeout=httpx.Timeout(12.0, connect=5.0),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )

    def _request(self, path: str, params: Dict[str, Any], retries: int = 2) -> Dict[str, Any]:
        """发送请求（带短暂指数退避重试）"""
        import time
        req_params = dict(params)
        req_params["key"] = self.api_key
        last_err: Optional[Exception] = None
        for attempt in range(retries + 1):
            try:
                resp = self._client.get(f"{self.base_url}{path}", params=req_params)
                resp.raise_for_status()
                return resp.json()
            except Exception as e:
                last_err = e
                if attempt < retries:
                    time.sleep(0.25 * (2 ** attempt))
        if last_err:
            raise last_err
        return {}

    def search_poi(self, keywords: str, city: str, citylimit: bool = True) -> List[POIInfo]:
        """搜索POI（带缓存）"""
        from .cache_service import get_cache_service, TTL_POI

        cache = get_cache_service()
        cache_key = f"amap:poi:{city}:{keywords}:{int(citylimit)}"
        cached = cache.get(cache_key)
        if isinstance(cached, list):
            try:
                return [POIInfo(**item) for item in cached]
            except Exception:
                pass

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
                    loc_raw = poi.get("location", "")
                    if not isinstance(loc_raw, str) or "," not in loc_raw:
                        continue
                    loc = loc_raw.split(",")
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
                if pois:
                    cache.set(cache_key, [p.model_dump() for p in pois], ttl=TTL_POI)
                return pois
            return []
        except Exception as e:
            print(f"[ERROR] POI搜索失败: {e}")
            return []

    def get_poi_photos(self, poi_id: str) -> List[str]:
        """获取POI图片列表（带缓存）"""
        from .cache_service import get_cache_service, TTL_POI

        if not poi_id:
            return []
        cache = get_cache_service()
        cache_key = f"amap:photos:{poi_id}"
        cached = cache.get(cache_key)
        if isinstance(cached, list):
            return cached

        try:
            data = self._request("/v3/place/detail", {"id": poi_id, "extensions": "all"})

            if data.get("status") == "1" and data.get("pois"):
                photos = data["pois"][0].get("photos", [])
                urls = [p.get("url", "") for p in photos if p.get("url")]
                cache.set(cache_key, urls, ttl=TTL_POI)
                return urls
            return []
        except Exception as e:
            print(f"[ERROR] 获取POI图片失败: {e}")
            return []

    def get_weather(self, city: str) -> List[WeatherInfo]:
        """查询天气（带 2 小时短缓存）"""
        from .cache_service import get_cache_service, TTL_WEATHER

        cache = get_cache_service()
        cache_key = f"amap:weather:{city}"
        cached = cache.get(cache_key)
        if isinstance(cached, list):
            try:
                return [WeatherInfo(**item) for item in cached]
            except Exception:
                pass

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
                if weather_list:
                    cache.set(cache_key, [w.model_dump() for w in weather_list], ttl=TTL_WEATHER)
                return weather_list
            return []
        except Exception as e:
            print(f"[ERROR] 天气查询失败: {e}")
            return []

    def _resolve_point(self, address: str, city: Optional[str] = None) -> Optional[str]:
        """地址/坐标 → 'lng,lat'；本身已是坐标则直接返回（避免多余地理编码）"""
        text = (address or "").strip()
        if not text:
            return None
        if _COORD_RE.match(text):
            lng_s, lat_s = text.replace(" ", "").split(",")[:2]
            return f"{float(lng_s)},{float(lat_s)}"
        loc = self.geocode(text, city)
        if not loc:
            return None
        return f"{loc.longitude},{loc.latitude}"

    def _query_route(self, origin: str, destination: str, route_type: str,
                     city: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """调用一次高德路线接口，解析出 {distance, duration, polyline}；无方案返回 None"""
        if route_type == "walking":
            path = "/v3/direction/walking"
        elif route_type == "driving":
            path = "/v3/direction/driving"
        else:
            path = "/v3/direction/transit/integrated"

        params: Dict[str, Any] = {"origin": origin, "destination": destination}
        if route_type == "transit" and city:
            params["city"] = city

        data = self._request(path, params)
        if data.get("status") != "1":
            return None
        route = data.get("route") or {}

        polyline: List[List[float]] = []
        if route_type == "transit":
            transits = route.get("transits") or []
            if not transits:
                return None
            t = transits[0]
            for seg in t.get("segments") or []:
                walking = seg.get("walking") or {}
                for step in walking.get("steps") or []:
                    polyline.extend(_parse_polyline(step.get("polyline") or ""))
                for busline in ((seg.get("bus") or {}).get("buslines") or [])[:1]:
                    polyline.extend(_parse_polyline(busline.get("polyline") or ""))
            dist = float(t.get("distance") or 0)
            dur = int(float(t.get("duration") or 0))
        else:
            paths = route.get("paths") or []
            if not paths:
                return None
            p = paths[0]
            for step in p.get("steps") or []:
                polyline.extend(_parse_polyline(step.get("polyline") or ""))
            dist = float(p.get("distance") or 0)
            dur = int(float(p.get("duration") or 0))

        return {"distance": dist, "duration": dur, "polyline": polyline}

    def plan_route(
        self,
        origin_address: str,
        destination_address: str,
        origin_city: Optional[str] = None,
        destination_city: Optional[str] = None,
        route_type: str = "walking"
    ) -> Dict[str, Any]:
        """规划路线（带 7 天路线腿缓存）：返回 {distance, duration, route_type, description, polyline}"""
        from .cache_service import get_cache_service, TTL_ROUTE

        try:
            origin = self._resolve_point(origin_address, origin_city)
            destination = self._resolve_point(destination_address, destination_city)
            if not origin or not destination:
                return {}

            rtype = route_type if route_type in ("walking", "driving", "transit") else "walking"
            city = origin_city or destination_city

            cache = get_cache_service()
            cache_key = f"amap:route:{origin}:{destination}:{rtype}:{city or ''}"
            cached = cache.get(cache_key)
            if isinstance(cached, dict) and cached.get("distance") is not None:
                return cached

            result = self._query_route(origin, destination, rtype, city)
            if not result and rtype == "transit":
                # 公交无方案（线路覆盖不足/距离太短）时降级为步行
                rtype = "walking"
                result = self._query_route(origin, destination, rtype, city)
            if not result:
                return {}

            distance = float(result["distance"])
            duration = int(result["duration"])
            name = _ROUTE_TYPE_NAMES.get(rtype, rtype)
            description = f"{name}约{_format_duration(duration)} · {_format_distance(distance)}"
            payload = {
                "distance": distance,
                "duration": duration,
                "route_type": rtype,
                "description": description,
                "polyline": result["polyline"],
            }
            cache.set(cache_key, payload, ttl=TTL_ROUTE)
            return payload
        except Exception as e:
            print(f"[ERROR] 路线规划失败: {e}")
            return {}

    def geocode(self, address: str, city: Optional[str] = None) -> Optional[Location]:
        """地理编码（带缓存）"""
        from .cache_service import get_cache_service, TTL_POI

        cache = get_cache_service()
        cache_key = f"amap:geo:{city or ''}:{address}"
        cached = cache.get(cache_key)
        if isinstance(cached, dict) and "longitude" in cached and "latitude" in cached:
            return Location(longitude=float(cached["longitude"]), latitude=float(cached["latitude"]))

        try:
            params = {"address": address}
            if city:
                params["city"] = city

            data = self._request("/v3/geocode/geo", params)

            if data.get("status") == "1" and data.get("geocodes"):
                loc_str = data["geocodes"][0].get("location", "")
                if "," in loc_str:
                    lng, lat = loc_str.split(",")[:2]
                    loc = Location(longitude=float(lng), latitude=float(lat))
                    cache.set(cache_key, loc.model_dump(), ttl=TTL_POI)
                    return loc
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
