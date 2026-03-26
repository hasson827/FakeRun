"""设备相关数据模型"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class DeviceInfo:
    """iOS 设备信息"""
    udid: str
    name: str
    version: str
    model: str
    developer_mode_enabled: bool
    is_connected: bool = False
    
    @property
    def major_version(self) -> int:
        """获取主版本号"""
        return int(self.version.split('.')[0])
    
    @property
    def is_ios17_plus(self) -> bool:
        """是否为 iOS 17+"""
        return self.major_version >= 17


@dataclass
class TunnelInfo:
    """隧道连接信息"""
    address: str
    port: int
    interface: Optional[str] = None
    
    @property
    def rsd_option(self) -> list:
        """生成 pymobiledevice3 的 --rsd 选项参数"""
        return ["--rsd", self.address, str(self.port)]
