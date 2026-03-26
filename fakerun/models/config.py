"""配置模型定义 - 使用 Pydantic 进行验证"""

from pathlib import Path
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


class PaceConfig(BaseModel):
    """配速配置"""
    mode: Literal["constant", "variable", "interval", "progressive"] = Field(
        default="constant",
        description="跑步模式"
    )
    base_speed: float = Field(
        default=2.5,
        gt=0,
        lt=10,
        description="基础速度 (m/s)"
    )
    variation: float = Field(
        default=0.5,
        ge=0,
        lt=2,
        description="速度变化范围 (m/s)"
    )
    interval_time: Optional[int] = Field(
        default=None,
        gt=0,
        description="间歇时间 (秒)，仅 interval 模式使用"
    )


class RouteConfig(BaseModel):
    """路线配置"""
    file: Path = Field(
        default=Path("HNroute.txt"),
        description="路线文件路径"
    )
    format: Literal["auto", "json", "gpx", "csv", "txt"] = Field(
        default="auto",
        description="路线文件格式 (auto 自动检测)"
    )
    loop: bool = Field(
        default=False,
        description="是否循环跑步"
    )
    interpolation_interval: float = Field(
        default=0.2,
        gt=0,
        lt=1,
        description="位置更新间隔 (秒)"
    )
    
    @field_validator("file")
    @classmethod
    def validate_file_exists(cls, v: Path) -> Path:
        """验证文件存在（仅在加载时检查，不强制要求创建时存在）"""
        return v


class GpsNoiseConfig(BaseModel):
    """GPS 噪声配置"""
    enabled: bool = Field(
        default=True,
        description="是否启用 GPS 噪声"
    )
    meters: float = Field(
        default=3.0,
        ge=0,
        le=10,
        description="噪声范围（米）"
    )


class Config(BaseModel):
    """主配置类"""
    
    # 设备配置
    device_timeout: int = Field(
        default=30,
        gt=0,
        description="设备连接超时时间 (秒)"
    )
    auto_reconnect: bool = Field(
        default=True,
        description="设备断开后是否自动重连"
    )
    
    # 跑步配置
    pace: PaceConfig = Field(default_factory=PaceConfig)
    route: RouteConfig = Field(default_factory=RouteConfig)
    
    # 面板刷新频率
    refresh_rate: float = Field(
        default=1.0,
        ge=0.5,
        le=10.0,
        description="面板刷新频率（秒）"
    )
    
    # GPS 噪声配置
    gps_noise: GpsNoiseConfig = Field(default_factory=GpsNoiseConfig)
    
    # 统计配置
    enable_stats: bool = Field(
        default=True,
        description="是否启用统计"
    )
    auto_pause: bool = Field(
        default=True,
        description="是否启用自动暂停"
    )
    auto_pause_threshold: int = Field(
        default=10,
        gt=0,
        description="自动暂停检测时间 (秒)"
    )
    
    # 日志配置
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO",
        description="日志级别"
    )
    log_file: Optional[Path] = Field(
        default=None,
        description="日志文件路径"
    )
    
    # 用户配置
    user_weight: Optional[float] = Field(
        default=None,
        gt=0,
        lt=300,
        description="用户体重 (kg)，用于卡路里计算"
    )
    
    @classmethod
    def from_yaml(cls, path: Path = Path("config.yaml")) -> "Config":
        """从 YAML 文件加载配置，默认读取当前目录的 config.yaml"""
        import yaml
        if not path.exists():
            # 如果文件不存在，返回默认配置
            return cls()
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return cls.model_validate(data)
    
    def to_yaml(self, path: Path) -> None:
        """保存配置到 YAML 文件"""
        import yaml
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(self.model_dump(mode="json"), f, allow_unicode=True)
