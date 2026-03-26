"""位置模拟器 - 处理 GPS 位置模拟"""

import asyncio
import logging
import random
import math
from typing import Optional, Callable
from functools import lru_cache

from pymobiledevice3.services.dvt.instruments.location_simulation import LocationSimulation
from pymobiledevice3.services.dvt.instruments.dvt_provider import DvtProvider

from ..models.route import Route, RoutePoint
from ..models.stats import RunningStats

logger = logging.getLogger(__name__)


class LocationSimulator:
    """
    GPS 位置模拟器
    
    功能：
    - 设置单个位置
    - 模拟路线移动
    - 支持多种速度策略
    - 添加位置抖动（模拟真实 GPS 误差）
    """
    
    def __init__(self, dvt: DvtProvider):
        self.dvt = dvt
        self.location_sim = LocationSimulation(dvt)
        self._current_point: Optional[RoutePoint] = None
        self._is_running = False
        self._stats: Optional[RunningStats] = None
    
    async def connect(self) -> None:
        """连接 LocationSimulation 服务"""
        await self.location_sim.connect()
    
    async def set_location(self, lat: float, lng: float, altitude: Optional[float] = None) -> None:
        """
        设置设备位置
        
        Args:
            lat: 纬度 (WGS-84)
            lng: 经度 (WGS-84)
            altitude: 海拔（可选）
        """
        await self.location_sim.set(lat, lng)
        self._current_point = RoutePoint(lat=lat, lng=lng, altitude=altitude)
        logger.debug(f"位置设置: {lat:.6f}, {lng:.6f}")
    
    async def clear_location(self) -> None:
        """清除模拟位置，恢复真实定位"""
        await self.location_sim.clear()
        logger.info("已恢复真实定位")
    
    async def simulate_route(
        self,
        route: Route,
        speed_ms: float = 3.3,
        update_interval: float = 0.2,
        on_update: Optional[Callable[[RoutePoint, RunningStats], None]] = None,
        add_noise: bool = True,
        noise_meters: float = 2.0,
    ) -> None:
        """
        模拟沿路线移动
        
        Args:
            route: 跑步路线
            speed_ms: 速度（米/秒）
            update_interval: 位置更新间隔（秒）
            on_update: 位置更新回调
            add_noise: 是否添加 GPS 抖动
            noise_meters: 抖动范围（米）
        """
        from geopy.distance import geodesic
        
        self._is_running = True
        self._stats = RunningStats()
        self._stats.start_new_lap()
        
        logger.info(f"开始模拟跑步，路线: {route.name}, 距离: {route.total_distance:.1f}m, 速度: {speed_ms:.1f}m/s")
        
        last_point = None
        
        for point in route.points:
            if not self._is_running:
                logger.info("模拟已停止")
                break
            
            # 添加随机抖动（模拟真实 GPS）
            if add_noise and noise_meters > 0:
                noisy_point = self._add_gps_noise(point, noise_meters)
            else:
                noisy_point = point
            
            # 设置位置
            await self.set_location(noisy_point.lat, noisy_point.lng, noisy_point.altitude)
            
            # 更新统计
            if last_point:
                distance = geodesic(
                    (last_point.lat, last_point.lng),
                    (noisy_point.lat, noisy_point.lng)
                ).meters
                self._stats.update_distance(distance)
            
            self._stats.update_speed(speed_ms)
            
            # 触发回调
            if on_update:
                on_update(noisy_point, self._stats)
            
            last_point = point
            
            # 等待下一个更新点
            await asyncio.sleep(update_interval)
        
        self._stats.finish()
        logger.info(f"模拟完成，总距离: {self._stats.total_distance:.1f}m")
    
    def _add_gps_noise(self, point: RoutePoint, noise_meters: float) -> RoutePoint:
        """
        添加 GPS 噪声
        
        模拟真实 GPS 的误差，在指定范围内随机偏移
        """
        # 1 纬度约等于 111km
        # 1 经度约等于 111km * cos(纬度)
        
        lat_noise = (random.random() - 0.5) * 2 * (noise_meters / 111000)
        lng_noise = (random.random() - 0.5) * 2 * (noise_meters / (111000 * math.cos(math.radians(point.lat))))
        
        return RoutePoint(
            lat=point.lat + lat_noise,
            lng=point.lng + lng_noise,
            altitude=point.altitude,
        )
    
    def stop(self) -> None:
        """停止模拟"""
        self._is_running = False
    
    @property
    def is_running(self) -> bool:
        """是否正在模拟"""
        return self._is_running
    
    @property
    def stats(self) -> RunningStats:
        """获取统计信息"""
        return self._stats
    
    @property
    def current_point(self) -> Optional[RoutePoint]:
        """获取当前位置"""
        return self._current_point


