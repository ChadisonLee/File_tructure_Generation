import tkinter as tk
from tkinter import filedialog, messagebox
import os
import re


def parse_tree_structure(text):
    """
    解析树形文本结构（如 tree 命令输出格式），生成需要创建的文件和文件夹列表。
    支持格式示例：
    cs-dust2/
    ├── server/
    │   ├── index.js
    │   ├── GameServer.js
    └── public/
        ├── index.html
        └── style.css
    """
    lines = text.strip().split('\n')
    if not lines:
        return []

    # 标准化行：移除行尾空白，过滤空行
    raw_lines = []
    for line in lines:
        stripped = line.rstrip()
        if stripped:
            raw_lines.append(stripped)

    if not raw_lines:
        return []

    # 步骤1: 解析每一行的深度和原始名称（带可能的注释）
    parsed_items = []  # 每个元素为 (depth, raw_name)
    for line in raw_lines:
        # 计算深度：统计行首的树形符号和空格数量，每个缩进级别通常为4个空格或 "│   "
        # 先将常见的树形符号替换为等宽空格，便于计算前导空格数量
        norm_line = line
        # 替换树形连接符为4个空格
        norm_line = norm_line.replace('├── ', '    ')
        norm_line = norm_line.replace('└── ', '    ')
        norm_line = norm_line.replace('│   ', '    ')
        norm_line = norm_line.replace('    ', '    ')  # 保持一致性
        # 计算前导空格数
        leading_spaces = len(norm_line) - len(norm_line.lstrip(' '))
        depth = leading_spaces // 4  # 假设每级缩进4个空格

        # 提取原始名称：去除行首的树形符号和空白字符
        # 使用正则匹配名称部分（忽略树形符号）
        name_match = re.search(r'[├└│─\s]*([^├└│─\n].*?)(?:\s*#|$)', line)
        if name_match:
            raw_name = name_match.group(1).strip()
        else:
            # 后备方案：手动清理
            cleaned = re.sub(r'^[│├└─\s]+', '', line)
            raw_name = cleaned.split('#')[0].strip()

        if raw_name:
            parsed_items.append((depth, raw_name))

    if not parsed_items:
        return []

    # 步骤2: 根据深度重建完整路径，并记录所有节点
    stack = []  # 存储当前路径的各个部分
    all_paths = []  # 存储 (完整路径, 原始名称)

    for depth, name in parsed_items:
        # 调整栈到当前深度
        while len(stack) > depth:
            stack.pop()

        # 构建当前节点的完整路径
        if stack:
            parent_path = '/'.join(stack)
            full_path = f"{parent_path}/{name}"
        else:
            full_path = name

        all_paths.append((full_path, name))

        # 将当前节点压栈，以便后续子节点使用
        # 注意：即使当前节点可能是文件，但仍需压栈（如果它有子节点，后续解析会覆盖深度）
        # 但为了正确处理兄弟节点，我们先压栈，后续如果遇到同深度兄弟节点，pop会把它移除
        stack.append(name)

    # 步骤3: 确定每个节点是文件夹还是文件
    # 规则：
    # 1. 如果原始名称以 '/' 结尾，则强制为文件夹
    # 2. 如果存在其他节点以当前节点的完整路径为前缀（即当前节点是其他节点的父目录），则为文件夹
    # 3. 否则为文件
    path_set = {path for path, _ in all_paths}

    result = []  # 存储 (相对路径, is_directory)
    for full_path, raw_name in all_paths:
        # 规则1: 显式以斜线结尾
        if raw_name.endswith('/') or full_path.endswith('/'):
            is_dir = True
            # 规范化路径，确保没有尾部斜线（用于后续创建）
            norm_path = full_path.rstrip('/')
        else:
            # 规则2: 检查是否是其他路径的前缀
            prefix_candidate = full_path + '/'
            is_dir = any(p.startswith(prefix_candidate) for p in path_set if p != full_path)
            norm_path = full_path

        # 避免重复添加相同的路径（可能存在多次声明）
        if not any(p == norm_path for p, _ in result):
            result.append((norm_path, is_dir))

    # 额外处理：确保根目录被标记为文件夹（如果它下面有子节点）
    # 根目录通常是第一个节点，但它可能没有以斜线结尾
    if result:
        root_path = result[0][0]
        # 如果根目录是第一个路径，且下面有其他节点，则强制为文件夹
        if len(result) > 1 and not result[0][1]:
            # 检查根目录是否作为其他路径的前缀
            root_prefix = root_path + '/'
            if any(p.startswith(root_prefix) for p, _ in result[1:]):
                result[0] = (root_path, True)

    # 去重并保持顺序
    unique = []
    seen = set()
    for path, is_dir in result:
        if path not in seen:
            seen.add(path)
            unique.append((path, is_dir))

    return unique


