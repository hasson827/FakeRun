"""配速策略测试"""

import pytest
from fakerun.services.pace_strategies import (
    create_strategy,
    ConstantPaceStrategy,
    VariablePaceStrategy,
    IntervalPaceStrategy,
    ProgressivePaceStrategy,
    PaceConfig,
)


def test_constant_pace():
    """测试固定配速"""
    config = PaceConfig(base_speed=3.3, min_speed=2.0, max_speed=5.0)
    strategy = ConstantPaceStrategy(config, add_noise=False)
    
    speed = strategy.get_speed(0.5, 60)
    assert speed == pytest.approx(3.3, abs=0.1)


def test_variable_pace():
    """测试变速配速"""
    config = PaceConfig(base_speed=3.3, variation=0.5)
    strategy = VariablePaceStrategy(config)
    
    # 应该产生不同的速度
    speeds = [strategy.get_speed(0.5, i) for i in range(10)]
    assert len(set(speeds)) > 1  # 应该有变化


def test_interval_pace():
    """测试间歇配速"""
    config = PaceConfig(base_speed=3.3)
    strategy = IntervalPaceStrategy(
        config,
        fast_interval=60,
        slow_interval=60,
        fast_speed_multiplier=1.5,
        slow_speed_multiplier=0.8,
    )
    
    # 快跑阶段（0-60秒）
    fast_speed = strategy.get_speed(0.5, 30)
    # 慢跑阶段（60-120秒）
    slow_speed = strategy.get_speed(0.5, 90)
    
    assert fast_speed > slow_speed


def test_progressive_pace():
    """测试渐进配速"""
    config = PaceConfig(base_speed=3.3, min_speed=2.0, max_speed=5.0)
    strategy = ProgressivePaceStrategy(config)
    
    start_speed = strategy.get_speed(0.0, 0)
    mid_speed = strategy.get_speed(0.5, 300)
    end_speed = strategy.get_speed(1.0, 600)
    
    # 应该越来越快
    assert start_speed < mid_speed < end_speed


def test_create_strategy_factory():
    """测试策略工厂函数"""
    strategies = [
        ("constant", ConstantPaceStrategy),
        ("variable", VariablePaceStrategy),
        ("interval", IntervalPaceStrategy),
        ("progressive", ProgressivePaceStrategy),
    ]
    
    for mode, expected_class in strategies:
        strategy = create_strategy(mode, base_speed=3.3)
        assert isinstance(strategy, expected_class)


def test_invalid_strategy_mode():
    """测试无效策略模式"""
    with pytest.raises(ValueError):
        create_strategy("invalid_mode")


def test_speed_bounds():
    """测试速度边界限制"""
    config = PaceConfig(base_speed=3.3, min_speed=2.0, max_speed=4.0)
    strategy = ConstantPaceStrategy(config)
    
    # 速度应该在 min 和 max 之间
    for progress in [0, 0.25, 0.5, 0.75, 1.0]:
        speed = strategy.get_speed(progress, 0)
        assert config.min_speed <= speed <= config.max_speed
