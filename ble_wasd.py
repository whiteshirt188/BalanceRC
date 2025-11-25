"""
这是一个wasd控制铁头山羊平衡车的蓝牙代码
发送格式为“move <前进速度> <转向角度>\n”
采用缓慢加速而非直接达到极速，这样手感比较好
🤣
我加了一个stop命令来停止,防止车子失控
这个代码使用pygame库来处理键盘输入和界面显示
bleak库来处理蓝牙通信
需要安装pygame和bleak库
"""

import pygame
import asyncio
import threading
import queue
from bleak import BleakClient


# --- 配置 ---
MAC_ADDRESS = "EC:B0:A1:03:1A:9E"
SEND_INTERVAL = 100 # ms
MAX_SPEED = 100 # 最大速度
MAX_TURN = 100 # 最大转向速度

# --- 全局通信对象 ---
q = queue.Queue()
stop_event = threading.Event()
ble_status = "Disconnected"

# --- 蓝牙部分 ---
async def ble_task():
    global ble_status
    print("正在连接蓝牙...")
    ble_status = "Connecting..."
    print(f"待连接🔗的设备地址: {MAC_ADDRESS}")

    try:
        # 1. 使用 BleakClient 连接
        async with BleakClient(MAC_ADDRESS) as client:
            print(f"蓝牙连接成功！{client.is_connected}")
            ble_status = "Connected"

            # 2. 找到 writeable characteristic
            target_uuid = None
            for service in client.services:
                for char in service.characteristics:
                    if "write-without-response" in char.properties:
                        target_uuid = char.uuid
                        break
                    elif "write" in char.properties:
                        target_uuid = char.uuid
                if target_uuid:
                    break

            if not target_uuid:
                print("未找到可写入的特征值(UUID)")
                ble_status = "No Writeable UUID"
                print("请确保设备已开启且在范围内。")
                return
            
            print(f"找到可写入的UUID: {target_uuid}")

            # 3. 进入 while 循环监听 queue
            while not stop_event.is_set():
                try:
                    cmd = q.get(timeout=0.02) # 设置超时，避免死等
                    await client.write_gatt_char(target_uuid, cmd.encode(), response=False)
                except queue.Empty:
                    pass
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    print(f"发送命令时出错: {e}")
                    if not client.is_connected:
                        print("检测到蓝牙断开，停止发送。")
                        break
                    

        print("蓝牙任务结束，断开连接。")
        ble_status = "Disconnected"

    except Exception as e:
        print(f"蓝牙连接失败: {e}")
        ble_status = "Connection Failed"
        print("请确保设备已开启且在范围内。")
        print(f"并检查MAC地址{MAC_ADDRESS}是否正确。")


def run_ble_thread():
    """蓝牙线程入口，运行异步任务"""
    asyncio.run(ble_task())

# --- 主程序 ---
def main():
    pygame.init()
    screen = pygame.display.set_mode((600, 450))
    pygame.display.set_caption("WASD 铁头山羊平衡车控制器")  # 提示用户
    clock = pygame.time.Clock()  # 创建时钟对象，用于控制帧率
    
    # 启动蓝牙线程
    t = threading.Thread(target=run_ble_thread, daemon=True)
    t.start()
    
    running = True
    last_send = 0
    
    # [关键修改] 速度变量必须定义在循环外面,才能累积数值
    current_move = 0
    current_turn = 0
    
    while running:
        # 1. 处理退出事件
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            
        # 2. 读取键盘 (WASD)
        keys = pygame.key.get_pressed()
        
        # --- 目标速度设定 ---
        target_move = 0
        target_turn = 0
        
        # 根据平衡车的设置，左转为正，右转为负
        # 请根据需要自行调整
        if keys[pygame.K_w]: target_move = MAX_SPEED
        if keys[pygame.K_s]: target_move = -MAX_SPEED
        if keys[pygame.K_a]: target_turn = MAX_TURN
        if keys[pygame.K_d]: target_turn = -MAX_TURN
        
        # --- 平滑算法 (让 current 慢慢追赶 target) ---
        # 加速度系数 (值越小越平滑，值越大反应越快)
        ACCEL = 3 
        
        if keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]:
            target_move //= 2  # 按住 Shift 键减半速度
            target_turn //= 2  # 按住 Shift 键减半转向
            

        # 前后移动平滑
        if current_move < target_move:
            current_move = min(current_move + ACCEL, target_move)
        elif current_move > target_move:
            current_move = max(current_move - ACCEL, target_move)
            
        # 转向不做平滑处理
        current_turn = target_turn

        
        # 急停逻辑：按下空格，强制归零
        if keys[pygame.K_SPACE]:
            target_move = 0
            target_turn = 0
            current_move = 0
            current_turn = 0
        
        # 3. 发送指令 (限流 + 清空队列)
        now = pygame.time.get_ticks()
        if now - last_send > SEND_INTERVAL:
            # 发送的是平滑后的 current 值
            cmd = f"move {int(current_move)} {int(current_turn)}\n"
            
            # 清空 q，然后 q.put(cmd)
            while not q.empty():
                q.get_nowait() # 扔掉旧的
            q.put(cmd)     # 放新的
            
            last_send = now
            
        # 4. 简单的界面绘制
        screen.fill((255, 255, 255)) # 先清屏

        # 显示当前速度
        # print(f"Keys: W={keys[pygame.K_w]} S={keys[pygame.K_s]} | Move: {int(current_move)}") # 调试打印
        font = pygame.font.SysFont("arial", 36) # 改用 arial 字体更通用
        text = font.render(f"Move: {int(current_move)}  Turn: {int(current_turn)}", True, (0, 0, 0))
        screen.blit(text, (20, 20))
        
        # 显示输入法提示和控制说明
        font_small = pygame.font.SysFont("arial", 20)
        tip_text = font_small.render("Tips: Switch to English Input", True, (255, 0, 0))
        screen.blit(tip_text, (20, 80))
        
        control_text = font_small.render("WASD: Move | SPACE: Stop | SHIFT: Slow Mode", True, (0, 0, 255))
        screen.blit(control_text, (20, 110))
        
        # 显示蓝牙状态
        status_color = (0, 180, 0) if ble_status == "Connected" else (255, 0, 0)
        status_text = font_small.render(f"Bluetooth: {ble_status}", True, status_color)
        screen.blit(status_text, (20, 140))

        pygame.display.flip() # 最后刷新屏幕
        clock.tick(60)  # 控制循环频率为60FPS

    # 退出清理
    stop_event.set()
    pygame.quit()

if __name__ == "__main__":
    main()