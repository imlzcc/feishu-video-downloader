import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import json
import os
import requests
import time
import random
from urllib.parse import urlparse
from pathlib import Path
import queue
import logging

class FeishuVideoDownloader:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("飞书视频下载器")
        self.root.geometry("800x600")
        self.root.resizable(True, True)
        
        # 配置变量
        self.app_id_var = tk.StringVar()
        self.app_secret_var = tk.StringVar()
        self.base_id_var = tk.StringVar()
        self.table_id_var = tk.StringVar()
        self.save_path_var = tk.StringVar()
        
        # 延迟配置
        self.min_delay_var = tk.StringVar(value="2")
        self.max_delay_var = tk.StringVar(value="8")
        
        # 线程通信队列
        self.log_queue = queue.Queue()
        
        # 下载统计
        self.total_count = 0
        self.success_count = 0
        self.failed_count = 0
        self.is_downloading = False
        
        # 设置日志
        self.setup_logging()
        
        # 创建界面
        self.create_widgets()
        
        # 加载配置
        self.load_config()
        
        # 启动日志处理
        self.process_log_queue()
    
    def setup_logging(self):
        """设置日志系统"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(),
                logging.FileHandler('feishu_downloader.log', encoding='utf-8')
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def create_widgets(self):
        """创建GUI界面"""
        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置区域
        config_frame = ttk.LabelFrame(main_frame, text="飞书配置", padding="10")
        config_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # App ID
        ttk.Label(config_frame, text="App ID:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        ttk.Entry(config_frame, textvariable=self.app_id_var, width=40).grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 10))
        
        # App Secret
        ttk.Label(config_frame, text="App Secret:").grid(row=0, column=2, sticky=tk.W, padx=(0, 5))
        ttk.Entry(config_frame, textvariable=self.app_secret_var, width=40, show="*").grid(row=0, column=3, sticky=(tk.W, tk.E))
        
        # Base ID
        ttk.Label(config_frame, text="Base ID:").grid(row=1, column=0, sticky=tk.W, padx=(0, 5), pady=(10, 0))
        ttk.Entry(config_frame, textvariable=self.base_id_var, width=40).grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(0, 10), pady=(10, 0))
        
        # Table ID
        ttk.Label(config_frame, text="Table ID:").grid(row=1, column=2, sticky=tk.W, padx=(0, 5), pady=(10, 0))
        ttk.Entry(config_frame, textvariable=self.table_id_var, width=40).grid(row=1, column=3, sticky=(tk.W, tk.E), pady=(10, 0))
        
        # 保存路径区域
        path_frame = ttk.LabelFrame(main_frame, text="保存路径", padding="10")
        path_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(path_frame, text="视频保存位置:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        ttk.Entry(path_frame, textvariable=self.save_path_var, width=60, state="readonly").grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 10))
        ttk.Button(path_frame, text="选择文件夹", command=self.select_folder).grid(row=0, column=2)
        
        # 延迟配置区域
        delay_frame = ttk.LabelFrame(main_frame, text="下载设置", padding="10")
        delay_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(delay_frame, text="随机延迟范围:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        ttk.Entry(delay_frame, textvariable=self.min_delay_var, width=8).grid(row=0, column=1, sticky=tk.W, padx=(0, 5))
        ttk.Label(delay_frame, text="到").grid(row=0, column=2, sticky=tk.W, padx=(0, 5))
        ttk.Entry(delay_frame, textvariable=self.max_delay_var, width=8).grid(row=0, column=3, sticky=tk.W, padx=(0, 10))
        ttk.Label(delay_frame, text="秒 (避免被封禁)").grid(row=0, column=4, sticky=tk.W)
        
        # 进度显示区域
        progress_frame = ttk.LabelFrame(main_frame, text="下载进度", padding="10")
        progress_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        self.progress_var = tk.StringVar(value="准备就绪")
        ttk.Label(progress_frame, textvariable=self.progress_var).grid(row=0, column=0, sticky=tk.W)
        
        self.data_stats_var = tk.StringVar(value="数据统计: 未获取")
        ttk.Label(progress_frame, textvariable=self.data_stats_var, font=("Arial", 9)).grid(row=1, column=0, sticky=tk.W, pady=(2, 0))
        
        self.progress_bar = ttk.Progressbar(progress_frame, mode='determinate')
        self.progress_bar.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(5, 0))
        
        # 控制区域
        control_frame = ttk.Frame(main_frame)
        control_frame.grid(row=4, column=0, columnspan=2, pady=(0, 10))
        
        self.download_button = ttk.Button(control_frame, text="开始下载", command=self.start_download, style="Accent.TButton")
        self.download_button.pack(side=tk.LEFT, padx=(0, 10))
        
        self.stop_button = ttk.Button(control_frame, text="停止下载", command=self.stop_download, state="disabled")
        self.stop_button.pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(control_frame, text="获取统计", command=self.get_data_stats).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(control_frame, text="保存配置", command=self.save_config).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(control_frame, text="清空日志", command=self.clear_log).pack(side=tk.LEFT)
        
        # 日志控制台
        log_frame = ttk.LabelFrame(main_frame, text="操作日志", padding="10")
        log_frame.grid(row=5, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 0))
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=20, width=80)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(5, weight=1)
        config_frame.columnconfigure(1, weight=1)
        config_frame.columnconfigure(3, weight=1)
        path_frame.columnconfigure(1, weight=1)
        progress_frame.columnconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
    
    def select_folder(self):
        """选择保存文件夹"""
        folder = filedialog.askdirectory(title="选择视频保存文件夹")
        if folder:
            self.save_path_var.set(folder)
    
    def log_message(self, message, level="INFO"):
        """线程安全的日志输出"""
        self.log_queue.put((message, level))
    
    def process_log_queue(self):
        """处理日志队列（在主线程中运行）"""
        try:
            while True:
                message, level = self.log_queue.get_nowait()
                timestamp = time.strftime("%H:%M:%S")
                log_entry = f"[{timestamp}] {level}: {message}\n"
                self.log_text.insert(tk.END, log_entry)
                self.log_text.see(tk.END)
                self.root.update_idletasks()
        except queue.Empty:
            pass
        finally:
            # 每100ms检查一次队列
            self.root.after(100, self.process_log_queue)
    
    def clear_log(self):
        """清空日志"""
        self.log_text.delete(1.0, tk.END)
    
    def validate_inputs(self):
        """验证输入参数"""
        if not self.app_id_var.get().strip():
            messagebox.showerror("错误", "请输入 App ID")
            return False
        if not self.app_secret_var.get().strip():
            messagebox.showerror("错误", "请输入 App Secret")
            return False
        if not self.base_id_var.get().strip():
            messagebox.showerror("错误", "请输入 Base ID")
            return False
        if not self.table_id_var.get().strip():
            messagebox.showerror("错误", "请输入 Table ID")
            return False
        if not self.save_path_var.get().strip():
            messagebox.showerror("错误", "请选择保存路径")
            return False
        
        # 验证延迟配置
        try:
            min_delay = float(self.min_delay_var.get())
            max_delay = float(self.max_delay_var.get())
            if min_delay < 0 or max_delay < 0:
                messagebox.showerror("错误", "延迟时间不能为负数")
                return False
            if min_delay > max_delay:
                messagebox.showerror("错误", "最小延迟不能大于最大延迟")
                return False
        except ValueError:
            messagebox.showerror("错误", "延迟时间必须是数字")
            return False
        
        return True
    
    def start_download(self):
        """开始下载（在主线程中调用）"""
        if not self.validate_inputs():
            return
        
        if self.is_downloading:
            messagebox.showwarning("警告", "下载任务正在进行中，请等待完成")
            return
        
        # 重置统计
        self.total_count = 0
        self.success_count = 0
        self.failed_count = 0
        self.is_downloading = True
        
        # 禁用按钮
        self.download_button.config(state="disabled", text="下载中...")
        self.stop_button.config(state="normal")
        self.progress_bar['value'] = 0
        self.progress_var.set("准备开始下载...")
        
        # 启动后台线程
        download_thread = threading.Thread(target=self.download_worker, daemon=True)
        download_thread.start()
    
    def download_worker(self):
        """后台下载工作线程"""
        try:
            self.log_message("开始下载任务...")
            
            # 获取配置
            app_id = self.app_id_var.get().strip()
            app_secret = self.app_secret_var.get().strip()
            base_id = self.base_id_var.get().strip()
            table_id = self.table_id_var.get().strip()
            save_path = self.save_path_var.get().strip()
            min_delay = float(self.min_delay_var.get())
            max_delay = float(self.max_delay_var.get())
            
            # 创建保存目录
            os.makedirs(save_path, exist_ok=True)
            
            # 获取访问令牌
            self.log_message("正在获取访问令牌...")
            token = self.get_tenant_access_token(app_id, app_secret)
            if not token:
                self.log_message("获取访问令牌失败", "ERROR")
                return
            
            self.log_message("访问令牌获取成功")
            
            # 获取表格数据
            self.log_message("正在获取表格数据...")
            records = self.get_table_records(token, base_id, table_id)
            if not records:
                self.log_message("获取表格数据失败", "ERROR")
                return
            
            # 筛选未下载的记录
            self.log_message("正在筛选未下载的记录...")
            undownloaded_records = []
            for i, record in enumerate(records):
                if not self.is_downloaded(record):
                    undownloaded_records.append(record)
                
                # 每处理1000条记录显示一次进度
                if (i + 1) % 1000 == 0:
                    self.log_message(f"已处理 {i + 1}/{len(records)} 条记录，发现 {len(undownloaded_records)} 个待下载视频")
            
            self.total_count = len(undownloaded_records)
            self.log_message(f"筛选完成！总共 {len(records)} 条记录，发现 {self.total_count} 个待下载视频")
            
            # 更新数据统计显示
            stats_text = f"数据统计: 总计 {len(records)} 条，待下载 {self.total_count} 条"
            self.root.after(0, lambda: self.data_stats_var.set(stats_text))
            
            if not undownloaded_records:
                self.log_message("没有需要下载的视频")
                return
            
            # 设置进度条最大值
            self.root.after(0, lambda: self.progress_bar.config(maximum=self.total_count))
            
            # 下载视频
            for i, record in enumerate(undownloaded_records, 1):
                if not self.is_downloading:  # 检查是否被停止
                    break
                    
                try:
                    # 更新进度
                    progress_text = f"正在处理第 {i}/{self.total_count} 个视频... (成功: {self.success_count}, 失败: {self.failed_count})"
                    self.root.after(0, lambda text=progress_text: self.progress_var.set(text))
                    self.root.after(0, lambda val=i-1: self.progress_bar.config(value=val))
                    
                    self.log_message(f"正在处理第 {i}/{self.total_count} 个视频...")
                    
                    # 获取视频URL
                    video_url = self.get_video_url(record)
                    if not video_url:
                        self.log_message(f"记录 {record.get('record_id', 'unknown')} 没有有效的视频URL", "WARNING")
                        self.failed_count += 1
                        continue
                    
                    # 下载视频
                    filename = self.download_video(video_url, save_path, record.get('record_id'))
                    if filename:
                        self.log_message(f"视频下载成功: {filename}")
                        
                        # 更新表格状态
                        if self.update_download_status(token, base_id, table_id, record['record_id']):
                            self.log_message(f"状态更新成功: {filename}")
                            self.success_count += 1
                        else:
                            self.log_message(f"状态更新失败: {filename}", "WARNING")
                            self.failed_count += 1
                    else:
                        self.log_message(f"视频下载失败: {video_url}", "ERROR")
                        self.failed_count += 1
                    
                    # 随机延迟，避免被封禁
                    if i < self.total_count:  # 最后一个不需要延迟
                        delay = random.uniform(min_delay, max_delay)
                        self.log_message(f"等待 {delay:.1f} 秒后继续...")
                        time.sleep(delay)
                        
                except Exception as e:
                    self.log_message(f"处理记录时出错: {str(e)}", "ERROR")
                    self.failed_count += 1
                    continue
            
            # 完成统计
            self.root.after(0, lambda: self.progress_bar.config(value=self.total_count))
            self.root.after(0, lambda: self.progress_var.set(f"下载完成！成功: {self.success_count}, 失败: {self.failed_count}"))
            
            self.log_message(f"下载任务完成！成功下载 {self.success_count}/{self.total_count} 个视频")
            if self.failed_count > 0:
                self.log_message(f"失败 {self.failed_count} 个视频", "WARNING")
            
        except Exception as e:
            self.log_message(f"下载过程中发生错误: {str(e)}", "ERROR")
        finally:
            # 恢复按钮状态
            self.is_downloading = False
            self.root.after(0, self.reset_download_button)
    
    def stop_download(self):
        """停止下载"""
        if self.is_downloading:
            self.is_downloading = False
            self.log_message("正在停止下载任务...", "WARNING")
            self.reset_download_button()
    
    def get_data_stats(self):
        """获取数据统计"""
        if not self.validate_basic_inputs():
            return
        
        # 启动后台线程获取统计
        stats_thread = threading.Thread(target=self.get_stats_worker, daemon=True)
        stats_thread.start()
    
    def validate_basic_inputs(self):
        """验证基本输入参数（用于统计）"""
        if not self.app_id_var.get().strip():
            messagebox.showerror("错误", "请输入 App ID")
            return False
        if not self.app_secret_var.get().strip():
            messagebox.showerror("错误", "请输入 App Secret")
            return False
        if not self.base_id_var.get().strip():
            messagebox.showerror("错误", "请输入 Base ID")
            return False
        if not self.table_id_var.get().strip():
            messagebox.showerror("错误", "请输入 Table ID")
            return False
        return True
    
    def get_stats_worker(self):
        """获取数据统计的后台工作线程"""
        try:
            self.log_message("正在获取数据统计...")
            
            # 获取配置
            app_id = self.app_id_var.get().strip()
            app_secret = self.app_secret_var.get().strip()
            base_id = self.base_id_var.get().strip()
            table_id = self.table_id_var.get().strip()
            
            # 获取访问令牌
            token = self.get_tenant_access_token(app_id, app_secret)
            if not token:
                self.log_message("获取访问令牌失败", "ERROR")
                return
            
            # 获取表格数据
            records = self.get_table_records(token, base_id, table_id)
            if not records:
                self.log_message("获取表格数据失败", "ERROR")
                return
            
            # 统计未下载的记录
            undownloaded_count = 0
            for record in records:
                if not self.is_downloaded(record):
                    undownloaded_count += 1
            
            # 更新统计显示
            stats_text = f"数据统计: 总计 {len(records)} 条，待下载 {undownloaded_count} 条"
            self.root.after(0, lambda: self.data_stats_var.set(stats_text))
            
            self.log_message(f"数据统计完成！总计 {len(records)} 条记录，其中 {undownloaded_count} 条待下载")
            
        except Exception as e:
            self.log_message(f"获取数据统计时发生错误: {str(e)}", "ERROR")
    
    def reset_download_button(self):
        """重置下载按钮状态"""
        self.download_button.config(state="normal", text="开始下载")
        self.stop_button.config(state="disabled")
    
    def get_tenant_access_token(self, app_id, app_secret):
        """获取访问令牌"""
        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        headers = {"Content-Type": "application/json; charset=utf-8"}
        data = {
            "app_id": app_id,
            "app_secret": app_secret
        }
        
        try:
            response = requests.post(url, headers=headers, json=data, timeout=30)
            response.raise_for_status()
            result = response.json()
            
            if result.get("code") == 0:
                return result.get("tenant_access_token")
            else:
                self.log_message(f"获取令牌失败: {result.get('msg', '未知错误')}", "ERROR")
                return None
        except Exception as e:
            self.log_message(f"获取令牌时发生错误: {str(e)}", "ERROR")
            return None
    
    def get_table_records(self, token, base_id, table_id):
        """获取表格记录（支持分页）"""
        all_records = []
        page_token = None
        page_size = 500  # 飞书API每页最大500条
        page_num = 1
        
        self.log_message("开始获取表格数据（支持分页）...")
        
        while True:
            try:
                # 构建请求URL
                url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{base_id}/tables/{table_id}/records"
                params = {"page_size": page_size}
                if page_token:
                    params["page_token"] = page_token
                
                headers = {
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json; charset=utf-8"
                }
                
                self.log_message(f"正在获取第 {page_num} 页数据...")
                response = requests.get(url, headers=headers, params=params, timeout=30)
                response.raise_for_status()
                result = response.json()
                
                if result.get("code") == 0:
                    data = result.get("data", {})
                    items = data.get("items", [])
                    all_records.extend(items)
                    
                    self.log_message(f"第 {page_num} 页获取成功，获得 {len(items)} 条记录")
                    
                    # 检查是否还有更多数据
                    has_more = data.get("has_more", False)
                    page_token = data.get("page_token")
                    
                    if not has_more or not page_token:
                        break
                    
                    page_num += 1
                    
                    # 添加短暂延迟，避免API限制
                    time.sleep(0.5)
                    
                else:
                    self.log_message(f"获取第 {page_num} 页数据失败: {result.get('msg', '未知错误')}", "ERROR")
                    break
                    
            except Exception as e:
                self.log_message(f"获取第 {page_num} 页数据时发生错误: {str(e)}", "ERROR")
                break
        
        self.log_message(f"数据获取完成！总共获得 {len(all_records)} 条记录")
        return all_records if all_records else None
    
    def is_downloaded(self, record):
        """检查记录是否已下载"""
        fields = record.get("fields", {})
        # 查找"已下载"字段，可能的值包括"是"、"true"、"1"等
        downloaded_value = fields.get("已下载", "")
        return str(downloaded_value).lower() in ["是", "true", "1", "yes"]
    
    def get_video_url(self, record):
        """从记录中提取视频URL"""
        fields = record.get("fields", {})
        
        # 尝试不同的字段名，根据您的表格结构
        url_fields = ["视频url", "视频下载链接", "视频链接", "URL", "链接", "video_url", "url", "视频地址"]
        
        for field_name in url_fields:
            if field_name in fields:
                url = fields[field_name]
                if isinstance(url, str) and url.strip():
                    url = url.strip()
                    # 验证是否是有效的Pexels URL
                    if "pexels.com" in url or url.startswith("http"):
                        return url
        
        return None
    
    def download_video(self, url, save_path, record_id):
        """下载视频文件"""
        try:
            # 解析URL获取文件名
            parsed_url = urlparse(url)
            filename = os.path.basename(parsed_url.path)
            
            # 如果没有文件名，使用record_id
            if not filename or '.' not in filename:
                filename = f"video_{record_id}.mp4"
            
            # 确保文件名安全
            filename = "".join(c for c in filename if c.isalnum() or c in "._-")
            
            file_path = os.path.join(save_path, filename)
            
            # 下载文件
            response = requests.get(url, stream=True, timeout=60)
            response.raise_for_status()
            
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            return filename
            
        except Exception as e:
            self.log_message(f"下载视频失败 {url}: {str(e)}", "ERROR")
            return None
    
    def update_download_status(self, token, base_id, table_id, record_id):
        """更新下载状态"""
        url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{base_id}/tables/{table_id}/records/{record_id}"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8"
        }
        data = {
            "fields": {
                "已下载": "是"
            }
        }
        
        try:
            response = requests.put(url, headers=headers, json=data, timeout=30)
            response.raise_for_status()
            result = response.json()
            
            return result.get("code") == 0
        except Exception as e:
            self.log_message(f"更新状态失败: {str(e)}", "ERROR")
            return False
    
    def save_config(self):
        """保存配置到文件"""
        config = {
            "app_id": self.app_id_var.get(),
            "base_id": self.base_id_var.get(),
            "table_id": self.table_id_var.get(),
            "save_path": self.save_path_var.get(),
            "min_delay": self.min_delay_var.get(),
            "max_delay": self.max_delay_var.get()
        }
        
        try:
            with open("config.json", "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            self.log_message("配置保存成功")
        except Exception as e:
            self.log_message(f"保存配置失败: {str(e)}", "ERROR")
    
    def load_config(self):
        """从文件加载配置"""
        try:
            if os.path.exists("config.json"):
                with open("config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
                
                self.app_id_var.set(config.get("app_id", ""))
                self.base_id_var.set(config.get("base_id", ""))
                self.table_id_var.set(config.get("table_id", ""))
                self.save_path_var.set(config.get("save_path", ""))
                self.min_delay_var.set(config.get("min_delay", "2"))
                self.max_delay_var.set(config.get("max_delay", "8"))
                
                self.log_message("配置加载成功")
        except Exception as e:
            self.log_message(f"加载配置失败: {str(e)}", "ERROR")
    
    def run(self):
        """运行应用程序"""
        self.root.mainloop()

if __name__ == "__main__":
    app = FeishuVideoDownloader()
    app.run()
