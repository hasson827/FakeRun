"""路线相关测试"""

import pytest
from fakerun.models.route import Route, RoutePoint
from fakerun.core.route_engine import RouteEngine


def test_route_point_validation():
    """测试路线点验证"""
    # 有效坐标
    point = RoutePoint(lat=39.9042, lng=116.4074)
    assert point.lat == 39.9042
    assert point.lng == 116.4074
    
    # 无效纬度
    with pytest.raises(ValueError):
        RoutePoint(lat=91, lng=116.4074)
    
    # 无效经度
    with pytest.raises(ValueError):
        RoutePoint(lat=39.9042, lng=181)


def test_route_distance_calculation():
    """测试路线距离计算"""
    points = [
        RoutePoint(lat=39.9042, lng=116.4074),  # 北京
        RoutePoint(lat=31.2304, lng=121.4737),  # 上海
    ]
    
    route = Route(name="beijing_shanghai", points=points)
    
    # 北京到上海约 1000+ 公里
    assert route.total_distance > 1_000_000  # 米


def test_route_gpx_export():
    """测试 GPX 导出"""
    points = [
        RoutePoint(lat=39.9042, lng=116.4074, altitude=50),
        RoutePoint(lat=39.9043, lng=116.4075, altitude=51),
    ]
    
    route = Route(name="test", points=points)
    gpx = route.to_gpx()
    
    assert "<?xml version=" in gpx
    assert "<gpx" in gpx
    assert 'lat="39.9042"' in gpx
    assert 'lon="116.4074"' in gpx


def test_route_interpolation():
    """测试路线插值"""
    points = [
        RoutePoint(lat=39.9042, lng=116.4074),
        RoutePoint(lat=39.9043, lng=116.4075),
    ]
    
    route = Route(name="test", points=points)
    interpolated = route.interpolate(interval_meters=5)
    
    # 插值后点应该更多
    assert len(interpolated.points) > len(route.points)


def test_create_circle():
    """测试创建圆形路线"""
    route = RouteEngine.create_circle(
        center_lat=39.9042,
        center_lng=116.4074,
        radius_meters=100,
        num_points=36,
    )
    
    assert route.name == "circle"
    assert len(route.points) == 37  # 36 + 1（闭合）
    assert route.total_distance > 600  # 周长约 628 米
