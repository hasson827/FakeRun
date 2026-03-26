"""配速策略 - 定义不同的跑步速度模式"""

import random
import math
from abc import ABC, abstractmethod
from typing import Iterator
from dataclasses import dataclass


@dataclass
class PaceConfig:
    """配速配置"""
    base_speed: float = 3.3  # m/s
    min_speed: float = 2.0  # m/s
    max_speed: float = 5.0  # m/s
    variation: float = 0.5  # m/s


class PaceStrategy(ABC):
    """
    配速策略基类
    
    定义如何计算跑步过程中的速度
    """
    
    def __init__(self, config: PaceConfig = None):
        self.config = config or PaceConfig()
    
    @abstractmethod
    def get_speed(self, progress: float, elapsed_time: float) -> float:
        """
        获取当前速度
        
        Args:
            progress: 进度 (0.0 - 1.0)
            elapsed_time: 已用时间（秒）
        
        Returns:
            float: 速度 (m/s)
        """
        pass
    
    def get_speeds(self, num_points: int, total_time: float) -> Iterator[float]:
        """
        生成一系列速度值
        
        Args:
            num_points: 点数
            total_time: 总时间（秒）
        
        Yields:
            float: 速度 (m/s)
        """
        for i in range(num_points):
            progress = i / num_points
            elapsed = (i / num_points) * total_time
            yield self.get_speed(progress, elapsed)


class ConstantPaceStrategy(PaceStrategy):
    """
    固定配速策略
    
    以恒定速度跑步，可添加小幅随机波动模拟真实跑步
    """
    
    def __init__(self, config: PaceConfig = None, add_noise: bool = True):
        super().__init__(config)
        self.add_noise = add_noise
    
    def get_speed(self, progress: float, elapsed_time: float) -> float:
        speed = self.config.base_speed
        
        if self.add_noise:
            # 添加 ±5% 的随机波动
            noise = (random.random() - 0.5) * 0.1
            speed *= (1 + noise)
        
        return max(self.config.min_speed, min(self.config.max_speed, speed))


class VariablePaceStrategy(PaceStrategy):
    """
    变速配速策略
    
    模拟真实跑步中的速度变化，如加速跑、节奏跑
    """
    
    def __init__(
        self,
        config: PaceConfig = None,
        variation_frequency: float = 0.1,  # 变化频率
    ):
        super().__init__(config)
        self.variation_frequency = variation_frequency
    
    def get_speed(self, progress: float, elapsed_time: float) -> float:
        # 使用正弦波叠加随机变化
        base = self.config.base_speed
        variation = self.config.variation
        
        # 周期性变化
        cyclic = math.sin(elapsed_time * self.variation_frequency * 2 * math.pi)
        
        # 随机变化
        random_var = (random.random() - 0.5) * variation
        
        speed = base + cyclic * variation * 0.5 + random_var
        
        return max(self.config.min_speed, min(self.config.max_speed, speed))


class IntervalPaceStrategy(PaceStrategy):
    """
    间歇跑策略
    
    快跑和慢跑交替，用于速度训练
    """
    
    def __init__(
        self,
        config: PaceConfig = None,
        fast_interval: float = 60,   # 快跑时间（秒）
        slow_interval: float = 60,   # 慢跑时间（秒）
        fast_speed_multiplier: float = 1.3,  # 快跑速度倍数
        slow_speed_multiplier: float = 0.8,  # 慢跑速度倍数
    ):
        super().__init__(config)
        self.fast_interval = fast_interval
        self.slow_interval = slow_interval
        self.fast_speed = config.base_speed * fast_speed_multiplier if config else 4.0
        self.slow_speed = config.base_speed * slow_speed_multiplier if config else 2.5
    
    def get_speed(self, progress: float, elapsed_time: float) -> float:
        cycle_time = self.fast_interval + self.slow_interval
        position_in_cycle = elapsed_time % cycle_time
        
        if position_in_cycle < self.fast_interval:
            # 快跑阶段
            return min(self.fast_speed, self.config.max_speed)
        else:
            # 慢跑阶段
            return max(self.slow_speed, self.config.min_speed)


class ProgressivePaceStrategy(PaceStrategy):
    """
    渐进加速策略
    
    开始较慢，逐渐加速，最后冲刺
    适用于比赛配速训练
    """
    
    def __init__(
        self,
        config: PaceConfig = None,
        warmup_ratio: float = 0.2,   # 热身阶段占比
        sprint_ratio: float = 0.1,   # 冲刺阶段占比
    ):
        super().__init__(config)
        self.warmup_ratio = warmup_ratio
        self.sprint_ratio = sprint_ratio
    
    def get_speed(self, progress: float, elapsed_time: float) -> float:
        min_spd = self.config.min_speed
        max_spd = self.config.max_speed
        base_spd = self.config.base_speed
        
        if progress < self.warmup_ratio:
            # 热身阶段：从 min_speed 加速到 base_speed
            p = progress / self.warmup_ratio
            return min_spd + (base_spd - min_spd) * p
        
        elif progress > (1 - self.sprint_ratio):
            # 冲刺阶段：从 base_speed 加速到 max_speed
            p = (progress - (1 - self.sprint_ratio)) / self.sprint_ratio
            return base_spd + (max_spd - base_spd) * p
        
        else:
            # 稳定阶段：base_speed 附近小幅波动
            main_progress = (progress - self.warmup_ratio) / (1 - self.warmup_ratio - self.sprint_ratio)
            # 轻微加速趋势
            gradual_increase = main_progress * 0.1 * base_spd
            noise = (random.random() - 0.5) * 0.2 * base_spd
            return base_spd + gradual_increase + noise


def create_strategy(
    mode: str,
    base_speed: float = 3.3,
    **kwargs
) -> PaceStrategy:
    """
    工厂函数：根据模式创建配速策略
    
    Args:
        mode: 策略模式 ("constant", "variable", "interval", "progressive")
        base_speed: 基础速度 (m/s)
        **kwargs: 额外的策略参数
    
    Returns:
        PaceStrategy: 配速策略实例
    """
    config = PaceConfig(base_speed=base_speed)
    
    strategies = {
        "constant": ConstantPaceStrategy,
        "variable": VariablePaceStrategy,
        "interval": IntervalPaceStrategy,
        "progressive": ProgressivePaceStrategy,
    }
    
    if mode not in strategies:
        raise ValueError(f"未知的配速模式: {mode}，可用: {list(strategies.keys())}")
    
    return strategies[mode](config=config, **kwargs)
