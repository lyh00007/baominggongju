# -*- coding: UTF-8 -*-
'''
@File    ：event_gui.py
@IDE     ：PyCharm 
@Author  ：修明
@Email   ：lzmpt@qq.com
@Date    ：2024/12/31 0031 22:46 
@Detail  ：报名工具辅助工具 - PyQt GUI版
'''
import base64
import hashlib
import json
import os
import random
import string
import threading
import time
import sys
from datetime import datetime
from urllib.parse import urlparse

import cv2
import requests
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QLineEdit, QPushButton, QTextEdit, QTableWidget, 
                             QTableWidgetItem, QTabWidget, QProgressBar, QMessageBox,
                             QGroupBox, QComboBox, QSpinBox, QCheckBox, QHeaderView,
                             QSplitter, QFrame, QListWidget, QListWidgetItem, QDialog)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QThread, QDateTime
from PyQt5.QtGui import QFont, QPalette, QColor, QPixmap, QIcon
from PyQt5 import QtGui

requests.packages.urllib3.disable_warnings()

class Login():
    def __init__(self):
        self.base_url = "https://api-xcx-qunsou.weiyoubot.cn"
        self.login_headers = {
            'accept': 'application/json, text/plain, */*',
            'accept-language': 'zh-CN,zh;q=0.9',
            'cache-control': 'no-cache',
            'dnt': '1',
            'origin': 'https://p.baominggongju.com',
            'pragma': 'no-cache',
            'priority': 'u=1, i',
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0'
        }
        self.submit_headers = {
            'authority': 'api-xcx-qunsou.weiyoubot.cn',
            'accept': '*/*',
            'accept-language': 'zh-CN,zh;q=0.9',
            'content-type': 'application/json',
            'referer': 'https://servicewechat.com/wxfaa08012777a431e/1173/page-frame.html',
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/107.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781(0x6700143B) NetType/WIFI MiniProgramEnv/Windows WindowsWechat/WMPF WindowsWechat(0x63090a13) XWEB/8555',
            'xweb_xhr': '1'
        }
        self.token = ""
        self.personal_info = ""
        self.extra_info = {}

    def get_personal_info(self):
        url = f"{self.base_url}/xcx/enroll/v1/userinfo"
        try:
            response = requests.get(
                url,
                params={"access_token": self.token},
                headers=self.login_headers,
                timeout=10,
                verify=False
            )
            response_data = response.json()
            if response_data.get('msg') == 'ok':
                self.personal_info = response_data['data']
                return self.personal_info
        except Exception as e:
            print(f"获取个人信息失败: {e}")
        return None

    def verify_token(self):
        personal_info = self.get_personal_info()
        if personal_info is None:
            return False
        
        self.personal_info = personal_info
        # 提取预填信息
        self.extra_info = {}
        extra_infos = personal_info.get('extra_info', [])
        for extra_info in extra_infos:
            if extra_info.get('name') and len(extra_info['name']) > 0:
                self.extra_info[extra_info['name'][0]] = extra_info.get('value', '')
        
        return True

