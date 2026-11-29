import threading
import os
import time
import re
import json
import requests
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.clock import Clock

# 处理手机端路径兼容
try:
    from android.storage import primary_external_storage_path
    IS_ANDROID = True
except ImportError:
    IS_ANDROID = False

def get_save_folder():
    if IS_ANDROID:
        base_path = primary_external_storage_path()
    else:
        base_path = os.path.expanduser("~")
    folder = os.path.join(base_path, "MySpiderData")
    os.makedirs(folder, exist_ok=True)
    return folder

# ==========================================
# 👇 核心爬虫逻辑 👇
# ==========================================
def my_spider(urls_text, cookie_input, referer_input, log_func):
    log_func("=== 开始处理任务 ===")
    
    url_list = [line.strip() for line in urls_text.split('\n') if line.strip()]
    if not url_list:
        log_func("错误：没有输入任何网址！")
        return
        
    log_func(f"共检测到 {len(url_list)} 条网址待处理。")
    save_dir = get_save_folder()
    
    user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

    for index, url in enumerate(url_list, 1):
        log_func(f"\n[{index}/{len(url_list)}] 正在解析: {url}")
        
        try:
            # 加上 Referer 和完整的请求头
            headers = {
                "cookie": cookie_input,
                'user-agent': user_agent,
                'Referer': referer_input, # 👈 这里使用了输入的 Referer
            }

            thejson = requests.get(url=url, headers=headers, timeout=15)
            
            there = "<script>window.__playinfo__=(.*?)</script>"
            match = re.findall(there, thejson.text)
            if not match:
                log_func(f"❌ 解析失败: 未找到 __playinfo__ 数据。请检查链接或Cookie。")
                continue
                
            thedata = match[0]
            s = json.loads(thedata)
            audioUrl = s["data"]["dash"]["audio"][0]['baseUrl']
            
            there2 = "<title>(.*?)</title>"
            name = str(re.findall(there2, thejson.text)[0])
            title = re.sub(r'[\\/:*?"<>|]', '', name)
            
            file_path = os.path.join(save_dir, f"{title}.mp3")
            log_func(f"正在下载: {title}.mp3")
            
            # 下载音频时也必须带上 Referer，否则直接 403
            audior = requests.get(url=audioUrl, headers=headers, stream=True, timeout=20)
            with open(file_path, "wb") as f:
                for chunk in audior.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        
            log_func(f"✅ 保存成功: {title}.mp3")
            
        except Exception as e:
            log_func(f"❌ 处理出错: {str(e)}")
            
    log_func("\n=== 所有任务执行完毕 ===")

# ==========================================
# 👇 UI 界面 👇
# ==========================================
class SpiderApp(App):
    def build(self):
        layout = BoxLayout(orientation='vertical', padding=10, spacing=10)
        
        self.url_input = TextInput(hint_text='请粘贴多条网址 (一行一个)', multiline=True, size_hint_y=0.3)
        
        self.cookie_input = TextInput(hint_text='请输入 Cookie (必填)', multiline=False, size_hint_y=0.1)
        
        # 新增：Referer 输入框，默认给个B站的，如果以后换网站直接改这里
        self.referer_input = TextInput(
            text='https://www.bilibili.com/', 
            hint_text='请输入 Referer (防盗链来源)', 
            multiline=False, 
            size_hint_y=0.1
        )
        
        scroll = ScrollView(size_hint_y=0.35)
        self.log_label = Label(text="等待执行...", size_hint_y=None, halign='left', valign='top')
        self.log_label.bind(texture_size=lambda instance, value: setattr(instance, 'height', value[1]))
        self.log_label.bind(width=lambda instance, value: setattr(instance, 'text_size', (value, None)))
        scroll.add_widget(self.log_label)
        
        self.btn = Button(text='启动批量下载', size_hint_y=0.15, background_color=(0, 0.8, 1, 1))
        self.btn.bind(on_press=self.start_spider)
        
        layout.add_widget(self.url_input)
        layout.add_widget(self.cookie_input)
        layout.add_widget(self.referer_input)
        layout.add_widget(scroll)
        layout.add_widget(self.btn)
        
        return layout

    def update_log(self, message):
        def update(instance, value):
            self.log_label.text += f"\n{message}"
        Clock.schedule_once(lambda dt: update(self.log_label, message), 0)

    def start_spider(self, instance):
        urls_text = self.url_input.text.strip()
        cookie = self.cookie_input.text.strip()
        referer = self.referer_input.text.strip()
        
        if not urls_text or not cookie:
            self.update_log("⚠️ 提示：网址和 Cookie 必须填写！")
            return
            
        self.btn.disabled = True
        
        def run_thread():
            my_spider(urls_text, cookie, referer, self.update_log)
            Clock.schedule_once(lambda dt: setattr(self.btn, 'disabled', False), 0)
            
        threading.Thread(target=run_thread, daemon=True).start()

if __name__ == '__main__':
    SpiderApp().run()
