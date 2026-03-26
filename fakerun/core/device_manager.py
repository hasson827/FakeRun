"""设备管理器 - 处理 iOS 设备连接和隧道管理"""

import asyncio
import logging
from typing import Optional, Callable
from contextlib import asynccontextmanager

from pymobiledevice3.lockdown import create_using_usbmux, LockdownClient
from pymobiledevice3.remote.remote_service_discovery import RemoteServiceDiscoveryService
from pymobiledevice3.services.dvt.instruments.dvt_provider import DvtProvider
from pymobiledevice3.services.amfi import AmfiService
from pymobiledevice3.exceptions import NoDeviceConnectedError

from ..models.device import DeviceInfo, TunnelInfo

logger = logging.getLogger(__name__)


class DeviceManager:
    """
    iOS 设备管理器
    
    负责：
    - 设备发现和连接
    - 开发者模式检查
    - 隧道建立和管理
    - DVT 服务连接
    """
    
    def __init__(self):
        self._lockdown: Optional[LockdownClient] = None
        self._rsd: Optional[RemoteServiceDiscoveryService] = None
        self._dvt: Optional[DvtProvider] = None
        self._tunnel_info: Optional[TunnelInfo] = None
        self._disconnect_callbacks: list[Callable] = []
    
    async def find_and_connect(self, timeout: float = 30.0) -> DeviceInfo:
        """
        查找并连接设备
        
        Args:
            timeout: 连接超时时间（秒）
            
        Returns:
            DeviceInfo: 设备信息
            
        Raises:
            NoDeviceConnectedError: 未找到设备
            RuntimeError: 设备版本过低或未开启开发者模式
        """
        logger.info("正在查找 iOS 设备...")
        
        # 等待设备连接
        lockdown = await self._wait_for_device(timeout)
        
        # 获取设备信息
        device_info = await self._get_device_info(lockdown)
        logger.info(f"找到设备: {device_info.name} (iOS {device_info.version})")
        
        # 检查 iOS 版本
        if not device_info.is_ios17_plus:
            raise RuntimeError(f"需要 iOS 17+，当前版本: {device_info.version}")
        
        # 检查开发者模式
        if not device_info.developer_mode_enabled:
            logger.warning("设备未开启开发者模式，尝试启用...")
            AmfiService(lockdown).reveal_developer_mode_option_in_ui()
            raise RuntimeError(
                "请在设备上开启开发者模式：\n"
                "设置 -> 隐私与安全性 -> 开发者模式 -> 开启\n"
                "开启后需要重启设备并输入密码"
            )
        
        self._lockdown = lockdown
        return device_info
    
    async def _wait_for_device(self, timeout: float) -> LockdownClient:
        """等待设备连接"""
        import time
        start = time.time()
        
        while time.time() - start < timeout:
            try:
                lockdown = await create_using_usbmux()
                
                # 检查是否已解锁
                if lockdown.all_values.get("PasswordProtected"):
                    logger.info("设备已锁定，请解锁后按回车继续...")
                    input()
                    continue
                
                return lockdown
                
            except NoDeviceConnectedError:
                await asyncio.sleep(1)
        
        raise NoDeviceConnectedError("未找到已连接的 iOS 设备")
    
    async def _get_device_info(self, lockdown: LockdownClient) -> DeviceInfo:
        """获取设备信息"""
        dev_mode = await lockdown.get_developer_mode_status()
        return DeviceInfo(
            udid=lockdown.udid,
            name=lockdown.all_values.get("DeviceName", "Unknown"),
            version=lockdown.all_values.get("ProductVersion", "0.0"),
            model=lockdown.all_values.get("ProductType", "Unknown"),
            developer_mode_enabled=dev_mode,
            is_connected=True,
        )
    
    async def start_tunnel(self) -> TunnelInfo:
        """
        建立开发者隧道
        
        Returns:
            TunnelInfo: 隧道信息
        """
        if not self._lockdown:
            raise RuntimeError("请先连接设备")
        
        logger.info("正在建立开发者隧道...")
        
        # 使用 pymobiledevice3 CLI 启动隧道
        import subprocess
        import re
        
        process = subprocess.Popen(
            ["python", "-m", "pymobiledevice3", "lockdown", "start-tunnel"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        
        # 解析隧道地址
        rsd_pattern = re.compile(r"--rsd (\S+) (\d+)")
        address, port = None, None
        
        while True:
            line = process.stdout.readline()
            if not line:
                break
            
            logger.debug(f"tunnel: {line.strip()}")
            
            match = rsd_pattern.search(line)
            if match:
                address = match.group(1)
                port = int(match.group(2))
                break
        
        if not address or not port:
            process.terminate()
            raise RuntimeError("无法建立隧道")
        
        self._tunnel_info = TunnelInfo(address=address, port=port)
        logger.info(f"隧道建立成功: {address}:{port}")
        
        return self._tunnel_info
    
    async def connect_rsd(self) -> RemoteServiceDiscoveryService:
        """
        连接 Remote Service Discovery
        
        Returns:
            RemoteServiceDiscoveryService: RSD 服务
        """
        if not self._tunnel_info:
            raise RuntimeError("请先建立隧道")
        
        logger.info("正在连接 RSD...")
        
        self._rsd = RemoteServiceDiscoveryService(
            (self._tunnel_info.address, self._tunnel_info.port)
        )
        await self._rsd.connect()
        
        logger.info("RSD 连接成功")
        return self._rsd
    
    async def create_dvt(self) -> DvtProvider:
        """
        创建 DVT (Developer Tools) 连接
        
        Returns:
            DvtProvider: DVT 服务
        """
        if not self._rsd:
            raise RuntimeError("请先连接 RSD")
        
        logger.info("正在创建 DVT 连接...")
        
        # 新版 API: 使用 DvtProvider
        self._dvt = DvtProvider(self._rsd)
        await self._dvt.connect()
        
        logger.info("DVT 连接成功")
        return self._dvt
    
    @asynccontextmanager
    async def session(self):
        """
        设备会话上下文管理器
        
        使用示例:
        ```python
        async with device_manager.session() as dvt:
            # 使用 dvt 进行操作
            pass
        ```
        """
        try:
            # 连接流程
            await self.find_and_connect()
            await self.start_tunnel()
            await self.connect_rsd()
            dvt = await self.create_dvt()
            
            yield dvt
            
        finally:
            await self.disconnect()
    
    async def disconnect(self) -> None:
        """断开所有连接"""
        logger.info("正在断开连接...")
        
        if self._dvt:
            try:
                await self._dvt.close()
            except Exception as e:
                logger.warning(f"关闭 DVT 连接时出错: {e}")
            self._dvt = None
        
        if self._rsd:
            try:
                await self._rsd.close()
            except Exception as e:
                logger.warning(f"关闭 RSD 连接时出错: {e}")
            self._rsd = None
        
        # 触发断开回调
        for callback in self._disconnect_callbacks:
            try:
                callback()
            except Exception as e:
                logger.warning(f"断开回调执行出错: {e}")
        
        self._lockdown = None
        self._tunnel_info = None
        
        logger.info("已断开连接")
    
    def on_disconnect(self, callback: Callable) -> None:
        """注册断开连接回调"""
        self._disconnect_callbacks.append(callback)
    
    @property
    def is_connected(self) -> bool:
        """是否已连接"""
        return self._lockdown is not None
    
    @property
    def dvt(self) -> Optional[DvtProvider]:
        """获取 DVT 连接"""
        return self._dvt
