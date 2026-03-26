"""CLI 主入口"""

import asyncio
import signal
import sys
import time
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.live import Live
from rich.text import Text

from ..models.config import Config
from ..models.route import RoutePoint
from ..models.stats import RunningStats
from ..core.device_manager import DeviceManager
from ..core.route_engine import RouteEngine
from ..services.running_session import RunningSession, SessionConfig
from ..services.pace_strategies import create_strategy

app = typer.Typer(
    name="fakerun",
    help="工程化 iOS 虚拟跑步工具",
    no_args_is_help=True,
)
console = Console()

# 全局状态
session: Optional[RunningSession] = None


def signal_handler(sig, frame):
    """处理 Ctrl+C"""
    global session
    if session and session.is_running:
        console.print("\n[yellow]正在停止跑步...[/yellow]")
        session.stop()
    else:
        sys.exit(0)


signal.signal(signal.SIGINT, signal_handler)


def create_stats_panel(stats: RunningStats, current_lap: int, is_running: bool = True) -> Panel:
    """创建统计面板"""
    # 计算配速
    if stats.avg_speed > 0:
        pace_min_km = (1000 / 60) / stats.avg_speed
        pace_str = f"{pace_min_km:.2f} min/km"
        speed_str = f"{stats.avg_speed * 3.6:.2f} km/h"
    else:
        pace_str = "--"
        speed_str = "--"
    
    # 计算总时间（实时）
    total_seconds = stats.elapsed_time if is_running else stats.total_duration.total_seconds()
    hours = int(total_seconds // 3600)
    minutes = int((total_seconds % 3600) // 60)
    seconds = int(total_seconds % 60)
    time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    
    # 显示已完成圈数（current_lap 是当前正在跑的圈，减1是已完成的）
    completed_laps = max(0, current_lap - 1)
    
    # 创建表格
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("label", style="cyan", justify="right")
    table.add_column("value", style="green", justify="left")
    
    table.add_row("总距离:", f"{stats.total_distance:.1f} m")
    table.add_row("总时间:", time_str)
    table.add_row("当前配速:", pace_str)
    table.add_row("当前速度:", speed_str)
    table.add_row("最大速度:", f"{stats.max_speed * 3.6:.2f} km/h" if stats.max_speed > 0 else "--")
    table.add_row("完成圈数:", str(completed_laps))
    if current_lap > 0:
        table.add_row("当前第几圈:", str(current_lap))
    
    return Panel(
        table,
        title="[bold yellow]🏃 跑步实时统计[/bold yellow]",
        border_style="blue",
        padding=(1, 2),
    )


@app.command()
def run(
    route: Optional[Path] = typer.Option(
        None,
        "--route", "-r",
        help="路线文件路径（默认从 config.yaml 读取）",
        exists=True,
    ),
    speed: Optional[float] = typer.Option(
        None,
        "--speed", "-s",
        help="基础速度 (m/s)（默认从 config.yaml 读取）",
        min=0.5,
        max=10.0,
    ),
    mode: Optional[str] = typer.Option(
        None,
        "--mode", "-m",
        help="配速模式（默认从 config.yaml 读取）",
    ),
    loop: Optional[bool] = typer.Option(
        None,
        "--loop/--no-loop",
        help="是否循环跑步（默认从 config.yaml 读取）",
    ),
    config: Optional[Path] = typer.Option(
        None,
        "--config", "-c",
        help="配置文件路径（默认: config.yaml）",
        exists=True,
    ),
    refresh_rate: Optional[float] = typer.Option(
        None,
        "--refresh", "-f",
        help="面板刷新频率（秒）（默认从 config.yaml 读取）",
        min=0.5,
        max=10.0,
    ),
):
    """开始虚拟跑步（无参数时自动使用 config.yaml）"""
    asyncio.run(_run_async(route, speed, mode, loop, config, refresh_rate))


async def _run_async(
    route_path: Optional[Path],
    speed: Optional[float],
    mode: Optional[str],
    loop: Optional[bool],
    config_path: Optional[Path],
    refresh_rate: Optional[float],
):
    """异步运行 - 无参数时自动从 config.yaml 读取默认值"""
    global session
    
    # 加载配置文件（默认 config.yaml）
    cfg = Config.from_yaml(config_path or Path("config.yaml"))
    
    # 使用命令行参数或配置文件中的默认值
    final_route_path = route_path or cfg.route.file
    final_speed = speed if speed is not None else cfg.pace.base_speed
    final_mode = mode or cfg.pace.mode
    final_loop = loop if loop is not None else cfg.route.loop
    final_refresh_rate = refresh_rate if refresh_rate is not None else cfg.refresh_rate
    
    # 检查路线文件是否存在
    if not final_route_path.exists():
        console.print(f"[red]路线文件不存在: {final_route_path}[/red]")
        console.print("[yellow]提示: 使用 `fakerun init` 创建示例路线，或检查 config.yaml 中的 route.file 配置[/yellow]")
        raise typer.Exit(1)
    
    # 加载路线
    try:
        route = RouteEngine.load(final_route_path)
    except Exception as e:
        console.print(f"[red]加载路线失败: {e}[/red]")
        raise typer.Exit(1)
    
    # 显示路线信息
    console.print(Panel.fit(
        f"[bold green]路线: {route.name}[/bold green]\n"
        f"距离: {route.total_distance:.1f}m\n"
        f"点数: {len(route.points)}\n"
        f"配速模式: {final_mode}\n"
        f"基础速度: {final_speed} m/s",
        title="跑步信息"
    ))
    
    # 连接设备
    device_manager = DeviceManager()
    
    try:
        with console.status("[bold green]正在连接设备..."):
            device_info = await device_manager.find_and_connect()
        
        console.print(f"[green]已连接设备: {device_info.name} (iOS {device_info.version})[/green]")
        
        with console.status("[bold green]正在建立隧道..."):
            await device_manager.start_tunnel()
            await device_manager.connect_rsd()
            dvt = await device_manager.create_dvt()
        
        console.print("[green]隧道建立成功[/green]")
        
    except Exception as e:
        console.print(f"[red]设备连接失败: {e}[/red]")
        raise typer.Exit(1)
    
    # 创建会话
    session = RunningSession(dvt)
    
    # 配置会话
    pace_strategy = create_strategy(final_mode, base_speed=final_speed)
    session_config = SessionConfig(
        route=route,
        pace_strategy=pace_strategy,
        update_interval=cfg.route.interpolation_interval,
        add_gps_noise=cfg.gps_noise.enabled,
        gps_noise_meters=cfg.gps_noise.meters,
        loop=final_loop,
    )
    session.configure(session_config)
    
    # 创建实时面板
    console.print("\n[bold cyan]跑步开始！按 Ctrl+C 停止[/bold cyan]\n")
    
    # 用于存储最新统计
    latest_stats = {"stats": session.stats, "lap": 0}
    
    def on_location_update(point: RoutePoint, stats: RunningStats):
        """位置更新回调"""
        latest_stats["stats"] = stats
        latest_stats["lap"] = session.current_lap
    
    def on_lap_complete(lap: int, stats: RunningStats):
        """单圈完成回调"""
        latest_stats["lap"] = lap
        latest_stats["stats"] = stats
    
    session.on_location_update(on_location_update)
    session.on_lap_complete(on_lap_complete)
    
    # 启动跑步
    run_task = asyncio.create_task(session.start())
    
    # 实时刷新面板
    try:
        with Live(
            create_stats_panel(latest_stats["stats"], latest_stats["lap"], is_running=True),
            refresh_per_second=1/final_refresh_rate,
            console=console,
        ) as live:
            while not run_task.done():
                live.update(create_stats_panel(latest_stats["stats"], latest_stats["lap"], is_running=True))
                await asyncio.sleep(final_refresh_rate)
    except KeyboardInterrupt:
        console.print("\n[yellow]正在停止...[/yellow]")
        session.stop()
    
    # 等待跑步结束
    try:
        stats = await run_task
    except Exception as e:
        console.print(f"[red]跑步出错: {e}[/red]")
        raise
    finally:
        await device_manager.disconnect()
    
    # 显示最终结果
    console.print("\n")
    _show_final_stats(stats)


def _show_final_stats(stats: RunningStats):
    """显示最终统计"""
    table = Table(title="跑步统计")
    table.add_column("项目", style="cyan")
    table.add_column("数值", style="green")
    
    table.add_row("总距离", f"{stats.total_distance:.1f} m")
    table.add_row("总时间", str(stats.total_duration).split('.')[0])
    
    if stats.avg_speed > 0:
        pace_min_km = (1000 / 60) / stats.avg_speed
        table.add_row("平均配速", f"{pace_min_km:.2f} min/km")
        table.add_row("平均速度", f"{stats.avg_speed * 3.6:.2f} km/h")
    
    table.add_row("最大速度", f"{stats.max_speed * 3.6:.2f} km/h")
    table.add_row("完成圈数", str(len(stats.laps)))
    
    console.print(table)


@app.command()
def validate(
    route: Path = typer.Argument(
        ...,
        help="路线文件路径",
        exists=True,
    ),
):
    """验证路线文件"""
    try:
        route_obj = RouteEngine.load(route)
        errors = RouteEngine.validate(route_obj)
        
        if errors:
            console.print(f"[red]路线验证失败:[/red]")
            for error in errors:
                console.print(f"  - {error}")
            raise typer.Exit(1)
        else:
            console.print(f"[green]✓ 路线验证通过[/green]")
            console.print(f"  名称: {route_obj.name}")
            console.print(f"  距离: {route_obj.total_distance:.1f}m")
            console.print(f"  点数: {len(route_obj.points)}")
            
    except Exception as e:
        console.print(f"[red]验证失败: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def convert(
    input: Path = typer.Argument(
        ...,
        help="输入文件路径",
        exists=True,
    ),
    output: Path = typer.Argument(
        ...,
        help="输出文件路径",
    ),
):
    """转换路线文件格式"""
    try:
        route = RouteEngine.load(input)
        RouteEngine.save(route, output)
        console.print(f"[green]已转换: {input} -> {output}[/green]")
    except Exception as e:
        console.print(f"[red]转换失败: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def init(
    name: str = typer.Argument(
        "my_route",
        help="路线名称",
    ),
    lat: float = typer.Option(
        39.9042,
        "--lat",
        help="中心点纬度",
    ),
    lng: float = typer.Option(
        116.4074,
        "--lng",
        help="中心点经度",
    ),
    radius: float = typer.Option(
        100.0,
        "--radius", "-r",
        help="半径（米）",
    ),
):
    """创建示例圆形路线"""
    route = RouteEngine.create_circle(lat, lng, radius, name=name)
    output = Path(f"{name}.json")
    RouteEngine.save(route, output)
    console.print(f"[green]已创建路线: {output}[/green]")
    console.print(f"  距离: {route.total_distance:.1f}m")
    console.print(f"  点数: {len(route.points)}")


@app.command()
def test_pace(
    mode: str = typer.Argument(
        "all",
        help="测试模式 (constant, variable, interval, progressive, all)",
    ),
    duration: int = typer.Option(
        20,
        "--duration", "-d",
        help="测试持续时间（秒）",
        min=5,
        max=120,
    ),
):
    """测试配速策略（不连接设备，仅模拟速度变化）"""
    import time
    from ..services.pace_strategies import create_strategy, PaceConfig
    from rich.table import Table
    
    def test_single_mode(mode_name: str, duration: int):
        console.print(f"\n[bold cyan]测试 {mode_name} 模式[/bold cyan]\n")
        
        # 创建策略
        config = PaceConfig(base_speed=3.0, min_speed=2.0, max_speed=5.0, variation=0.5)
        
        if mode_name == "interval":
            strategy = create_strategy(mode_name, base_speed=3.0, fast_interval=5, slow_interval=5)
        elif mode_name == "progressive":
            strategy = create_strategy(mode_name, base_speed=3.0, warmup_ratio=0.3, sprint_ratio=0.2)
        else:
            strategy = create_strategy(mode_name, base_speed=3.0)
        
        speeds = []
        start_time = time.time()
        
        # 模拟跑步
        while time.time() - start_time < duration:
            elapsed = time.time() - start_time
            progress = elapsed / duration
            speed = strategy.get_speed(progress, elapsed)
            speeds.append(speed)
            time.sleep(0.5)
        
        # 显示结果
        table = Table(title=f"{mode_name.upper()} 模式结果")
        table.add_column("指标", style="cyan")
        table.add_column("数值", style="green")
        
        table.add_row("平均速度", f"{sum(speeds)/len(speeds):.2f} m/s ({sum(speeds)/len(speeds)*3.6:.1f} km/h)")
        table.add_row("最小速度", f"{min(speeds):.2f} m/s ({min(speeds)*3.6:.1f} km/h)")
        table.add_row("最大速度", f"{max(speeds):.2f} m/s ({max(speeds)*3.6:.1f} km/h)")
        table.add_row("速度变化", f"{max(speeds) - min(speeds):.2f} m/s")
        
        # 显示速度曲线
        curve = ""
        for s in speeds[::max(1, len(speeds)//20)]:  # 采样20个点
            if s > 4.0:
                curve += "█"
            elif s > 3.5:
                curve += "▆"
            elif s > 3.0:
                curve += "▄"
            elif s > 2.5:
                curve += "▂"
            else:
                curve += "_"
        table.add_row("速度曲线", curve)
        
        console.print(table)
    
    if mode == "all":
        modes = ["constant", "variable", "interval", "progressive"]
        console.print("\n[bold yellow]=" * 40)
        console.print("[bold yellow]  测试所有配速策略")
        console.print("[bold yellow]=" * 40)
        for m in modes:
            test_single_mode(m, duration)
            time.sleep(0.5)
        console.print("\n[bold green]所有测试完成！[/bold green]\n")
    else:
        test_single_mode(mode, duration)


if __name__ == "__main__":
    app()
