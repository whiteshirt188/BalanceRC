import asyncio
from bleak import BleakScanner

async def scan():
    print("正在扫描附近的蓝牙设备，请稍候...")
    devices = await BleakScanner.discover()
    
    print(f"扫描到 {len(devices)} 个设备:")
    for d in devices:
        # 过滤掉那些没有名字的设备，方便查看
        if d.name and d.name != "Unknown":
            print(f"------------------------------------------------")
            print(f"设备名: {d.name}")
            print(f"地  址: {d.address}")
            print(f"信号值: {d.rssi}")
            print(f"------------------------------------------------")
        else:
            # 如果你想看所有设备（包括没名字的），把这行打印打开
            # print(f"未知设备 - 地址: {d.address}")
            pass

    print("\n如果看到了你的平衡车（名字可能叫 Robot, BLE, JDY, HC-08 等），请记下它的【地址】")

# 运行
asyncio.run(scan())