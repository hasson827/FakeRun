"""路线引擎 - 处理路线加载、解析和优化"""

import json
import logging
from pathlib import Path
from typing import Union, List

from ..models.route import Route, RoutePoint
from .location_simulator import CoordinateConverter

logger = logging.getLogger(__name__)


class RouteEngine:
    """
    路线引擎
    
    功能：
    - 加载多种格式的路线文件
    - 坐标系转换
    - 路线插值（根据速度生成均匀点）
    - 路线验证
    """
    
    @staticmethod
    def load(path: Union[str, Path], format: str = "auto") -> Route:
        """
        加载路线文件
        
        Args:
            path: 文件路径
            format: 文件格式 ("auto", "json", "gpx", "csv")
        
        Returns:
            Route: 路线对象
        """
        path = Path(path)
        
        if not path.exists():
            raise FileNotFoundError(f"路线文件不存在: {path}")
        
        # 自动检测格式
        if format == "auto":
            suffix = path.suffix.lower().lstrip('.')
            # 对于 .txt 文件，尝试作为 JSON 处理（兼容原项目）
            format = 'json' if suffix == 'txt' else suffix
        
        logger.info(f"加载路线文件: {path} (格式: {format})")
        
        content = path.read_text(encoding='utf-8')
        
        if format == 'json':
            return RouteEngine._load_json(content, path.stem)
        elif format in ('gpx', 'xml'):
            return Route.from_gpx(content, path.stem)
        elif format == 'csv':
            return RouteEngine._load_csv(content, path.stem)
        else:
            raise ValueError(f"不支持的路线格式: {format}")
    
    @staticmethod
    def _load_json(content: str, name: str) -> Route:
        """加载 JSON 格式路线"""
        content = content.strip()
        
        # 检测格式：如果是标准 JSON 数组，直接解析
        if content.startswith('['):
            data = json.loads(content)
        else:
            # 处理原项目的格式: {"lng": ..., "lat": ...},{...}（没有方括号包裹）
            data = json.loads(f"[{content}]")
        
        points = []
        for item in data:
            lng = float(item['lng'])
            lat = float(item['lat'])
            
            # 检测坐标系并转换
            # 百度坐标范围大致在 73-135E, 3-54N
            if 73 <= lng <= 135 and 3 <= lat <= 54:
                logger.debug(f"检测到百度坐标，转换为 WGS-84")
                lng, lat = CoordinateConverter.bd09_to_wgs84(lng, lat)
            
            points.append(RoutePoint(lat=lat, lng=lng))
        
        return Route(name=name, points=points)
    
    @staticmethod
    def _load_csv(content: str, name: str) -> Route:
        """加载 CSV 格式路线"""
        import csv
        import io
        
        points = []
        reader = csv.DictReader(io.StringIO(content))
        
        for row in reader:
            lat = float(row.get('lat', row.get('latitude', 0)))
            lng = float(row.get('lng', row.get('longitude', row.get('lon', 0))))
            alt = float(row['altitude']) if 'altitude' in row else None
            
            points.append(RoutePoint(lat=lat, lng=lng, altitude=alt))
        
        return Route(name=name, points=points)
    
    @staticmethod
    def interpolate_by_speed(route: Route, speed_ms: float, dt: float = 0.2) -> List[RoutePoint]:
        """
        根据速度对路线进行插值
        
        类似原项目的 fixLockT 函数：
        - speed_ms: 速度（米/秒）
        - dt: 时间间隔（秒）
        - 返回插值后的点列表
        
        算法：
        1. 计算相邻两点之间的距离
        2. 根据速度和时间间隔，计算需要多少中间点
        3. 线性插值生成中间点
        """
        from geopy.distance import geodesic
        
        if len(route.points) < 2:
            return route.points
        
        interpolated = []
        
        for i in range(len(route.points)):
            a = route.points[i]
            b = route.points[(i + 1) % len(route.points)]
            
            # 计算两点间距离
            distance = geodesic(
                (a.lat, a.lng),
                (b.lat, b.lng)
            ).meters
            
            # 根据速度和时间间隔计算步数
            # steps = distance / (speed_ms * dt)
            steps = max(1, int(distance / (speed_ms * dt)))
            
            # 生成插值点
            for j in range(steps):
                ratio = j / steps
                lat = a.lat + (b.lat - a.lat) * ratio
                lng = a.lng + (b.lng - a.lng) * ratio
                alt = None
                if a.altitude is not None and b.altitude is not None:
                    alt = a.altitude + (b.altitude - a.altitude) * ratio
                
                interpolated.append(RoutePoint(lat=lat, lng=lng, altitude=alt))
        
        # 添加最后一个点
        interpolated.append(route.points[-1])
        
        logger.debug(f"路线插值: {len(route.points)} 点 -> {len(interpolated)} 点")
        return interpolated
    
    @staticmethod
    def save(route: Route, path: Union[str, Path], format: str = "auto") -> None:
        """
        保存路线到文件
        
        Args:
            route: 路线对象
            path: 保存路径
            format: 文件格式
        """
        path = Path(path)
        
        if format == "auto":
            format = path.suffix.lower().lstrip('.')
        
        if format == 'gpx':
            content = route.to_gpx()
        elif format == 'json':
            content = json.dumps([
                {"lat": p.lat, "lng": p.lng, "altitude": p.altitude}
                for p in route.points
            ], indent=2)
        else:
            raise ValueError(f"不支持的保存格式: {format}")
        
        path.write_text(content, encoding='utf-8')
        logger.info(f"路线已保存: {path}")
    
    @staticmethod
    def create_circle(
        center_lat: float,
        center_lng: float,
        radius_meters: float,
        num_points: int = 36,
        name: str = "circle"
    ) -> Route:
        """
        创建圆形路线
        
        Args:
            center_lat: 中心点纬度
            center_lng: 中心点经度
            radius_meters: 半径（米）
            num_points: 点的数量
            name: 路线名称
        
        Returns:
            Route: 圆形路线
        """
        import math
        
        # 1 度纬度约等于 111km
        # 1 度经度约等于 111km * cos(纬度)
        lat_delta = radius_meters / 111000
        lng_delta = radius_meters / (111000 * math.cos(math.radians(center_lat)))
        
        points = []
        for i in range(num_points):
            angle = 2 * math.pi * i / num_points
            lat = center_lat + lat_delta * math.sin(angle)
            lng = center_lng + lng_delta * math.cos(angle)
            points.append(RoutePoint(lat=lat, lng=lng))
        
        # 闭合圆形
        points.append(points[0])
        
        return Route(name=name, points=points)
    
    @staticmethod
    def validate(route: Route) -> list[str]:
        """
        验证路线有效性
        
        Returns:
            list[str]: 错误信息列表，为空表示有效
        """
        errors = []
        
        if len(route.points) < 2:
            errors.append("路线至少需要 2 个点")
        
        for i, point in enumerate(route.points):
            if not (-90 <= point.lat <= 90):
                errors.append(f"点 {i}: 纬度 {point.lat} 超出范围")
            if not (-180 <= point.lng <= 180):
                errors.append(f"点 {i}: 经度 {point.lng} 超出范围")
        
        return errors
