"""跑步会话 - 管理单次跑步的完整生命周期"""

import asyncio
import logging
import random
import time
from typing import Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime

from pymobiledevice3.services.dvt.instruments.dvt_provider import DvtProvider

from ..models.route import Route, RoutePoint
from ..models.stats import RunningStats
from ..core.location_simulator import LocationSimulator
from ..core.route_engine import RouteEngine
from .pace_strategies import PaceStrategy, ConstantPaceStrategy

logger = logging.getLogger(__name__)


@dataclass
class SessionConfig:
    """会话配置"""
    route: Route
    pace_strategy: PaceStrategy = field(default_factory=lambda: ConstantPaceStrategy())
    update_interval: float = 0.2  # 更新间隔（秒）
    add_gps_noise: bool = True
    gps_noise_meters: float = 2.0
    loop: bool = True
    max_laps: Optional[int] = None


class RunningSession:
    """跑步会话管理"""
    
    def __init__(self, dvt: DvtProvider):
        self.dvt = dvt
        self.simulator = LocationSimulator(dvt)
        self.config: Optional[SessionConfig] = None
        
        self._is_running = False
        self._is_paused = False
        self._current_lap = 0
        self._stats = RunningStats()
        
        self._on_location_update: Optional[Callable[[RoutePoint, RunningStats], None]] = None
        self._on_lap_complete: Optional[Callable[[int, RunningStats], None]] = None
        self._on_finish: Optional[Callable[[RunningStats], None]] = None
    
    def configure(self, config: SessionConfig) -> None:
        """配置会话"""
        self.config = config
        self._stats = RunningStats()
        logger.info(f"会话已配置: 路线={config.route.name}, 距离={config.route.total_distance:.1f}m")
    
    async def start(self) -> RunningStats:
        """开始跑步会话"""
        if not self.config:
            raise RuntimeError("请先配置会话")
        
        self._is_running = True
        self._is_paused = False
        self._current_lap = 0
        self._stats = RunningStats()
        
        # 连接 LocationSimulator
        await self.simulator.connect()
        
        logger.info("=" * 50)
        logger.info(f"开始跑步: {self.config.route.name}")
        logger.info(f"路线距离: {self.config.route.total_distance:.1f}m")
        logger.info(f"配速策略: {self.config.pace_strategy.__class__.__name__}")
        logger.info("=" * 50)
        
        try:
            while self._is_running:
                self._current_lap += 1
                
                if self.config.max_laps and self._current_lap > self.config.max_laps:
                    logger.info(f"已达到最大圈数限制 ({self.config.max_laps})")
                    break
                
                logger.info(f"第 {self._current_lap} 圈开始")
                self._stats.start_new_lap()
                
                await self._run_lap()
                
                if self._on_lap_complete:
                    self._on_lap_complete(self._current_lap, self._stats)
                
                if not self.config.loop:
                    logger.info("非循环模式，跑步结束")
                    break
            
        except asyncio.CancelledError:
            logger.info("跑步被取消")
        except Exception as e:
            logger.error(f"跑步过程中出错: {e}")
            raise
        finally:
            await self._cleanup()
        
        return self._stats
    
    async def _run_lap(self) -> None:
        """跑完一圈 - 使用插值法保持恒定速度"""
        from geopy.distance import geodesic
        
        route = self.config.route
        lap_start_time = datetime.now()
        
        # 根据平均速度计算插值后的路线
        # 使用配置的基础速度或策略的基础速度
        avg_speed = self.config.pace_strategy.config.base_speed if self.config.pace_strategy.config else 2.5
        
        # 对路线进行插值（类似原项目的 fixLockT）
        interpolated_points = RouteEngine.interpolate_by_speed(
            route, 
            speed_ms=avg_speed,
            dt=self.config.update_interval
        )
        
        logger.debug(f"插值后点数: {len(interpolated_points)}")
        
        last_point = None
        clock = time.time()
        
        for i, point in enumerate(interpolated_points):
            # 检查暂停
            while self._is_paused and self._is_running:
                await asyncio.sleep(0.1)
            
            if not self._is_running:
                break
            
            # 添加 GPS 抖动
            if self.config.add_gps_noise:
                display_point = self._add_noise(point)
            else:
                display_point = point
            
            # 设置位置
            await self.simulator.set_location(display_point.lat, display_point.lng, display_point.altitude)
            
            # 更新统计
            if last_point:
                distance = geodesic(
                    (last_point.lat, last_point.lng),
                    (point.lat, point.lng)
                ).meters
                self._stats.update_distance(distance)
            
            self._stats.update_speed(avg_speed)
            
            # 触发回调
            if self._on_location_update:
                self._on_location_update(display_point, self._stats)
            
            last_point = point
            
            # 控制更新频率 - 每隔固定时间更新
            elapsed = time.time() - clock
            if elapsed < self.config.update_interval:
                await asyncio.sleep(self.config.update_interval - elapsed)
            clock = time.time()
        
        logger.info(f"第 {self._current_lap} 圈完成")
    
    def _add_noise(self, point: RoutePoint) -> RoutePoint:
        """添加 GPS 噪声"""
        import math
        
        noise_m = self.config.gps_noise_meters
        
        lat_noise = (random.random() - 0.5) * 2 * (noise_m / 111000)
        lng_noise = (random.random() - 0.5) * 2 * (noise_m / (111000 * math.cos(math.radians(point.lat))))
        
        return RoutePoint(
            lat=point.lat + lat_noise,
            lng=point.lng + lng_noise,
            altitude=point.altitude,
        )
    
    async def _cleanup(self) -> None:
        """清理资源"""
        self._is_running = False
        self._stats.finish()
        
        # 恢复真实定位
        try:
            await self.simulator.clear_location()
        except Exception as e:
            logger.warning(f"清除定位时出错: {e}")
        
        logger.info("=" * 50)
        logger.info("跑步结束")
        logger.info(f"总距离: {self._stats.total_distance:.1f}m")
        logger.info(f"总时间: {self._stats.total_duration}")
        if self._stats.avg_speed > 0:
            logger.info(f"平均配速: {(1000/60)/self._stats.avg_speed:.2f} min/km")
        logger.info("=" * 50)
        
        if self._on_finish:
            self._on_finish(self._stats)
    
    def pause(self) -> None:
        """暂停跑步"""
        if self._is_running and not self._is_paused:
            self._is_paused = True
            logger.info("跑步已暂停")
    
    def resume(self) -> None:
        """恢复跑步"""
        if self._is_running and self._is_paused:
            self._is_paused = False
            logger.info("跑步已恢复")
    
    def stop(self) -> None:
        """停止跑步"""
        if self._is_running:
            self._is_running = False
            logger.info("跑步停止中...")
    
    def on_location_update(self, callback: Callable[[RoutePoint, RunningStats], None]) -> None:
        """设置位置更新回调"""
        self._on_location_update = callback
    
    def on_lap_complete(self, callback: Callable[[int, RunningStats], None]) -> None:
        """设置单圈完成回调"""
        self._on_lap_complete = callback
    
    def on_finish(self, callback: Callable[[RunningStats], None]) -> None:
        """设置跑步完成回调"""
        self._on_finish = callback
    
    @property
    def is_running(self) -> bool:
        return self._is_running
    
    @property
    def is_paused(self) -> bool:
        return self._is_paused
    
    @property
    def stats(self) -> RunningStats:
        return self._stats
    
    @property
    def current_lap(self) -> int:
        return self._current_lap
