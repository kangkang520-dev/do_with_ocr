import os
import time
import base64
import re
import win32gui
import win32con
import win32com.client
import pyautogui
import pyperclip
from openai import OpenAI

# === 配置 ===
API_KEY = "sk-huftyogjybcvlbbjqiknmkuuhimpsavisnbfmedxflsfakbd"
BASE_URL = "https://api.siliconflow.cn/v1"
OCR_MODEL = "deepseek-ai/DeepSeek-OCR"
IMAGE_FILENAME = "debug_full_qq.png"

# ⚠️ 这里填你想点击的文字片段（只要包含这两个字就能匹配到）
TARGET_TEXT = "eternal"  
SEND_TEXT = "芜湖" 

# === 1. 窗口控制函数 (增强版：支持最小化唤醒) ===
def focus_window(window_title):
    """查找并聚焦指定标题的窗口，支持唤醒最小化的窗口"""
    target_hwnd = None
    max_area = 0

    def callback(hwnd, ctx):
        nonlocal target_hwnd, max_area
        # IsWindowVisible 对最小化窗口也通常返回 True
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if window_title in title:
                # === 修改关键点：优先处理最小化窗口 ===
                if win32gui.IsIconic(hwnd):
                    # 如果窗口是最小化的，它很大概率就是主窗口（不用检查大小）
                    # 只有当我们还没找到确定的主窗口时，暂时先标记它
                    if target_hwnd is None:
                        target_hwnd = hwnd
                    return

                # === 非最小化窗口，才检查尺寸 ===
                rect = win32gui.GetWindowRect(hwnd)
                w = rect[2] - rect[0]
                h = rect[3] - rect[1]
                
                # 过滤掉 200x200 以下的小悬浮窗/隐藏窗
                if w > 200 and h > 200:
                    area = w * h
                    if area > max_area:
                        max_area = area
                        target_hwnd = hwnd

    win32gui.EnumWindows(callback, None)
    
    if not target_hwnd:
        print(f"未找到窗口（标题包含 '{window_title}'）")
        return None

    try:
        # === 唤醒逻辑 ===
        # 如果是最小化的，先还原
        if win32gui.IsIconic(target_hwnd):
            print("检测到窗口最小化，正在还原...")
            win32gui.ShowWindow(target_hwnd, win32con.SW_RESTORE)
            time.sleep(0.5) # 给窗口一点时间展开动画
        
        # 强制置顶 (模拟 Alt 键防止被系统拦截)
        shell = win32com.client.Dispatch("WScript.Shell")
        shell.SendKeys('%') 
        win32gui.SetForegroundWindow(target_hwnd)
        time.sleep(0.5) # 等待完全聚焦
        
        # 此时窗口已恢复，再获取坐标就是准确的了
        rect = win32gui.GetWindowRect(target_hwnd)
        x, y = rect[0], rect[1]
        w, h = rect[2] - x, rect[3] - y
        
        return (x, y, w, h)
    except Exception as e:
        print(f"聚焦窗口失败: {e}")
        return None

# === 2. API 调用函数 (保持不变) ===
def get_ocr_result_with_coords(image_path):
    with open(image_path, "rb") as f:
        base64_img = base64.b64encode(f.read()).decode('utf-8')

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)
    print("正在请求 DeepSeek-OCR ...")
    response = client.chat.completions.create(
        model=OCR_MODEL,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64_img}"}},
                {"type": "text", "text": "<|grounding|>OCR this image."}
            ]
        }],
        temperature=0.1
    )
    return response.choices[0].message.content