class CoordinateConverter:
    """
    坐标系转换工具
    
    支持：
    - BD-09 (百度坐标)
    - GCJ-02 (火星坐标/国测局坐标)
    - WGS-84 (GPS 坐标)
    """
    
    X_PI = 3.14159265358979324 * 3000.0 / 180.0
    PI = 3.1415926535897932384626
    A = 6378245.0  # 长半轴
    EE = 0.00669342162296594323  # 偏心率平方
    
    @classmethod
    @lru_cache(maxsize=1024)
    def bd09_to_wgs84(cls, lng: float, lat: float) -> tuple[float, float]:
        """
        百度坐标 (BD-09) 转 GPS 坐标 (WGS-84)
        
        百度地图使用的是 BD-09 坐标系，需要转换为 WGS-84 才能在 iOS 设备上使用
        """
        # 先转 GCJ-02
        gcj_lng, gcj_lat = cls._bd09_to_gcj02(lng, lat)
        # 再转 WGS-84
        return cls._gcj02_to_wgs84(gcj_lng, gcj_lat)
    
    @classmethod
    def _bd09_to_gcj02(cls, lng: float, lat: float) -> tuple[float, float]:
        """BD-09 转 GCJ-02"""
        x = lng - 0.0065
        y = lat - 0.006
        z = math.sqrt(x * x + y * y) - 0.00002 * math.sin(y * cls.X_PI)
        theta = math.atan2(y, x) - 0.000003 * math.cos(x * cls.X_PI)
        gcj_lng = z * math.cos(theta)
        gcj_lat = z * math.sin(theta)
        return gcj_lng, gcj_lat
    
    @classmethod
    def _gcj02_to_wgs84(cls, lng: float, lat: float) -> tuple[float, float]:
        """GCJ-02 转 WGS-84"""
        if cls._out_of_china(lng, lat):
            return lng, lat
        
        dlat = cls._transform_lat(lng - 105.0, lat - 35.0)
        dlng = cls._transform_lng(lng - 105.0, lat - 35.0)
        
        radlat = lat / 180.0 * cls.PI
        magic = math.sin(radlat)
        magic = 1 - cls.EE * magic * magic
        sqrtmagic = math.sqrt(magic)
        
        dlat = (dlat * 180.0) / ((cls.A * (1 - cls.EE)) / (magic * sqrtmagic) * cls.PI)
        dlng = (dlng * 180.0) / (cls.A / sqrtmagic * math.cos(radlat) * cls.PI)
        
        wgs_lat = lat - dlat
        wgs_lng = lng - dlng
        
        return wgs_lng, wgs_lat
    
    @classmethod
    def _transform_lat(cls, lng: float, lat: float) -> float:
        """纬度转换"""
        ret = -100.0 + 2.0 * lng + 3.0 * lat + 0.2 * lat * lat
        ret += 0.1 * lng * lat + 0.2 * math.sqrt(abs(lng))
        ret += (20.0 * math.sin(6.0 * lng * cls.PI) + 20.0 * math.sin(2.0 * lng * cls.PI)) * 2.0 / 3.0
        ret += (20.0 * math.sin(lat * cls.PI) + 40.0 * math.sin(lat / 3.0 * cls.PI)) * 2.0 / 3.0
        ret += (160.0 * math.sin(lat / 12.0 * cls.PI) + 320 * math.sin(lat * cls.PI / 30.0)) * 2.0 / 3.0
        return ret
    
    @classmethod
    def _transform_lng(cls, lng: float, lat: float) -> float:
        """经度转换"""
        ret = 300.0 + lng + 2.0 * lat + 0.1 * lng * lng
        ret += 0.1 * lng * lat + 0.1 * math.sqrt(abs(lng))
        ret += (20.0 * math.sin(6.0 * lng * cls.PI) + 20.0 * math.sin(2.0 * lng * cls.PI)) * 2.0 / 3.0
        ret += (20.0 * math.sin(lng * cls.PI) + 40.0 * math.sin(lng / 3.0 * cls.PI)) * 2.0 / 3.0
        ret += (150.0 * math.sin(lng / 12.0 * cls.PI) + 300.0 * math.sin(lng / 30.0 * cls.PI)) * 2.0 / 3.0
        return ret
    
    @classmethod
    def _out_of_china(cls, lng: float, lat: float) -> bool:
        """判断是否在中国以外（中国以外无需转换）"""
        return lng < 72.004 or lng > 137.8347 or lat < 0.8293 or lat > 55.8271
