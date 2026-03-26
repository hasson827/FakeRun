"""统计数据模型"""

from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime, timedelta


@dataclass
class LapStats:
    """单圈统计"""
    lap_number: int
    start_time: datetime
    end_time: Optional[datetime] = None
    distance: float = 0.0  # 米
    duration: Optional[timedelta] = None
    avg_pace: Optional[float] = None  # 分钟/公里
    
    def finish(self, end_time: datetime) -> None:
        """完成本圈"""
        self.end_time = end_time
        self.duration = end_time - self.start_time
        if self.duration.total_seconds() > 0 and self.distance > 0:
            # pace = 时间(分钟) / 距离(公里)
            self.avg_pace = (self.duration.total_seconds() / 60) / (self.distance / 1000)


@dataclass
class RunningStats:
    """跑步统计"""
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    
    total_distance: float = 0.0  # 米
    total_duration: timedelta = field(default_factory=lambda: timedelta(0))
    
    current_speed: float = 0.0  # m/s
    avg_speed: float = 0.0  # m/s
    max_speed: float = 0.0  # m/s
    
    laps: List[LapStats] = field(default_factory=list)
    current_lap: Optional[LapStats] = None
    
    calories: Optional[float] = None  # 千卡
    
    def start_new_lap(self) -> None:
        """开始新圈"""
        if self.current_lap:
            self.current_lap.finish(datetime.now())
            self.laps.append(self.current_lap)
        
        lap_number = len(self.laps) + 1
        self.current_lap = LapStats(
            lap_number=lap_number,
            start_time=datetime.now()
        )
    
    def update_distance(self, delta_meters: float) -> None:
        """更新距离"""
        self.total_distance += delta_meters
        if self.current_lap:
            self.current_lap.distance += delta_meters
    
    def update_speed(self, speed: float) -> None:
        """更新速度"""
        self.current_speed = speed
        self.max_speed = max(self.max_speed, speed)
        
        # 重新计算平均速度
        elapsed = (datetime.now() - self.start_time).total_seconds()
        if elapsed > 0:
            self.avg_speed = self.total_distance / elapsed
    
    def calculate_calories(self, weight_kg: float) -> float:
        """根据体重计算卡路里消耗（简化公式）"""
        # METs (代谢当量) 估算：
        # - 慢跑 (8 km/h): ~8 METs
        # - 快跑 (12 km/h): ~12 METs
        
        speed_kmh = self.avg_speed * 3.6
        if speed_kmh < 6:
            mets = 6.0
        elif speed_kmh < 8:
            mets = 8.0
        elif speed_kmh < 10:
            mets = 10.0
        elif speed_kmh < 12:
            mets = 11.5
        else:
            mets = 12.5
        
        # 卡路里 = METs * 体重(kg) * 时间(小时)
        duration_hours = self.total_duration.total_seconds() / 3600
        self.calories = mets * weight_kg * duration_hours
        return self.calories
    
    @property
    def elapsed_time(self) -> float:
        """获取已用时间（秒）"""
        return (datetime.now() - self.start_time).total_seconds()
    
    def finish(self) -> None:
        """结束跑步"""
        self.end_time = datetime.now()
        self.total_duration = self.end_time - self.start_time
        
        if self.current_lap:
            self.current_lap.finish(self.end_time)
            self.laps.append(self.current_lap)
            self.current_lap = None
    
    def to_dict(self) -> dict:
        """导出为字典"""
        return {
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "total_distance_m": round(self.total_distance, 2),
            "total_duration_sec": self.total_duration.total_seconds(),
            "avg_speed_ms": round(self.avg_speed, 2),
            "max_speed_ms": round(self.max_speed, 2),
            "avg_pace_min_km": round((1000 / 60) / self.avg_speed, 2) if self.avg_speed > 0 else None,
            "calories": round(self.calories, 2) if self.calories else None,
            "laps": [
                {
                    "lap": lap.lap_number,
                    "distance_m": round(lap.distance, 2),
                    "duration_sec": lap.duration.total_seconds() if lap.duration else 0,
                    "avg_pace_min_km": round(lap.avg_pace, 2) if lap.avg_pace else None,
                }
                for lap in self.laps
            ]
        }