def generate_structure(base_path, items):
    """
    根据解析出的项目列表生成文件和文件夹。
    items: 列表，每个元素为 (relative_path, is_directory)
    """
    for rel_path, is_dir in items:
        full_path = os.path.join(base_path, rel_path)
        if is_dir:
            # 创建文件夹
            os.makedirs(full_path, exist_ok=True)
        else:
            # 创建文件：确保父目录存在，然后创建空文件
            parent_dir = os.path.dirname(full_path)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write('')  # 创建空文件


# 创建GUI
root = tk.Tk()
root.title("文件结构生成器 - 支持树形文本")
root.geometry("600x500")

# 标签
label = tk.Label(root, text="请输入树形文件结构（如 tree 命令输出格式）：\n"
                            "示例：\n"
                            "project/\n"
                            "├── src/\n"
                            "│   ├── main.js\n"
                            "│   └── utils.js\n"
                            "└── README.md",
                 justify="left", font=("Arial", 10))
label.pack(pady=10)

# 文本框
text_area = tk.Text(root, height=18, width=70, font=("Courier", 10))
text_area.pack(pady=10, padx=10, fill=tk.BOTH, expand=True)


# 按钮
def generate():
    # 选择输出目录
    output_dir = filedialog.askdirectory(title="选择输出目录（将在该目录下生成文件结构）")
    if not output_dir:
        return

    # 获取文本
    structure_text = text_area.get("1.0", tk.END)
    if not structure_text.strip():
        messagebox.showwarning("警告", "请输入有效的文件结构。")
        return

    try:
        # 解析树形结构
        items = parse_tree_structure(structure_text)
        if not items:
            messagebox.showwarning("警告", "未能解析出任何文件或文件夹，请检查输入格式。\n"
                                           "确保每行包含正确的树形符号（├──、└──、│）和名称。")
            return

        # 生成结构
        generate_structure(output_dir, items)

        # 统计信息
        dirs = sum(1 for _, is_dir in items if is_dir)
        files = len(items) - dirs
        messagebox.showinfo("成功", f"文件结构已生成在：\n{output_dir}\n\n"
                                    f"创建了 {dirs} 个文件夹，{files} 个文件。")
    except Exception as e:
        messagebox.showerror("错误", f"生成失败：{str(e)}")


generate_btn = tk.Button(root, text="生成文件结构", command=generate, bg="#4CAF50", fg="white", font=("Arial", 12))
generate_btn.pack(pady=15)


# 示例填充按钮（方便测试）
def fill_example():
    example = """cs-dust2/
├── server/
│   ├── index.js             # 入口：启动服务器
│   ├── GameServer.js        # 游戏核心逻辑（玩家、回合、经济、C4、碰撞）
│   ├── Player.js            # 玩家类
│   ├── constants.js         # 常量配置
│   ├── db.js                # 数据库初始化与操作
│   └── api.js               # 登录注册 API 路由
├── public/
│   ├── index.html
│   ├── style.css
│   ├── game.js              # 前端入口，主循环调度
│   ├── modules/
│   │   ├── ThreeCore.js     # Three.js 初始化（渲染器、场景、相机、光照）
│   │   ├── MapBuilder.js    # 地图构建（纹理、墙壁、箱子、包点）
│   │   ├── PlayerModel.js   # 玩家模型与武器模型
│   │   ├── RemotePlayer.js  # 远程玩家管理
│   │   ├── LocalPlayer.js   # 本地玩家控制（移动、射击、视角）
│   │   ├── HUD.js           # 界面更新（血量、弹药、金钱、小地图等）
│   │   ├── Network.js       # Socket.IO 通信封装
│   │   ├── Effects.js       # 子弹轨迹、烟雾、闪光
│   │   └── Input.js         # 键鼠输入管理
│   └── style.css
├── package.json"""
    text_area.delete("1.0", tk.END)
    text_area.insert("1.0", example)


example_btn = tk.Button(root, text="填充示例", command=fill_example)
example_btn.pack(pady=5)

# 运行GUI
root.mainloop()