class Lecture(Login):
    def __init__(self):
        super().__init__()
        self.history_item = []
        self.history_item_index = {}

    def get_history_registration(self):
        try:
            url = f"{self.base_url}/xcx/enroll/v1/user/history"
            response = requests.get(
                url, 
                params={"access_token": self.token}, 
                headers=self.login_headers,
                timeout=10,
                verify=False
            )
            response_data = response.json()
            if response.status_code == 200:
                data = response_data.get("data", [])
                self.history_item = []
                
                for history_item in data:
                    if history_item.get("status") == 1:  # 进行中的活动
                        history_data = {
                            "title": history_item.get("title", ""),
                            "start_time": history_item.get("start_time", 0),
                            "status": history_item.get("status", 0),
                            "eid": history_item.get("eid", ""),
                            "limit": history_item.get("limit", 0)
                        }
                        self.history_item.append(history_data)
                    else:
                        # 未开始的活动
                        current_timestamp = time.time()
                        item_start_time = history_item.get("start_time", 0)
                        if item_start_time > current_timestamp:
                            history_data = {
                                "title": history_item.get("title", ""),
                                "start_time": item_start_time,
                                "status": history_item.get("status", 0),
                                "eid": history_item.get("eid", ""),
                                "limit": history_item.get("limit", 0)
                            }
                            self.history_item.append(history_data)
                
                # 构建索引
                self.history_item_index = {}
                for index, item in enumerate(self.history_item, 1):
                    self.history_item_index[str(index)] = item
                
                return True
                
        except Exception as e:
            print(f"获取历史活动失败: {e}")
        
        return False

    def get_registration_info(self, eid: str):
        url = f"{self.base_url}/xcx/enroll/v1/req_detail"
        try:
            response = requests.get(
                url,
                params={"access_token": self.token, "eid": eid},
                headers=self.login_headers,
                timeout=10,
                verify=False
            )
            if response.status_code == 200:
                data = response.json().get('data', {})
                return data.get('req_info', [])
        except Exception as e:
            print(f"获取报名信息失败: {e}")
        return None

    def _is_calculation_field(self, field_name):
        if '=' in field_name:
            return True
        math_operators = ['+', '-', '×', '*', '÷', '/']
        has_operator = any(op in field_name for op in math_operators)
        if has_operator and any(char.isdigit() for char in field_name):
            return True
        return False

    def _calculate_expression(self, field_name):
        expression = field_name.strip()
        if expression.endswith('='):
            expression = expression[:-1]
        
        import re
        expression = re.sub(r'[^\d+\-×*÷/().\s]', '', expression)
        expression = expression.replace('×', '*').replace('÷', '/').replace(' ', '')
        
        try:
            result = eval(expression)
            return result
        except:
            return self._simple_calculate(field_name)

    def _simple_calculate(self, field_name):
        import re
        match = re.search(r'(\d+)\s*([+×*÷/\-])\s*(\d+)', field_name.replace('=', ''))
        if match:
            num1 = int(match.group(1))
            operator = match.group(2)
            num2 = int(match.group(3))
            
            if operator in ['+', '＋']:
                return num1 + num2
            elif operator in ['-', '－']:
                return num1 - num2
            elif operator in ['×', '*']:
                return num1 * num2
            elif operator in ['÷', '/']:
                return num1 // num2 if num2 != 0 else 0
        return 0

    def _get_field_value(self, item):
        field_name = item["field_name"]
        
        if self._is_calculation_field(field_name):
            try:
                result = self._calculate_expression(field_name)
                return "计算题", str(result)
            except:
                return "计算题", "0"
        
        field_name_clean = field_name.replace('#', '').replace('%', '').strip()
        
        for key, value in self.extra_info.items():
            if key == field_name_clean:
                return key, value
        
        field_name_set = set(field_name_clean)
        for key, value in self.extra_info.items():
            key_set = set(key)
            if key_set.issubset(field_name_set):
                return key, value
        
        if any(word in field_name for word in ['姓名', '名字', '名称']):
            return "姓名", self.extra_info.get('姓名', '未知')
        elif any(word in field_name for word in ['学号', '编号', '号码']):
            return "学号", self.extra_info.get('学号', '未知')
        elif any(word in field_name for word in ['学院', '院系', '专业']):
            return "学院", self.extra_info.get('学院', '1')
        
        return "未匹配", "默认值"

    def get_registration_info_main(self, eid):
        info = self.get_registration_info(eid)
        if not info:
            return None

        infoes = []
        for item in info:
            field_name_key, field_value = self._get_field_value(item)
            field_data = {
                "field_name": item["field_name"],
                "field_value": field_value,
                "field_key": item["field_key"],
                "ignore": item.get("ignore", 0)
            }
            infoes.append(field_data)
        
        return infoes

    def generate_a_and_s(self, eid: str, token: str):
        def randow_key():
            n = int(65536 * (1 + random.random()))
            return hex(n)[-4:]
        
        rand_part = randow_key()
        k = rand_part + token[:2]
        I = hashlib.md5(eid.encode()).hexdigest()
        b = int(time.time() * 1000)
        M = k + hashlib.md5(f"{I}{b}qwrq2w".encode()).hexdigest()
        return M, b

    def submit_registration(self, eid: str, info: list):
        url = f'{self.base_url}/xcx/enroll/v5/enroll'
        _a, _s = self.generate_a_and_s(eid=eid, token=self.token)
        
        data = {
            "access_token": self.token,
            "eid": eid,
            "info": info,
            "on_behalf": 0,
            "items": [],
            "referer": "",
            "fee_type": "",
            "from": "xcx",
            "_a": f"{_a}",
            "_s": f"{_s}"
        }

        try:
            response = requests.post(
                url,
                headers=self.submit_headers,
                data=json.dumps(data),
                verify=False,
                timeout=10
            )
            result = response.json()
            return result.get('msg') in ['', '提交次数超过限制', '活动期间，只允许提交1次'], result.get('msg', '未知错误')
        except Exception as e:
            return False, str(e)

