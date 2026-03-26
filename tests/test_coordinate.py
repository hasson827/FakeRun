"""坐标转换测试"""

import pytest
from fakerun.core.location_simulator import CoordinateConverter


def test_bd09_to_wgs84():
    """测试百度坐标转 GPS 坐标"""
    # 北京天安门（百度坐标）
    bd_lng, bd_lat = 116.410, 39.916
    
    wgs_lng, wgs_lat = CoordinateConverter.bd09_to_wgs84(bd_lng, bd_lat)
    
    # 验证范围（转换后应在合理范围内）
    assert 116.3 < wgs_lng < 116.5
    assert 39.8 < wgs_lat < 40.0


def test_coordinate_converter_cache():
    """测试坐标转换缓存"""
    # 多次调用应返回相同结果
    result1 = CoordinateConverter.bd09_to_wgs84(116.410, 39.916)
    result2 = CoordinateConverter.bd09_to_wgs84(116.410, 39.916)
    
    assert result1 == result2


def test_out_of_china():
    """测试中国范围外坐标不转换"""
    # 纽约坐标（应原样返回）
    lng, lat = -74.006, 40.713
    result_lng, result_lat = CoordinateConverter._gcj02_to_wgs84(lng, lat)
    
    # 中国范围外应原样返回
    assert result_lng == lng
    assert result_lat == lat
