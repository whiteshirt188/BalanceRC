# 从零开发：Python 键盘蓝牙平衡车遥控器指南

这份指南将带你从头梳理如何编写一个基于键盘 (WASD) 的蓝牙遥控程序。我们将采用 **“双线程 + 队列”** 的架构，这是处理 UI 交互与硬件通信最稳健的模式。

## 1. 核心架构设计

在开始写代码之前，必须理解为什么要这样设计：

*   **UI 线程 (Pygame)**: 必须以 60FPS 运行，不能有任何阻塞，否则窗口会“未响应”。
*   **蓝牙线程 (Bleak/Asyncio)**: 蓝牙连接和发送是 I/O 操作，耗时且不稳定。
*   **解决方案**: 
    *   UI 线程只负责“产生”指令（生产者）。
    *   蓝牙线程只负责“发送”指令（消费者）。
    *   中间通过一个 **队列 (Queue)** 来传递数据。

```mermaid
graph LR
    A[键盘输入 WASD] -->|Pygame主循环| B(计算速度数值)
    B -->|每100ms放入| C{Queue 队列}
    C -->|取出指令| D[蓝牙后台线程]
    D -->|BLE Write| E[平衡车]
```

---

## 2. 逐步实现思路

### 第一阶段：搭建 UI 与键盘监听
**目标**：按 W/S/A/D 能在控制台打印出正确的速度值，不涉及蓝牙。

1.  **初始化 Pygame**: 设置窗口大小。
2.  **按键映射逻辑**:
    *   使用 `pygame.key.get_pressed()` 获取所有按键状态。
    *   **W**: `move = 100`
    *   **S**: `move = -100`
    *   **A**: `turn = -60` (转向速度建议比直行低，否则太灵敏)
    *   **D**: `turn = 60`
    *   **无按键**: `move = 0`, `turn = 0`
3.  **急停逻辑**: 如果按下空格 (Space)，强制所有速度归零。

### 第二阶段：编写蓝牙工作线程
**目标**：建立一个能独立运行、不断从队列取数据发送的异步函数。

1.  **定义全局变量**:
    *   `cmd_queue`: 用于存放指令。
    *   `stop_event`: 用于通知线程结束。
2.  **编写 `async def ble_main()`**:
    *   连接设备 (`BleakClient`).
    *   自动寻找可写入的 UUID (遍历 `client.services`).
    *   **发送循环**:
        *   `while not stop_event.is_set():`
        *   `cmd = queue.get()` (阻塞等待指令)
        *   `client.write_gatt_char(..., response=False)` (**关键**: 必须 False，否则慢十倍)

### 第三阶段：整合与限流 (最关键的一步)
**目标**：将 UI 和 蓝牙结合，并解决延迟问题。

1.  **启动线程**: 使用 `threading.Thread` 启动蓝牙循环。
2.  **限流控制 (The 100ms Rule)**:
    *   在 Pygame 循环里，不要每一帧都往队列塞数据！
    *   记录 `last_send_time`。
    *   只有 `current_time - last_send_time > 100` 时才发送。
3.  **防积压优化 (Anti-Lag)**:
    *   **问题**: 如果电脑卡顿，队列里积压了 50 个“前进”指令，松手后车还会跑 5 秒。
    *   **解决**: 每次放入新指令前，**清空队列中所有旧指令**。
    ```python
    # 伪代码
    while not queue.empty():
        queue.get_nowait() # 扔掉旧的
    queue.put(new_cmd)     # 放新的
    ```

---

## 3. 代码骨架 (Skeleton Code)

你可以复制这个骨架，填入具体的逻辑：

```python
import pygame
import asyncio
import threading
import queue
from bleak import BleakClient

# --- 配置 ---
MAC_ADDRESS = "EC:B0:A1:03:1A:9E"
SEND_INTERVAL = 100 # ms

# --- 全局通信对象 ---
q = queue.Queue()
stop_event = threading.Event()

# --- 蓝牙部分 ---
async def ble_task():
    print("正在连接蓝牙...")
    # TODO: 1. 使用 BleakClient 连接
    # TODO: 2. 找到 writeable characteristic
    # TODO: 3. 进入 while 循环监听 queue
    #      cmd = q.get()
    #      await client.write_gatt_char(..., cmd, response=False)
    pass

def run_ble_thread():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(ble_task())

# --- 主程序 ---
def main():
    pygame.init()
    screen = pygame.display.set_mode((400, 300))
    
    # 启动蓝牙线程
    t = threading.Thread(target=run_ble_thread, daemon=True)
    t.start()
    
    running = True
    last_send = 0
    
    while running:
        # 1. 处理退出事件
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            
        # 2. 读取键盘 (WASD)
        keys = pygame.key.get_pressed()
        move, turn = 0, 0
        
        # TODO: 根据 keys[pygame.K_w] 等设置 move/turn 的值
        
        # 3. 发送指令 (限流 + 清空队列)
        now = pygame.time.get_ticks()
        if now - last_send > SEND_INTERVAL:
            cmd = f"move {move} {turn}\n"
            
            # TODO: 清空 q，然后 q.put(cmd)
            
            last_send = now
            
        # 4. 简单的界面绘制
        screen.fill((255, 255, 255))
        pygame.display.flip()
        pygame.time.Clock().tick(60)

    # 退出清理
    stop_event.set()
    pygame.quit()

if __name__ == "__main__":
    main()
```

## 4. 调试建议

1.  **先不连车调试**: 把 `ble_task` 里的连接代码注释掉，只打印 `print(f"发送: {cmd}")`。运行程序，按 WASD，看控制台打印的频率是否稳定在每秒 10 次左右，且松手后数值立刻归零。
2.  **转向速度**: 键盘是数字量（要么 0 要么 1），不像摇杆是模拟量。建议转向速度 (`turn`) 不要设太大（例如设 50-60），否则按一下方向键车子会猛甩。
3.  **急停**: 务必实现空格键急停功能，以防程序卡死或失控时能物理切断动力。