class LoginThread(QThread):
    finished = pyqtSignal(bool, str)
    
    def __init__(self, token):
        super().__init__()
        self.token = token
        self.lecture = Lecture()
    
    def run(self):
        self.lecture.token = self.token
        success = self.lecture.verify_token()
        if success:
            self.finished.emit(True, "登录成功！")
        else:
            self.finished.emit(False, "登录失败，请检查token是否正确")

class HistoryThread(QThread):
    finished = pyqtSignal(bool, list)
    
    def __init__(self, lecture):
        super().__init__()
        self.lecture = lecture
    
    def run(self):
        success = self.lecture.get_history_registration()
        self.finished.emit(success, self.lecture.history_item)

class RegistrationThread(QThread):
    finished = pyqtSignal(bool, str)
    status_update = pyqtSignal(str)
    info_update = pyqtSignal(dict)  # 新增信号，用于传递详细信息
    
    def __init__(self, lecture, eid, delay_time=0):
        super().__init__()
        self.lecture = lecture
        self.eid = eid
        self.delay_time = delay_time
        self.is_running = True
    
    def run(self):
        try:
            # 获取活动信息
            activity = None
            for item in self.lecture.history_item:
                if item['eid'] == self.eid:
                    activity = item
                    break
            
            if not activity:
                self.finished.emit(False, "未找到活动信息")
                return
            
            start_time = activity['start_time']
            current_time = time.time()
            
            # 等待活动开始
            while self.is_running and current_time < start_time:
                remaining = start_time - current_time
                self.status_update.emit(f"等待活动开始... 剩余时间: {remaining:.1f}秒")
                time.sleep(0.5)
                current_time = time.time()
            
            if not self.is_running:
                return
            
            # 延迟提交
            if self.delay_time > 0:
                self.status_update.emit(f"延迟提交 {self.delay_time}毫秒...")
                time.sleep(self.delay_time / 1000)
            
            # 获取报名信息并提交
            self.status_update.emit("获取报名信息...")
            info = self.lecture.get_registration_info_main(self.eid)
            
            if info:
                # 输出题目信息
                self.info_update.emit({
                    'type': 'questions',
                    'data': info
                })
                
                self.status_update.emit("提交报名...")
                success, msg = self.lecture.submit_registration(self.eid, info)
                
                # 输出提交结果
                self.info_update.emit({
                    'type': 'result',
                    'success': success,
                    'message': msg,
                    'submitted_data': info
                })
                
                self.finished.emit(success, msg)
            else:
                self.finished.emit(False, "获取报名信息失败")
                
        except Exception as e:
            self.finished.emit(False, f"报名过程出错: {str(e)}")
    
    def stop(self):
        self.is_running = False

