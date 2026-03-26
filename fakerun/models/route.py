"""路线数据模型"""

from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime


@dataclass
class RoutePoint:
    """路线上的单个点"""
    lat: float  # 纬度 (WGS-84)
    lng: float  # 经度 (WGS-84)
    altitude: Optional[float] = None  # 海拔 (米)
    timestamp: Optional[datetime] = None  # 时间戳
    
    def __post_init__(self):
        """验证坐标范围"""
        if not -90 <= self.lat <= 90:
            raise ValueError(f"纬度 {self.lat} 超出范围 [-90, 90]")
        if not -180 <= self.lng <= 180:
            raise ValueError(f"经度 {self.lng} 超出范围 [-180, 180]")


@dataclass
class Route:
    """跑步路线"""
    name: str
    points: List[RoutePoint]
    description: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    total_distance: Optional[float] = None  # 总距离 (米)，可自动计算
    
    def __post_init__(self):
        """自动计算总距离"""
        if self.total_distance is None and self.points:
            self.total_distance = self.calculate_distance()
    
    def calculate_distance(self) -> float:
        """计算路线总距离（米）"""
        from geopy.distance import geodesic
        
        total = 0.0
        for i in range(len(self.points) - 1):
            p1 = self.points[i]
            p2 = self.points[i + 1]
            total += geodesic(
                (p1.lat, p1.lng),
                (p2.lat, p2.lng)
            ).meters
        return total
    
    def interpolate(self, interval_meters: float = 1.0) -> "Route":
        """对路线进行插值，使点间距均匀"""
        from geopy.distance import geodesic
        
        if len(self.points) < 2:
            return self
        
        new_points = [self.points[0]]
        
        for i in range(len(self.points) - 1):
            p1 = self.points[i]
            p2 = self.points[i + 1]
            
            segment_distance = geodesic(
                (p1.lat, p1.lng),
                (p2.lat, p2.lng)
            ).meters
            
            if segment_distance < interval_meters:
                continue
            
            # 线性插值
            num_points = int(segment_distance / interval_meters)
            for j in range(1, num_points + 1):
                ratio = j / num_points
                lat = p1.lat + (p2.lat - p1.lat) * ratio
                lng = p1.lng + (p2.lng - p1.lng) * ratio
                alt = None
                if p1.altitude is not None and p2.altitude is not None:
                    alt = p1.altitude + (p2.altitude - p1.altitude) * ratio
                
                new_points.append(RoutePoint(lat=lat, lng=lng, altitude=alt))
        
        new_points.append(self.points[-1])
        
        return Route(
            name=f"{self.name}_interpolated",
            points=new_points,
            description=self.description,
        )
    
    def to_gpx(self) -> str:
        """导出为 GPX 格式"""
        gpx = ['<?xml version="1.0" encoding="UTF-8"?>']
        gpx.append('<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">')
        gpx.append(f'  <trk><name>{self.name}</name><trkseg>')
        
        for point in self.points:
            ele = f"<ele>{point.altitude}</ele>" if point.altitude else ""
            time = f"<time>{point.timestamp.isoformat()}</time>" if point.timestamp else ""
            gpx.append(
                f'    <trkpt lat="{point.lat}" lon="{point.lng}">'
                f'{ele}{time}</trkpt>'
            )
        
        gpx.append('  </trkseg></trk>')
        gpx.append('</gpx>')
        return '\n'.join(gpx)
    
    @classmethod
    def from_gpx(cls, gpx_content: str, name: str = "imported") -> "Route":
        """从 GPX 内容导入路线"""
        import xml.etree.ElementTree as ET
        
        root = ET.fromstring(gpx_content)
        
        # 处理命名空间
        ns = {'gpx': 'http://www.topografix.com/GPX/1/1'}
        
        points = []
        for trkpt in root.findall('.//gpx:trkpt', ns) or root.findall('.//trkpt'):
            lat = float(trkpt.get('lat'))
            lon = float(trkpt.get('lon'))
            
            ele_elem = trkpt.find('gpx:ele', ns) or trkpt.find('ele')
            altitude = float(ele_elem.text) if ele_elem is not None else None
            
            time_elem = trkpt.find('gpx:time', ns) or trkpt.find('time')
            timestamp = datetime.fromisoformat(time_elem.text.replace('Z', '+00:00')) if time_elem is not None else None
            
            points.append(RoutePoint(lat=lat, lng=lon, altitude=altitude, timestamp=timestamp))
        
        return cls(name=name, points=points)
