import re
import sys
import do  # 导入改造后的 do.py

# === 应用配置表 ===
# 格式: "标准名称": {"title": "真实窗口标题", "offsets": (x偏移, y偏移)}
APP_CONFIGS = {
    "QQ": {
        "title": "QQ",
        "offsets": (55, 90)
    },
    "WECHAT": {
        "title": "微信",
        "offsets": (60, 65)
    },
    "DEWU": {
        "title": "得物商家客服",
        "offsets": (55, 140)
    }
}

# === 别名映射 ===
# 将用户输入的各种叫法映射到标准名称
ALIAS_MAP = {
    "qq": "QQ", "QQ": "QQ",
    "wx": "WX", "WX": "WECHAT", "微信": "WECHAT",
    "dw": "DEWU", "得物": "DEWU"
}

def parse_command(command):
    """
    解析指令: "去[App]给[Target]发送[Msg]"
    """
    # 正则表达式说明：
    # 去(.+?)  -> 捕获App名称
    # [给|向](.+?) -> 捕获目标对象，支持“给”或“向”
    # 发送(.+) -> 捕获发送内容
    pattern = r"去(.+?)[给|向](.+?)发送(.+)"
    match = re.search(pattern, command)
    
    if match:
        raw_app = match.group(1).strip()
        target_text = match.group(2).strip()
        send_text = match.group(3).strip()
        
        # 处理 App 别名
        std_app = ALIAS_MAP.get(raw_app.upper(), None)
        if not std_app and raw_app in ALIAS_MAP: # 尝试直接匹配中文key
             std_app = ALIAS_MAP[raw_app]

        if std_app:
            return std_app, target_text, send_text
        else:
            print(f"错误: 未知的应用名称 '{raw_app}'。支持: QQ, 微信, 得物")
            return None
    else:
        print("错误: 指令格式不正确。请使用格式：去[应用]给[人名]发送[内容]")
        return None

def main_loop():
    print("==============================================")
    print("智能发送助手已启动")
    print("支持应用: QQ, 微信(wx), 得物(dw)")
    print("示例指令: '去微信给A发送B'")
    print("输入 'exit' 或 'q' 退出")
    print("==============================================")

    while True:
        try:
            command = input("\n请输入指令：").strip()
            
            if not command:
                continue
            if command.lower() in ['exit', 'q', '退出']:
                print("程序已退出。")
                break

            # 1. 解析指令
            result = parse_command(command)
            if not result:
                continue
            
            app_key, target, msg = result
            
            # 2. 获取配置
            config = APP_CONFIGS[app_key]
            real_title = config["title"]
            off_x, off_y = config["offsets"]

            print(f"--> 识别任务: 应用[{real_title}] | 目标[{target}] | 内容[{msg}]")
            
            # 3. 调用 do.py 执行任务
            do.execute_task(
                window_title=real_title,
                target_text=target,
                send_text=msg,
                offset_x=off_x,
                offset_y=off_y
            )

        except KeyboardInterrupt:
            print("\n程序强行终止")
            break
        except Exception as e:
            print(f"发生未知错误: {e}")

if __name__ == "__main__":
    main_loop()