# === 3. 坐标解析函数 (⚠️ 核心修改部分) ===
def find_target_coordinates(ocr_text, target_keyword):
    """
    解析新格式: <|ref|>文字<|/ref|><|det|>[[y1, x1, y2, x2]]<|/det|>
    """
    # 正则解释：
    # <\|ref\|>(.*?)<\|/ref\|>  --> 捕获文字内容
    # <\|det\|>\[\[(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\]\]<\|/det\|> --> 捕获四个坐标数字
    pattern = r"<\|ref\|>(.*?)<\|/ref\|><\|det\|>\[\[(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\]\]<\|/det\|>"
    
    # 查找所有匹配项
    matches = re.findall(pattern, ocr_text, re.DOTALL)
    
    for text_content, x1, y1, x2, y2 in matches:
        # 只要识别到的长句子里包含目标关键字（比如 "康康" 在 "康康康康...过程" 里）
        if target_keyword in text_content:
            print(f"找到匹配文本: '{text_content.strip()}'")
            print(f"原始坐标: [{y1}, {x1}, {y2}, {x2}]")
            
            y_min, x_min, y_max, x_max = int(y1), int(x1), int(y2), int(x2)
            
            # DeepSeek 返回的是 [y_min, x_min, y_max, x_max] (0-1000 归一化)
            center_y_norm = (y_min + y_max) / 2
            center_x_norm = (x_min + x_max) / 2
            
            return center_x_norm, center_y_norm

    return None, None

# === 主流程 ===
def execute_task(window_title, target_text, send_text, offset_x, offset_y):
    """
    通用执行函数
    :param window_title: 窗口标题关键词 (如 "QQ", "微信", "得物")
    :param target_text: 要点击的目标名字
    :param send_text: 要发送的内容
    :param offset_x: 截图左侧裁剪像素
    :param offset_y: 截图顶部裁剪像素
    """
    # 1. 聚焦窗口
    print(f"正在寻找窗口: {window_title} ...")
    window_info = focus_window(window_title)
    if not window_info: 
        print(f"任务终止: 未找到窗口 {window_title}")
        return
    
    win_x, win_y, win_w, win_h = window_info
    
    # 计算裁剪区域
    crop_x = win_x + offset_x
    crop_y = win_y + offset_y
    crop_w = win_w - offset_x
    crop_h = win_h - offset_y
    
    print(f"窗口: {win_w}x{win_h}, 裁剪后: {crop_w}x{crop_h} (偏移: {offset_x}, {offset_y})")

    # 2. 截图
    screenshot_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), IMAGE_FILENAME)
    try:
        pyautogui.screenshot(screenshot_path, region=(crop_x, crop_y, crop_w, crop_h))
        print(f"截图已保存: {screenshot_path}")
    except Exception as e:
        print(f"截图失败 (可能窗口太小或被遮挡): {e}")
        return

    # 3. 调用 OCR
    ocr_result = get_ocr_result_with_coords(screenshot_path)
    
    # 4. 解析坐标 (注意：OCR结果是基于裁剪图片的)
    norm_x, norm_y = find_target_coordinates(ocr_result, target_text)

    if norm_x is not None:
        # 5. 坐标还原：基于裁剪区域
        click_x = crop_x + (norm_x / 1000 * crop_w)
        click_y = crop_y + (norm_y / 1000 * crop_h)

        print(f"执行操作 -> 点击坐标: ({int(click_x)}, {int(click_y)})")
        
        # 动作序列
        pyautogui.moveTo(click_x, click_y, duration=0.5)
        pyautogui.click()
        time.sleep(1)

        print(f"执行操作 -> 输入: {send_text}")
        pyperclip.copy(send_text)
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(1)
        
        pyautogui.press('enter')
        time.sleep(1)
        print(">>> 发送完成！ <<<")
    else:
        print(f"在裁剪区域中未找到文字: {target_text}")

# === 默认入口 (保持独立运行能力) ===
def main():
    # 这里保留你原来的 QQ 默认配置
    default_app = "QQ"
    default_target = "zyy"     # 默认点击对象
    default_msg = "芜湖"       # 默认发送内容
    
    # QQ 的默认裁剪参数
    default_offset_x = 55
    default_offset_y = 90
    
    execute_task(default_app, default_target, default_msg, default_offset_x, default_offset_y)

if __name__ == "__main__":
    main()