class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("用户登录")
        self.setFixedSize(400, 200)
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout()
        
        # Token输入
        token_layout = QHBoxLayout()
        token_layout.addWidget(QLabel("Token:"))
        self.token_input = QLineEdit()
        self.token_input.setPlaceholderText("请输入小程序抓包获取的token")
        token_layout.addWidget(self.token_input)
        layout.addLayout(token_layout)
        
        # 说明文字
        info_label = QLabel(
            "注意：请使用抓包工具获取小程序登录token\n"
            "推荐使用 ProxyPin 等抓包工具\n"
            "配置教程请参考项目文档"
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet("color: gray; font-size: 10px;")
        layout.addWidget(info_label)
        
        # 按钮
        button_layout = QHBoxLayout()
        self.login_btn = QPushButton("登录")
        self.login_btn.clicked.connect(self.accept)
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(self.login_btn)
        button_layout.addWidget(self.cancel_btn)
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def get_token(self):
        return self.token_input.text().strip()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.lecture = Lecture()
        self.registration_thread = None
        self.setup_ui()
        self.setup_signals()
        
    def setup_ui(self):
        self.setWindowTitle("报名工具辅助工具v2.0 - madebyxxg")
        self.setGeometry(100, 100, 1200, 800)
        
        # 设置样式
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #cccccc;
                border-radius: 5px;
                margin-top: 1ex;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
            QPushButton {
                background-color: #4CAF50;
                border: none;
                color: white;
                padding: 8px 16px;
                text-align: center;
                text-decoration: none;
                font-size: 14px;
                margin: 4px 2px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:disabled {
                background-color: #cccccc;
            }
            QTableWidget {
                gridline-color: #d0d0d0;
                selection-background-color: #4CAF50;
            }
            QHeaderView::section {
                background-color: #f0f0f0;
                padding: 4px;
                border: 1px solid #d0d0d0;
                font-weight: bold;
            }
        """)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        
        # 标题
        title_label = QLabel("报名工具辅助工具")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("font-size: 24px; font-weight: bold; color: #2c3e50; margin: 10px;")
        main_layout.addWidget(title_label)
        
        # 创建标签页
        self.tab_widget = QTabWidget()
        main_layout.addWidget(self.tab_widget)
        
        # 登录标签页
        self.setup_login_tab()
        # 活动标签页
        self.setup_activity_tab()
        # 个人信息标签页
        self.setup_profile_tab()
        # 报名监控标签页
        self.setup_monitor_tab()
        
        # 状态栏
        self.statusBar().showMessage("就绪")
        
    def setup_login_tab(self):
        login_tab = QWidget()
        layout = QVBoxLayout(login_tab)
        
        # 登录组
        login_group = QGroupBox("用户登录")
        login_layout = QVBoxLayout()
        
        # 当前登录状态
        self.login_status_label = QLabel("未登录")
        self.login_status_label.setStyleSheet("color: red; font-weight: bold;")
        login_layout.addWidget(self.login_status_label)
        
        # 登录按钮
        self.login_btn = QPushButton("点击登录")
        self.login_btn.clicked.connect(self.show_login_dialog)
        login_layout.addWidget(self.login_btn)
        
        login_group.setLayout(login_layout)
        layout.addWidget(login_group)
        
        # 使用说明组
        info_group = QGroupBox("使用说明")
        info_layout = QVBoxLayout()
        
        info_text = QTextEdit()
        info_text.setReadOnly(True)
        info_text.setPlainText(
        "使用说明：\n\n"
        "1. 本工具不自带抓包功能，access_token 需要用户自行抓取；\n"
        "2. 正确流程：先在微信小程序中正常登录 → 刷新活动列表 → 在小程序内填写个人预设信息；\n"
        "3. 完成以上操作后，再使用抓包工具（如 ProxyPin、mitmproxy、Stream、X-Recorder 等）抓取接口请求；\n"
        "4. 抓取目标接口：https://api-xcx-qunsou.weiyoubot.cn，从中提取 access_token；\n"
        "5. 获取 access_token 后，将其填入本程序，即可自动查询活动或执行报名。\n\n"
        "⚠ 本工具仅供学习与技术研究使用，请勿用于任何违规用途。\n\n"
)
        info_layout.addWidget(info_text)
        info_group.setLayout(info_layout)
        layout.addWidget(info_group)
        
        self.tab_widget.addTab(login_tab, "登录")
        
    def setup_activity_tab(self):
        activity_tab = QWidget()
        layout = QVBoxLayout(activity_tab)
        
        # 活动列表组
        activity_group = QGroupBox("历史活动")
        activity_layout = QVBoxLayout()
        
        # 刷新按钮
        refresh_layout = QHBoxLayout()
        self.refresh_btn = QPushButton("刷新活动列表")
        self.refresh_btn.clicked.connect(self.refresh_activities)
        refresh_layout.addWidget(self.refresh_btn)
        refresh_layout.addStretch()
        activity_layout.addLayout(refresh_layout)
        
        # 活动表格
        self.activity_table = QTableWidget()
        self.activity_table.setColumnCount(5)
        self.activity_table.setHorizontalHeaderLabels(["序号", "活动标题", "开始时间", "状态", "报名人数"])
        self.activity_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        activity_layout.addWidget(self.activity_table)
        
        activity_group.setLayout(activity_layout)
        layout.addWidget(activity_group)
        
        self.tab_widget.addTab(activity_tab, "活动列表")
        
    def setup_profile_tab(self):
        profile_tab = QWidget()
        layout = QVBoxLayout(profile_tab)
        
        # 个人信息组
        personal_group = QGroupBox("个人信息")
        personal_layout = QVBoxLayout()
        
        self.profile_table = QTableWidget()
        self.profile_table.setColumnCount(2)
        self.profile_table.setHorizontalHeaderLabels(["字段", "值"])
        self.profile_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        personal_layout.addWidget(self.profile_table)
        
        personal_group.setLayout(personal_layout)
        layout.addWidget(personal_group)
        
        # 预填信息组
        extra_group = QGroupBox("预填信息")
        extra_layout = QVBoxLayout()
        
        self.extra_table = QTableWidget()
        self.extra_table.setColumnCount(2)
        self.extra_table.setHorizontalHeaderLabels(["字段", "值"])
        self.extra_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        extra_layout.addWidget(self.extra_table)
        
        extra_group.setLayout(extra_layout)
        layout.addWidget(extra_group)
        
        self.tab_widget.addTab(profile_tab, "个人信息")
        
    def setup_monitor_tab(self):
        monitor_tab = QWidget()
        layout = QVBoxLayout(monitor_tab)
        
        # 活动选择组
        select_group = QGroupBox("选择活动")
        select_layout = QVBoxLayout()
        
        # 活动选择
        activity_select_layout = QHBoxLayout()
        activity_select_layout.addWidget(QLabel("选择活动:"))
        self.activity_combo = QComboBox()
        activity_select_layout.addWidget(self.activity_combo)
        select_layout.addLayout(activity_select_layout)
        
        # 活动信息
        self.selected_activity_info = QTextEdit()
        self.selected_activity_info.setReadOnly(True)
        self.selected_activity_info.setMaximumHeight(100)
        select_layout.addWidget(self.selected_activity_info)
        
        # 延迟设置
        delay_layout = QHBoxLayout()
        delay_layout.addWidget(QLabel("延迟提交(毫秒):"))
        self.delay_spin = QSpinBox()
        self.delay_spin.setRange(0, 10000)
        self.delay_spin.setValue(0)
        self.delay_spin.setSuffix(" ms")
        delay_layout.addWidget(self.delay_spin)
        delay_layout.addStretch()
        select_layout.addLayout(delay_layout)
        
        select_group.setLayout(select_layout)
        layout.addWidget(select_group)
        
        # 监控控制组
        control_group = QGroupBox("报名监控")
        control_layout = QVBoxLayout()
        
        # 状态显示
        self.monitor_status = QLabel("未开始监控")
        self.monitor_status.setStyleSheet("font-weight: bold; color: gray;")
        control_layout.addWidget(self.monitor_status)
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        control_layout.addWidget(self.progress_bar)
        
        # 控制按钮
        button_layout = QHBoxLayout()
        self.start_btn = QPushButton("开始监控")
        self.start_btn.clicked.connect(self.start_monitoring)
        self.stop_btn = QPushButton("停止监控")
        self.stop_btn.clicked.connect(self.stop_monitoring)
        self.stop_btn.setEnabled(False)
        button_layout.addWidget(self.start_btn)
        button_layout.addWidget(self.stop_btn)
        button_layout.addStretch()
        control_layout.addLayout(button_layout)
        
        # 日志输出
        log_group = QGroupBox("监控日志")
        log_layout = QVBoxLayout()
        
        self.log_output = QTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setMaximumHeight(300)  # 限制高度，避免占用太多空间
        log_layout.addWidget(self.log_output)
        
        log_group.setLayout(log_layout)
        layout.addWidget(log_group)
        
        control_group.setLayout(control_layout)
        layout.addWidget(control_group)
        
        self.tab_widget.addTab(monitor_tab, "报名监控")
        
    def setup_signals(self):
        self.activity_combo.currentIndexChanged.connect(self.on_activity_selected)
        
    def show_login_dialog(self):
        dialog = LoginDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            token = dialog.get_token()
            if token:
                self.login_with_token(token)
    
    def login_with_token(self, token):
        self.login_btn.setEnabled(False)
        self.login_btn.setText("登录中...")
        
        self.login_thread = LoginThread(token)
        self.login_thread.finished.connect(self.on_login_finished)
        self.login_thread.start()
    
    def on_login_finished(self, success, message):
        if success:
            self.lecture = self.login_thread.lecture
            self.login_status_label.setText(f"已登录 - 用户名: {self.lecture.personal_info.get('name', '未知')}")
            self.login_status_label.setStyleSheet("color: green; font-weight: bold;")
            self.refresh_activities()
            self.update_profile_info()
            self.update_activity_combo()
            QMessageBox.information(self, "登录成功", message)
        else:
            self.login_status_label.setText("登录失败")
            self.login_status_label.setStyleSheet("color: red; font-weight: bold;")
            QMessageBox.warning(self, "登录失败", message)
        
        self.login_btn.setEnabled(True)
        self.login_btn.setText("重新登录")
    
    def refresh_activities(self):
        if not self.lecture.token:
            QMessageBox.warning(self, "错误", "请先登录")
            return
        
        self.refresh_btn.setEnabled(False)
        self.refresh_btn.setText("获取中...")
        
        self.history_thread = HistoryThread(self.lecture)
        self.history_thread.finished.connect(self.on_history_finished)
        self.history_thread.start()
    
    def on_history_finished(self, success, activities):
        if success:
            self.update_activity_table(activities)
            self.update_activity_combo()
            self.statusBar().showMessage(f"获取到 {len(activities)} 个活动")
        else:
            QMessageBox.warning(self, "错误", "获取活动列表失败")
        
        self.refresh_btn.setEnabled(True)
        self.refresh_btn.setText("刷新活动列表")
    
    def update_activity_table(self, activities):
        self.activity_table.setRowCount(len(activities))
        
        for row, activity in enumerate(activities):
            # 序号
            self.activity_table.setItem(row, 0, QTableWidgetItem(str(row + 1)))
            # 标题
            self.activity_table.setItem(row, 1, QTableWidgetItem(activity['title']))
            # 开始时间
            start_time = datetime.fromtimestamp(activity['start_time']).strftime('%Y-%m-%d %H:%M:%S')
            self.activity_table.setItem(row, 2, QTableWidgetItem(start_time))
            # 状态
            status = "进行中" if activity['status'] == 1 else "未开始"
            self.activity_table.setItem(row, 3, QTableWidgetItem(status))
            # 报名人数
            self.activity_table.setItem(row, 4, QTableWidgetItem(str(activity['limit'])))
    
    def update_activity_combo(self):
        self.activity_combo.clear()
        for index, activity in enumerate(self.lecture.history_item, 1):
            self.activity_combo.addItem(f"{index}. {activity['title']}", activity['eid'])
    
    def on_activity_selected(self, index):
        if index >= 0 and self.lecture.history_item:
            activity_index = index
            if activity_index < len(self.lecture.history_item):
                activity = self.lecture.history_item[activity_index]
                info_text = f"活动标题: {activity['title']}\n"
                info_text += f"开始时间: {datetime.fromtimestamp(activity['start_time']).strftime('%Y-%m-%d %H:%M:%S')}\n"
                info_text += f"活动状态: {'进行中' if activity['status'] == 1 else '未开始'}\n"
                info_text += f"报名人数: {activity['limit']}"
                self.selected_activity_info.setPlainText(info_text)
    
    def update_profile_info(self):
        # 更新个人信息表格
        self.profile_table.setRowCount(2)
        self.profile_table.setItem(0, 0, QTableWidgetItem("姓名"))
        self.profile_table.setItem(0, 1, QTableWidgetItem(self.lecture.personal_info.get('name', '未知')))
        self.profile_table.setItem(1, 0, QTableWidgetItem("电话"))
        self.profile_table.setItem(1, 1, QTableWidgetItem(self.lecture.personal_info.get('phone', '未知')))
        
        # 更新预填信息表格
        self.extra_table.setRowCount(len(self.lecture.extra_info))
        for row, (key, value) in enumerate(self.lecture.extra_info.items()):
            self.extra_table.setItem(row, 0, QTableWidgetItem(key))
            self.extra_table.setItem(row, 1, QTableWidgetItem(str(value)))
    
    def start_monitoring(self):
        if self.activity_combo.currentIndex() == -1:
            QMessageBox.warning(self, "错误", "请先选择一个活动")
            return
        
        activity_index = self.activity_combo.currentIndex()
        eid = self.activity_combo.currentData()
        delay_time = self.delay_spin.value()
        
        self.log_output.clear()  # 清空之前的日志
        self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] 🚀 开始监控活动...")
        self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] 📋 活动ID: {eid}")
        self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] ⏰ 延迟设置: {delay_time}ms")
        self.log_output.append("=" * 50)
        
        self.monitor_status.setText("监控中...")
        self.monitor_status.setStyleSheet("color: orange; font-weight: bold;")
        
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.progress_bar.setVisible(True)
        
        self.registration_thread = RegistrationThread(self.lecture, eid, delay_time)
        self.registration_thread.finished.connect(self.on_registration_finished)
        self.registration_thread.status_update.connect(self.on_status_update)
        self.registration_thread.info_update.connect(self.on_info_update)  # 新增信号连接
        self.registration_thread.start()
    
    def on_info_update(self, info_data):
        """处理详细信息更新"""
        info_type = info_data.get('type')
        
        if info_type == 'questions':
            questions = info_data.get('data', [])
            self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] 📝 获取到报名题目:")
            self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] 📋 共 {len(questions)} 个字段:")
            
            for i, question in enumerate(questions, 1):
                field_name = question.get('field_name', '')
                field_value = question.get('field_value', '')
                field_key = question.get('field_key', '')
                ignore = question.get('ignore', 0)
                
                self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}]   {i}. 【{field_name}】")
                self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}]     答案: {field_value}")
                self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}]     字段键: {field_key}")
                if ignore == 1:
                    self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}]     ⚠️ 忽略字段")
            
            self.log_output.append("=" * 50)
        
        elif info_type == 'result':
            success = info_data.get('success', False)
            message = info_data.get('message', '')
            submitted_data = info_data.get('submitted_data', [])
            
            if success:
                self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ 提交成功!")
            else:
                self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] ❌ 提交失败!")
            
            self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] 📤 服务器返回: {message}")
            
            # 显示提交的数据摘要
            self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] 📊 提交数据摘要:")
            for i, data in enumerate(submitted_data, 1):
                field_name = data.get('field_name', '')
                field_value = data.get('field_value', '')[:50]  # 限制显示长度
                if len(data.get('field_value', '')) > 50:
                    field_value += "..."
                
                self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}]   {i}. {field_name} → {field_value}")


    def stop_monitoring(self):
        if self.registration_thread:
            self.registration_thread.stop()
            self.registration_thread.wait(1000)
        
        self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] 监控已停止")
        self.monitor_status.setText("监控已停止")
        self.monitor_status.setStyleSheet("color: gray; font-weight: bold;")
        
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress_bar.setVisible(False)
    
    def on_status_update(self, status):
        self.monitor_status.setText(status)
        # 只在重要状态更新时输出到日志
        if "等待活动开始" not in status or "剩余时间:" in status and int(status.split(":")[1].split(".")[0]) % 5 == 0:
            self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] ⏳ {status}")
            
    def on_registration_finished(self, success, message):
        if success:
            self.monitor_status.setText("报名成功！")
            self.monitor_status.setStyleSheet("color: green; font-weight: bold;")
            self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ 报名成功: {message}")
            QMessageBox.information(self, "报名成功", f"报名成功！\n{message}")
        else:
            self.monitor_status.setText("报名失败")
            self.monitor_status.setStyleSheet("color: red; font-weight: bold;")
            self.log_output.append(f"[{datetime.now().strftime('%H:%M:%S')}] ❌ 报名失败: {message}")
            QMessageBox.warning(self, "报名失败", f"报名失败\n{message}")
        
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress_bar.setVisible(False)

def main():
    app = QApplication(sys.argv)
    
    # 设置应用程序信息
    app.setApplicationName("报名工具辅助工具")
    app.setApplicationVersion("2.0")
    app.setOrganizationName("修明")
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()